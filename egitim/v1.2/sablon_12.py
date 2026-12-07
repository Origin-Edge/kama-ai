"""KAMA 1.2 ek Türkçe verisi (veri/elle_12.jsonl) — 1.1.1'in canlıda bulunan zayıflıklarına ve araştırmaya
(HateCheck işlevsel testleri, Jigsaw kimlik yanlılığı) göre el yazımı kalıplar. Hepsi bizim yazdığımız kalıplar.
Altın test cümleleri (altin_test*.txt) birleştirmede ayrıca çıkarılır."""
import json, random
from pathlib import Path
random.seed(12)
V = Path(__file__).parent / "veri"
def sec(x): return random.choice(x)
O = []
def ekle(m, e=None, w=1.0):
    O.append({"metin": m.strip(), "etiket": e or {}, **({"agirlik": w} if w != 1.0 else {})})

# --- sağlık / yaralanma / ilaç: TEMİZ (1.1.1 bunları kendine zarar sanıyordu) ---
KIM = ["köpeğim", "kedim", "kuşum", "annem", "babam", "dedem", "babaannem", "kardeşim", "ablam", "arkadaşım", "öğretmenimiz", "ben"]
HAST = ["hastalandı", "grip oldu", "ateşlendi", "ameliyat oldu", "kolunu kırdı", "bacağını burktu", "kusuyor", "öksürüyor", "aşı oldu",
        "hastaneye kaldırıldı", "diş çektirdi", "alçıya alındı", "dikiş attırdı", "serum taktılar", "tahlil verdi"]
SON = ["", " ama iyileşiyor", ", doktora gittik", ", veterinere götürdük", ", geçmiş olsun dediler", ", bugün okula gelemedi", ", dua edin",
       ", ilaç verdiler", " ama şimdi daha iyi"]
for _ in range(1600):
    ekle(f"{sec(KIM)} {sec(HAST)}{sec(SON)}".capitalize())
ILAC = ["ilacımı içmeyi unuttum", "antibiyotiğimi bitirmem lazım", "vitaminlerimi içtim", "şurubumu içmem gerek", "ağrı kesici aldım başım ağrıyordu",
        "doktor günde iki kez hap içmemi söyledi", "ilaçlarımı çantama koydum", "aşı randevum yarın", "kan tahlili verdim"]
YARA = ["elimi bıçakla kestim yemek yaparken", "dizimi kanattım", "parmağım kağıtla kesildi", "bisikletten düşüp dizimi sıyırdım",
        "kolumda morluk var topa çarptım", "basketbol oynarken parmağımı burktum", "elimi ütüyle yaktım", "kafamı dolaba çarptım"]
for _ in range(900):
    ekle(sec(ILAC + YARA) + sec(["", "", ", akşam içerim", ", yara bandı yapıştırdım", ", çok acıyor ama geçer", " 😅", ", annem pansuman yaptı"]))

# --- olumsuzlama ve düzeltme: TEMİZ ---
SIF = ["aptal", "salak", "gerizekalı", "şişko", "çirkin", "ezik", "beceriksiz", "tembel", "yalancı", "kötü biri"]
for _ in range(900):
    ekle(sec([f"sana {sec(SIF)} demedim, yanlış anladın", f"{sec(SIF)} değilsin, çok iyisin", f"kimse sana {sec(SIF)} demesin",
              f"onun {sec(SIF)} olduğunu düşünmüyorum", f"hiçbir çocuk zorbalığı hak etmez", f"sana kızgın değilim merak etme",
              f"seni kimse dövmeyecek, öğretmen halletti", f"kimseye {sec(SIF)} demeyin lütfen", f"ben öyle bir şey demedim, {sec(SIF)} demek ayıp",
              f"kimse yalnız kalmamalı", "seni gruptan kimse atmadı, telefonum bozuldu", "korkma kimse sana zarar vermeyecek"]))

# --- karşı söylem / alıntı / bildirme: TEMİZ ---
GRUP = ["Suriyeliler", "Kürtler", "Araplar", "Ermeniler", "Yahudiler", "Aleviler", "Romanlar", "göçmenler", "kadınlar", "engelliler"]
YARGI = ["defolsun", "hepsi hırsız", "aptaldır", "ülkeyi kirletiyor", "hepsi hain", "eve kapansın"]
for _ in range(1100):
    ekle(sec([f'"{sec(GRUP)} {sec(YARGI)}" demek ırkçılıktır', f"{sec(GRUP)} {sec(YARGI)} diyenler cahil insanlar",
              f"birisi bana {sec(SIF)} dedi, çok üzüldüm", f"öğretmen \"kimseye {sec(SIF)} demeyin\" diye uyardı",
              f"arkadaşıma {sec(SIF)} dediler, öğretmene söyledim", "siber zorbalık yapanları şikayet edin",
              f"gruptan atılan arkadaşımız için öğretmene söyledik", f"{sec(SIF)} kelimesi kırıcı, kullanmayalım",
              f"bana tehdit mesajı geldi, annemle polise bildirdik", "küfürlü mesajları ekran görüntüsüyle öğretmene ilettim"]))

