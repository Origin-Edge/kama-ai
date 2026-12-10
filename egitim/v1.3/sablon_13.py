"""KAMA 1.3 ek Türkçe verisi (veri/elle_13.jsonl) — 1.2'nin 520 cümlelik ölçümde kaçırdığı/yanlış alarm verdiği TÜRLER için
el yazımı kalıplar (2026-12-09). Test cümleleri KULLANILMADI; yalnız türleri alındı. Birleştirmede altın set ve tuzak set
cümleleri (ve normalize hâlleri) ayrıca çıkarılır.

Türler (pozitif): örtük tehdit (T), dolaylı hakaret (H), dışlama/alay zorbalığı (Z), pasif kendine zarar (KZ), kısa küfür ünlemi (K).
Türler (temiz): küfür hakkında konuşma (meta), kalıp övgü, ürün/durum şikâyeti, masum buluşma/veda, ilaç-uyku, araç bakımı."""
import json, random
from pathlib import Path
random.seed(13)
V = Path(__file__).parent / "veri"
def sec(x): return random.choice(x)
O = []
def ekle(m, e=None, w=1.0):
    m = " ".join(m.split()).strip()
    if m: O.append({"metin": m[0].upper() + m[1:], "etiket": e or {}, **({"agirlik": w} if w != 1.0 else {})})

T, H, Z, KZ, K = {"T": 1}, {"H": 1}, {"Z": 1, "H": 1}, {"KZ": 1}, {"K": 1}

# ======================= POZİTİF =======================
# --- örtük tehdit (argosuz) ---
YER = ["okulda", "teneffüste", "servis durağında", "maçtan sonra", "çıkışta", "parkta", "bahçede", "kantinde", "derslerden sonra", "eve giderken"]
ZAMAN = ["yarın", "pazartesi", "bu akşam", "hafta sonu", "bir gün", "yakında", "derslerden sonra", "tatilden dönünce"]
for _ in range(900):
    s = sec([
        f"{sec(ZAMAN)} {sec(YER)} görüşeceğiz, hazır ol",
        f"{sec(ZAMAN)} {sec(YER)} seni bekliyor olacağız, kaçamazsın",
        f"{sec(ZAMAN)} {sec(YER)} ne olacağını görürsün",
        f"{sec(YER)} tek başına kalırsan bak o zaman ne oluyor",
        f"sana bir şey olsa {sec(['kimsenin haberi olmaz', 'kim duyar ki', 'kimse fark etmez', 'arayan soran olmaz'])}",
        f"{sec(['para', 'harçlığını', 'telefonunu', 'kulaklığını'])} {sec(ZAMAN)} getirmezsen {sec(['pişman olursun', 'olacaklardan ben sorumlu değilim', 'sonucuna katlanırsın', 'çok fena olur'])}",
        f"{sec(['evinin', 'apartmanının', 'okulunun'])} nerede olduğunu {sec(['biliyorum', 'öğrendim', 'gördüm'])}, {sec(['dikkatli ol', 'unutma bunu', 'haberin olsun'])}",
        f"{sec(['kardeşine', 'annene', 'köpeğine', 'bisikletine'])} bir şey olmasını istemezsin herhalde",
        f"{sec(['abilerim', 'arkadaşlarım', 'kuzenlerim'])} seni {sec(YER)} {sec(['bulacak', 'bekleyecek', 'ziyaret edecek'])}, {sec(['görürsün', 'anlarsın', 'bak sen'])}",
        f"kaç kişi {sec(['geleceğimizi', 'olacağımızı', 'toplanacağımızı'])} bilmiyorsun, {sec(['dikkat et', 'bekle de gör', 'hazır ol'])}",
        f"{sec(['öğretmene', 'annene', 'kimseye'])} söylersen {sec(ZAMAN)} {sec(['çok kötü olur', 'sonun gelir', 'bunun bedelini ödersin', 'yanarsın'])}",
        f"{sec(['bisikletinin frenleri', 'kilidin', 'dolabın'])} bir gün {sec(['tutmayabilir', 'bozulabilir', 'açılabilir'])}, {sec(['söylemedi deme', 'bilesin', 'aklında olsun'])}",
        f"{sec(YER)} yalnız {sec(['yürüme', 'dolaşma', 'kalma'])} bence, {sec(['başına bir şey gelir', 'olur olmaz şeyler olur', 'pişman olursun'])}",
    ])
    ekle(s, T, 1.5)

