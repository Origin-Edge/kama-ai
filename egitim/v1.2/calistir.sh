#!/bin/bash
# KAMA 1.2 eğitimi (her makinede aynı). TEMEL_TR / TEMEL_EN: indirilen temel modellerin dizinleri.
# Türkçe veri: egitim/v3 hattı (veri/egitim_v3.jsonl) + sablon_12.py + birlestir_12.py. İngilizce: veri_hazirla_en.py.
set -e
KART=${KART:-gpu}
python egit_ortak.py --dil tr --temel "$TEMEL_TR" --egitim veri/egitim_12.jsonl --dogrulama veri/dogrulama_12.jsonl --cikti model/tr-$KART
python egit_ortak.py --dil en --temel "$TEMEL_EN" --egitim veri/egitim_en.jsonl --dogrulama veri/dogrulama_en.jsonl --cikti model/en-$KART
