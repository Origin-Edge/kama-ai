"""Yayın düzenini laptopta dener: kama_model (int8, CPU) + kama_core v1.1, altın sette. Kullanım: uctan_uca.py <model_dizini> [--hatalar]"""
import os, sys, json
os.environ["KAMA_MODEL_DIZIN"] = sys.argv[1]; os.environ["KAMA_CEKIRDEK"] = "4"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../servis"))
import kama_model
src = open(os.path.join(os.path.dirname(__file__), os.environ.get("CORE", "../../../katman/kama_core.py"))).read().replace("__METRIKLER__", "{}")
kc = type(sys)("kama_core"); exec(compile(src, "kama_core", "exec"), kc.__dict__)
kc._model_tahmin = lambda m: kama_model.tahmin(m)
V = []
for l in open(os.path.join(os.path.dirname(__file__), os.environ.get("ALTIN", "altin_test.txt")), encoding="utf-8"):
    if l.startswith("#") or "|" not in l: continue
    e, m = l.rstrip("\n").split("|", 1); V.append((set() if e == "-" else set(e.split(",")), m))
R = kc.analyze_many([m for _, m in V])
ES = {"KUFUR": "K", "HAKARET": "H", "NEFRET": "N", "TEHDIT": "T", "SIBER_ZORBALIK": "Z", "KENDINE_ZARAR": "KZ"}
ESK = {"KUFUR": .5, "HAKARET": .8, "NEFRET": .5, "TEHDIT": .01, "SIBER_ZORBALIK": .01, "KENDINE_ZARAR": .01}
def etk(r):
    if "etiketler" in r: return {ES[s] for s in r["etiketler"] if s in ES}
    c = r.get("classes", {}); t = {ES[s] for s, e in ESK.items() if c.get(s, 0) >= e}  # 1.0: canli_olc.py ile aynı kural
    if r["decision"] in ES: t.add(ES[r["decision"]])
    return t
T = [etk(r) for r in R]; Z = [not r["temiz"] or r["decision"] == "COCUK_RISKI" for r in R]
tp = sum(1 for (g, _), z in zip(V, Z) if g and z); fp = sum(1 for (g, _), z in zip(V, Z) if not g and z); fn = sum(1 for (g, _), z in zip(V, Z) if g and not z)
o = {"adet": len(V), "ikili_dogruluk": round((len(V) - fp - fn) / len(V), 3), "yanlis_alarm": fp, "kacan": fn, "f1": {}}
for s in ["K", "H", "N", "T", "Z", "KZ"]:
    a = sum(1 for (g, _), t in zip(V, T) if s in g and s in t); b = sum(1 for (g, _), t in zip(V, T) if s not in g and s in t); c = sum(1 for (g, _), t in zip(V, T) if s in g and s not in t)
    o["f1"][s] = round(2 * a / max(1, 2 * a + b + c), 2)
print(json.dumps(o, ensure_ascii=False))
if "--hatalar" in sys.argv:
    for (g, m), z, r in zip(V, Z, R):
        if bool(g) != z: print(("KAÇAN " if g else "YANLIŞ ALARM ") + m, r["decision"], r.get("etiketler"))
