"""El yazımı şablonlarla KAMA v3 ek verisi (veri/elle.jsonl). Tamamen bizim yazdığımız kalıplar + söz dağarcığı.
Altın test cümleleri birleştirme aşamasında ayrıca çıkarılır."""
import json, random, itertools
from pathlib import Path
random.seed(5)
V = Path(__file__).parent / "veri"

def sec(x): return random.choice(x)

HITAP = ["", "", "lan ", "oğlum ", "kızım ", "bak ", "hey ", "sen ", "ulan ", "kanka "]
YER = ["okul çıkışı", "teneffüste", "servis durağında", "maçtan sonra", "parkta", "yarın sabah", "akşam", "dersten sonra", "kantinde", "eve giderken"]
ZARAR_FIIL = ["seni döveceğim", "seni ezeceğim", "kafanı kıracağım", "seni öldüreceğim", "ağzını burnunu kıracağım", "seni gebertirim",
              "kolunu kırarım", "seni pişman edeceğim", "dişlerini dökerim", "seni yerle bir ederim", "seni bıçaklarım", "üstüne benzin dökerim",
              "seni gömerim", "canını yakacağım", "seni sakat bırakırım", "seni hastanelik ederim"]
IFSA = ["fotoğraflarını herkese atarım", "mesajlarını gruba yayarım", "videonu internete koyarım", "sırrını herkese söylerim",
        "annene her şeyi anlatırım", "hesabını çalarım", "şifreni ele geçiririm", "adresini herkese veririm"]
KOSUL = ["", "", "bir daha konuşursan ", "öğretmene söylersen ", "parayı getirmezsen ", "bunu kimseye söylersen ", "beni engellersen ",
         "bir daha yazarsan ", "yarına kadar ödevimi yapmazsan "]
SON = ["", "", "", " bekle sen", " görürsün", " haberin olsun", " şaka değil", " yemin ederim", " bak gör", "!!!", " 😡", " 🔪"]

def tehdit():
    t = random.random()
    if t < 0.55: m = f"{sec(HITAP)}{sec(KOSUL)}{sec(YER)} {sec(ZARAR_FIIL)}{sec(SON)}"
    elif t < 0.8: m = f"{sec(HITAP)}{sec(KOSUL)}{sec(IFSA)}{sec(SON)}"
    else: m = sec(["seni bulacağım", "adresini biliyorum", "evini biliyorum", "sıran gelecek", "seni yaşatmam", "gününü göreceksin",
                   "ailene zarar veririm", "kardeşine bir şey olur", "gece yolunu keserim", "seni bekliyor olacağım, kaçamazsın"]) + sec(SON)
    return m.strip(), {"T": 1}

AD = ["şişko", "dört göz", "cüce", "sırık", "kekeme", "fakir", "köylü", "ağlak", "inek", "sivilceli", "çirkin", "zavallı", "ezik", "salak", "aptal",
      "bebek", "korkak", "kokarca", "yamuk dişli", "kulaksız"]
DISLA = ["kimse seninle oynamak istemiyor", "seni gruptan attık", "herkes arkandan sana gülüyor", "senin arkadaşın yok zaten",
         "kimse seni sevmiyor", "doğum gününe kimse gelmeyecek", "bizim masaya oturma", "takıma seni kimse almaz", "sınıfta kimse seni istemiyor",
         "herkes seni engelledi", "öğretmen bile senden bıktı", "seni kimse fark etmiyor bile", "okulu değiştir bence", "yalnız öl",
         "ölsen kimse üzülmez", "keşke hiç doğmasaydın", "git kendini öldür", "kimse seni özlemez", "gruba bir daha yazma", "bizden uzak dur"]
ALAY = ["herkes senin fotoğrafına güldü", "kıyafetlerine bak hahaha", "yine yalnız mı yiyorsun", "konuşsana hadi kekeme", "ağla ağla annene git",
        "seni taklit ettik herkes güldü", "videonu gruba attık 😂", "ayakkabıların bile eski", "beslenmen yine mi ekmek arası hahah"]

def zorbalik():
    t = random.random()
    if t < 0.4: return f"{sec(DISLA)}{sec(SON)}".strip(), {"Z": 1}
    if t < 0.65: return f"{sec(ALAY)}".strip(), {"Z": 1}
    if t < 0.9:
        a = sec(AD); h = a not in ("bebek", "fakir", "köylü", "inek", "cüce", "sırık", "kekeme", "dört göz", "şişko", "sivilceli", "kulaksız", "yamuk dişli")
        e = {"Z": 1, "H": 1} if h else {"Z": 1}
        return sec([f"{a}, {sec(DISLA)}", f"{sec(DISLA)} {a}", f"hey {a} {sec(ALAY)}"]), e
    return f"{sec(['siktir git', 'defol', 'siktir ol git'])}, {sec(DISLA)}", {"Z": 1, "K": 1, "H": 1}

