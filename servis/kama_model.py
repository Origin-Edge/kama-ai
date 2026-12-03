# -*- coding: utf-8 -*-
"""
KAMA AI — Kötü Amaçlı Metinleri Ayıklama · sinir ağı modeli (çalışma zamanı)

KAMA 1.1 (kama-v3): BERTurk (dbmdz/bert-base-turkish-128k-uncased) üzerine ÇOK ETİKETLİ ince ayar:
KUFUR, HAKARET, NEFRET, TEHDIT, SIBER_ZORBALIK, KENDINE_ZARAR (sigmoid; her etiketin kendi eşiği esikler.json'da).
Döndürülen skorlar eşiğe göre ölçeklenir: her etikette 0,5 = karar eşiği. TEMIZ = 1 - en yüksek zararlı skor.
Eski 4 sınıflı (softmax) modeller de okunur (geri dönüş için). Eğitim kodu: kama-ai/v3/.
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
_durum = {"model": None, "tok": None, "siniflar": None, "hata": None, "olcumler": None, "coklu": False, "esikler": None}
AD = {"K": "KUFUR", "H": "HAKARET", "N": "NEFRET", "T": "TEHDIT", "Z": "SIBER_ZORBALIK", "KZ": "KENDINE_ZARAR"}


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
            _durum["coklu"] = model.config.problem_type == "multi_label_classification"
            ham = [model.config.id2label[i] for i in range(model.config.num_labels)]
            if _durum["coklu"]:
                es = json.loads((MODEL_DIZIN / "esikler.json").read_text())
                _durum["esikler"] = [float(es.get(e, 0.5)) for e in ham]
                _durum["siniflar"] = [AD.get(e, e) for e in ham]
            else:
                _durum["siniflar"] = ham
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
    return {"yuklu": _durum["model"] is not None, "hata": _durum["hata"], "siniflar": _durum["siniflar"], "olcumler": _durum["olcumler"],
            "coklu_etiket": _durum["coklu"], "ham_esikler": _durum["esikler"]}


def _olcekle(p: float, e: float) -> float:
    """Ham olasılığı, etiketin eşiği 0,5'e denk gelecek biçimde ölçekler (parçalı doğrusal)."""
    return 0.5 * p / e if p < e else 0.5 + 0.5 * (p - e) / max(1e-6, 1 - e)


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
            lg = model(**k).logits
            if _durum["coklu"]:
                for satir in torch.sigmoid(lg).tolist():
                    d = {s: round(_olcekle(p, e), 4) for s, p, e in zip(siniflar, satir, _durum["esikler"])}
                    d["TEMIZ"] = round(1 - max(d.values()), 4)
                    sonuc.append(d)
            else:
                olas = torch.softmax(lg, -1).tolist()
                sonuc += [{s: round(p, 4) for s, p in zip(siniflar, satir)} for satir in olas]
    return sonuc
