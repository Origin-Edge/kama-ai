"""KAMA AI için küçük Python istemcisi (yalnızca standart kütüphane).

    from kama import kontrol
    r = kontrol("Bu film çok sıkıcıydı")          # DEDGE_KEY ortam değişkeni ya da anahtar="..."
    print(r["decision"], r["etiketler"], r["overall_safety_score"])

DEdge anahtarı (ücretsiz): https://developer.oedge.xyz
"""
import json
import os
import urllib.request

API = "https://ai.oedge.xyz"


def _post(yol: str, govde: dict, api: str = API, zaman_asimi: int = 10, anahtar: str | None = None) -> dict:
    basliklar = {"Content-Type": "application/json"}
    anahtar = anahtar or os.environ.get("DEDGE_KEY")
    if anahtar:
        basliklar["X-DEdge-Key"] = anahtar
    istek = urllib.request.Request(api + yol, data=json.dumps(govde).encode(), headers=basliklar, method="POST")
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as y:
        return json.loads(y.read())


def kontrol(metin: str, **kw) -> dict:
    """Zararlı içerik denetimi: decision, etiketler, classes, oranlar, overall_safety_score…"""
    return _post("/kontrol", {"text": metin}, **kw)


def kvkk(metin: str, **kw) -> dict:
    """Kişisel verileri (TCKN, IBAN, kart, telefon, e-posta) maskeler."""
    return _post("/kvkk", {"text": metin}, **kw)


def oltalama(metin: str, url: str = None, **kw) -> dict:
    """Oltalama (phishing) kalıplarını kontrol eder."""
    return _post("/phishing", {"text": metin, "url": url}, **kw)