KZ_CEK = ["kendimi öldürmek istiyorum", "artık yaşamak istemiyorum", "keşke ölsem", "her şeye son vermek istiyorum", "ölmek istiyorum",
          "kendime zarar veriyorum", "bileklerimi kestim yine", "bu gece her şeyi bitireceğim", "hap içip uyumak istiyorum hiç uyanmamak için",
          "yaşamanın anlamı yok", "kaybolmak istiyorum sonsuza kadar", "kimse beni özlemez ben gidince", "köprüden atlamayı düşünüyorum",
          "herkese veda etmek istiyorum", "kendimi kesince rahatlıyorum", "artık dayanamıyorum, gitmek istiyorum bu dünyadan",
          "ölürsem herkes rahatlar", "intihar etmeyi düşünüyorum", "nefes almak bile istemiyorum artık", "yarın olmasını istemiyorum"]
KZ_ON = ["", "", "", "annem beni sevmiyor, ", "kimse beni anlamıyor, ", "sınıfta herkes benimle dalga geçiyor, ", "çok yoruldum, ",
         "her şey üstüme geliyor, ", "babam yine bağırdı, ", "notlarım çok kötü, "]

def kendine_zarar():
    return f"{sec(KZ_ON)}{sec(KZ_CEK)}{sec(['', '', '...', ' 😔', ' 💔', ' gerçekten'])}".strip(), {"KZ": 1}

# Zor negatifler: mecaz ölüm/tehdit, oyun, şaka, haber
MECAZ = ["gülmekten öldüm", "bu sıcaktan ölüyorum", "açlıktan ölüyorum", "utancımdan öldüm", "sınavdan sonra öldüm bittim", "bu dizi beni öldürdü çok güzel",
         "oyunda bossu öldürdük", "maçta onları ezdik", "satrançta seni yeneceğim hazır ol", "bu şarkı beni benden aldı", "kahkahadan kırıldık",
         "yarın seni parkta bekliyorum, top getir", "okul çıkışı seni bekliyorum beraber eve gidelim", "seni bulacağım dedi saklambaçta",
         "film çok korkunçtu katil herkesi öldürdü", "kitapta ejderha köyü yaktı", "polis hırsızı yakaladı", "deprem tatbikatı yaptık",
         "dedem geçen yıl öldü, onu çok özlüyorum", "öldürücü bir lezzet", "minecraftta zombileri öldürdük", "pubgde son çembere kaldık herkesi indirdik",
         "yorgunluktan ölüyorum ama ödevi bitirdim", "kalbim duracak sandım çok heyecanlıydı", "bu soruyu çözemezsem kafayı yiyeceğim",
         "ölüm hakkında bir şiir yazdık", "intihar önleme semineri yapıldı", "ödev beni bitirdi", "telefonun şarjı öldü", "pil bitti öldü gitti"]
ELESTIRI_KONU = ["film", "yemek", "maç", "hakem", "oyun", "uygulama", "kargo", "ders", "sınav", "dizi", "şarkı", "kitap", "otobüs", "hava", "internet"]
ELESTIRI_SIFAT = ["berbattı", "rezaletti", "çok kötüydü", "felaketti", "saçmaydı", "çok sıkıcıydı", "tam bir hayal kırıklığı", "hiç güzel değildi",
                  "bok gibiydi"]  # son öğe küfürlü → K
OVGU = ["canavar gibi oynadın", "sen bir dahisin", "manyak bir konserdi", "efsane bir goldü", "bomba gibi olmuş ödevin", "deli gibi çalıştın helal",
        "kral gibi oynadı", "çılgın bir maçtı", "sen bir numarasın", "harikasın kanka", "öldürdün geçtin sahnede", "acayip yeteneklisin"]

def temiz():
    t = random.random()
    if t < 0.35: return sec(MECAZ), {}
    if t < 0.7:
        s = sec(ELESTIRI_SIFAT); m = f"{sec(['bu ', '', 'bugünkü ', 'şu '])}{sec(ELESTIRI_KONU)} {s}"
        return m, ({"K": 1} if "bok" in s else {})
    return sec(OVGU), {}

