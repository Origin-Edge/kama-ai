#!/bin/bash
# KAMA 1.3 Türkçe eğitimi. TEMEL_TR: indirilen dbmdz/bert-base-turkish-128k-uncased dizini.
# Önce: veri/egitim_12.jsonl (egitim/v1.2 hattı), veri/dogrulama_12.jsonl ve test kümeleri veri/ altında olmalı.
# İngilizce model 1.2 ile aynıdır (egitim/v1.2).
set -e
python sablon_13.py       # 1.3 ek örnekleri → veri/elle_13.jsonl
python birlestir_13.py    # egitim_12 + elle_13, test cümleleri ve benzerleri çıkarılır → veri/egitim_13.jsonl
python ../v1.2/egit_ortak.py --dil tr --temel "$TEMEL_TR" --egitim veri/egitim_13.jsonl --dogrulama veri/dogrulama_12.jsonl --cikti model/tr-13
