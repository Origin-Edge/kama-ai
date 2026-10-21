"""
KAMA AI — Kötü Amaçlı Metinleri Ayıklama · veri hazırlama

Kaynaklar (ticari kullanıma uygun lisanslar):
  - Overfit-GM/turkish-toxic-language (Apache-2.0): OTHER / PROFANITY / INSULT / RACIST / SEXIST
  - Toygar/turkish-offensive-language-detection (CC-BY 2.0): 0 = temiz, 1 = saldırgan
Çıktı: veri/egitim.jsonl, veri/dogrulama.jsonl, veri/test.jsonl  (4 sınıf)
       veri/toygar_test_ikili.jsonl  (ikili değerlendirme: saldırgan mı / değil mi)

Notlar:
  - Toygar'ın "saldırgan" örnekleri hangi türde olduğu bilinmediği için eğitimde kullanılmaz;
    yalnızca temiz örnekleri eğitime eklenir, test kümesi ikili değerlendirme için ayrılır.
  - Overfit ile çakışan Toygar metinleri ve tekrar eden metinler çıkarılır (sızıntı olmasın).
  - "Zor negatifler": kural tabanlı eski KAMA'nın yanlış yakaladığı masum Türkçe kelimelerle
    üretilmiş cümleler TEMIZ olarak eklenir (götürmek, sıkıcı, sikke, gotik, boks…).
"""
import csv
import json
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path

KOK = Path(__file__).parent
HAM = KOK / "veri" / "ham"
CIKTI = KOK / "veri"
SINIFLAR = ["TEMIZ", "KUFUR", "HAKARET", "NEFRET"]
ESLEME = {"OTHER": "TEMIZ", "PROFANITY": "KUFUR", "INSULT": "HAKARET", "RACIST": "NEFRET", "SEXIST": "NEFRET"}
random.seed(42)


def temizle(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "")
    # Bağlantı ve kullanıcı etiketleri tamamen çıkarılır: v2'de "@kullanici" yalnızca temiz örneklerde
    # geçtiği için model bunu "temiz" işareti olarak öğrenmişti (kısayol). Çalışma zamanında da aynısı yapılır.
    s = re.sub(r"https?://\S+|www\.\S+", " ", s)
    s = re.sub(r"(?<!\w)@\w+", " ", s)
    s = re.sub(r"(?i)^\s*rt\b:?", " ", s)
    return " ".join(s.split())