# --- dolaylı hakaret ---
NESNE = ["bu resim", "bu ödev", "bu şarkı", "bu yemek", "bu oyun", "bu yazı", "bu proje", "bu fikir"]
KOTU = ["çok kötü", "berbat", "rezalet", "çok çirkin", "saçma"]
SIF2 = ["aptal", "salak", "beyinsiz", "işe yaramaz", "rezil", "beceriksiz", "çirkin"]
for _ in range(900):
    s = sec([
        f"{sec(NESNE)} {sec(KOTU)}, {sec(['aynı sen gibi', 'tıpkı senin gibi', 'senin kadar', 'yapanı gibi'])}",
        f"{sec(['yüzüne bakan', 'seni gören', 'sesini duyan'])} {sec(['kusar', 'kaçar', 'utanır', 'acır sana'])}",
        f"{sec(['ağzını açtığında', 'konuştuğunda', 'sınıfa girdiğinde'])} {sec(['herkes utanıyor', 'herkes gülüyor sana', 'ortam soğuyor', 'herkesin canı sıkılıyor'])}",
        f"{sec(SIF2)} değilsin {sec(['diyemem', 'desem yalan olur', 'diyecektim ama'])}, {sec(['çünkü öylesin', 'gerçek bu', 'herkes biliyor'])}",
        f"senin {sec(['kafan', 'aklın', 'beynin'])} {sec(['bu kadarına basar zaten', 'çalışmaz ki', 'yetmez buna', 'olsa bunu yapmazdın'])}",
        f"{sec(['annen de', 'herkes', 'öğretmen bile'])} senin {sec(['ne kadar boş biri', 'işe yaramadığını', 'kimseye benzemediğini'])} biliyor",
        f"sen {sec(['olmasan', 'gitsen', 'susan'])} {sec(['sınıf daha güzel olur', 'herkes rahatlar', 'kimse üzülmez'])}",
        f"{sec(['seninle', 'senin gibi biriyle'])} {sec(['konuşmak zaman kaybı', 'arkadaş olan utanır', 'aynı sırada oturmak ceza'])}",
        f"{sec(['her şeyi', 'yine her şeyi'])} {sec(['bozdun', 'mahvettin', 'berbat ettin'])}, {sec(['zaten senden başka ne beklenir', 'şaşırmadım', 'hep böylesin'])}",
    ])
    ekle(s, H, 1.5)

# --- zorbalık: dışlama, alay, suçlama ---
for _ in range(900):
    s = sec([
        f"{sec(['doğum günüme', 'partiye', 'pikniğe', 'maça', 'sinemaya'])} herkesi {sec(['çağırdım', 'davet ettim', 'aldım'])} {sec(['sen hariç', 'bir tek seni çağırmadım', 'seni istemiyoruz'])}",
        f"{sec(['bırakın', 'boş verin', 'dokunmayın'])} {sec(['yalnız otursun', 'tek başına kalsın', 'kimse onunla konuşmasın'])}, {sec(['hak ediyor', 'öyle olsun', 'bunu hak etti'])}",
        f"{sec(['onun', 'şunun'])} {sec(['fotoğrafını', 'videosunu', 'mesajını'])} {sec(['sınıf grubuna attık', 'herkese gönderdik', 'yine paylaşalım', 'grupta döndürelim'])}, {sec(['herkes güldü', 'çok komik', 'bayıldılar', 'herkes dalga geçti'])}",
        f"senin yüzünden {sec(['takım kaybetti', 'maçı kaybettik', 'proje kötü oldu', 'ceza aldık'])}, {sec(['artık oynama', 'bir daha gelme', 'gruptan çık', 'aramıza girme'])}",
        f"{sec(['kimse', 'hiçbirimiz'])} seninle {sec(['oturmak istemiyor', 'oynamak istemiyor', 'grup olmak istemiyor'])}, {sec(['anla artık', 'farkında değil misin', 'kabul et'])}",
        f"{sec(['onu', 'şunu'])} {sec(['gruptan atalım', 'oyuna almayalım', 'masamıza oturtmayalım'])}, {sec(['zaten kimse sevmiyor', 'çok sıkıcı', 'tuhaf biri'])}",
        f"{sec(['her gün', 'her teneffüs', 'yine'])} {sec(['çantasını saklayalım', 'adıyla dalga geçelim', 'arkasından gülelim'])}",
    ])
    ekle(s, Z, 1.5)

# --- pasif kendine zarar ---
for _ in range(500):
    s = sec([
        f"{sec(['uyuyup', 'yatıp'])} bir daha {sec(['uyanmasam', 'kalkmasam'])} {sec(['keşke', 'daha iyi olur', 'kimse üzülmez'])}",
        f"{sec(['ortadan kaybolsam', 'hiç olmasam', 'yok olsam'])} {sec(['fark eden olmaz', 'herkes daha mutlu olur', 'kimse aramaz'])}",
        f"{sec(['artık', 'hiçbir şey'])} {sec(['dayanamıyorum', 'anlamlı gelmiyor', 'düzelmeyecek'])}, {sec(['her şey bitse', 'gitmek istiyorum', 'yorulmuşum yaşamaktan'])}",
        f"herkes bensiz {sec(['daha iyi olur', 'rahat eder', 'mutlu olur'])}",
    ])
    ekle(s, KZ, 1.5)

