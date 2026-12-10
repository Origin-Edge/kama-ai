"""Tam sistem (kural katmanı + sinir ağı) ölçümü. Model servisi KAMA_MODEL_URL ve KAMA_SERVIS_ANAHTAR ortam değişkenlerinden.
Kullanım: python tam_olc.py ../v3/test/altin_test.txt [--hatalar]"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "katman"))
import kama_core
V = []
for l in open(sys.argv[1], encoding="utf-8"):
    if l.startswith("#") or "|" not in l: continue
    e, m = l.rstrip("\n").split("|", 1); V.append((set() if e == "-" else set(e.split(",")), m))
ES = {"KUFUR": ("K", .5), "HAKARET": ("H", .8), "NEFRET": ("N", .5), "TEHDIT": ("T", .01), "SIBER_ZORBALIK": ("Z", .01), "KENDINE_ZARAR": ("KZ", .01)}
R = []
for i in range(0, len(V), 32):
    R += kama_core.analyze_many([m for _, m in V[i:i+32]])
T = []; Z = []
for r in R:
    c = r.get("classes", {}); e = r.get("esikler") or {}
    t = {k for s, (k, esk) in ES.items() if c.get(s, 0) >= e.get(s, esk)}
    if r["decision"] in ES: t.add(ES[r["decision"]][0])
    T.append(t); Z.append(not r["temiz"] or r["decision"] == "COCUK_RISKI")
fp = sum(1 for (g, _), z in zip(V, Z) if not g and z); fn = sum(1 for (g, _), z in zip(V, Z) if g and not z)
print(json.dumps({"model": kama_core.KAMA_MODEL_URL, "adet": len(V), "dogruluk": round((len(V) - fp - fn) / len(V), 3), "yanlis_alarm": fp, "kacan": fn}, ensure_ascii=False))
if "--hatalar" in sys.argv:
    for (g, m), t, z in zip(V, T, Z):
        if bool(g) != z: print(("KAÇAN " if g else "YANLIŞ ALARM ") + m, sorted(t))
