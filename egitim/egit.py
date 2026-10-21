"""
KAMA AI — Kötü Amaçlı Metinleri Ayıklama · model eğitimi

Temel model: dbmdz/bert-base-turkish-128k-uncased (BERTurk, MIT lisansı)
Sınıflar: TEMIZ, KUFUR, HAKARET, NEFRET
Kullanım: .venv/bin/python egit.py [--tur 3] [--paket 32]
Çıktı: model/kama-v2/ (model, tokenizer, etiketler.json, olcumler.json)
"""
import argparse
import json
import math
import random
import time
from collections import Counter
from pathlib import Path

import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

KOK = Path(__file__).parent
SINIFLAR = ["TEMIZ", "KUFUR", "HAKARET", "NEFRET"]
TEMEL = "dbmdz/bert-base-turkish-128k-uncased"


def tr_kucuk(s: str) -> str:
    """Türkçeye uygun küçük harf (İ→i, I→ı); uncased BERTurk için eğitimde ve çalışırken aynı."""
    return s.replace("İ", "i").replace("I", "ı").lower()


def oku(ad: str) -> list[dict]:
    return [json.loads(l) for l in (KOK / "veri" / ad).open(encoding="utf-8")]


class Kume(Dataset):
    def __init__(self, ornekler, tok, uzunluk):
        self.o, self.tok, self.uz = ornekler, tok, uzunluk

    def __len__(self):
        return len(self.o)

    def __getitem__(self, i):
        return self.o[i]

    def topla(self, parti):
        k = self.tok([tr_kucuk(o["metin"]) for o in parti], truncation=True, max_length=self.uz, padding=True, return_tensors="pt")
        if "etiket" in parti[0]:
            k["labels"] = torch.tensor([SINIFLAR.index(o["etiket"]) for o in parti])
        return k


def olc(gercek: list[int], tahmin: list[int]) -> dict:
    n = len(SINIFLAR)
    m = [[0] * n for _ in range(n)]
    for g, t in zip(gercek, tahmin):
        m[g][t] += 1
    sinif = {}
    for i, ad in enumerate(SINIFLAR):
        tp = m[i][i]; fp = sum(m[j][i] for j in range(n)) - tp; fn = sum(m[i]) - tp
        p = tp / (tp + fp) if tp + fp else 0.0; r = tp / (tp + fn) if tp + fn else 0.0
        sinif[ad] = {"kesinlik": round(p, 4), "duyarlilik": round(r, 4), "f1": round(2 * p * r / (p + r) if p + r else 0.0, 4), "adet": sum(m[i])}
    dogru = sum(m[i][i] for i in range(n))
    # İkili görünüm: zararlı (TEMIZ dışı) mı?
    tp = sum(m[i][j] for i in range(1, n) for j in range(1, n)); fp = sum(m[0][j] for j in range(1, n)); fn = sum(m[i][0] for i in range(1, n))
    p = tp / (tp + fp) if tp + fp else 0.0; r = tp / (tp + fn) if tp + fn else 0.0
    return {"dogruluk": round(dogru / len(gercek), 4), "makro_f1": round(sum(v["f1"] for v in sinif.values()) / n, 4), "sinif": sinif,
            "ikili": {"kesinlik": round(p, 4), "duyarlilik": round(r, 4), "f1": round(2 * p * r / (p + r) if p + r else 0.0, 4),
                      "yanlis_pozitif_orani": round(fp / max(1, sum(m[0])), 4)},
            "karisiklik": m}


