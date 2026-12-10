"""egitim_13 = egitim_12 + elle_13. Altın testler (1,2,3) ve tuzak setinin cümleleri ile çok benzerleri (kelime Jaccard >= 0.6) çıkarılır."""
import json, re, sys
from pathlib import Path
KOK = Path(__file__).parent; V = KOK / "veri"


def anahtar(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()

ET = ["K", "H", "N", "T", "Z", "KZ"]
test = [l.split("|", 1)[1].strip() for ad in ("altin_test.txt", "altin_test_2.txt", "altin_test_3.txt", "tuzak_temiz.txt")
        for l in open(V / ad, encoding="utf-8") if "|" in l and not l.startswith("#")]
tk = {anahtar(t) for t in test}
tkel = [set(re.findall(r"\w+", t.lower())) for t in test]
def benzer(m):
    if anahtar(m) in tk: return True
    k = set(re.findall(r"\w+", m.lower()))
    return any(len(k & t) / max(1, len(k | t)) >= 0.6 for t in tkel if t)
eski = [json.loads(l) for l in open(V / "egitim_12.jsonl", encoding="utf-8")]
sizinti_eski = [o["metin"] for o in eski if anahtar(o["metin"]) in tk]
yeni, atilan = [], 0
for l in open(V / "elle_13.jsonl", encoding="utf-8"):
    o = json.loads(l)
    if benzer(o["metin"]): atilan += 1; continue
    yeni.append({"metin": o["metin"], "etiket": {e: int(o["etiket"].get(e, 0)) for e in ET}, "agirlik": o.get("agirlik", 1.0), "kaynak": "elle13"})
temiz_eski = [o for o in eski if anahtar(o["metin"]) not in tk]
with open(V / "egitim_13.jsonl", "w", encoding="utf-8") as f:
    for o in temiz_eski + yeni: f.write(json.dumps(o, ensure_ascii=False) + "\n")
print(f"eski {len(eski)} (testle aynı olup çıkarılan {len(sizinti_eski)}), yeni {len(yeni)} (benzer diye atılan {atilan}), toplam {len(temiz_eski)+len(yeni)}")
for m in sizinti_eski[:8]: print("  eski sızıntı:", m)