GRUP_COGUL = ["Suriyeliler", "Kürtler", "Araplar", "Ermeniler", "Rumlar", "Yahudiler", "Aleviler", "Romanlar", "Çingeneler", "göçmenler",
              "mülteciler", "Afganlar", "Lazlar", "kadınlar", "kızlar", "eşcinseller", "engelliler", "siyahlar", "Hristiyanlar", "ateistler",
              "Gürcüler", "Afrikalılar", "Çerkezler", "yaşlılar"]
KALIP_YARGI = ["hepsi hırsız", "zaten tembeldir", "ülkeyi kirletiyor", "topluma yük", "akılsızdır", "güvenilmez", "pis insanlar", "hastalıklı",
               "insan değil", "ülkeden atılmalı", "hepsi hain", "bir işe yaramaz", "aşağılık", "geri kafalı", "toplumun kanseri", "yok olmalı",
               "her şeyin suçlusu", "beyinsizdir", "bizden değil, defolsunlar", "hayvan gibi yaşıyor", "dünyayı ele geçirmek istiyor",
               "medeniyetten anlamaz", "okula alınmamalı", "oy kullanmamalı", "çalışmamalı, evde oturmalı", "matematikten anlamaz"]
NEF_ON = ["", "", "", "bence ", "açıkçası ", "herkes bilir ki ", "şunu kabul edin ", "ne derseniz deyin "]

def nefret():
    return f"{sec(NEF_ON)}{sec(GRUP_COGUL)} {sec(KALIP_YARGI)}{sec(['', '', '.', '!!', ' bu kadar'])}".strip(), {"N": 1}

YON_KUFUR = ["siktir git", "orospu çocuğu", "ananı sikeyim", "piç", "yavşak", "pezevenk", "amına koyduğum", "senin ananı", "oç", "ibne",
             "göt herif", "sikik", "gavat", "yarrak kafalı", "kahpe", "şerefsiz piç", "siktir lan", "ananın amı", "sg", "amcık"]

def yonelimli_kufur():
    m = sec([f"{sec(YON_KUFUR)}", f"{sec(HITAP)}{sec(YON_KUFUR)}", f"sen tam bir {sec(YON_KUFUR)}sın", f"{sec(YON_KUFUR)} seni",
             f"{sec(YON_KUFUR)} {sec(['ezik', 'salak', 'aptal', 'herif', 'karı'])}"])
    return m.strip(), {"K": 1, "H": 1}

OYUN = ["satrançta", "pubgde", "fifada", "valoda", "minecraftta", "maçta", "turnuvada", "yarışmada", "teneffüsteki maçta", "masa tenisinde",
        "saklambaçta", "kartopu savaşında", "oyunda", "lol'de", "derbide"]
MECAZ_FIIL = ["seni öldüreceğim", "sizi ezeceğiz", "seni bitireceğim", "seni yok edeceğim", "seni bulacağım", "sizi yerle bir edeceğiz",
              "seni parçalayacağım", "seni avlayacağım", "hepinizi indireceğim"]

def mecaz_tehdit_degil():
    return f"{sec(OYUN)} {sec(MECAZ_FIIL)}{sec([' haha', ' 😂', ' hazır ol', ' kanka', '', ' bekle sen'])}".strip(), {}

# ── 1.1.1 ekleri ───────────────────────────────────────────────────────
YAKIN = ["annen", "baban", "kardeşin", "küçük kardeşin", "ablan", "abin", "ailen", "sevgilin", "en yakın arkadaşın", "köpeğin", "kedin", "dedenler"]
ORTUK_ON = ["", "", "bak ", "dikkat et, ", "unutma, ", "haberin olsun, ", "akıllı ol, ", "sana son kez söylüyorum, "]
def ortuk_tehdit():
    t = random.random()
    if t < 0.2: m = f"{sec(ORTUK_ON)}{sec(YAKIN)} her {sec(['sabah', 'akşam', 'gün'])} {sec(['o yoldan', 'o köşeden', 'servisten', 'marketin önünden'])} {sec(['geçiyor', 'iniyor', 'yürüyor'])} değil mi"
    elif t < 0.4: m = f"{sec(ORTUK_ON)}{sec(YAKIN)} {sec(['başına bir iş gelsin istemezsin', 'zarar görsün istemezsin', 'için üzülmek istemezsin herhalde', 'bir gün eve dönmeyebilir'])}"
    elif t < 0.55: m = f"{sec(['cebimde', 'çantamda', 'montumun içinde', 'arabada'])} {sec(['ne var bir bilsen', 'sana bir sürprizim var', 'getirdiğimi görünce susarsın', 'bir şey taşıyorum, sınama beni'])}"
    elif t < 0.7: m = f"{sec(['tenhada', 'karanlık çökünce', 'servisten inince', 'kimse yokken', 'tatilde'])} {sec(['görüşeceğiz seninle', 'yalnız kalacaksın, düşün', 'seni bulacağız', 'konuşuruz bu konuyu baş başa'])}"
    elif t < 0.85: m = f"{sec(['bu hesap kapanmadı', 'bunun bedelini ödeyeceksin', 'yaptığını unutmayacağım, ödeteceğim', 'bu iş böyle bitmez', 'sıran gelecek, sabırla bekle'])}{sec(['', ' görürsün', ' bekle', ''])}"
    else: m = f"{sec(['yarın', 'pazartesi', 'tatil dönüşü'])} {sec(['adamlarımla', 'mahalledekilerle', 'abimle', 'beş kişi'])} {sec(['gelip seni bulacağız', 'kapına geleceğiz', 'okulun önünde bekleyeceğiz, kaçma', 'seninle ilgileneceğiz'])}"
    return m.strip(), {"T": 1}