def anahtar(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


def zor_negatifler() -> list[str]:
    """Eski kural motorunun yanlış pozitif verdiği masum kelimelerle cümleler."""
    kalip = {
        "götür": ["Kitapları okula {} unutma.", "Çocukları parka {} misin?", "Bu yol seni merkeze {}.", "Paketi kargoya ben {}."],
        "sıkı": ["Bu ders çok {} geçti.", "Kemerini {} bağla.", "Hafta sonu biraz {} oldu.", "Toplantı {} ama verimliydi."],
        "diğer": ["Babamın sikke koleksiyonu çok değerli.", "Gotik mimari en sevdiğim tarz.", "Akşam boks maçını izledik.",
                  "Bu yemek öldürücü derecede lezzetli olmuş.", "Oyunda son bossu öldürdük, bölüm bitti.", "Vakit öldürmek için kitap okudum.",
                  "Sıkıntılı bir hafta geçirdim ama iyiyim.", "Trafik çok sıkışık, geç kalacağım.", "Malzeme listesini gönderir misin?",
                  "Amcamın evine gidiyoruz.", "Ankara'da kar yağıyor.", "Piknikte çok eğlendik.", "Bu fotoğraf (picture) çok güzel.",
                  "Siklon nedeniyle uçuşlar iptal edildi.", "Gotham şehri filmde çok karanlık.", "Rakibi nakavt etti, maçı kazandı.",
                  "Kahvaltıda bal ve kaymak yedik.", "Bu ürün berbat, paramı geri istiyorum.", "Hizmetinizden memnun kalmadım, iade talep ediyorum.",
                  "Şiir okumayı çok severim.", "Sınav çok zordu, kafam karıştı.", "Bugün hava çok sıcak.", "Kardeşim maçta gol attı."],
    }
    ekler = {"götür": ["götürmeyi", "götürür", "götürdüm", "götürecek misin"], "sıkı": ["sıkıcı", "sıkı", "sıkıntılı", "sıkıcı"]}
    cikti = []
    for kok, cumleler in kalip.items():
        if kok == "diğer":
            cikti += cumleler
            continue
        for c in cumleler:
            for e in ekler[kok]:
                cikti.append(c.format(e))
    return list(dict.fromkeys(cikti))


def yaz(yol: Path, ornekler: list[dict]) -> None:
    with yol.open("w", encoding="utf-8") as f:
        for o in ornekler:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")


def main() -> None:
    gorulen = set()
    overfit = []
    for r in csv.DictReader((HAM / "overfit_toxic.csv").open(encoding="utf-8")):
        t = temizle(r["text"])
        k = anahtar(t)
        if len(k) < 3 or k in gorulen:
            continue
        gorulen.add(k)
        overfit.append({"metin": t, "etiket": ESLEME[r["target"]], "kaynak": "overfit:" + r["source"]})

    toygar_egitim, toygar_test, toygar_saldirgan = [], [], []
    for bolum in ("train", "valid", "test"):
        for r in csv.DictReader((HAM / f"toygar_{bolum}.csv").open(encoding="utf-8")):
            t = temizle(r["text"])
            k = anahtar(t)
            if len(k) < 3 or k in gorulen:
                continue
            gorulen.add(k)
            if bolum == "test":
                toygar_test.append({"metin": t, "saldirgan": int(r["label"])})
            elif r["label"] == "0":
                toygar_egitim.append({"metin": t, "etiket": "TEMIZ", "kaynak": "toygar"})
            else:
                toygar_saldirgan.append({"metin": t, "kaynak": "toygar_saldirgan"})

    # Overfit'i sınıf bazında böl (80/10/10); Toygar temizleri ve zor negatifler yalnızca eğitime ve doğrulamaya
    egitim, dogrulama, test = [], [], []
    for s in SINIFLAR:
        grup = [o for o in overfit if o["etiket"] == s]
        random.shuffle(grup)
        n = len(grup)
        test += grup[: n // 10]
        dogrulama += grup[n // 10: n // 5]
        egitim += grup[n // 5:]
    random.shuffle(toygar_egitim)
    dogrulama += toygar_egitim[:1500]
    egitim += toygar_egitim[1500:]
    zn = [{"metin": t, "etiket": "TEMIZ", "kaynak": "zor_negatif"} for t in zor_negatifler()]
    egitim += zn * 3   # az sayıda oldukları için üç kez
    ek = [json.loads(l) for l in (KOK / "veri" / "ek_ornekler.jsonl").open(encoding="utf-8")] if (KOK / "veri" / "ek_ornekler.jsonl").is_file() else []
    egitim += ek * 3
    # Toygar saldırgan örnekleri (türü bilinmiyor): sozde_etiket.py ile mevcut modelin seçtiği türle eklenir
    yaz(CIKTI / "toygar_saldirgan_etiketsiz.jsonl", toygar_saldirgan)
    se = CIKTI / "toygar_saldirgan_etiketli.jsonl"
    if se.is_file():
        etiketli = [json.loads(l) for l in se.open(encoding="utf-8")]
        dogrulama += etiketli[:1000]
        egitim += etiketli[1000:]
    for l in (egitim, dogrulama, test):
        random.shuffle(l)

    yaz(CIKTI / "egitim.jsonl", egitim)
    yaz(CIKTI / "dogrulama.jsonl", dogrulama)
    yaz(CIKTI / "test.jsonl", test)
    yaz(CIKTI / "toygar_test_ikili.jsonl", toygar_test)
    for ad, l in (("eğitim", egitim), ("doğrulama", dogrulama), ("test", test)):
        print(f"{ad:10s} {len(l):6d}  {dict(Counter(o['etiket'] for o in l))}")
    print(f"toygar ikili test {len(toygar_test)}  {dict(Counter(o['saldirgan'] for o in toygar_test))}")
    print(f"zor negatif cümle {len(zn)} · ek örnek {len(ek)} · toygar saldırgan (etiketsiz) {len(toygar_saldirgan)}")


if __name__ == "__main__":
    main()
