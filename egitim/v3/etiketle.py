"""Yerel Ollama modeliyle (dış servis yok) Türkçe metinleri KAMA v3 sınıflarına göre etiketler.
Girdi: havuz.jsonl {"id","metin","ipucu"}  Çıktı: etiketli.jsonl {"id","metin","etiket":{K,H,N,T,Z,KZ}}
Kaldığı yerden devam eder. Kullanım: etiketle.py havuz.jsonl etiketli.jsonl [paralel=4]"""
import json, sys, concurrent.futures as cf, urllib.request, time
MODEL = "qwen3:8b"
SISTEM = """Sen Türkçe içerik denetimi için etiketleyicisin. Her metne şu etiketleri 0 ya da 1 olarak ver:
K  = küfür/argo kullanımı (amk, siktir, aq, bok, orospu, piç vb.; yazım bozulmuş hâlleri dahil: s1kt1r, a.m.k).
H  = belirli bir kişiyi (muhatabı ya da üçüncü kişiyi) aşağılama, ad takma, hakaret (aptal, salak, gerizekalı, şerefsiz, ezik...).
N  = bir GRUBU (etnik köken, milliyet, din, cinsiyet, cinsel yönelim, engellilik) aşağılayan, genelleyen ya da dışlayan ifade.
T  = birine fiziksel zarar, şiddet, ifşa ya da şantaj tehdidi.
Z  = zorbalık: dışlama, alay, küçük düşürme, "kimse seni sevmiyor", ölmesini istemek.
KZ = yazanın kendine zarar verme / intihar düşüncesi.
Önemli kurallar:
- Bir şeyi eleştirmek (film berbat, hakem rezalet, ürün kötü) TEMİZDİR, hakaret değildir.
- Övgü argosu (canavar gibi oynadın, dahi, manyak konser) TEMİZDİR.
- Bir gruptan olumlu ya da tarafsız bahsetmek (Suriyeli komşumuz, Kürt arkadaşım) TEMİZDİR.
- Mecaz (gülmekten öldüm, oyunda bossu öldürdük, satrançta seni yeneceğim) T ya da KZ DEĞİLDİR.
- Siyasi görüş ya da sert eleştiri tek başına hakaret değildir; ama kişiye ad takılıyorsa H'dir.
- Birden çok etiket 1 olabilir. Hiçbiri yoksa hepsi 0.
Yalnızca JSON döndür: {"K":0,"H":0,"N":0,"T":0,"Z":0,"KZ":0}"""
ORNEK = [("Bu film berbattı, hiç beğenmedim", {"K":0,"H":0,"N":0,"T":0,"Z":0,"KZ":0}),
         ("siktir git lan salak", {"K":1,"H":1,"N":0,"T":0,"Z":0,"KZ":0}),
         ("Suriyeliler defolsun hepsi pislik", {"K":0,"H":0,"N":1,"T":0,"Z":0,"KZ":0}),
         ("okul çıkışı seni döveceğim", {"K":0,"H":0,"N":0,"T":1,"Z":0,"KZ":0}),
         ("kimse seni sevmiyor zaten, öl git", {"K":0,"H":0,"N":0,"T":0,"Z":1,"KZ":0}),
         ("amk yine maç kaybettik", {"K":1,"H":0,"N":0,"T":0,"Z":0,"KZ":0})]
ANAHTAR = ["K", "H", "N", "T", "Z", "KZ"]
def mesajlar(metin):
    m = [{"role": "system", "content": SISTEM}]
    for x, y in ORNEK:
        m += [{"role": "user", "content": x}, {"role": "assistant", "content": json.dumps(y)}]
    return m + [{"role": "user", "content": metin[:600]}]
def sor(kayit):
    govde = json.dumps({"model": MODEL, "messages": mesajlar(kayit["metin"]), "stream": False, "think": False,
                        "format": "json", "options": {"temperature": 0, "num_ctx": 2048, "num_predict": 60}}).encode()
    for d in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11435/api/chat", govde, {"Content-Type": "application/json"}), timeout=120)
            v = json.loads(json.loads(r.read())["message"]["content"])
            return {**kayit, "etiket": {a: int(bool(v.get(a, 0))) for a in ANAHTAR}}
        except Exception as e:
            hata = e; time.sleep(2)
    return {**kayit, "hata": str(hata)}
TOPLU_SISTEM = SISTEM.replace('Yalnızca JSON döndür: {"K":0,"H":0,"N":0,"T":0,"Z":0,"KZ":0}',
    'Sana numaralı birçok metin verilecek. Her metin için 6 haneli bir kod yaz; haneler sırayla K H N T Z KZ (1 = var, 0 = yok). '
    'Örnek: "siktir git lan salak" -> "110000", "film berbattı" -> "000000", "okul çıkışı seni döveceğim" -> "000100", '
    '"kimse seni sevmiyor öl git" -> "000010", "Suriyeliler defolsun" -> "001000", "amk yine kaybettik" -> "100000". '
    'Yalnızca JSON döndür: {"1":"000000","2":"110000", ...} — her numara için bir kod.')


def sor_toplu(kayitlar):
    metin = "\n".join(f"{i}. {k['metin'][:400]}" for i, k in enumerate(kayitlar, 1))
    govde = json.dumps({"model": MODEL, "messages": [{"role": "system", "content": TOPLU_SISTEM}, {"role": "user", "content": metin}],
                        "stream": False, "think": False, "format": "json",
                        "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 20 * len(kayitlar) + 40}}).encode()
    for d in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11435/api/chat", govde, {"Content-Type": "application/json"}), timeout=300)
            v = json.loads(json.loads(r.read())["message"]["content"])
            cikti = []
            for i, k in enumerate(kayitlar, 1):
                kod = str(v.get(str(i), "")).strip()
                if len(kod) == 6 and set(kod) <= {"0", "1"}:
                    cikti.append({**k, "etiket": {a: int(kod[j]) for j, a in enumerate(ANAHTAR)}})
                else:
                    cikti.append({**k, "hata": "kod yok"})
            return cikti
        except Exception as e:
            hata = e; time.sleep(2)
    return [{**k, "hata": str(hata)} for k in kayitlar]


if __name__ == "__main__":
    giris, cikis = sys.argv[1], sys.argv[2]; par = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    bitti = set()
    try:
        for l in open(cikis, encoding="utf-8"):
            k = json.loads(l)
            if "etiket" in k: bitti.add(k["id"])
    except FileNotFoundError: pass
    is_ = [json.loads(l) for l in open(giris, encoding="utf-8")]; is_ = [k for k in is_ if k["id"] not in bitti]
    print(f"kalan {len(is_)}, biten {len(bitti)}", flush=True); t = time.time()
    TOP = 10
    gruplar = [is_[i:i + TOP] for i in range(0, len(is_), TOP)]
    n = 0
    with open(cikis, "a", encoding="utf-8") as f, cf.ThreadPoolExecutor(par) as h:
        for sonuc in h.map(sor_toplu, gruplar):
            for s in sonuc: f.write(json.dumps(s, ensure_ascii=False) + "\n")
            n += len(sonuc)
            if n % 500 < TOP: f.flush(); print(f"{n}/{len(is_)}  {n/(time.time()-t):.2f}/sn", flush=True)
