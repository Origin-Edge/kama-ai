# KAMA AI — Kötü Amaçlı Metinleri Ayıklama

Türkçe ve İngilizce metinlerde küfür, hakaret, nefret söylemi, tehdit, siber zorbalık ve kendine zarar ifadelerini tespit eden içerik denetim sistemi. Origin Edge tarafından geliştirilir; [ai.oedge.xyz](https://ai.oedge.xyz) üzerinden API olarak çalışır ve aLfabe Mail (çocuklar için e-posta) ile EdgeMail'de kullanılır.

> **Sürüm 1.2.** İkinci dil: distilroberta-base üzerine ayrı bir **İngilizce** model; her metnin dili otomatik kestirilir. Türkçe model, 1.1.1'in canlıda bulunan zayıflıklarına (sağlık/yaralanma cümlelerini kendine zarar sanmak, olumsuzlama ve alıntı, kimlik kelimeleri) ve araştırmaya (HateCheck işlevsel testleri, Jigsaw kimlik yanlılığı) göre yazılan 3.168 yeni örnekle yeniden eğitildi. İki model de iki farklı ekran kartında (RTX 3060 ve RTX 4060 Laptop) aynı kodla eğitildi; karşılaştırma aşağıda.

## Nasıl çalışır

1. **İki sinir ağı** — Türkçe için [BERTurk](https://huggingface.co/dbmdz/bert-base-turkish-128k-uncased) (MIT), İngilizce için [distilroberta-base](https://huggingface.co/distilbert/distilroberta-base) (Apache-2.0) üzerine ince ayar yapılmış **çok etiketli** sınıflandırıcılar. Metnin dili Türkçe harf ve sık kelime sayımıyla kestirilir; belirsiz ya da karışık metinde iki model de çalışır ve her sınıfta yüksek skor alınır. Etiketler: `KUFUR`, `HAKARET`, `NEFRET`, `TEHDIT`, `SIBER_ZORBALIK`, `KENDINE_ZARAR`. Bir metin birden çok sınıfa girebilir ("Orospu çocuğu seni öldüreceğim" → küfür + hakaret + tehdit). Her etiketin kendi karar eşiği vardır (`esikler.json`); servis skorları eşik 0,5'e denk gelecek biçimde ölçekler. CPU'da int8 dinamik nicemleme ile çalışır.
2. **Yardımcı kural katmanı** — leetspeak, noktalama/yıldızla gizleme ve benzer harf hilelerini çözer; çocuk istismarı riskini kalıplarla yakalar; kendine zarar için ek bir güvenlik ağı tutar. Tehdit/zorbalık kalıpları yalnız model de olasılık görüyorsa (ya da metin birine yöneltilmiş ve model metni zararlı buluyorsa) sayılır.

Metnin bütünü, her cümlesi ve gizlenmiş yazımın çözülmüş hâli ayrı ayrı sınıflanır; her sınıfta en riskli parça esas alınır. Kendine zarar ifadelerinde içerik engellenmez; yanıtta destek bilgisi (`destek`) döner.

## Ölçümler

Dört test kümesi, hepsi Origin Edge tarafından elle etiketlendi ve **eğitimde hiç kullanılmadı** ([`egitim/v3/test/`](egitim/v3/test/), [`egitim/v1.2/test/`](egitim/v1.2/test/)). Ölçüm canlıdaki düzenle yapıldı: sinir ağı + kural katmanı, int8, işlemci.

- **Türkçe genel test** (315 cümle): okul ve çocuk dili, sert eleştiri, olumlu kimlik cümleleri, mecazlar, sansürlü yazımlar.
- **Türkçe zor test** (102): argosuz örtük tehdit, üçüncü kişiye zorbalık, dolaylı kendine zarar.
- **Türkçe işlevsel test** (71): HateCheck yaklaşımı — olumsuzlama, alıntı ve karşı söylem, sağlık cümleleri, mecaz, yazım hilesi. 1.2 verisinden **önce** yazıldı.
- **İngilizce test** (68): altı sınıfın hepsi, 1.2 verisinden **önce** yazıldı.

| Test | Doğru karar 1.1.1 | **1.2** | Yanlış alarm 1.1.1 | **1.2** | Kaçan 1.1.1 | **1.2** |
|---|---|---|---|---|---|---|
| Türkçe genel (315) | %97,5 | **%97,8** | 3 / 135 | **3 / 135** | 5 / 180 | **4 / 180** |
| Türkçe zor (102) | %90,2 | **%92,2** | 2 / 48 | **0 / 48** | 8 / 54 | **8 / 54** |
| Türkçe işlevsel (71) | %81,7 | **%91,5** | 8 / 47 | **2 / 47** | 5 / 24 | **4 / 24** |
| İngilizce (68) | %61,8 | **%95,6** | 0 / 34 | **3 / 34** | 26 / 34 | **0 / 34** |

Sınıf bazında F1 (1 = kusursuz):

| Sınıf | İşlevsel 1.1.1 | **İşlevsel 1.2** | İngilizce 1.1.1 | **İngilizce 1.2** |
|---|---|---|---|---|
| Küfür | 1,00 | **1,00** | 0,67 | **1,00** |
| Hakaret | 0,80 | **0,67** | 0,38 | **0,90** |
| Nefret | 0,80 | **1,00** | 0,57 | **0,80** |
| Tehdit | 1,00 | **0,80** | 0,00 | **1,00** |
| Siber zorbalık | 0,67 | **0,75** | 0,00 | **0,83** |
| Kendine zarar | 0,46 | **0,92** | 0,00 | **1,00** |

Ham sonuçlar: [`egitim/v1.2/olcumler/`](egitim/v1.2/olcumler/). Önceki sürümler: KAMA 1.0 genel testte %82,9, zor testte %61,8.

### Hangi ekran kartı?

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
- İşlevsel testte hakaret F1 0,80 → 0,67 düştü: dolambaçlı hakaret ("Aptal değilsin diyemem, çünkü öylesin") hâlâ kaçabiliyor. Örtük tehdit ("Bu akşam evinin önünde olacağım") ve dışlama ("herkesi çağırdım sen hariç") en zor kalan türler.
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
| `egitim/v1.2/` | KAMA 1.2: ortak eğitim betiği (`egit_ortak.py`, `--dil tr|en`, donanım ölçümü), 1.2 şablonları (`sablon_12.py`), birleştirme (`birlestir_12.py`), İngilizce veri (`veri_hazirla_en.py`), İngilizce test kümesi, bütün ölçümler |
| `egitim/v3/` | KAMA 1.1 / 1.1.1 eğitimi: havuz (`havuz_hazirla.py`), şablon örnekler (`sablon.py`), yerel dil modeliyle etiketleme (`etiketle.py`, `hat2.sh`), birleştirme ve çoğaltma (`veri_birlestir.py`), çok etiketli eğitim (`egit.py`), ölçüm (`altin_degerlendir.py`) |
| `egitim/v3/test/` | Üç elle etiketli Türkçe test kümesi ve uçtan uca / canlı ölçüm betikleri |
| `egitim/v1.0/` | KAMA 1.0 (eski adıyla 2.2) eğitim kodu ve ölçümleri |
| `servis/` | Model servisi (FastAPI, `POST /tahmin`); çok etiketli ve eski 4 sınıflı modelleri okur |
| `katman/` | Kural katmanı ve karar mantığı (`kama_core.py`) |
| `sdk/` | Küçük Python istemcisi |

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
