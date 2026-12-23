# -*- coding: utf-8 -*-
"""
KAMA AI — Kötü Amaçlı Metinleri Ayıklama · sinir ağı modeli (çalışma zamanı)

KAMA 1.4: iki dil, iki model, iki çıkış (moderasyon 7 + guardrail 10 etiket; ağ: kama14.py).
Skorlardaki "_guardrail" yalnız bilgi içindir, moderasyon kararına girmez. Eski not: aynı 6 etiket (çok etiketli, sigmoid; her etiketin eşiği esikler.json'da):
  KUFUR, HAKARET, NEFRET, TEHDIT, SIBER_ZORBALIK, KENDINE_ZARAR
  - Türkçe:   BERTurk (dbmdz/bert-base-turkish-128k-uncased) üzerine ince ayar  → KAMA_MODEL_DIZIN
  - İngilizce: distilroberta-base üzerine ince ayar                              → KAMA_MODEL_DIZIN_EN (yoksa KAMA_MODEL_DIZIN/en)
Her metnin dili kestirilir (Türkçe harf / sık kelime sayımı). Belirsiz ya da karışık metinde iki model de çalışır,
her etikette yüksek olan skor alınır. İngilizce model yoksa her şey Türkçe modele gider (1.1 davranışı).
Döndürülen skorlar eşiğe göre ölçeklenir: her etikette 0,5 = karar eşiği. TEMIZ = 1 - en yüksek zararlı skor.
CPU'da çalışır; doğrusal katmanlar int8'e nicemlenir (dinamik quantization) ve toplu tahmin yapılır.
Model yüklenemezse None döner; kama_core kural katmanıyla çalışmaya devam eder. Eğitim kodu: kama-ai/egit_ortak.py.
"""
import hashlib
import json
import os
import re
import threading
import unicodedata
from collections import OrderedDict
from pathlib import Path

MODEL_DIZIN = Path(os.environ.get("KAMA_MODEL_DIZIN", Path(__file__).parent / "kama_model_dosyalari"))
MODEL_DIZIN_EN = Path(os.environ.get("KAMA_MODEL_DIZIN_EN", MODEL_DIZIN / "en"))
CEKIRDEK = int(os.environ.get("KAMA_CEKIRDEK", "2"))
UZUNLUK = 256
AD = {"K": "KUFUR", "H": "HAKARET", "N": "NEFRET", "T": "TEHDIT", "Z": "SIBER_ZORBALIK", "KZ": "KENDINE_ZARAR", "C": "CINSEL"}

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
    from kama14 import yukle
    model, tok, a = yukle(str(dizin))
    if os.environ.get("KAMA_NICEM") == "kanal":
        model = torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear: torch.ao.quantization.per_channel_dynamic_qconfig})
    # int8 KULLANMA: ModernBERT İngilizce doğruluğu %89,7 → %73,5, kendine zarar 3/4 → 0/4 (2026-12-23 ölçümü)
    e = a["esikler"]
    return {"model": model, "tok": tok, "coklu": True, "siniflar": [AD[x] for x in a["moderasyon"]],
            "esikler": [float(e[x]) for x in a["moderasyon"]], "g_siniflar": a["guardrail"],
            "g_esikler": [float(e[x]) for x in a["guardrail"]], "g_esik": float(a["guardrail_esik"]), "olcumler": None}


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
    n = len(m["siniflar"])
    temiz = [hazirla(x, d) for x in metinler]
    bellek = m.setdefault("bellek", OrderedDict())     # aynı cümle/kelime bir istekte iki kez sorulur; yalnız RAM'de, özet anahtarla
    ozet = [hashlib.blake2b(x.encode(), digest_size=16).digest() for x in temiz]
    sonuc = {h: bellek[h] for h in ozet if h in bellek}
    yeni = list({h: x for h, x in zip(ozet, temiz) if h not in sonuc}.items())
    uz = [len(a) for a in m["tok"]([x for _, x in yeni], truncation=True, max_length=UZUNLUK)["input_ids"]] if yeni else []
    sira, gruplar = sorted(range(len(yeni)), key=lambda i: uz[i]), []
    for i in sira:     # yalnız yakın uzunluktakiler birlikte işlenir; uzun metin kısa cümleleri şişirmesin
        if gruplar and len(gruplar[-1]) < 32 and uz[i] <= uz[gruplar[-1][0]] * 1.5 + 2:
            gruplar[-1].append(i)
        else:
            gruplar.append([i])
    with torch.inference_mode():
        for g in gruplar:
            k = m["tok"]([yeni[j][1] for j in g], truncation=True, max_length=UZUNLUK, padding=True, return_tensors="pt")
            for j, satir in zip(g, torch.sigmoid(m["model"](k["input_ids"], k["attention_mask"])).tolist()):
                o = {s: round(_olcekle(p, e), 4) for s, p, e in zip(m["siniflar"], satir[:n], m["esikler"])}
                o["_guardrail"] = {"skor": round(_olcekle(max(satir[n:]), m["g_esik"]), 4),
                                   "siniflar": {s: round(_olcekle(p, e), 4) for s, p, e in zip(m["g_siniflar"], satir[n:], m["g_esikler"])}}
                sonuc[yeni[j][0]] = o
    with _kilit:
        for h, _ in yeni:
            bellek[h] = sonuc[h]
        while len(bellek) > 4096:
            bellek.popitem(last=False)
    return [dict(sonuc[h]) for h in ozet]


