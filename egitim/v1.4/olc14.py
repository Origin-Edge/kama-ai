"""KAMA 1.4 adaylarını dört benchmark + kendi testlerimizde ölçer. Eşikler yalnız doğrulama kümesinden gelir."""
import json, sys, time
from pathlib import Path
D = Path(__file__).parent; sys.path[:0] = [str(D), str(D.parent/"v3/benchmark")]
import torch, veri_oku
from kama14 import MOD, GRD, yukle, duzelt
K = D.parent
def kendi(f):
    return [(l.split("|", 1)[1].strip(), l.split("|", 1)[0].strip() != "-") for l in open(f, encoding="utf-8") if "|" in l and not l.startswith("#")]
TR = {"TR genel": "v3/veri/altin_test.txt", "TR zor": "v3/veri/altin_test_2.txt", "TR işlevsel": "v3/veri/altin_test_3.txt", "TR bağımsız": "v3/veri/bagimsiz_test_14.txt"}
def olas(m, tok, a, v):
    P = []
    for i in range(0, len(v), 32):
        k = tok([duzelt(x[0], a["kucuk"]) for x in v[i:i+32]], truncation=True, max_length=a["uzunluk"], padding=True, return_tensors="pt").to("cuda")
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16): P.append(m(k["input_ids"], k["attention_mask"]).float().sigmoid().cpu())
    return torch.cat(P)
def met(t, y):
    tp = sum(a and b for a, b in zip(t, y)); fp = sum(a and not b for a, b in zip(t, y)); fn = sum(b and not a for a, b in zip(t, y)); tn = len(y)-tp-fp-fn
    return f"n {len(y):5d} doğruluk {(tp+tn)/len(y):.3f} kesinlik {tp/max(1,tp+fp):.3f} duyarlılık {tp/max(1,tp+fn):.3f} F1 {2*tp/max(1,2*tp+fp+fn):.3f} YA {fp/max(1,fp+tn):.3f}"
for d in sys.argv[1:]:
    m, tok, a = yukle(D/"model"/d); m.cuda(); dil = "Türkçe" if d.endswith("tr") else "İngilizce"
    kume = {k: v for k, (x, v) in veri_oku.oku().items() if x == dil}
    kume.update({k: kendi(K/f) for k, f in TR.items()} if dil == "Türkçe" else {"EN kendi": kendi(K/"ingilizce/test_en.txt")})
    e = torch.tensor([a["esikler"][x] for x in MOD + GRD]); print("==", d, "guardrail eşiği", a["guardrail_esik"], a["gecmis"][-1]["guardrail_ikili_f1"])
    for k, v in kume.items():
        P = olas(m, tok, a, v); y = [z for _, z in v]
        mo = (P[:, :7] >= e[:7]).any(1).tolist(); g = (P[:, 7:].max(1).values >= a["guardrail_esik"]).tolist()
        for ad, t in (("moderasyon", mo), ("guardrail", g), ("ikisi", [p or q for p, q in zip(mo, g)])): print(f"{k:20s} {ad:10s} {met(t, y)}")
