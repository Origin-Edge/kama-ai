"""Yalnız ÖZGÜN Türkçe kaynaklardan etiketleme havuzu (çeviri Jigsaw ATILDI).
Kaynaklar: Overfit-GM (told, bully, troff, offenseval; Apache-2.0), Toygar (CC-BY 2.0).
Altın test cümleleriyle çakışanlar çıkarılır."""
import csv, json, re, sys, random, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "v1.0"))
from veri_hazirla import temizle, anahtar
HAM = Path(__file__).parent / "veri/ham"; random.seed(7)
altin = {anahtar(l.split("|", 1)[1]) for l in open(Path(__file__).parent / "test/altin_test.txt", encoding="utf-8") if "|" in l and not l.startswith("#")}
gor, havuz = set(), []
def ekle(metin, kaynak, ipucu):
    m = temizle(metin)
    a = anahtar(m)
    if len(a) < 2 or a in gor or a in altin: return
    gor.add(a); havuz.append({"id": f"{kaynak}-{len(havuz)}", "metin": m, "kaynak": kaynak, "ipucu": ipucu})
for r in csv.DictReader(open(HAM / "overfit_toxic.csv", encoding="utf-8")):
    if r["source"] != "jigsaw": ekle(r["text"], r["source"], r["target"])
for d in ["toygar_train.csv", "toygar_valid.csv", "toygar_test.csv"]:
    for r in csv.DictReader(open(HAM / d, encoding="utf-8")): ekle(r["text"], "toygar", r["label"])
random.shuffle(havuz)
with open(Path(__file__).parent / "veri/havuz.jsonl", "w", encoding="utf-8") as f:
    for k in havuz: f.write(json.dumps(k, ensure_ascii=False) + "\n")
from collections import Counter
print(len(havuz), Counter(k["kaynak"] for k in havuz), Counter(k["ipucu"] for k in havuz))