GUVENLIK_AGI = ("KENDINE_ZARAR", "TEHDIT")   # bu iki etikette KAMA 1.3 de bakar, yüksek olan skor alınır
KAMA13_URL = os.environ.get("KAMA13_URL", "").rstrip("/")


_bellek13: OrderedDict = OrderedDict()


def _tahmin13(metinler: list[str]) -> list[dict] | None:
    """Tek kelimeler sorulmaz (içinde geçtikleri cümle zaten sorulur). Uzun metin ayrı istekte gider ki kısa cümleler
    onun boyuna tamamlanıp yavaşlamasın. Sonuçlar bellekte tutulur."""
    if not KAMA13_URL:
        return None
    import urllib.request
    ozet = [hashlib.blake2b(x.encode(), digest_size=16).digest() if len(x.split()) > 1 else None for x in metinler]
    sonuc = {h: _bellek13[h] for h in ozet if h and h in _bellek13}
    yeni = {h: x for h, x in zip(ozet, metinler) if h and h not in sonuc}
    for grup in ([h for h, x in yeni.items() if len(x) <= 120], [h for h, x in yeni.items() if len(x) > 120]):
        if not grup:
            continue
        try:
            q = urllib.request.Request(KAMA13_URL + "/tahmin", json.dumps({"metinler": [yeni[h] for h in grup]}).encode(),
                                       {"Content-Type": "application/json", "X-Kama-Anahtar": os.environ.get("KAMA_SERVIS_ANAHTAR", "")})
            with urllib.request.urlopen(q, timeout=15) as y:
                sonuc.update(zip(grup, json.load(y)["sonuclar"]))
        except Exception as e:  # noqa: BLE001
            print(f"[kama14] 1.3 güvenlik ağı yanıt vermedi ({len(grup)} metin): {e!r}", flush=True)
    with _kilit:
        for h in yeni:
            if h in sonuc:
                _bellek13[h] = {s: sonuc[h].get(s, 0.0) for s in GUVENLIK_AGI}
        while len(_bellek13) > 4096:
            _bellek13.popitem(last=False)
    return [sonuc.get(h, {}) if h else {} for h in ozet]


def _enyuksek(a: dict, b: dict) -> dict:
    o = {s: max(a[s], b[s]) for s in a if not s.startswith("_")}
    ga, gb = a["_guardrail"], b["_guardrail"]
    o["_guardrail"] = {"skor": max(ga["skor"], gb["skor"]), "siniflar": {s: max(v, gb["siniflar"][s]) for s, v in ga["siniflar"].items()}}
    return o


def tahmin(metinler: list[str]) -> list[dict] | None:
    """Her metin için {sınıf: olasılık} döndürür (+ "_dil"); model yoksa None."""
    if not metinler or not hazir():
        return None
    en_var = "en" in _modeller
    from concurrent.futures import ThreadPoolExecutor
    havuz = ThreadPoolExecutor(1); ag = havuz.submit(_tahmin13, metinler)
    diller = [dil(m) if en_var else "tr" for m in metinler]
    tr_i = [i for i, d in enumerate(diller) if d in ("tr", "ikisi")]
    en_i = [i for i, d in enumerate(diller) if d in ("en", "ikisi")]
    tr_s = dict(zip(tr_i, _calistir(_modeller["tr"], [metinler[i] for i in tr_i], "tr"))) if tr_i else {}
    en_s = dict(zip(en_i, _calistir(_modeller["en"], [metinler[i] for i in en_i], "en"))) if en_i else {}
    eski = ag.result(); havuz.shutdown(wait=False)
    sonuc = []
    for i, d in enumerate(diller):
        a, b = tr_s.get(i), en_s.get(i)
        o = dict(a or b) if not (a and b) else _enyuksek(a, b)
        if eski:
            for s in GUVENLIK_AGI:
                o[s] = max(o[s], eski[i].get(s, 0.0))
        if _modeller["tr"]["coklu"]:
            o["TEMIZ"] = round(1 - max(v for k, v in o.items() if k != "TEMIZ" and not k.startswith("_")), 4)
        o["_dil"] = d
        sonuc.append(o)
    return sonuc