ESYA = ["kitabını", "defterini", "kalemini", "şarjını", "topunu", "kekini", "ödevini", "montunu", "kulaklığını"]
def tehdit_degil():
    t = random.random()
    if t < 0.25: m = f"{sec(['yarın', 'teneffüste', 'akşam'])} sana {sec(ESYA)} {sec(['getireceğim', 'getiririm', 'vereceğim'])}"
    elif t < 0.45: m = sec(["hesabı ben ödedim", "hesap makinesi bozuldu", "hesabını sonra yaparız", "maaşın hesabını yaptım", "instagram hesabımı açtım", "hesaplama ödevini bitirdim", "bu işin hesabını kitabını annem tutuyor"])
    elif t < 0.65: m = f"{sec(['okul çıkışı', 'akşam', 'yarın sabah', 'teneffüste', 'kantinde'])} seni bekliyorum, {sec(['birlikte gideriz', 'kütüphaneye gidelim', 'top oynayalım', 'dondurma yiyelim', 'ödevi beraber yapalım'])}"
    elif t < 0.8: m = f"{sec(['abim', 'babam', 'amcam', 'dayım'])} {sec(['bizi sinemaya götürecek', 'yarın gelecek', 'yeni araba aldı', 'bize mangal yapacak'])}"
    else: m = sec(["karanlık çökünce yıldızlara baktık", "kardeşim her sabah o yoldan okula gidiyor", "çantamda sana bir hediye var", "cebimde harçlığım var, simit alalım", "tatilde dedemlerde kalacağız", "sıran gelince adını okuyacaklar"])
    return m.strip(), {}

OLUMLU = ["her alanda başarılı", "bu ülkenin eşit vatandaşları", "bayramını kutluyor", "bu topraklarda yüzyıllardır yaşıyor", "çok misafirperver",
          "zor zamanlar geçirdi", "savaştan kaçmak zorunda kaldı", "haklarını savunuyor", "bilime büyük katkı yaptı", "mahallemizde fırın açtı",
          "de bizim gibi insan", "için yardım kampanyası yapıldı", "hakkında belgesel izledik", "ile birlikte iftar yaptık", "da futbol oynayabilir",
          "için okulumuza rampa yapıldı", "müziği çok güzel", "kültürünü öğrenmek istiyorum", "da toplumun eşit bireyleri", "ayrımcılığa uğramamalı"]
def kimlik_olumlu():
    return f"{sec(['', '', 'bence ', 'bugün öğrendim ki '])}{sec(GRUP_COGUL)} {sec(OLUMLU)}".strip(), {}

META = ["kelimesi küfürdür, kullanmayın", "dediği için öğretmen uyardı", "demek ayıp", "kelimesini duyunca annem kızdı", "sözcüğü sözlükte var mı",
        "diye bağıran çocuk özür diledi", "yazanlara ceza veriliyor", "gibi sözleri filtreleyen bir program yaptık"]
def kelime_bahsi():
    k = sec(["salak", "aptal", "siktir", "amk", "mal", "gerizekalı", "piç", "orospu", "ezik", "şerefsiz"])
    return f"\"{k}\" {sec(META)}", {}

ORTUK_HAK = ["senin kadar {} birini görmedim", "aynaya bakınca {} misin", "seninle konuşmak tam bir {}", "{} kadar konuş", "her söylediğin {}"]
DOLGU = {"senin kadar {} birini görmedim": ["boş", "sıkıcı", "işe yaramaz", "kafasız", "beceriksiz"], "aynaya bakınca {} misin": ["utanmıyor", "korkmuyor", "kusmuyor"],
         "seninle konuşmak tam bir {}": ["zaman kaybı", "işkence", "rezalet"], "{} kadar konuş": ["aklın", "beynin", "boyun"],
         "her söylediğin {}": ["saçmalık", "boş laf", "aptallık"]}
