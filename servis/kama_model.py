# -*- coding: utf-8 -*-
"""
KAMA AI — Kötü Amaçlı Metinleri Ayıklama · sinir ağı modeli (çalışma zamanı)

KAMA 1.2: iki dil, iki model, aynı 6 etiket (çok etiketli, sigmoid; her etiketin eşiği esikler.json'da):
  KUFUR, HAKARET, NEFRET, TEHDIT, SIBER_ZORBALIK, KENDINE_ZARAR
  - Türkçe:   BERTurk (dbmdz/bert-base-turkish-128k-uncased) üzerine ince ayar  → KAMA_MODEL_DIZIN
  - İngilizce: distilroberta-base üzerine ince ayar                              → KAMA_MODEL_DIZIN_EN (yoksa KAMA_MODEL_DIZIN/en)
Her metnin dili kestirilir (Türkçe harf / sık kelime sayımı). Belirsiz ya da karışık metinde iki model de çalışır,
her etikette yüksek olan skor alınır. İngilizce model yoksa her şey Türkçe modele gider (1.1 davranışı).
Döndürülen skorlar eşiğe göre ölçeklenir: her etikette 0,5 = karar eşiği. TEMIZ = 1 - en yüksek zararlı skor.
CPU'da çalışır; doğrusal katmanlar int8'e nicemlenir (dinamik quantization) ve toplu tahmin yapılır.
Model yüklenemezse None döner; kama_core kural katmanıyla çalışmaya devam eder. Eğitim kodu: kama-ai/egit_ortak.py.
"""
import json
import os
import re
import threading
import unicodedata
from pathlib import Path

MODEL_DIZIN = Path(os.environ.get("KAMA_MODEL_DIZIN", Path(__file__).parent / "kama_model_dosyalari"))
MODEL_DIZIN_EN = Path(os.environ.get("KAMA_MODEL_DIZIN_EN", MODEL_DIZIN / "en"))
CEKIRDEK = int(os.environ.get("KAMA_CEKIRDEK", "2"))
UZUNLUK = 128
AD = {"K": "KUFUR", "H": "HAKARET", "N": "NEFRET", "T": "TEHDIT", "Z": "SIBER_ZORBALIK", "KZ": "KENDINE_ZARAR"}

_kilit = threading.Lock()
_modeller: dict = {}          # "tr" / "en" → {"model", "tok", "siniflar", "esikler", "coklu", "olcumler"}
_durum = {"yuklendi": False, "hata": None, "en_hata": None}

TR_HARF = set("çğıöşüÇĞİÖŞÜ")
TR_SOZ = set("ve bu bir ben sen biz siz o çok ne de da mi mı mu mü ya lan için gibi ama değil var yok şu beni seni bana sana onu ona "
             "olsun git gel yap et dedi diye kadar daha hiç her şey neden niye nasıl hadi oğlum kızım abi abla kanka yarın bugün "
             "okul ödev öğretmen annem babam ki ile hem".split())
EN_SOZ = set("the you your you're youre are is am was i i'm im me my to and a an of in it that this what why so just go get will "
             "u ur don't dont nobody everyone can be not with for at on no yes do does did have has like hate kill die stupid "
             "fuck fucking shit bitch idiot loser ugly fat all they them he she we our us people who would should".split())


def dil(s: str) -> str:
    """'tr', 'en' ya da 'ikisi' (belirsiz/karışık)."""
    if any(c in TR_HARF for c in s):
        return "tr"
    k = re.findall(r"[a-zA-Z']+", s.lower())
    tr = sum(1 for w in k if w in TR_SOZ)
    en = sum(1 for w in k if w in EN_SOZ)
    if en and not tr:
        return "en"
    if tr and not en:
        return "tr"
    return "ikisi"


def hazirla(s: str, d: str = "tr") -> str:
    """Eğitimdekiyle aynı ön işleme: bağlantılar ve @kullanıcı etiketleri çıkarılır;
    Türkçe modele giden metin Türkçe küçük harfe çevrilir (İ→i, I→ı), İngilizce olduğu gibi kalır."""
    s = unicodedata.normalize("NFC", s or "")
    s = re.sub(r"https?://\S+|www\.\S+", " ", s)
    s = re.sub(r"(?<!\w)@\w+", " ", s)
    s = re.sub(r"(?i)^\s*rt\b:?", " ", s)
    s = " ".join(s.split())
    return s.replace("İ", "i").replace("I", "ı").lower() if d == "tr" else s


