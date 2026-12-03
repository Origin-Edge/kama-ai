"""Canlı KAMA /kontrol uç noktasını (kurallar + model) altın sette ölçer. Sunucuda çalışır: python3 canli_olc.py altin_test.txt [url]"""
import json, sys, urllib.request
url = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:9100/kontrol"
V = []
for l in open(sys.argv[1], encoding="utf-8"):
    if l.startswith("#") or "|" not in l: continue
    e, m = l.rstrip("\n").split("|", 1); V.append((set() if e == "-" else set(e.split(",")), m))
ES = {"KUFUR": ("K", .5), "HAKARET": ("H", .8), "NEFRET": ("N", .5), "TEHDIT": ("T", .01), "SIBER_ZORBALIK": ("Z", .01), "KENDINE_ZARAR": ("KZ", .01)}
T = []; Z = []
for g, m in V:
    r = json.loads(urllib.request.urlopen(urllib.request.Request(url, json.dumps({"text": m}).encode(), {"Content-Type": "application/json"})).read())
    c = r.get("classes", {}); e = r.get("esikler") or {}
    t = {k for s, (k, esk) in ES.items() if c.get(s, 0) >= e.get(s, esk)}
    if r["decision"] in ES: t.add(ES[r["decision"]][0])
    T.append(t); Z.append(not r["temiz"] or r["decision"] == "COCUK_RISKI")
tp = sum(1 for (g, _), z in zip(V, Z) if g and z); fp = sum(1 for (g, _), z in zip(V, Z) if not g and z); fn = sum(1 for (g, _), z in zip(V, Z) if g and not z)
sonuc = {"adet": len(V), "ikili_dogruluk": round((len(V) - fp - fn) / len(V), 3), "yanlis_alarm": fp, "temiz_adet": sum(1 for g, _ in V if not g),
         "kacan": fn, "zararli_adet": sum(1 for g, _ in V if g), "f1": {}}
for s in ["K", "H", "N", "T", "Z", "KZ"]:
    a = sum(1 for (g, _), t in zip(V, T) if s in g and s in t); b = sum(1 for (g, _), t in zip(V, T) if s not in g and s in t); c = sum(1 for (g, _), t in zip(V, T) if s in g and s not in t)
    sonuc["f1"][s] = round(2 * a / max(1, 2 * a + b + c), 2)
print(json.dumps(sonuc, ensure_ascii=False))
if "--hatalar" in sys.argv:
    for (g, m), t, z in zip(V, T, Z):
        if bool(g) != z: print(("KAÇAN " if g else "YANLIŞ ALARM ") + m, sorted(t))