@torch.no_grad()
def tahmin_et(model, yukleyici, cihaz):
    model.eval()
    olasilik = []
    for k in yukleyici:
        k = {a: v.to(cihaz) for a, v in k.items() if a != "labels"}
        with torch.autocast("cuda", dtype=torch.float16, enabled=cihaz == "cuda"):
            cikti = model(**k).logits
        olasilik += torch.softmax(cikti.float(), -1).cpu().tolist()
    return olasilik


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--tur", type=int, default=3)
    a.add_argument("--paket", type=int, default=32)
    a.add_argument("--uzunluk", type=int, default=128)
    a.add_argument("--oran", type=float, default=3e-5)
    a.add_argument("--cikti", default="model/kama-v2")
    a.add_argument("--baslangic", default=None, help="ince ayara devam edilecek model dizini (ör. model/kama-v21)")
    arg = a.parse_args()
    random.seed(42); torch.manual_seed(42)
    cihaz = "cuda" if torch.cuda.is_available() else "cpu"
    print("cihaz:", cihaz, torch.cuda.get_device_name(0) if cihaz == "cuda" else "")

    kaynak = arg.baslangic or TEMEL
    tok = AutoTokenizer.from_pretrained(kaynak)
    model = AutoModelForSequenceClassification.from_pretrained(
        kaynak, num_labels=len(SINIFLAR), id2label=dict(enumerate(SINIFLAR)), label2id={s: i for i, s in enumerate(SINIFLAR)}).to(cihaz)

    egitim, dogrulama, test = oku("egitim.jsonl"), oku("dogrulama.jsonl"), oku("test.jsonl")
    ikili = oku("toygar_test_ikili.jsonl")
    ke = Kume(egitim, tok, arg.uzunluk)
    yuk = DataLoader(ke, batch_size=arg.paket, shuffle=True, collate_fn=ke.topla, num_workers=2)
    yuk_d = DataLoader(Kume(dogrulama, tok, arg.uzunluk), batch_size=128, collate_fn=ke.topla)
    yuk_t = DataLoader(Kume(test, tok, arg.uzunluk), batch_size=128, collate_fn=ke.topla)
    yuk_i = DataLoader(Kume(ikili, tok, arg.uzunluk), batch_size=128, collate_fn=ke.topla)

    # Dengesiz sınıflar için ağırlık (karekök ters frekans)
    say = Counter(o["etiket"] for o in egitim)
    agirlik = torch.tensor([math.sqrt(len(egitim) / (len(SINIFLAR) * say[s])) for s in SINIFLAR], device=cihaz)
    kayip_f = torch.nn.CrossEntropyLoss(weight=agirlik)
    print("sınıf ağırlıkları:", dict(zip(SINIFLAR, [round(x, 2) for x in agirlik.tolist()])))

    opt = torch.optim.AdamW(model.parameters(), lr=arg.oran, weight_decay=0.01)
    adim = len(yuk) * arg.tur
    plan = get_linear_schedule_with_warmup(opt, int(adim * 0.06), adim)
    olcek = torch.amp.GradScaler("cuda", enabled=cihaz == "cuda")
    en_iyi, cikti = -1.0, KOK / arg.cikti
    cikti.mkdir(parents=True, exist_ok=True)
    gecmis = []

    for tur in range(1, arg.tur + 1):
        model.train(); bas = time.time(); toplam = 0.0
        for i, k in enumerate(yuk, 1):
            k = {a_: v.to(cihaz) for a_, v in k.items()}
            etiket = k.pop("labels")
            with torch.autocast("cuda", dtype=torch.float16, enabled=cihaz == "cuda"):
                kayip = kayip_f(model(**k).logits.float(), etiket)
            opt.zero_grad(set_to_none=True)
            olcek.scale(kayip).backward()
            olcek.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            olcek.step(opt); olcek.update(); plan.step()
            toplam += kayip.item()
            if i % 200 == 0:
                print(f"  tur {tur} adım {i}/{len(yuk)} kayıp {toplam / i:.4f} ({time.time() - bas:.0f} sn)", flush=True)
        o = tahmin_et(model, yuk_d, cihaz)
        m = olc([SINIFLAR.index(x["etiket"]) for x in dogrulama], [max(range(len(p)), key=p.__getitem__) for p in o])
        gecmis.append({"tur": tur, "kayip": round(toplam / len(yuk), 4), "dogrulama_makro_f1": m["makro_f1"], "dogrulama_dogruluk": m["dogruluk"]})
        print(f"TUR {tur}: kayıp {toplam / len(yuk):.4f} · doğrulama makro-F1 {m['makro_f1']} · doğruluk {m['dogruluk']} · {time.time() - bas:.0f} sn", flush=True)
        if m["makro_f1"] > en_iyi:
            en_iyi = m["makro_f1"]
            model.save_pretrained(cikti); tok.save_pretrained(cikti)
            print("  → en iyi model kaydedildi", flush=True)

    # Test: en iyi model ile, eğitimde hiç görülmemiş veride
    model = AutoModelForSequenceClassification.from_pretrained(cikti).to(cihaz)
    o = tahmin_et(model, yuk_t, cihaz)
    test_m = olc([SINIFLAR.index(x["etiket"]) for x in test], [max(range(len(p)), key=p.__getitem__) for p in o])
    oi = tahmin_et(model, yuk_i, cihaz)
    g = [x["saldirgan"] for x in ikili]; t = [int(p[0] < 0.5) for p in oi]
    tp = sum(1 for a_, b in zip(g, t) if a_ and b); fp = sum(1 for a_, b in zip(g, t) if not a_ and b); fn = sum(1 for a_, b in zip(g, t) if a_ and not b)
    pr = tp / max(1, tp + fp); rc = tp / max(1, tp + fn)
    ikili_m = {"dogruluk": round(sum(1 for a_, b in zip(g, t) if a_ == b) / len(g), 4), "kesinlik": round(pr, 4), "duyarlilik": round(rc, 4),
               "f1": round(2 * pr * rc / max(1e-9, pr + rc), 4), "adet": len(g)}
    sonuc = {"model": "KAMA AI v2 — Kötü Amaçlı Metinleri Ayıklama", "temel_model": TEMEL, "siniflar": SINIFLAR,
             "egitim_adedi": len(egitim), "gecmis": gecmis, "test": test_m, "dis_test_toygar_ikili": ikili_m,
             "ayarlar": vars(arg), "tarih": time.strftime("%Y-%m-%d %H:%M")}
    (cikti / "olcumler.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=2))
    (cikti / "etiketler.json").write_text(json.dumps(SINIFLAR, ensure_ascii=False))
    print(json.dumps({"test_makro_f1": test_m["makro_f1"], "test_dogruluk": test_m["dogruluk"], "test_ikili": test_m["ikili"],
                      "sinif": {k: v["f1"] for k, v in test_m["sinif"].items()}, "toygar_ikili": ikili_m}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
