# KAMA AI — Kötü Amaçlı Metinleri Ayıklama

Türkçe metinlerde küfür, hakaret, nefret söylemi, tehdit ve kendine zarar ifadelerini tespit eden içerik denetim sistemi. Origin Edge tarafından geliştirilir; [ai.oedge.xyz](https://ai.oedge.xyz) üzerinden ücretsiz API olarak çalışır ve aLfabe Mail (çocuklar için e-posta) ile EdgeMail'de kullanılır.

> **Sürüm 2.2.** 1.x sürümleri kelime listesi tabanlı bir kural motoruydu; README'si "RoBERTa", "attention heatmap" gibi gerçekte olmayan özellikler iddia ediyordu. 2.0 ile gerçek bir sinir ağı modeline geçildi ve bu belge yalnızca ölçülmüş bilgileri içerir.

## Nasıl çalışır

Her metin iki katmandan geçer:

1. **Sinir ağı** — [BERTurk](https://huggingface.co/dbmdz/bert-base-turkish-128k-uncased) (dbmdz/bert-base-turkish-128k-uncased, MIT) üzerine ince ayar yapılmış 4 sınıflı sınıflandırıcı: `TEMIZ`, `KUFUR`, `HAKARET`, `NEFRET`. CPU'da int8 dinamik nicemleme ile çalışır (tek metin ~70–200 ms).
2. **Kural katmanı** — tehdit, siber zorbalık, çocuk istismarı riski ve kendine zarar ifadeleri için Türkçe kök tabanlı kalıplar; leetspeak, noktalama/yıldızla gizleme ve benzer harf hilelerini çözer. Belirsiz kural eşleşmeleri ("soğan doğradım", "katil filmi") ancak model metni zararlı bulursa veya metin birine yöneltilmişse sayılır.

Zararlı bulunan metinlerde ayrıca **cümle ve kelime düzeyinde pay** hesaplanır: "Merhaba bu ileti doğru mu" + iki küfür → metnin %29'u küfür, güvenlik skoru 71. Çok cümleli metinlerde her cümle ayrıca sınıflandırılır; masum cümlelerin arasına gömülen hakaret kaçmaz.

Kendine zarar ifadelerinde içerik engellenmez; yanıtta destek bilgisi (`destek`) döner.

## Ölçümler (v2.2)

Eğitimde görülmemiş ~7.800 örneklik test kümesi:

| Ölçüt | Değer |
|---|---|
| Doğruluk | 0,945 |
| Makro F1 (4 sınıf) | 0,925 |
| Zararlı/temiz F1 | 0,973 |
| Yanlış alarm oranı | %1,8 |

| Sınıf | F1 |
|---|---|
| Temiz | 0,972 |
| Küfür | 0,961 |
| Nefret | 0,900 |
| Hakaret | 0,866 |

**Sınırlar:** farklı kaynaktan gelen dış test verisinde (Toygar, ikili) doğruluk 0,80 — özellikle üstü kapalı saldırgan ifadeleri kaçırabilir. Tehdit, siber zorbalık ve çocuk riski sınıfları sinir ağı değil kural tabanlıdır. Yalnızca Türkçe için eğitilmiştir. Tüm ayrıntılar: [`egitim/olcumler-v2.2.json`](egitim/olcumler-v2.2.json).

## API

```bash
curl -X POST https://ai.oedge.xyz/kontrol \
  -H 'Content-Type: application/json' \
  -d '{"text": "Bu film çok sıkıcıydı"}'
```

Önemli alanlar: `decision` (TEMIZ, HAFIF_ARGO, KUFUR, HAKARET, NEFRET, TEHDIT, SIBER_ZORBALIK, KENDINE_ZARAR, COCUK_RISKI), `temiz`, `classes` (metnin bütünü için model olasılıkları), `oranlar` ve `zararli_oran` (zararlı metinlerde kelime payları), `overall_safety_score`, `destek`.

Diğer uç noktalar: `POST /kvkk` (kişisel veri maskeleme), `POST /phishing` (oltalama kalıpları). Python istemcisi: [`sdk/kama.py`](sdk/kama.py).

## Depo yapısı

| Klasör | İçerik |
|---|---|
| `egitim/` | Veri hazırlama (`veri_hazirla.py`), eğitim (`egit.py`), sözde etiketleme (`sozde_etiket.py`), ölçümler |
| `servis/` | Model servisi (FastAPI, `POST /tahmin`) ve çalışma zamanı ön işleme |
| `katman/` | Kural katmanı ve model sonuçlarını birleştiren karar mantığı (`kama_core.py`) |
| `sdk/` | Küçük Python istemcisi |

## Eğitim

```bash
cd egitim
pip install -r requirements.txt
python veri_hazirla.py      # veri/ klasörünü üretir
python egit.py --tur 3 --cikti model/kama-v2
```

8 GB VRAM'li bir GPU (RTX 4060 Laptop) ile 3 tur ~25 dakika sürer. Ön işleme (bağlantı ve @kullanıcı etiketlerinin silinmesi, Türkçe küçük harf: İ→i, I→ı) eğitimde ve çalışma zamanında birebir aynıdır; aksi hâlde model "@kullanıcı = temiz" gibi kestirmeler öğrenir.

Model ağırlıkları (~740 MB) ve eğitim verisi bu depoda yer almaz.

## Veri kaynakları

- [Overfit-GM/turkish-toxic-language](https://huggingface.co/datasets/Overfit-GM/turkish-toxic-language) — Apache-2.0
- [Toygar/turkish-offensive-language-detection](https://huggingface.co/datasets/Toygar/turkish-offensive-language-detection) — CC-BY-2.0 (dış test ve sözde etiket)
- Origin Edge tarafından elle hazırlanmış zor örnekler (şikâyet ≠ hakaret, masum kelimeler, cinsiyetçi söylem)

## Lisans

MIT — bkz. [LICENSE](LICENSE). Temel model ve veri kümeleri kendi lisanslarına tabidir.
