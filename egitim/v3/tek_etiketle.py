"""etiketle.py'nin TEK TEK kipi (altın sette daha isabetli: ikili 0.857). Kullanım: tek_etiketle.py giris cikis [paralel]"""
import json, sys, time, concurrent.futures as cf
from etiketle import sor
giris, cikis = sys.argv[1], sys.argv[2]; par = int(sys.argv[3]) if len(sys.argv) > 3 else 4
bitti = set()
try: bitti = {json.loads(l)["id"] for l in open(cikis, encoding="utf-8") if '"etiket"' in l}
except FileNotFoundError: pass
is_ = [k for k in (json.loads(l) for l in open(giris, encoding="utf-8")) if k["id"] not in bitti]
print(f"kalan {len(is_)}", flush=True); t = time.time()
with open(cikis, "a", encoding="utf-8") as f, cf.ThreadPoolExecutor(par) as h:
    for i, s in enumerate(h.map(sor, is_), 1):
        f.write(json.dumps(s, ensure_ascii=False) + "\n")
        if i % 1000 == 0: f.flush(); print(f"{i}/{len(is_)} {i/(time.time()-t):.2f}/sn", flush=True)
