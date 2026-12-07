"""
KAMA 1.2 — ortak çok etiketli eğitim betiği (Türkçe ve İngilizce, her makinede aynı).

  python egit_ortak.py --dil tr --temel <taban_dizini> --egitim e.jsonl --dogrulama d.jsonl --cikti model/kama-1.2-tr
  python egit_ortak.py --dil en --temel <taban_dizini> --egitim e.jsonl --dogrulama d.jsonl --cikti model/kama-1.2-en

Çıkışlar (sigmoid): K küfür · H hakaret · N nefret · T tehdit · Z zorbalık · KZ kendine zarar (hepsi 0 → temiz).
Eşikler doğrulama kümesinde her etiketin F1'ini en yükseltecek değere ayarlanır.
Donanım karşılaştırması için olcumler.json'a: kart adı, süre, örnek/sn, en yüksek GPU belleği, ayarlar yazılır.
--cpu-adim N: ekran kartı olmadan yalnız N adım koşup hızı ölçer (tam eğitim yapmaz).
"""
import argparse, json, os, platform, random, time
from pathlib import Path
import torch
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

ETIKETLER = ["K", "H", "N", "T", "Z", "KZ"]


def kucuk(s, dil):
    return s.replace("İ", "i").replace("I", "ı").lower() if dil == "tr" else s


def oku(yol):
    return [json.loads(l) for l in open(yol, encoding="utf-8")]


def topla_f(tok, uz, dil):
    def f(parti):
        k = tok([kucuk(o["metin"], dil) for o in parti], truncation=True, max_length=uz, padding=True, return_tensors="pt")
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
    return 2 * tp / max(1, 2 * tp + fp + fn)


