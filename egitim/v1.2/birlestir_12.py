"""KAMA 1.2 Türkçe verisi: v3 eğitim/doğrulama + sablon_12.py'nin ürettiği elle_12.jsonl.
Altın test cümleleri (altin_test*.txt) eğitimden çıkarılır; yeni örneklerin %5'i doğrulamaya gider."""
import json, random
random.seed(12)
test = set()
for ad in ["altin_test.txt", "altin_test_2.txt", "altin_test_3.txt"]:
    for l in open(f"veri/{ad}", encoding="utf-8"):
        if "|" in l and not l.startswith("#"): test.add(l.split("|", 1)[1].strip().lower())
eg = [json.loads(l) for l in open("veri/egitim_v3.jsonl", encoding="utf-8")]
dg = [json.loads(l) for l in open("veri/dogrulama_v3.jsonl", encoding="utf-8")]
yeni = [json.loads(l) for l in open("veri/elle_12.jsonl", encoding="utf-8")]
yeni = [o for o in yeni if o["metin"].lower() not in test]
random.shuffle(yeni); n = len(yeni) // 20
eg12 = [o for o in eg if o["metin"].strip().lower() not in test] + yeni[n:]
dg12 = dg + yeni[:n]
random.shuffle(eg12)
for ad, x in (("egitim_12.jsonl", eg12), ("dogrulama_12.jsonl", dg12)):
    with open(f"veri/{ad}", "w", encoding="utf-8") as f:
        for o in x: f.write(json.dumps(o, ensure_ascii=False) + "\n")
print("eğitim", len(eg12), "doğrulama", len(dg12))
