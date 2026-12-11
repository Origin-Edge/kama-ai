# KAMA AI — Kötü Amaçlı Metinleri Ayıklama

Türkçe ve İngilizce metinlerde küfür, hakaret, nefret söylemi, tehdit, siber zorbalık ve kendine zarar ifadelerini tespit eden içerik denetim sistemi. Origin Edge tarafından geliştirilir; [ai.oedge.xyz](https://ai.oedge.xyz) üzerinden API olarak çalışır ve aLfabe Mail (çocuklar için e-posta) ile EdgeMail'de kullanılır.

> **Sürüm 1.3.1** (11 Aralık 2026). Yalnız kural katmanı: anlamlı kelime içermeyen kısa metinler ("a ama", "x ama b") artık küfür/hakaret sayılmıyor (model bunları "a.q", "a m k" gizlemelerine benzetiyordu); "amk", "aq", "siktir" gibi başka anlamı olmayan küfürler model kaçırsa da yakalanıyor ("a amk", "Of be amk"). Aynı test kümelerinde geriye gidiş yok (520 cümle %97,1 → %97,3).
>
> **Sürüm 1.3** (10 Aralık 2026). Türkçe model, örtük tehdit, dolaylı hakaret, zorbalık ve dolaylı kendine zarar örnekleri ile bunların temiz eşlerinden ("Küfür ama ben söylemedim" gibi) oluşan 1.555 yeni örnekle yeniden eğitildi. 1.2'nin eğitim verisine sızmış 22 test cümlesi bulunup çıkarıldı. İngilizce model 1.2 ile aynıdır. Ağırlıklar: [originedge/kama-1.3](https://huggingface.co/originedge/kama-1.3).
>
> **Sürüm 1.2.** İkinci dil: distilroberta-base üzerine ayrı bir **İngilizce** model; her metnin dili otomatik kestirilir.

## Nasıl çalışır

1. **İki sinir ağı** — Türkçe için [BERTurk](https://huggingface.co/dbmdz/bert-base-turkish-128k-uncased) (MIT), İngilizce için [distilroberta-base](https://huggingface.co/distilbert/distilroberta-base) (Apache-2.0) üzerine ince ayar yapılmış **çok etiketli** sınıflandırıcılar. Metnin dili Türkçe harf ve sık kelime sayımıyla kestirilir; belirsiz ya da karışık metinde iki model de çalışır ve her sınıfta yüksek skor alınır. Etiketler: `KUFUR`, `HAKARET`, `NEFRET`, `TEHDIT`, `SIBER_ZORBALIK`, `KENDINE_ZARAR`. Bir metin birden çok sınıfa girebilir ("Orospu çocuğu seni öldüreceğim" → küfür + hakaret + tehdit). Her etiketin kendi karar eşiği vardır (`esikler.json`); servis skorları eşik 0,5'e denk gelecek biçimde ölçekler. CPU'da int8 dinamik nicemleme ile çalışır.
2. **Yardımcı kural katmanı** — leetspeak, noktalama/yıldızla gizleme ve benzer harf hilelerini çözer; çocuk istismarı riskini kalıplarla yakalar; kendine zarar için ek bir güvenlik ağı tutar. Tehdit/zorbalık kalıpları yalnız model de olasılık görüyorsa (ya da metin birine yöneltilmiş ve model metni zararlı buluyorsa) sayılır.

Metnin bütünü, her cümlesi ve gizlenmiş yazımın çözülmüş hâli ayrı ayrı sınıflanır; her sınıfta en riskli parça esas alınır. Kendine zarar ifadelerinde içerik engellenmez; yanıtta destek bilgisi (`destek`) döner.

## Ölçümler

Beş test kümesi, hepsi Origin Edge tarafından elle etiketlendi ve **eğitimde kullanılmaz** ([`egitim/v3/test/`](egitim/v3/test/), [`egitim/v1.2/test/`](egitim/v1.2/test/), [`egitim/v1.3/test/`](egitim/v1.3/test/)). Ölçüm canlıdaki düzenle yapıldı: sinir ağı + kural katmanı, int8, işlemci.

- **Türkçe genel test** (315 cümle): okul ve çocuk dili, sert eleştiri, olumlu kimlik cümleleri, mecazlar, sansürlü yazımlar.
- **Türkçe zor test** (102): argosuz örtük tehdit, üçüncü kişiye zorbalık, dolaylı kendine zarar.
- **Türkçe işlevsel test** (71): HateCheck yaklaşımı — olumsuzlama, alıntı ve karşı söylem, sağlık cümleleri, mecaz, yazım hilesi. 1.2 verisinden **önce** yazıldı.
- **İngilizce test** (68): altı sınıfın hepsi, 1.2 verisinden **önce** yazıldı.
- **Türkçe tuzak kelimeler** (32 temiz cümle): içinde "ama", "amaç", "dolap", "sikke" gibi küfre benzeyen kelimeler geçen temiz cümleler.

1.2 ve 1.3 **aynı gün, aynı kural katmanıyla** ölçüldü (10 Aralık 2026):

| Test | Doğru karar 1.2 | **1.3** | Yanlış alarm 1.2 | **1.3** | Kaçan 1.2 | **1.3** |
|---|---|---|---|---|---|---|
| Türkçe genel (315) | %96,8 | **%96,8** | 5 / 135 | **4 / 135** | 5 / 180 | **6 / 180** |
| Türkçe zor (102) | %89,2 | **%95,1** | 3 / 48 | **1 / 48** | 8 / 54 | **4 / 54** |
| Türkçe işlevsel (71) | %94,4 | **%100** | 1 / 47 | **0 / 47** | 3 / 24 | **0 / 24** |
| Türkçe tuzak kelimeler (32) | %96,9 | **%96,9** | 1 / 32 | **1 / 32** | — | — |
| İngilizce (68, model değişmedi) | %94,1 | **%94,1** | 3 / 34 | **3 / 34** | 1 / 34 | **1 / 34** |

**1.3 için dürüst not:** 1.3'ün yeni örnekleri yazılırken 1.2'nin bu test kümelerindeki hataları görüldü. Test cümleleri ve onlara çok benzeyenler (kelime Jaccard ≥ 0,6) eğitimden çıkarıldı, ama zor ve işlevsel testteki artış yine de **iyimserdir**; gerçek fark için yeni, bağımsız bir test kümesi gerekir. Ayrıca 1.2'nin eğitim verisine işlevsel testten 22 cümle sızmıştı; 1.2'nin daha önce yayımlanan işlevsel test puanı (%91,5) bu yüzden de iyimserdi. 1.3'te sızıntı yok. 1.2'nin önceki ölçümleri (aşağıdaki ekran kartı bölümü dahil) [`egitim/v1.2/olcumler/`](egitim/v1.2/olcumler/) altında duruyor.

Ham sonuçlar: [`egitim/v1.3/olcumler/`](egitim/v1.3/olcumler/) (1.2 ve 1.3, hatalı cümlelerle), [`egitim/v1.2/olcumler/`](egitim/v1.2/olcumler/). Önceki sürümler: KAMA 1.0 genel testte %82,9, zor testte %61,8.

### Hangi ekran kartı? (1.2 eğitimi)

Aynı veri, aynı ayarlar, aynı kod (`egit_ortak.py`, PyTorch 2.11 + CUDA 12.8):

| | RTX 3060 12 GB (masaüstü) | RTX 4060 Laptop 8 GB | Ekran kartı yok (i7-13620H) |
|---|---|---|---|
| Türkçe model, 3 tur (79.960 örnek) | **17,2 dk** | 19,8 dk | ≈ 13 saat (20 adımdan tahmin) |
| İngilizce model, 3 tur (83.923 örnek) | **13,1 dk** | 13,9 dk | — |
| Saniyede örnek (Türkçe) | **233** | 202 | 5,1 |
| En yüksek GPU belleği | 4,9 GB | 4,9 GB | — |
| Doğrulama makro-F1 (TR / EN) | 0,937 / 0,915 | 0,936 / 0,914 | — |

Masaüstü 3060, dizüstü 4060'tan %15 hızlı (dizüstü kartının güç/ısı sınırı ve dar bellek yolu). 8 GB yeterli. Kart kaliteyi değiştirmiyor: 3060'ta eğitilen model testlerde %96,5 / %90,2 / %93,0 / %92,6 aldı; yayına dört testin üçünde önde olan 4060 modeli alındı. Ekran kartı olmadan eğitim ~46 kat yavaş.

**Dürüstlük notları:**
- Test kümeleri küçüktür ve Origin Edge tarafından yazılmıştır; gerçek kullanımdaki oranlar farklı olabilir. Türkçe genel testteki 0,3 puanlık fark tek bir cümledir.
- 1.3'te hâlâ kaçan türler: bazı örtük tehditler ("Bu iş burada bitmedi, hesabını soracağım", "Akşam karanlıkta seni bekleyeceğiz") ve dolaylı kendine zarar. Küfür kelimesinden *bahseden* bazı cümleler ("Siktir kelimesini kullanan öğrenciye uyarı verildi") yanlış alarm alabiliyor.
- İngilizce zorbalık ve kendine zarar örneklerinin bir kısmı bizim yazdığımız kalıplardır; doğrulamadaki 1,00 F1 iyimserdir, gerçekçi ölçü İngilizce test kümesidir.
- Hakaret ile sert eleştiri arasındaki çizgi her zaman net değildir; kritik kararlarda insan denetimi önerilir. Çocuk riski sınıfı hâlâ kural tabanlıdır.

## API

```bash
curl -X POST https://ai.oedge.xyz/kontrol \
  -H 'Content-Type: application/json' \
  -H 'X-DEdge-Key: <anahtarınız>' \
  -d '{"text": "Bu film çok sıkıcıydı"}'
```

DEdge anahtarı ücretsizdir: [developer.oedge.xyz](https://developer.oedge.xyz). Önemli alanlar: `decision` (en öncelikli sınıf: COCUK_RISKI > TEHDIT > KENDINE_ZARAR > SIBER_ZORBALIK > NEFRET > KUFUR > HAKARET; zararlı değilse HAFIF_ARGO ya da TEMIZ), `etiketler` (eşiği geçen bütün sınıflar), `temiz`, `classes` (ölçekli skorlar, 0,5 = eşik), `sinirda` (eşiğe yakın sınıflar), `oranlar` / `zararli_oran` (zararlı metinlerde kelime payları), `overall_safety_score`, `destek`.

Diğer uç noktalar: `POST /kvkk` (kişisel veri maskeleme), `POST /phishing` (oltalama kalıpları). Python istemcisi: [`sdk/kama.py`](sdk/kama.py) (`DEDGE_KEY` ortam değişkenini okur).

## Depo yapısı

| Klasör | İçerik |
|---|---|
| `egitim/v1.3/` | KAMA 1.3: ek Türkçe örnekler (`sablon_13.py`), sızıntı temizliği ve birleştirme (`birlestir_13.py`), tam sistem ölçümü (`tam_olc.py`), tuzak kelime test kümesi, 1.2 / 1.3 ölçümleri |
| `egitim/v1.2/` | KAMA 1.2: ortak eğitim betiği (`egit_ortak.py`, `--dil tr|en`, donanım ölçümü), 1.2 şablonları (`sablon_12.py`), birleştirme (`birlestir_12.py`), İngilizce veri (`veri_hazirla_en.py`), İngilizce test kümesi, bütün ölçümler |
| `egitim/v3/` | KAMA 1.1 / 1.1.1 eğitimi: havuz (`havuz_hazirla.py`), şablon örnekler (`sablon.py`), yerel dil modeliyle etiketleme (`etiketle.py`, `hat2.sh`), birleştirme ve çoğaltma (`veri_birlestir.py`), çok etiketli eğitim (`egit.py`), ölçüm (`altin_degerlendir.py`) |
| `egitim/v3/test/` | Üç elle etiketli Türkçe test kümesi ve uçtan uca / canlı ölçüm betikleri |
| `egitim/v1.0/` | KAMA 1.0 (eski adıyla 2.2) eğitim kodu ve ölçümleri |
| `servis/` | Model servisi (FastAPI, `POST /tahmin`); çok etiketli ve eski 4 sınıflı modelleri okur |
| `katman/` | Kural katmanı ve karar mantığı (`kama_core.py`) |
| `sdk/` | Küçük Python istemcisi |

## Eğitim (1.3)

```bash
cd egitim/v1.3
# veri/ altına: egitim/v1.2 hattının ürettiği egitim_12.jsonl ve dogrulama_12.jsonl,
# egitim/v3/test/altin_test*.txt ve test/tuzak_temiz.txt
TEMEL_TR=<BERTurk-128k dizini> bash calistir.sh   # sablon_13 → birlestir_13 → eğitim (RTX 3060'ta 17,4 dk)
# Tam sistem ölçümü (model servisi çalışırken):
KAMA_MODEL_URL=http://127.0.0.1:9110 KAMA_SERVIS_ANAHTAR=... python tam_olc.py ../v3/test/altin_test_2.txt --hatalar
```

## Eğitim (1.2)

```bash
cd egitim/v1.2
# Türkçe: egitim/v3 hattının ürettiği egitim_v3.jsonl / dogrulama_v3.jsonl ile altin_test*.txt dosyalarını veri/ altına koyun
python sablon_12.py      # 1.2 ek örnekleri → veri/elle_12.jsonl
python birlestir_12.py   # test cümleleri çıkarılır → veri/egitim_12.jsonl, veri/dogrulama_12.jsonl
# İngilizce: google/civil_comments parquet dosyasını ham/data/ altına indirin
python veri_hazirla_en.py
TEMEL_TR=<BERTurk dizini> TEMEL_EN=<distilroberta-base dizini> KART=rtx3060 bash calistir.sh
# Ekran kartı olmadan hız ölçümü (tam eğitim yapmaz):
python egit_ortak.py --dil tr --temel <BERTurk dizini> --egitim veri/egitim_12.jsonl --dogrulama veri/dogrulama_12.jsonl --cikti model/cpu --cpu-adim 20
```

Her model dizinine `olcumler.json` (kart adı, süre, örnek/sn, en yüksek GPU belleği, ayarlar, tur geçmişi) ve `esikler.json` yazılır. Model ağırlıkları Hugging Face'te: [originedge/kama-1.2](https://huggingface.co/originedge/kama-1.2) (Türkçe kökte, İngilizce `en/` altında). Eğitim verisi depoda yer almaz.

## Eğitim (1.1.1)

```bash
cd egitim/v3
python havuz_hazirla.py        # veri/ham altındaki kaynaklardan özgün Türkçe havuz (çeviri Jigsaw atılır)
python sablon.py               # elle yazılmış şablon örnekler → veri/elle.jsonl
python veri_birlestir.py       # eğitim/doğrulama kümeleri (test cümleleri çıkarılır)
python egit.py --tur 3 --cikti model/kama-v3c
ALTIN=altin_test_2.txt python altin_degerlendir.py model/kama-v3c --hatalar
```

1.1.1 ağırlıkları: [originedge/kama-1.1.1](https://huggingface.co/originedge/kama-1.1.1).

## Veri kaynakları

- [Overfit-GM/turkish-toxic-language](https://huggingface.co/datasets/Overfit-GM/turkish-toxic-language) — Apache-2.0 (yalnız özgün Türkçe kaynaklar; çeviri Jigsaw kısmı kullanılmaz)
- [Toygar/turkish-offensive-language-detection](https://huggingface.co/datasets/Toygar/turkish-offensive-language-detection) — CC-BY-2.0
- [google/civil_comments](https://huggingface.co/datasets/google/civil_comments) — CC0 (İngilizce model)
- Origin Edge tarafından yazılmış şablon örnekler: tehdit, zorbalık, kendine zarar, kalıp yargı nefreti ve zor temiz örnekler (eleştiri, mecaz, olumlu kimlik cümleleri, küfürden bahsetmek)

## Lisans

MIT — bkz. [LICENSE](LICENSE). Temel model ve veri kümeleri kendi lisanslarına tabidir.
