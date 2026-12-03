"""Altın test setinde bir modeli ölçer. Kullanım: altin_degerlendir.py <model_yolu> [--v2]
v2 (eski 4 sınıflı) modellerde: TEMIZ dışı her tahmin 'zararlı' sayılır; KUFUR->K, HAKARET->H, NEFRET->N."""
import os, sys, json, torch
from pathlib import Path
from transformers import AutoModelForSequenceClassification, AutoTokenizer
KOK = Path(__file__).parent
def oku():
    for l in open(KOK / "test" / os.environ.get("ALTIN", "altin_test.txt"), encoding="utf-8"):
        if l.startswith("#") or "|" not in l: continue
        e, m = l.rstrip("\n").split("|", 1)
        yield (set() if e == "-" else set(e.split(","))), m
kucuk = lambda s: s.replace("İ", "i").replace("I", "ı").lower()
yol = sys.argv[1]; eski = "--v2" in sys.argv
tok = AutoTokenizer.from_pretrained(yol); m = AutoModelForSequenceClassification.from_pretrained(yol).eval().cuda()
V = list(oku()); X = [x for _, x in V]
with torch.inference_mode():
    k = tok([kucuk(x) for x in X], padding=True, truncation=True, max_length=128, return_tensors="pt").to("cuda")
    lg = m(**k).logits
if eski:
    ES = {"KUFUR": "K", "HAKARET": "H", "NEFRET": "N"}
    ad = [m.config.id2label[i] for i in range(lg.shape[1])]
    T = [({ES[ad[i]]} if ad[i] in ES else set()) for i in lg.argmax(-1).tolist()]
else:
    ad = [m.config.id2label[i] for i in range(lg.shape[1])]
    esik = json.load(open(Path(yol) / "esikler.json")) if (Path(yol) / "esikler.json").exists() else {}
    p = torch.sigmoid(lg).tolist()
    T = [{ad[j] for j, v in enumerate(r) if v >= esik.get(ad[j], 0.5)} for r in p]
# ikili
tp = sum(1 for (g, _), t in zip(V, T) if g and t); fp = sum(1 for (g, _), t in zip(V, T) if not g and t)
fn = sum(1 for (g, _), t in zip(V, T) if g and not t); tn = len(V) - tp - fp - fn
print(f"İKİLİ (zararlı mı): doğruluk {(tp+tn)/len(V):.3f} · yanlış alarm {fp}/{fp+tn} · kaçırılan {fn}/{tp+fn}")
for s in ["K", "H", "N", "T", "Z", "KZ"]:
    a = sum(1 for (g, _), t in zip(V, T) if s in g and s in t); b = sum(1 for (g, _), t in zip(V, T) if s not in g and s in t)
    c = sum(1 for (g, _), t in zip(V, T) if s in g and s not in t)
    f1 = 2 * a / (2 * a + b + c) if a else 0.0
    print(f"  {s:3s} F1 {f1:.2f}  (doğru {a}, fazladan {b}, kaçan {c})")
tam = sum(1 for (g, _), t in zip(V, T) if g == t); print(f"Tam eşleşme: {tam}/{len(V)} = {tam/len(V):.3f}")
if "--hatalar" in sys.argv:
    for (g, x), t in zip(V, T):
        if g != t: print(f"  beklenen {','.join(sorted(g)) or '-':8s} tahmin {','.join(sorted(t)) or '-':8s} {x}")
