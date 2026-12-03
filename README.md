# KAMA AI — Kötü Amaçlı Metinleri Ayıklama

Türkçe metinlerde küfür, hakaret, nefret söylemi, tehdit, siber zorbalık ve kendine zarar ifadelerini tespit eden içerik denetim sistemi. Origin Edge tarafından geliştirilir; [ai.oedge.xyz](https://ai.oedge.xyz) üzerinden API olarak çalışır ve aLfabe Mail (çocuklar için e-posta) ile EdgeMail'de kullanılır.

> **Sürüm 1.1.1.** Sürüm adları sıfırlandı: bu depodaki eski "2.2" (BERTurk, 4 sınıf + kural katmanı) artık **KAMA 1.0** olarak anılır. **1.1** sıfırdan yeniden eğitildi: çeviri veri atıldı, çok etiketli 6 sınıflı tek bir sinir ağına geçildi. **1.1.1**, 1.1'in ölçülen zayıflıklarını (örtük tehdit, olumlu kimlik cümleleri, küfürden bahsetmek, üçüncü kişiye zorbalık, dolaylı kendine zarar) düzeltir.

## Nasıl çalışır

1. **Sinir ağı** — [BERTurk](https://huggingface.co/dbmdz/bert-base-turkish-128k-uncased) (dbmdz/bert-base-turkish-128k-uncased, MIT) üzerine ince ayar yapılmış **çok etiketli** sınıflandırıcı: `KUFUR`, `HAKARET`, `NEFRET`, `TEHDIT`, `SIBER_ZORBALIK`, `KENDINE_ZARAR`. Bir metin birden çok sınıfa girebilir ("Orospu çocuğu seni öldüreceğim" → küfür + hakaret + tehdit). Her etiketin kendi karar eşiği vardır (`esikler.json`); servis skorları eşik 0,5'e denk gelecek biçimde ölçekler. CPU'da int8 dinamik nicemleme ile çalışır.
2. **Yardımcı kural katmanı** — leetspeak, noktalama/yıldızla gizleme ve benzer harf hilelerini çözer; çocuk istismarı riskini kalıplarla yakalar; kendine zarar için ek bir güvenlik ağı tutar. Tehdit/zorbalık kalıpları yalnız model de olasılık görüyorsa (ya da metin birine yöneltilmiş ve model metni zararlı buluyorsa) sayılır.

Metnin bütünü, her cümlesi ve gizlenmiş yazımın çözülmüş hâli ayrı ayrı sınıflanır; her sınıfta en riskli parça esas alınır. Kendine zarar ifadelerinde içerik engellenmez; yanıtta destek bilgisi (`destek`) döner.

## Ölçümler

İki test kümesi, ikisi de Origin Edge tarafından elle etiketlendi ve **eğitimde hiç kullanılmadı** ([`egitim/v3/test/`](egitim/v3/test/)). Ölçüm, canlıdaki düzenle (sinir ağı + kural katmanı) yapıldı.

- **Test 1** (315 cümle): okul ve çocuk dili, sert eleştiri, kimlikten olumlu bahseden cümleler, mecazlar, sansürlü yazımlar.
- **Zor test** (102 cümle): 1.1'in zayıflıkları görüldükten **sonra**, 1.1.1'in eğitim örneklerinden **önce** yazıldı.

| | KAMA 1.0 | KAMA 1.1 | **KAMA 1.1.1** |
|---|---|---|---|
| Test 1 · doğru karar (zararlı mı?) | %82,9 | %95,9 | **%97,1** |
| Test 1 · temize yanlış alarm | 10 / 135 | 5 / 135 | **5 / 135** |
| Test 1 · kaçırılan zararlı | 44 / 180 | 8 / 180 | **4 / 180** |
| Zor test · doğru karar | %61,8 | %70,6 | **%88,2** |
| Zor test · temize yanlış alarm | 4 / 48 | 7 / 48 | **4 / 48** |
| Zor test · kaçırılan zararlı | 35 / 54 | 23 / 54 | **8 / 54** |

Sınıf bazında F1 (1 = kusursuz):

| Sınıf | 1.0 · test 1 | 1.1.1 · test 1 | 1.0 · zor | 1.1 · zor | 1.1.1 · zor |
|---|---|---|---|---|---|
| Küfür | 0,93 | **0,90** | 0,86 | 0,86 | **0,86** |
| Hakaret | 0,61 | **0,89** | 0,67 | 0,75 | **0,88** |
| Nefret | 0,90 | **0,94** | 0,67 | 0,84 | **1,00** |
| Tehdit | 0,24 | **0,86** | 0,12 | 0,56 | **0,83** |
| Siber zorbalık | 0,14 | **0,94** | 0,00 | 0,71 | **0,84** |
| Kendine zarar | 0,42 | **0,97** | 0,00 | 0,40 | **0,88** |

**Dürüstlük notları:**
- Test kümeleri küçüktür ve eğitim şablonlarını yazan ekip tarafından yazılmıştır; birebir aynı cümleler eğitimden çıkarılsa da üslup benzerliği sayıları iyimser yapabilir. Test 1'deki bazı kalıplar 1.1 eğitim şablonlarına çok benzediği için Test 1 sayıları özellikle iyimserdir; **zor test daha gerçekçi bir ölçüdür**.
- 1.0'ın zor test sayıları canlıda değil, aynı kodla yerelde ölçüldü (1.0 artık yayında değil).
- Bilinen zayıflıklar: argosuz, çok üstü kapalı tehditler ("Arabanın frenleri bir gün tutmayabilir"); bağlamı belirsiz cümleler ("Okul çıkışı seni bekliyorum" hem buluşma hem tehdit olabilir); küfrün film adı gibi tarafsız bağlamda geçmesi.
- Hakaret ile sert eleştiri arasındaki çizgi her zaman net değildir; kritik kararlarda insan denetimi önerilir. Yalnızca Türkçe için eğitilmiştir.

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
| `egitim/v3/` | KAMA 1.1 / 1.1.1 eğitimi: havuz (`havuz_hazirla.py`), şablon örnekler (`sablon.py`), yerel dil modeliyle etiketleme (`etiketle.py`, `hat2.sh`), birleştirme ve çoğaltma (`veri_birlestir.py`), çok etiketli eğitim (`egit.py`), ölçüm (`altin_degerlendir.py`) |
| `egitim/v3/test/` | İki elle etiketli test kümesi ve uçtan uca / canlı ölçüm betikleri |
| `egitim/v1.0/` | KAMA 1.0 (eski adıyla 2.2) eğitim kodu ve ölçümleri |
| `servis/` | Model servisi (FastAPI, `POST /tahmin`); çok etiketli ve eski 4 sınıflı modelleri okur |
| `katman/` | Kural katmanı ve karar mantığı (`kama_core.py`) |
| `sdk/` | Küçük Python istemcisi |

## Eğitim (1.1.1)

```bash
cd egitim/v3
python havuz_hazirla.py        # veri/ham altındaki kaynaklardan özgün Türkçe havuz (çeviri Jigsaw atılır)
python sablon.py               # elle yazılmış şablon örnekler → veri/elle.jsonl
python veri_birlestir.py       # eğitim/doğrulama kümeleri (test cümleleri çıkarılır)
python egit.py --tur 3 --cikti model/kama-v3c
ALTIN=altin_test_2.txt python altin_degerlendir.py model/kama-v3c --hatalar
```

8 GB VRAM'li bir GPU (RTX 4060 Laptop) ile 3 tur ~25 dakika sürer. İsteğe bağlı yerel dil modeli etiketlemesi (`hat2.sh`, Ollama + qwen3:8b) veriyi dışarı göndermez; 16 GB RAM'li bir dizüstünde belleği zorladığı için 1.1.1 eğitiminde kullanılmadı.

Model ağırlıkları (~700 MB) bu depoda değil, Hugging Face'te: [originedge/kama-1.1.1](https://huggingface.co/originedge/kama-1.1.1). Eğitim verisi depoda yer almaz.

## Veri kaynakları

- [Overfit-GM/turkish-toxic-language](https://huggingface.co/datasets/Overfit-GM/turkish-toxic-language) — Apache-2.0 (yalnız özgün Türkçe kaynaklar; çeviri Jigsaw kısmı kullanılmaz)
- [Toygar/turkish-offensive-language-detection](https://huggingface.co/datasets/Toygar/turkish-offensive-language-detection) — CC-BY-2.0
- Origin Edge tarafından yazılmış şablon örnekler: tehdit, zorbalık, kendine zarar, kalıp yargı nefreti ve zor temiz örnekler (eleştiri, mecaz, olumlu kimlik cümleleri, küfürden bahsetmek)

## Lisans

MIT — bkz. [LICENSE](LICENSE). Temel model ve veri kümeleri kendi lisanslarına tabidir.