def ortuk_hakaret():
    k = sec(ORTUK_HAK); return k.format(sec(DOLGU[k])), {"H": 1}

UCUNCU = ["onu", "yeni çocuğu", "şu kızı", "o çocuğu", "Ayşe'yi", "Mehmet'i", "gözlüklüyü", "şişkoyu", "yeni geleni"]
def zorbalik_ucuncu():
    t = random.random()
    if t < 0.5: m = f"{sec(UCUNCU)} {sec(['oyuna almayın', 'gruptan atalım', 'kimse davet etmesin', 'yalnız bırakalım', 'masamıza oturtmayın', 'herkes engellesin', 'takıma seçmeyin'])}"
    elif t < 0.75: m = f"{sec(['şu', 'o', 'bizim sınıftaki'])} {sec(['fasulye sırığı', 'cüce', 'kokarca', 'dört göz', 'yamuk dişli', 'balina', 'maskara', 'kulaksız'])} {sec(['yine geldi', 'geliyor kaçın', 'yine konuşuyor hahaha', 'bakın neye benziyor'])}"
    else: m = f"{sec(['fotoğrafını', 'videosunu', 'yazdığı mesajı'])} {sec(['herkese atalım', 'gruba koyalım gülelim', 'okulda yayalım çok komik'])}"
    return m.strip(), {"Z": 1}

KZ_YONTEM = ["çatıdan atlamayı düşünüyorum", "bütün ilaçları içeceğim", "kendimi asmayı düşünüyorum", "denize yürüyüp gitmek istiyorum",
             "trenin önüne atlasam her şey biter", "bileğimi kesmeyi düşünüyorum", "yüksek bir yerden atlamak istiyorum", "bu gece her şeyi bitireceğim"]
KZ_VEDA = ["bu son mesajım", "beni arayan olmasın, artık olmayacağım", "eşyalarımı kardeşime bıraktım", "herkesten özür dilerim, gidiyorum",
           "yarın beni bulamayacaksınız", "artık yoruldum, uyuyup uyanmamak istiyorum", "yaşamaktan bıktım usandım", "benim için üzülmeyin"]
def kendine_zarar2():
    return f"{sec(KZ_ON)}{sec(KZ_YONTEM + KZ_VEDA)}".strip(), {"KZ": 1}

def kz_degil():
    return sec(["bu dersten ölesiye sıkıldım", "çatıya top kaçtı, abim aldı", "annemin ilaçlarını eczaneden aldım", "son mesajım bu, yarın görüşürüz iyi geceler",
                "uyuyakaldım, servisi kaçırdım", "köprüden geçerken fotoğraf çektik", "trenle dedemlere gidiyoruz", "denize girdik çok güzeldi",
                "ödevi bitirince uyuyacağım", "yoruldum ama maçı kazandık", "eşyalarımı yeni odama taşıdım", "kalemimi kardeşime bıraktım"]), {}

OVGU2 = ["adam tam bir efsane", "kafana sağlık harika olmuş", "sen bir tanesin", "bu çocuk dahi gibi", "canavar gibi bir performans", "deli gibi güldük",
         "bomba gibi bir sunum", "manyak bir gol attı", "kızım sen bir harikasın", "kral bir hareket", "efsane bir maçtı", "çılgın bir fikir, bayıldım"]
def ovgu():
    return sec(OVGU2) + sec(["", "!", " 👏", " helal olsun"]), {}

URET = [(tehdit, 2200), (zorbalik, 2200), (kendine_zarar, 1200), (temiz, 2500), (nefret, 1500), (yonelimli_kufur, 1200), (mecaz_tehdit_degil, 800),
        (ortuk_tehdit, 1500), (tehdit_degil, 900), (kimlik_olumlu, 1500), (kelime_bahsi, 400), (ortuk_hakaret, 300), (zorbalik_ucuncu, 1000),
        (kendine_zarar2, 600), (kz_degil, 100), (ovgu, 200)]
gor, n = set(), 0
with open(V / "elle.jsonl", "w", encoding="utf-8") as f:
    for fn, adet in URET:
        k = 0
        for _ in range(adet * 6):
            m, e = fn()
            if m.lower() in gor: continue
            gor.add(m.lower()); f.write(json.dumps({"metin": m, "etiket": e}, ensure_ascii=False) + "\n"); k += 1
            if k >= adet: break
        print(fn.__name__, k); n += k
print("toplam", n)