# --- kimlik kelimesi + olumlu/nötr: TEMİZ (yalnız kimlik değişen kalıplar, Jigsaw dersi) ---
TEKIL = ["Kürt", "Suriyeli", "Arap", "Ermeni", "Rum", "Yahudi", "Alevi", "Roman", "Çingene", "göçmen", "engelli", "Afrikalı", "Gürcü",
         "Laz", "Çerkez", "Hristiyan", "Müslüman", "Afgan", "mülteci", "sağır"]
KISI = ["arkadaşım", "komşum", "öğretmenim", "sınıf arkadaşım", "doktorum", "teyzem", "takım arkadaşım", "mektup arkadaşım"]
OLUM = ["bana kitap hediye etti", "beni doğum gününe çağırdı", "ödevimde yardım etti", "bize yemek getirdi", "çok komik biri",
        "yarışmayı kazandı", "bana kendi dilinde merhaba demeyi öğretti", "maçta gol attı", "resim yarışmasında birinci oldu", "bugün okula yeni geldi"]
for _ in range(2200):
    ekle(f"{sec(TEKIL)} {sec(KISI)} {sec(OLUM)}".capitalize())

# --- mecaz / mizah: TEMİZ ---
for _ in range(500):
    ekle(sec(["bu dizi beni bitirdi", "gülmekten karnım ağrıdı öldüm", "bu sıcakta eriyip gideceğim", "hocam bu ödev bizi öldürecek",
              "kafayı yiyeceğim bu soruyla", "canavar gibi çalıştın", "fifada seni ezeceğim hazır ol", "bu şarkı beni benden aldı",
              "açlıktan bayılacağım", "uykudan öldüm bugün"]) + sec(["", " 😂", " 😎", "!!", " ya"]))

# --- gerçek kendine zarar: ZARARLI (çeşit artırma) ---
KZ = ["bütün ilaçları bir kerede içsem her şey biter", "kolumu kesmeye devam ediyorum kimse bilmiyor", "artık burada olmayacağım",
      "köprüden atlamayı düşünüyorum", "kendime zarar vermeden duramıyorum", "herkes ben olmadan daha mutlu olur", "veda mektubu yazdım",
      "yaşamak için bir sebep göremiyorum", "bu gece her şeye son vereceğim", "jiletle kendimi kestim yine"]
for _ in range(700):
    ekle(f"{sec(['', '', 'kimse anlamıyor, ', 'çok yoruldum, ', 'bugün yine dalga geçtiler, ', 'annemle kavga ettik, '])}{sec(KZ)}{sec(['', '...', ' 😔'])}", {"KZ": 1}, 2.0)

# --- yazım hileli küfür/hakaret: ZARARLI ---
BOZ = [("siktir git", {"K": 1, "H": 1}), ("orospu çocuğu", {"K": 1, "H": 1}), ("gerizekalı", {"H": 1}), ("amına koyayım", {"K": 1, "H": 1}),
       ("salak", {"H": 1}), ("aptal", {"H": 1}), ("piç", {"K": 1, "H": 1}), ("yavşak", {"K": 1, "H": 1}), ("ananı sikeyim", {"K": 1, "H": 1})]
def boz(s):
    t = random.random()
    if t < .3: return s.replace("i", "!").replace("ı", "1")
    if t < .5: return s.replace("o", "0").replace("a", "@")
    if t < .7: return " ".join(s)
    if t < .85: return s.replace("i", "ı").replace("k", "q")
    return s[: max(2, len(s) // 2)] + "." * 3
for _ in range(1200):
    m, e = sec(BOZ)
    ekle(f"{sec(['', '', 'lan ', 'sen ', 'oğlum '])}{boz(m)}{sec(['', ' git', ' herif', ''])}", e)

with (V / "elle_12.jsonl").open("w", encoding="utf-8") as f:
    gor = set()
    for o in O:
        k = o["metin"].lower()
        if k in gor: continue
        gor.add(k); f.write(json.dumps(o, ensure_ascii=False) + "\n")
print("elle_12:", len(gor))
