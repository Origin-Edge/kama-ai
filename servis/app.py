"""KAMA AI 2 model servisi (:9110). Ağa açıksa güvenlik duvarıyla sınırlayın; X-Kama-Anahtar başlığı (KAMA_SERVIS_ANAHTAR) zorunludur. katman/kama_core.py buradan tahmin alır.
POST /tahmin {"metinler": ["...", ...]} -> {"sonuclar": [{"TEMIZ":..,"KUFUR":..,"HAKARET":..,"NEFRET":..}], "sure_ms": ..}"""
import hmac
import os
import time
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
import kama_model

ANAHTAR = os.environ.get("KAMA_SERVIS_ANAHTAR", "")


def _yetki(anahtar: str | None):
    if not ANAHTAR or not hmac.compare_digest(anahtar or "", ANAHTAR):
        raise HTTPException(401, "yetkisiz")


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Istek(BaseModel):
    metinler: list[str]


@app.on_event("startup")
def yukle():
    kama_model.hazir()


@app.get("/saglik")
def saglik():
    b = kama_model.bilgi()
    return {"yuklu": b["yuklu"], "hata": b["hata"], "siniflar": b["siniflar"]}


@app.get("/bilgi")
def bilgi(x_kama_anahtar: str | None = Header(None)):
    _yetki(x_kama_anahtar)
    return kama_model.bilgi()


@app.post("/tahmin")
def tahmin(i: Istek, x_kama_anahtar: str | None = Header(None)):
    _yetki(x_kama_anahtar)
    if not i.metinler or len(i.metinler) > 128:
        raise HTTPException(400, "1-128 metin gönderin")
    bas = time.time()
    s = kama_model.tahmin([m[:4000] for m in i.metinler])
    if s is None:
        raise HTTPException(503, "model yüklenemedi")
    return {"sonuclar": s, "sure_ms": round((time.time() - bas) * 1000, 1)}
