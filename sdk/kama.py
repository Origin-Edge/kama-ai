"""KAMA AI için küçük Python istemcisi (yalnızca standart kütüphane).

    from kama import kontrol
    r = kontrol("Bu film çok sıkıcıydı")
    print(r["decision"], r["overall_safety_score"])
"""
import json
import urllib.request

API = "https://ai.oedge.xyz"


def _post(yol: str, govde: dict, api: str = API, zaman_asimi: int = 10) -> dict:
    istek = urllib.request.Request(api + yol, data=json.dumps(govde).encode(),
                                   headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as y:
        return json.loads(y.read())


def kontrol(metin: str, **kw) -> dict:
    """Zararlı içerik denetimi: decision, classes, oranlar, overall_safety_score…"""
    return _post("/kontrol", {"text": metin}, **kw)


def kvkk(metin: str, **kw) -> dict:
    """Kişisel verileri (TCKN, IBAN, kart, telefon, e-posta) maskeler."""
    return _post("/kvkk", {"text": metin}, **kw)


def oltalama(metin: str, url: str = None, **kw) -> dict:
    """Oltalama (phishing) kalıplarını kontrol eder."""
    return _post("/phishing", {"text": metin, "url": url}, **kw)