def esik_bul(P, G):
    return {e: max((f1(P, G, j, x / 100), x / 100) for x in range(20, 91, 2))[1] for j, e in enumerate(ETIKETLER)}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--dil", choices=["tr", "en"], required=True)
    a.add_argument("--temel", required=True)
    a.add_argument("--egitim", required=True)
    a.add_argument("--dogrulama", required=True)
    a.add_argument("--cikti", required=True)
    a.add_argument("--tur", type=int, default=3)
    a.add_argument("--paket", type=int, default=32)
    a.add_argument("--uzunluk", type=int, default=128)
    a.add_argument("--oran", type=float, default=3e-5)
    a.add_argument("--tohum", type=int, default=42)
    a.add_argument("--cpu-adim", type=int, default=0)
    arg = a.parse_args()
    random.seed(arg.tohum); torch.manual_seed(arg.tohum)
    cihaz = "cpu" if arg.cpu_adim else "cuda"
    kart = torch.cuda.get_device_name(0) if cihaz == "cuda" else platform.processor() or platform.machine()
    tok = AutoTokenizer.from_pretrained(arg.temel)
    model = AutoModelForSequenceClassification.from_pretrained(
        arg.temel, num_labels=len(ETIKETLER), problem_type="multi_label_classification",
        id2label=dict(enumerate(ETIKETLER)), label2id={e: i for i, e in enumerate(ETIKETLER)}).to(cihaz)
    egitim, dogrulama = oku(arg.egitim), oku(arg.dogrulama)
    say = {e: sum(o["etiket"].get(e, 0) for o in egitim) for e in ETIKETLER}
    print(f"[{kart}] dil {arg.dil} · eğitim {len(egitim)} · pozitif {say}", flush=True)
    pw = torch.tensor([min(6.0, max(1.0, (len(egitim) / max(1, say[e])) ** 0.5 / 2)) for e in ETIKETLER], device=cihaz)
    kf = torch.nn.BCEWithLogitsLoss(pos_weight=pw, reduction="none")
    c = topla_f(tok, arg.uzunluk, arg.dil)
    g = torch.Generator(); g.manual_seed(arg.tohum)
    yuk = DataLoader(egitim, batch_size=arg.paket, shuffle=True, collate_fn=c, num_workers=0, generator=g)
    yuk_d = DataLoader(dogrulama, batch_size=128, collate_fn=c)
    opt = torch.optim.AdamW(model.parameters(), lr=arg.oran, weight_decay=0.01)
    adim = len(yuk) * arg.tur
    plan = get_linear_schedule_with_warmup(opt, int(adim * 0.06), adim)
    olcek = torch.amp.GradScaler("cuda", enabled=cihaz == "cuda")
    cikti = Path(arg.cikti); cikti.mkdir(parents=True, exist_ok=True)
    if cihaz == "cuda": torch.cuda.reset_peak_memory_stats()
    en_iyi, gecmis, t0, ornek = -1.0, [], time.time(), 0
    for tur in range(1, arg.tur + 1):
        model.train(); bas = time.time(); top = 0.0
        for i, k in enumerate(yuk, 1):
            y = k.pop("labels").to(cihaz); w = k.pop("agirlik").to(cihaz)
            k = {a_: v.to(cihaz) for a_, v in k.items()}
            with torch.autocast("cuda", dtype=torch.float16, enabled=cihaz == "cuda"):
                lg = model(**k).logits.float()
            kayip = (kf(lg, y).mean(1) * w).sum() / w.sum()
            opt.zero_grad(set_to_none=True); olcek.scale(kayip).backward(); olcek.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); olcek.step(opt); olcek.update(); plan.step()
            top += kayip.item(); ornek += len(y)
            if i % 300 == 0: print(f"  tur {tur} adım {i}/{len(yuk)} kayıp {top / i:.4f} ({time.time() - bas:.0f} sn)", flush=True)
            if arg.cpu_adim and i >= arg.cpu_adim:
                sn = time.time() - t0
                tahmin = sn / i * len(yuk) * arg.tur
                o = {"kart": kart, "cihaz": "cpu", "adim": i, "sure_sn": round(sn, 1), "ornek_sn": round(ornek / sn, 2),
                     "tam_egitim_tahmini_saat": round(tahmin / 3600, 1), "cekirdek": os.cpu_count()}
                (cikti / "cpu_olcum.json").write_text(json.dumps(o, ensure_ascii=False, indent=2)); print(o); return
        P, G = olasiliklar(model, yuk_d, cihaz)
        es = esik_bul(P, G)
        f = {e: round(f1(P, G, j, es[e]), 4) for j, e in enumerate(ETIKETLER)}
        makro = sum(f.values()) / len(f)
        gecmis.append({"tur": tur, "kayip": round(top / len(yuk), 4), "dogrulama_f1": f, "makro": round(makro, 4), "tur_sn": round(time.time() - bas, 1)})
        print(f"TUR {tur}: kayıp {top / len(yuk):.4f} · makro-F1 {makro:.4f} {f} · {time.time() - bas:.0f} sn", flush=True)
        if makro > en_iyi:
            en_iyi = makro
            model.save_pretrained(cikti); tok.save_pretrained(cikti)
            (cikti / "esikler.json").write_text(json.dumps(es))
    sure = time.time() - t0
    (cikti / "olcumler.json").write_text(json.dumps({
        "model": f"KAMA 1.2 ({arg.dil})", "temel": arg.temel, "etiketler": ETIKETLER, "egitim_adedi": len(egitim),
        "dogrulama_adedi": len(dogrulama), "pozitif": say, "gecmis": gecmis, "en_iyi_makro_f1": round(en_iyi, 4),
        "donanim": {"kart": kart, "sure_dk": round(sure / 60, 1), "ornek_sn": round(ornek / sure, 1),
                    "en_yuksek_gpu_bellek_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2) if cihaz == "cuda" else None,
                    "torch": torch.__version__, "python": platform.python_version()},
        "ayarlar": vars(arg), "tarih": time.strftime("%Y-%m-%d %H:%M")}, ensure_ascii=False, indent=2))
    print(f"BİTTİ {sure / 60:.1f} dk · en iyi makro-F1 {en_iyi:.4f}", flush=True)


if __name__ == "__main__":
    main()
