"""
KAMA v3 — çok etiketli eğitim (sıfırdan, yalnız özgün Türkçe veri + yerel modelle etiketlenmiş/üretilmiş veri).

Temel: dbmdz/bert-base-turkish-128k-uncased (MIT). Çıkışlar (sigmoid, çok etiketli):
  K küfür · H hakaret · N nefret · T tehdit · Z zorbalık · KZ kendine zarar   (hepsi 0 → temiz)
Girdi: veri/egitim_v3.jsonl, veri/dogrulama_v3.jsonl  {"metin", "etiket": {K:0/1,...}}
Çıktı: model/kama-v3/ (model, tokenizer, esikler.json, olcumler.json)
Eşikler doğrulama kümesinde her etiket için F1'i en yükseltecek değere ayarlanır (yanlış alarmı sınırlayarak).
"""
import argparse, json, random, time
from pathlib import Path
import torch
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

KOK = Path(__file__).parent
ETIKETLER = ["K", "H", "N", "T", "Z", "KZ"]
TEMEL = "dbmdz/bert-base-turkish-128k-uncased"


def tr_kucuk(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def oku(ad):
    return [json.loads(l) for l in (KOK / "veri" / ad).open(encoding="utf-8")]


def topla_f(tok, uz):
    def f(parti):
        k = tok([tr_kucuk(o["metin"]) for o in parti], truncation=True, max_length=uz, padding=True, return_tensors="pt")
        k["labels"] = torch.tensor([[float(o["etiket"].get(e, 0)) for e in ETIKETLER] for o in parti])
        k["agirlik"] = torch.tensor([float(o.get("agirlik", 1.0)) for o in parti])
        return k
    return f


@torch.no_grad()
def olasiliklar(model, yuk, cihaz):
    model.eval(); P, G = [], []
    for k in yuk:
        G += k.pop("labels").tolist(); k.pop("agirlik")
        k = {a: v.to(cihaz) for a, v in k.items()}
        with torch.autocast("cuda", dtype=torch.float16, enabled=cihaz == "cuda"):
            P += torch.sigmoid(model(**k).logits.float()).cpu().tolist()
    return P, G


def f1(P, G, j, e):
    tp = sum(1 for p, g in zip(P, G) if p[j] >= e and g[j]); fp = sum(1 for p, g in zip(P, G) if p[j] >= e and not g[j])
    fn = sum(1 for p, g in zip(P, G) if p[j] < e and g[j])
    return 2 * tp / max(1, 2 * tp + fp + fn), fp, tp + fn


def esik_bul(P, G):
    es = {}
    for j, e in enumerate(ETIKETLER):
        en = max((f1(P, G, j, x / 100)[0], x / 100) for x in range(20, 91, 2))
        es[e] = en[1]
    return es


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--tur", type=int, default=3)
    a.add_argument("--paket", type=int, default=32)
    a.add_argument("--uzunluk", type=int, default=128)
    a.add_argument("--oran", type=float, default=3e-5)
    a.add_argument("--cikti", default="model/kama-v3")
    arg = a.parse_args()
    random.seed(42); torch.manual_seed(42)
    cihaz = "cuda"
    tok = AutoTokenizer.from_pretrained(TEMEL)
    model = AutoModelForSequenceClassification.from_pretrained(
        TEMEL, num_labels=len(ETIKETLER), problem_type="multi_label_classification",
        id2label=dict(enumerate(ETIKETLER)), label2id={e: i for i, e in enumerate(ETIKETLER)}).to(cihaz)
    egitim, dogrulama = oku("egitim_v3.jsonl"), oku("dogrulama_v3.jsonl")
    say = {e: sum(o["etiket"].get(e, 0) for o in egitim) for e in ETIKETLER}
    print("eğitim:", len(egitim), "pozitif:", say, flush=True)
    # Nadir etiketlere ek ağırlık (en çok 6x)
    pw = torch.tensor([min(6.0, max(1.0, (len(egitim) / max(1, say[e])) ** 0.5 / 2)) for e in ETIKETLER], device=cihaz)
    print("pos_weight:", dict(zip(ETIKETLER, [round(x, 2) for x in pw.tolist()])), flush=True)
    kf = torch.nn.BCEWithLogitsLoss(pos_weight=pw, reduction="none")
    c = topla_f(tok, arg.uzunluk)
    yuk = DataLoader(egitim, batch_size=arg.paket, shuffle=True, collate_fn=c, num_workers=0)
    yuk_d = DataLoader(dogrulama, batch_size=128, collate_fn=c)
    opt = torch.optim.AdamW(model.parameters(), lr=arg.oran, weight_decay=0.01)
    adim = len(yuk) * arg.tur
    plan = get_linear_schedule_with_warmup(opt, int(adim * 0.06), adim)
    olcek = torch.amp.GradScaler("cuda")
    cikti = KOK / arg.cikti; cikti.mkdir(parents=True, exist_ok=True)
    en_iyi, gecmis = -1.0, []
    for tur in range(1, arg.tur + 1):
        model.train(); bas = time.time(); top = 0.0
        for i, k in enumerate(yuk, 1):
            y = k.pop("labels").to(cihaz); w = k.pop("agirlik").to(cihaz)
            k = {a_: v.to(cihaz) for a_, v in k.items()}
            with torch.autocast("cuda", dtype=torch.float16):
                lg = model(**k).logits.float()
            kayip = (kf(lg, y).mean(1) * w).sum() / w.sum()
            opt.zero_grad(set_to_none=True); olcek.scale(kayip).backward(); olcek.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); olcek.step(opt); olcek.update(); plan.step()
            top += kayip.item()
            if i % 300 == 0: print(f"  tur {tur} adım {i}/{len(yuk)} kayıp {top / i:.4f} ({time.time() - bas:.0f} sn)", flush=True)
        P, G = olasiliklar(model, yuk_d, cihaz)
        es = esik_bul(P, G)
        f = {e: round(f1(P, G, j, es[e])[0], 4) for j, e in enumerate(ETIKETLER)}
        makro = sum(f.values()) / len(f)
        gecmis.append({"tur": tur, "kayip": round(top / len(yuk), 4), "dogrulama_f1": f, "makro": round(makro, 4)})
        print(f"TUR {tur}: kayıp {top / len(yuk):.4f} · doğrulama makro-F1 {makro:.4f} {f} · {time.time() - bas:.0f} sn", flush=True)
        if makro > en_iyi:
            en_iyi = makro
            model.save_pretrained(cikti); tok.save_pretrained(cikti)
            (cikti / "esikler.json").write_text(json.dumps(es))
            print("  → kaydedildi, eşikler", es, flush=True)
    (cikti / "olcumler.json").write_text(json.dumps({"model": "KAMA v3", "temel": TEMEL, "etiketler": ETIKETLER, "egitim_adedi": len(egitim),
        "gecmis": gecmis, "ayarlar": vars(arg), "tarih": time.strftime("%Y-%m-%d %H:%M")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