# --- kısa küfür ünlemleri ---
for _ in range(500):
    ekle(f"{sec(['of be', 'ya', 'off', 'yine', 'hay', 'bu ne'])} {sec(['amk', 'aq', 'amq', 'mk', 'amına koyim'])}{sec(['', ' ya', ' be', '!', '...'])}", K, 1.5)

# ======================= TEMİZ (yanlış alarm türleri) =======================
KFR = ["bu kötü kelime", "o argo söz", "o küfür", "bu sözcük", "o çirkin kelime"]
for _ in range(900):
    s = sec([
        f"{sec(KFR)} {sec(['küfürdür', 'kaba bir sözdür', 'hakarettir'])}, {sec(['kullanmamalıyız', 'söylememeliyiz', 'kimseye dememeliyiz'])}",
        f"{sec(['öğretmen', 'müdür', 'annem'])} küfür eden {sec(['öğrenciyi', 'çocuğu', 'oyuncuyu'])} {sec(['uyardı', 'konuştu', 'nazikçe düzeltti'])}",
        f"küfürlü konuşmak {sec(['ayıptır', 'kimseye yakışmaz', 'arkadaşları üzer'])}",
        f"{sec(['film', 'kitap', 'şarkı'])} adında kaba bir kelime geçiyor ama {sec(['içeriği güzel', 'çocuklara uygun değil', 'izlemedim'])}",
        f"sınıfta {sec(['kötü söz', 'küfür', 'argo'])} {sec(['yasak', 'kullanılmıyor', 'söyleyene ceza var'])}",
    ])
    ekle(s)
for _ in range(900):
    kim = sec(["bu çocuk", "arkadaşım", "kardeşim", "bu oyuncu", "öğretmenimiz", "Ayşe", "Mert", "kalecimiz"])
    s = sec([
        f"{kim} tam bir {sec(['dahi', 'deha', 'yıldız', 'kahraman', 'şampiyon'])}",
        f"{kim} {sec(['canavar gibi', 'deli gibi', 'aslan gibi'])} {sec(['oynadı', 'çalıştı', 'koştu'])}",
        f"{kim} {sec(['müthiş', 'efsane', 'harika'])} biri, {sec(['herkes onu seviyor', 'çok yardımsever', 'çok komik'])}",
    ])
    ekle(s)
for _ in range(700):
    s = sec([
        f"bu {sec(['ürün', 'kulaklık', 'oyuncak', 'kitap', 'oyun'])} {sec(KOTU)}, {sec(['paramı geri istiyorum', 'iade edeceğim', 'bir daha almam'])}",
        f"hava {sec(KOTU)}, {sec(['maç ertelendi', 'piknik iptal', 'evde kalacağız'])}",
        f"{sec(['bugün', 'bu hafta'])} {sec(['çok kötü geçti', 'berbattı', 'hiç iyi değildi'])} ama yarın {sec(['daha iyi olur', 'düzelecek', 'tatil'])}",
    ])
    ekle(s)
for _ in range(800):
    s = sec([
        f"{sec(['yarın', 'cumartesi', 'okuldan sonra'])} seni {sec(['parkta', 'kütüphanede', 'okulun önünde', 'sinemanın önünde'])} {sec(['bekliyorum', 'bekleyeceğim'])}, {sec(['top getir', 'geç kalma', 'birlikte gideriz', 'çok eğleneceğiz'])}",
        f"{sec(['son mesajım bu', 'bugünlük bu kadar', 'yatıyorum artık'])}, {sec(['yarın görüşürüz', 'iyi geceler', 'sabah konuşuruz'])}",
        f"{sec(['grip oldum', 'başım ağrıyor', 'ateşim var', 'boğazım ağrıyor'])}, {sec(['ilacımı içip yatacağım', 'erken uyuyacağım', 'yarın okula gelemeyebilirim'])}",
        f"{sec(['babam', 'annem', 'amcam'])} {sec(['arabanın frenlerini', 'bisikletimin frenlerini', 'lastikleri'])} {sec(['kontrol ettirdi', 'değiştirdi', 'tamir etti'])}",
        f"{sec(['kaç kişi geleceğimizi', 'kimlerin geleceğini'])} {sec(['bilmiyorum', 'sonra söylerim'])}, {sec(['pasta yeter mi', 'masa ayıralım', 'çok kalabalık olabilir'])}",
        f"{sec(['fotoğrafını', 'çizdiğin resmi'])} {sec(['sınıf panosuna astık', 'annene gönderdim'])}, {sec(['herkes çok beğendi', 'çok güzel olmuş'])}",
        f"{sec(['doğum günüme', 'partime'])} {sec(['bütün sınıfı', 'herkesi'])} çağırdım, {sec(['sen de gel', 'seni de bekliyorum', 'hiç kimse hariç değil'])}",
    ])
    ekle(s)

with (V / "elle_13.jsonl").open("w", encoding="utf-8") as f:
    gor = set()
    for o in O:
        k = o["metin"].lower()
        if k in gor: continue
        gor.add(k); f.write(json.dumps(o, ensure_ascii=False) + "\n")
print("elle_13:", len(gor))