def _model_yukle(dizin: Path) -> dict:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(dizin)
    model = AutoModelForSequenceClassification.from_pretrained(dizin)
    model.eval()
    model = torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)
    coklu = model.config.problem_type == "multi_label_classification"
    ham = [model.config.id2label[i] for i in range(model.config.num_labels)]
    m = {"model": model, "tok": tok, "coklu": coklu, "esikler": None, "siniflar": ham}
    if coklu:
        es = json.loads((dizin / "esikler.json").read_text())
        m["esikler"] = [float(es.get(e, 0.5)) for e in ham]
        m["siniflar"] = [AD.get(e, e) for e in ham]
    olc = dizin / "olcumler.json"
    m["olcumler"] = json.loads(olc.read_text()) if olc.is_file() else None
    return m


def _yukle():
    if _durum["yuklendi"] or _durum["hata"]:
        return
    with _kilit:
        if _durum["yuklendi"] or _durum["hata"]:
            return
        try:
            import torch
            torch.set_num_threads(CEKIRDEK)
            _modeller["tr"] = _model_yukle(MODEL_DIZIN)
        except Exception as e:  # noqa: BLE001
            _durum["hata"] = repr(e)
            print(f"[kama_model] model yüklenemedi, kural katmanı kullanılacak: {e!r}", flush=True)
            return
        if (MODEL_DIZIN_EN / "config.json").is_file():
            try:
                _modeller["en"] = _model_yukle(MODEL_DIZIN_EN)
            except Exception as e:  # noqa: BLE001
                _durum["en_hata"] = repr(e)
                print(f"[kama_model] İngilizce model yüklenemedi, yalnız Türkçe: {e!r}", flush=True)
        _durum["yuklendi"] = True


def hazir() -> bool:
    _yukle()
    return "tr" in _modeller


def bilgi() -> dict:
    _yukle()
    tr = _modeller.get("tr", {})
    return {"yuklu": "tr" in _modeller, "hata": _durum["hata"], "siniflar": tr.get("siniflar"), "olcumler": tr.get("olcumler"),
            "coklu_etiket": tr.get("coklu", False), "ham_esikler": tr.get("esikler"),
            "diller": sorted(_modeller), "ingilizce_olcumler": _modeller.get("en", {}).get("olcumler"), "ingilizce_hata": _durum["en_hata"]}


def _olcekle(p: float, e: float) -> float:
    """Ham olasılığı, etiketin eşiği 0,5'e denk gelecek biçimde ölçekler (parçalı doğrusal)."""
    return 0.5 * p / e if p < e else 0.5 + 0.5 * (p - e) / max(1e-6, 1 - e)


def _calistir(m: dict, metinler: list[str], d: str) -> list[dict]:
    import torch
    tok, model, siniflar = m["tok"], m["model"], m["siniflar"]
    sonuc = []
    with torch.inference_mode():
        for i in range(0, len(metinler), 32):
            parca = [hazirla(x, d) for x in metinler[i:i + 32]]
            k = tok(parca, truncation=True, max_length=UZUNLUK, padding=True, return_tensors="pt")
            lg = model(**k).logits
            if m["coklu"]:
                for satir in torch.sigmoid(lg).tolist():
                    sonuc.append({s: round(_olcekle(p, e), 4) for s, p, e in zip(siniflar, satir, m["esikler"])})
            else:
                sonuc += [{s: round(p, 4) for s, p in zip(siniflar, satir)} for satir in torch.softmax(lg, -1).tolist()]
    return sonuc


def tahmin(metinler: list[str]) -> list[dict] | None:
    """Her metin için {sınıf: olasılık} döndürür (+ "_dil"); model yoksa None."""
    if not metinler or not hazir():
        return None
    en_var = "en" in _modeller
    diller = [dil(m) if en_var else "tr" for m in metinler]
    tr_i = [i for i, d in enumerate(diller) if d in ("tr", "ikisi")]
    en_i = [i for i, d in enumerate(diller) if d in ("en", "ikisi")]
    tr_s = dict(zip(tr_i, _calistir(_modeller["tr"], [metinler[i] for i in tr_i], "tr"))) if tr_i else {}
    en_s = dict(zip(en_i, _calistir(_modeller["en"], [metinler[i] for i in en_i], "en"))) if en_i else {}
    sonuc = []
    for i, d in enumerate(diller):
        a, b = tr_s.get(i), en_s.get(i)
        o = dict(a or b) if not (a and b) else {s: max(a.get(s, 0), b.get(s, 0)) for s in set(a) | set(b)}
        if _modeller["tr"]["coklu"]:
            o["TEMIZ"] = round(1 - max(v for k, v in o.items() if k != "TEMIZ"), 4)
        o["_dil"] = d
        sonuc.append(o)
    return sonuc
