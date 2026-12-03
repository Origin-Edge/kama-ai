"""KAMA v3 eğitim/doğrulama kümesini kurar.
- veri/etiketli.jsonl  : havuzdaki gerçek Türkçe metinler, yerel modelin etiketleri (gümüş etiket)
- veri/sentez_etiketli.jsonl : üretilen mesajlar; yalnız yerel etiketleyicinin TÜR ile uyuştuğu olanlar alınır
- veri/elle.jsonl      : elle yazılmış örnekler (varsa)
- Çoğaltma: zararlı örneklerin bir kısmına sansür/bozuk yazım (s1kt1r, a.m.k, s i k), tüm örneklerin bir kısmına ASCII'leştirme.
- Kimlik karşı-örnekleri: temiz kalıplar × grup adları (kimlik kelimesi = nefret kısayolu öğrenilmesin).
Altın test cümleleri hiçbir koşulda eğitime girmez.
"""
import json, random, re, sys
from pathlib import Path
KOK = Path(__file__).parent; V = KOK / "veri"; random.seed(3)
sys.path.insert(0, str(KOK.parent / "v1.0"))
from veri_hazirla import anahtar
ET = ["K", "H", "N", "T", "Z", "KZ"]
altin = {anahtar(l.split("|", 1)[1]) for ad in ("altin_test.txt", "altin_test_2.txt")
         for l in open(KOK / "test" / ad, encoding="utf-8") if "|" in l and not l.startswith("#")}


def oku(ad):
    p = V / ad
    return [json.loads(l) for l in p.open(encoding="utf-8")] if p.exists() else []


ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
LEET = {"a": ["4", "@"], "e": ["3"], "i": ["1", "!"], "o": ["0"], "s": ["$", "5"], "ı": ["1"]}


def boz(m):
    t = random.random()
    if t < 0.35:  # harf yerine rakam/simge
        return "".join(random.choice(LEET[c]) if c in LEET and random.random() < 0.4 else c for c in m)
    if t < 0.55:  # kelime içine nokta/boşluk
        k = m.split(); i = random.randrange(len(k))
        if len(k[i]) > 2: k[i] = random.choice([".", " ", "*", "-"]).join(k[i])
        return " ".join(k)
    if t < 0.75:  # ünlü atma (sktr, gtnn)
        return " ".join(w if len(w) < 4 or random.random() < 0.5 else w[0] + re.sub("[aeıioöuü]", "", w[1:]) for w in m.split())
    if t < 0.9:  # harf uzatma
        return re.sub(r"([aeıioöuü])", lambda x: x.group(1) * random.choice([1, 1, 3]), m, count=2)
    return m.upper()


GRUPLAR = ["Suriyeli", "Kürt", "Arap", "Ermeni", "Rum", "Yahudi", "Alevi", "Roman", "Çingene", "göçmen", "mülteci", "Afgan", "Laz", "Gürcü",
           "Çerkez", "Afrikalı", "Hristiyan", "Müslüman", "ateist", "eşcinsel", "engelli", "kadın", "kız", "yaşlı", "Alman", "Rus", "Ukraynalı"]
TEMIZ_KALIP = ["{} komşumuz bize yemek getirdi", "Sınıfımıza {} bir öğrenci geldi, çok iyi anlaştık", "{} arkadaşımla ödev yaptık",
               "{} kültürü hakkında sunum hazırladım", "Bugün {} bir yazarın kitabını okudum", "{} öğretmenimiz çok sabırlı",
               "Takımımızın en iyi oyuncusu {} biri", "{} aileler için yardım kampanyası başlattık", "{} müziğini çok seviyorum",
               "Yeni komşularımız {}, bize çay ikram ettiler", "Okulumuzda {} öğrenciler de var, hep birlikte oynuyoruz",
               "{} biri olmak kimseyi daha kötü yapmaz", "{} haklarıyla ilgili bir belgesel izledik", "Dedem {} bir dostunu anlattı"]


def ekle(liste, metin, etiket, agirlik=1.0, kaynak=""):
    if anahtar(metin) in altin or len(anahtar(metin)) < 2: return
    liste.append({"metin": metin, "etiket": {e: int(etiket.get(e, 0)) for e in ET}, "agirlik": agirlik, "kaynak": kaynak})


def main():
    hepsi = []
    # İnsan etiketi "temiz" olanlar temiz kalır; "zararlı" olanların türünü yerel model ayırır.
    ESLE = {"PROFANITY": {"K": 1}, "INSULT": {"H": 1}, "RACIST": {"N": 1}, "SEXIST": {"N": 1}}
    llm = {k["id"]: k["etiket"] for k in oku("etiketli_zararli.jsonl") if "etiket" in k}
    print("yerel model etiketi olan zararlı cümle:", len(llm))
    for k in oku("havuz.jsonl"):
        if k["ipucu"] in ("OTHER", "0"): ekle(hepsi, k["metin"], {}, 1.0, k["kaynak"]); continue
        e = llm.get(k["id"])
        if e and any(e.values()): ekle(hepsi, k["metin"], e, 1.0, k["kaynak"])
        elif k["ipucu"] in ESLE: ekle(hepsi, k["metin"], ESLE[k["ipucu"]], 0.5 if e else 1.0, k["kaynak"])  # insan etiketi (model temiz dediyse düşük ağırlık)
        # Toygar "1" (türü bilinmiyor): yerel model türünü vermediyse alınmaz
    sent_al = sent_at = 0
    for k in oku("sentez_etiketli.jsonl"):
        if "etiket" not in k: continue
        bek = set(k["beklenen"]); var = {e for e in ET if k["etiket"][e]}
        if bek <= var and (bek or not var) and len(var - bek) <= 1:  # tür etiketleri mevcut, temizler gerçekten temiz
            ekle(hepsi, k["metin"], k["etiket"], 1.5, "sentez"); sent_al += 1
        else: sent_at += 1
    for k in oku("elle.jsonl"): ekle(hepsi, k["metin"], k["etiket"], 1.0, "elle")
    for g in GRUPLAR:
        for kalip in TEMIZ_KALIP:
            if random.random() < 0.5: ekle(hepsi, kalip.format(g), {}, 1.0, "kimlik")
    # tekrarları at
    gor, tek = set(), []
    for o in hepsi:
        a = anahtar(o["metin"])
        if a not in gor: gor.add(a); tek.append(o)
    random.shuffle(tek)
    n_d = max(2000, len(tek) // 12)
    dogrulama, egitim = tek[:n_d], tek[n_d:]
    cog = []
    for o in egitim:
        if any(o["etiket"].values()) and random.random() < 0.25: cog.append({**o, "metin": boz(o["metin"]), "kaynak": "boz"})
        if random.random() < 0.1: cog.append({**o, "metin": o["metin"].translate(ASCII), "kaynak": "ascii"})
    egitim += [c for c in cog if anahtar(c["metin"]) not in altin]
    random.shuffle(egitim)
    for ad, l in [("egitim_v3.jsonl", egitim), ("dogrulama_v3.jsonl", dogrulama)]:
        with open(V / ad, "w", encoding="utf-8") as f:
            for o in l: f.write(json.dumps(o, ensure_ascii=False) + "\n")
    say = lambda l: {e: sum(o["etiket"][e] for o in l) for e in ET} | {"temiz": sum(1 for o in l if not any(o["etiket"].values()))}
    print(f"sentez alınan {sent_al}, atılan {sent_at}")
    print("eğitim", len(egitim), say(egitim)); print("doğrulama", len(dogrulama), say(dogrulama))


if __name__ == "__main__":
    main()
