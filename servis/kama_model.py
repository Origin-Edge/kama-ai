# -*- coding: utf-8 -*-
"""
KAMA AI v2 — Kötü Amaçlı Metinleri Ayıklama · sinir ağı modeli (çalışma zamanı)

Model: BERTurk (dbmdz/bert-base-turkish-128k-uncased) üzerine ince ayar, 4 sınıf:
TEMIZ, KUFUR, HAKARET, NEFRET. Eğitim kodu ve ölçümler: kama-ai/ (egit.py, olcumler.json).
CPU'da çalışır; doğrusal katmanlar int8'e nicemlenir (dinamik quantization) ve toplu tahmin yapılır.
Model dosyaları yoksa veya yüklenemezse None döner; kama_core kural katmanıyla çalışmaya devam eder.
"""
import json
import os
import re
import threading
import unicodedata
from pathlib import Path

MODEL_DIZIN = Path(os.environ.get("KAMA_MODEL_DIZIN", Path(__file__).parent / "kama_model_dosyalari"))
CEKIRDEK = int(os.environ.get("KAMA_CEKIRDEK", "2"))
UZUNLUK = 128

_kilit = threading.Lock()
_durum = {"model": None, "tok": None, "siniflar": None, "hata": None, "olcumler": None}


def hazirla(s: str) -> str:
    """Eğitimdekiyle aynı ön işleme (kama-ai/veri_hazirla.py temizle + egit.py tr_kucuk):
    bağlantılar ve @kullanıcı etiketleri çıkarılır, Türkçe küçük harfe çevrilir (İ→i, I→ı)."""
    s = unicodedata.normalize("NFC", s or "")
    s = re.sub(r"https?://\S+|www\.\S+", " ", s)
    s = re.sub(r"(?<!\w)@\w+", " ", s)
    s = re.sub(r"(?i)^\s*rt\b:?", " ", s)
    return " ".join(s.split()).replace("İ", "i").replace("I", "ı").lower()


def _yukle():
    if _durum["model"] is not None or _durum["hata"]:
        return
    with _kilit:
        if _durum["model"] is not None or _durum["hata"]:
            return
        try:
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
            torch.set_num_threads(CEKIRDEK)
            tok = AutoTokenizer.from_pretrained(MODEL_DIZIN)
            model = AutoModelForSequenceClassification.from_pretrained(MODEL_DIZIN)
            model.eval()
            model = torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)
            _durum["siniflar"] = [model.config.id2label[i] for i in range(model.config.num_labels)]
            olc = MODEL_DIZIN / "olcumler.json"
            _durum["olcumler"] = json.loads(olc.read_text()) if olc.is_file() else None
            _durum["tok"], _durum["model"] = tok, model
        except Exception as e:  # noqa: BLE001
            _durum["hata"] = repr(e)
            print(f"[kama_model] model yüklenemedi, kural katmanı kullanılacak: {e!r}", flush=True)


def hazir() -> bool:
    _yukle()
    return _durum["model"] is not None


def bilgi() -> dict:
    _yukle()
    return {"yuklu": _durum["model"] is not None, "hata": _durum["hata"], "siniflar": _durum["siniflar"], "olcumler": _durum["olcumler"]}


def tahmin(metinler: list[str]) -> list[dict] | None:
    """Her metin için {sınıf: olasılık} döndürür; model yoksa None."""
    if not metinler or not hazir():
        return None
    import torch
    tok, model, siniflar = _durum["tok"], _durum["model"], _durum["siniflar"]
    sonuc = []
    with torch.inference_mode():
        for i in range(0, len(metinler), 32):
            parca = [hazirla(m) for m in metinler[i:i + 32]]
            k = tok(parca, truncation=True, max_length=UZUNLUK, padding=True, return_tensors="pt")
            olas = torch.softmax(model(**k).logits, -1).tolist()
            sonuc += [{s: round(p, 4) for s, p in zip(siniflar, satir)} for satir in olas]
    return sonuc
