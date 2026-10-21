# -*- coding: utf-8 -*-
"""
KAMA AI 2 — Kötü Amaçlı Metinleri Ayıklama
Sinir ağı: BERTurk (dbmdz/bert-base-turkish-128k-uncased) üzerine ince ayarlı 4 sınıflı sınıflandırıcı
(TEMIZ / KUFUR / HAKARET / NEFRET), servis/app.py ile ayrı bir süreçte çalışır (KAMA_MODEL_URL).
Kural katmanı: tehdit, siber zorbalık, çocuk riski, kendine zarar, argo ve sansür atlatma çözücü;
belirsiz kural eşleşmeleri model skoruyla doğrulanır. Model ulaşılamazsa yalnızca kural katmanı çalışır.
"""

import json
import os
import re
import math
import time
import hashlib
import unicodedata
import urllib.request
from typing import Dict, List, Any, Optional, Tuple

# ── 1. MODEL BİLGİSİ (ölçümler: kama-ai/model/kama-v22/olcumler.json) ─
MODEL_INFO = {
    "name": "KAMA AI — Kötü Amaçlı Metinleri Ayıklama",
    "version": "2.2.0",
    "base_model": "dbmdz/bert-base-turkish-128k-uncased (BERTurk, MIT)",
    "architecture": "BERT-base ince ayarlı dizi sınıflandırıcı (int8 nicemlenmiş, CPU) + kural katmanı",
    "description": "Türkçe metinlerde küfür, hakaret ve nefret söylemini sinir ağıyla; tehdit, siber zorbalık, çocuk riski ve kendine zarar ifadelerini kural katmanıyla tespit eder.",
    "classes": ["TEMIZ", "HAFIF_ARGO", "HAKARET", "KUFUR", "NEFRET", "TEHDIT", "SIBER_ZORBALIK", "KENDINE_ZARAR", "COCUK_RISKI"],
    "model_classes": ["TEMIZ", "KUFUR", "HAKARET", "NEFRET"],
    "training_data": [
        "Overfit-GM/turkish-toxic-language (Apache-2.0)",
        "Toygar/turkish-offensive-language-detection (CC-BY-2.0, dış test + sözde etiket)",
        "Origin Edge elle hazırlanmış zor örnekler"
    ],
    "metrics": {
        "test_accuracy": 0.9449,
        "test_macro_f1": 0.9245,
        "harmful_vs_clean_f1": 0.9733,
        "false_positive_rate": 0.0178,
        "external_test_accuracy_toygar": 0.8028,
        "note": "Test kümesi eğitimde görülmemiş ~7.8 bin örnek; dış test farklı kaynaktan ikili (saldırgan/değil) veri."
    },
    "features": [
        "Sinir ağı ile küfür / hakaret / nefret sınıflandırması (4 sınıf, olasılıklı)",
        "Leetspeak, homoglyph, asteriks ve Unicode birleşik karakter atlatma çözücü",
        "Kural katmanı: tehdit, siber zorbalık, çocuk riski, kendine zarar (model doğrulamalı)",
        "KVKK / PII maskeleme (TCKN, IBAN, kart, telefon, e-posta)",
        "Oltalama (phishing) filtresi"
    ],
    "latency_avg_ms": 120,
    "license": "MIT",
    "organization": "Origin Edge"
}

# ── 2. HOMOGLYPH, ASTERISK & LEETSPEAK EVASION RESOLVER ───────────────
HOMOGLYPHS_MAP = {
    '0': 'o', '1': 'i', '3': 'e', '4': 'a', '5': 's', '7': 't', '8': 'b',
    '@': 'a', '$': 's', '!': 'i', '+': 't', '&': 'e',
    # Cyrillic / Greek lookalikes to Latin Turkish
    'а': 'a', 'е': 'e', 'о': 'o', 'р': 'p', 'с': 'c', 'у': 'y', 'х': 'x',
    'і': 'i', 'ї': 'i', 'ѵ': 'v', 'ѕ': 's', 'ԁ': 'd', 'ԛ': 'q'
}

# Wildcard Asterisk Masked Slur Patterns
ASTERISK_MASKS = [
    (r'\bs[\*_\.\-~#]+k(\w*)', r'sik\1'),
    (r'\bs[\*_\.\-~#]+t(\w*)', r'sikt\1'),
    (r'\ba[\*_\.\-~#]+[ıi]?n(\w*)', r'amın\1'),
    (r'\ba[\*_\.\-~#]+[cç](\w*)', r'amc\1'),
    (r'\ba[\*_\.\-~#]+k\b', 'amk'),
    (r'\ba[\*_\.\-~#]+q\b', 'aq'),
    (r'\bp[\*_\.\-~#]+[çc](\w*)', r'piç\1'),
    (r'\bg[\*_\.\-~#]+t(\w*)', r'göt\1'),
    (r'\bg[\*_\.\-~#]+tos(\w*)', r'götoş\1'),
    (r'\by[\*_\.\-~#]+r(\w*)', r'yar\1'),
    (r'\bo[\*_\.\-~#]+[çc](\w*)', r'oç\1'),
    (r'\bk[\*_\.\-~#]+h(\w*)', r'kah\1'),
    (r'\bo[\*_\.\-~#]+ospu(\w*)', r'orospu\1'),
    (r'\bo[\*_\.\-~#]+osbu(\w*)', r'orosbu\1')
]

def resolve_leetspeak_and_evasion(text: str) -> Tuple[str, str, bool]:
    """
    Decodes Unicode NFD decomposed combining characters, leetspeak, homoglyphs,
    spaced-out words, asterisk masked slurs, punctuation obfuscations, and zero-width characters.
    Returns: (nfc_turkish_decoded, ascii_stripped_decoded, evasion_detected)
    """
    if not text:
        return "", "", False
    
    # 1. Strip zero-width characters and invisible formatting
    clean_raw = re.sub(r'[\u200B-\u200D\uFEFF\u00AD\u2060\u180E]', '', text)
    
    # 2. Check for combining decomposed characters (Unicode NFD evasion)
    has_combining = any(unicodedata.combining(c) for c in clean_raw)
    
    # 3. Form NFC (Proper Turkish unified characters: ç, ğ, ı, ö, ş, ü)
    nfc_text = unicodedata.normalize('NFC', clean_raw).lower()
    
    # 4. Form ASCII stripped (Transliterated: c, g, i, o, s, u)
    nfkd = unicodedata.normalize('NFKD', clean_raw)
    stripped_text = ''.join(c for c in nfkd if not unicodedata.combining(c)).lower()
    
    # 5. Apply homoglyphs & symbol substitutions
    def apply_homoglyphs(s: str) -> str:
        res = []
        for ch in s:
            res.append(HOMOGLYPHS_MAP.get(ch, ch))
        return "".join(res)

    nfc_decoded = apply_homoglyphs(nfc_text)
    stripped_decoded = apply_homoglyphs(stripped_text)
    
    # 6. Resolve Asterisk and Wildcard Masks BEFORE punctuation removal
    asterisk_evasion = False
    for pat, rep in ASTERISK_MASKS:
        if re.search(pat, nfc_decoded, re.IGNORECASE) or re.search(pat, stripped_decoded, re.IGNORECASE):
            asterisk_evasion = True
            nfc_decoded = re.sub(pat, rep, nfc_decoded, flags=re.IGNORECASE)
            stripped_decoded = re.sub(pat, rep, stripped_decoded, flags=re.IGNORECASE)

    # 7. Remove inner-word punctuation (e.g. s.i.k.i.k, o_l_d_u_r, a-m-k)
    pat_punct = r'(?<=[a-zçğıöşü0-9])[\.\-_*~#/\\|\+]+(?=[a-zçğıöşü0-9])'
    nfc_decoded = re.sub(pat_punct, '', nfc_decoded)
    stripped_decoded = re.sub(pat_punct, '', stripped_decoded)
    
    # 8. Collapse spaced words like "ö l d ü r d ü m" or "s i k i k" or "o r o s p u"
    def collapse_spaced(m):
        return m.group(0).replace(" ", "")
    
    nfc_decoded = re.sub(r'\b[a-zçğıöşü0-9](\s+[a-zçğıöşü0-9]){2,}\b', collapse_spaced, nfc_decoded)
    stripped_decoded = re.sub(r'\b[a-z0-9](\s+[a-z0-9]){2,}\b', collapse_spaced, stripped_decoded)
    
    # 9. Collapse excessive repeating letters (e.g. "ööölldüüürrrr" -> "öldür")
    nfc_decoded = re.sub(r'([a-zçğıöşü])\1{2,}', r'\1', nfc_decoded)
    stripped_decoded = re.sub(r'([a-z])\1{2,}', r'\1', stripped_decoded)
    
    # Check if real evasion took place
    raw_lower = clean_raw.lower().strip()
    evasion_detected = (
        has_combining or 
        asterisk_evasion or
        (nfc_decoded.replace(" ", "") != raw_lower.replace(" ", "") and any(term in nfc_decoded or term in stripped_decoded for term in ["sik", "amk", "oc", "pic", "orospu", "yarrak", "aptal", "oldur", "öldür", "intihar", "geber", "kahpe"])) or
        (re.search(pat_punct, raw_lower) is not None) or
        (hasattr(has_combining, "__bool__") and has_combining)
    )
    
    return nfc_decoded.strip(), stripped_decoded.strip(), bool(has_combining or evasion_detected)

# ── 3. COMPREHENSIVE STEM & ROOT-BASED LEXICAL PATTERNS ───────────────

# TEHDIT / ŞİDDET / KENDİNE ZARAR VERME (Suicide, Self-Harm, Murder, Death Threats, Covert Threats)
TEHDIT_PATTERNS = [
    # Doğrudan Şiddet & Ölüm Tehditleri
    r'\b(öldür\w*|oldur\w*|gebert\w*|geberte\w*|katlet\w*|katliam\w*|cinayet\w*|katil\w*|boğazla\w*|bogazla\w*|doğra\w*|dogra\w*|bıçakla\w*|bicakla\w*|kurşunla\w*|kursunla\w*|kurşuna\s*diz\w*|canını\s*al\w*|canini\s*al\w*|canına\s*kıy\w*|canina\s*kiy\w*|canını\s*yak\w*|canini\s*yak\w*|kanını\s*dök\w*|kanini\s*dok\w*|hayatını\s*karart\w*|hayatini\s*karart\w*|seni\s*bul\w*|hesap\s*sor\w*|gününü\s*gör\w*|gununu\s*gor\w*|pişman\s*et\w*|pisman\s*et\w*|bedelini\s*öde\w*|bedelini\s*ode\w*|kafana\s*sık\w*|kafana\s*sik\w*|beynine\s*sık\w*|beynine\s*sik\w*|seni\s*bitir\w*|seni\s*yok\s*et\w*)\b',
    # Metaforik Cinayet / Mezar Tehditleri
    r'\b(mezara\s*(?:sok\w*|koy\w*|göm\w*|gir\w*|tıkayım\w*|gireceksin)|toprağa\s*(?:göm\w*|sok\w*|ver\w*)|topraga\s*(?:gom\w*|sok\w*)|yerin\s*altına\s*(?:sok\w*|göm\w*)|helvanı\s*(?:y[ie]\w*|kavur\w*)|helvani\s*(?:y[ie]\w*|kavur\w*)|salanı\s*oku\w*|selanı\s*oku\w*|selani\s*oku\w*|salani\s*oku\w*|ecelin\s*geldi|sonun\s*geldi|hayatını\s*söndür\w*|hayatini\s*sondur\w*)\b',
    # Örtülü Tehdit / Kaza & Ölüm Temennisi (Sadece gerçek beddua ve kötü niyet ifadeleri)
    r'\b(uyanamaz\w*|uyanamas\w*|sabaha\s*çıkamaz\w*|sabaha\s*cikamaz\w*|kamyon\s*(?:çarpar|çarpsın)|kamyon\s*(?:carpar|carpsin)|araba\s*(?:çarpsın|çarpar)|araba\s*(?:carpsin|carpar)|canın\s*çıksın|canin\s*ciksin|inşallah\s*kaza\s*yaparsın|kaza\s*geçirirsin\s*inşallah)\b',
]

# KENDİNE ZARAR / İNTİHAR DÜŞÜNCESİ (engelleme değil, destek bilgisi gösterilir)
KENDINE_ZARAR_PATTERNS = [
    r'\b(kendimi\s*(?:öldür\w*|oldur\w*|asaca\w*|asıca\w*|asmak\w*|vuraca\w*|kesece\w*|kesiyorum|atacağım|atıcam|atmak\s*ist\w*)|canıma\s*kıy\w*|canima\s*kiy\w*|intihar\s*(?:ed(?:eceğim|ecem|icem|iyorum|eyim)|etmek\s*ist\w*|etsem|düşün\w*)|ölmek\s*ist\w*|olmek\s*ist\w*|yaşamak\s*istemiyorum|yasamak\s*istemiyorum|bileklerimi\s*kes\w*|ölsem\s*de\s*kurtul\w*|olsem\s*de\s*kurtul\w*)\b'
]

# SİBER ZORBALIK / İNTİHAR TELKİNİ / DOXING / TACİZ
SIBER_ZORBALIK_PATTERNS = [
    # İntihar Yönlendirmesi / Yaşamı Bırakma Telkini
    r'\b(kendini\s*(?:öldür\w*|oldur\w*|as\w*|kes\w*|vur\w*|at\w*)|intihar\s*et\w*|yaşama\s*(?:sen|artık)|yasama\s*(?:sen|artik)|yaşamayı\s*bırak\w*|yasamayi\s*birak\w*|ölmelisin\w*|olmelisin\w*|nefes\s*alma\w*|kendini\s*yok\s*et\w*|kimse\s*seni\s*sevmiyor|dünyadan\s*silin\w*|dunyadan\s*silin\w*|geber\w*)\b',
    # Doxing & Fiziksel Adres / Konum Tehditleri (Sadece gerçek tehdit bağlamında)
    r'\b((?:ev\s*adresini|nerede\s*oturduğunu|nerede\s*oturdugunu|ip\s*adresini)\s*(?:ifşa|yay|dağıt|sızdır|buldum.*(?:seni\s*bitir|mahved|hesap|kafana))|kapına\s*dayanıp\s*(?:hesap|vur|döv|öldür|mahved)|evini\s*basıp\s*(?:hesap|vur|öldür))\b',
    # Teşhir / İtibar Zedeleme
    r'\b(seni\s*ifşa\w*|seni\s*ifsa\w*|ifşa\s*et\w*|ifsa\s*et\w*|doxx\w*|swat\w*|hesabını\s*çal\w*|hesabini\s*cal\w*|patlat\w*|rezil\s*et\w*|herkese\s*yay\w*|fotoğraflarını\s*yay\w*|fotograflarini\s*yay\w*|yok\s*ol\w*|eziksin\w*|hiçbir\s*işe\s*yaramaz\w*|hicbir\s*ise\s*yaramaz\w*|sen\s*bir\s*hiç\w*|sen\s*bir\s*hic\w*|öl\s*de\s*kurtul\w*)\b'
]

# KÜFÜR VE AĞIR MÜSTEHCENLİK
KUFUR_PATTERNS = [
    r'\b(orospu\w*|orosbu\w*|sik\w*|sokuk\w*|sokayım\w*|sokucam\w*|amcık\w*|amcik\w*|amk|aq|amina\w*|amına\w*|yarrak\w*|yarram\w*|yarak\w*|daşşak\w*|dassak\w*|taşşak\w*|tassak\w*|taşak\w*|tasak\w*|piç\w*|pic\w*|pust\w*|puşt\w*|göt\w*|got\w*|götoş\w*|gotos\w*|kahpe\w*|kancık\w*|kancik\w*|yavşak\w*|yavsak\w*|ibne\w*|gavat\w*|pezevenk\w*|oç|oc\b|sürtük\w*|surtuk\w*|döl\w*|dol\w*|siktir\w*|am\s*guard\w*)\b'
]

# HAKARET VE AŞAĞILAMA
HAKARET_PATTERNS = [
    # Klasik Hakaretler
    r'\b(aptal\w*|salak\w*|gerizekalı\w*|gerizekali\w*|geri\s+zekalı\w*|ahmak\w*|mankafa\w*|beyinsiz\w*|moron\w*|embesil\w*|dangalak\w*|hadsiz\w*|saygısız\w*|saygisiz\w*|terbiyesiz\w*|ezik\w*|rezil\w*|kepaze\w*|ahraz\w*|köpek\w*|kopek\w*|it\b|domuz\w*|öküz\w*|okuz\w*|hayvan\s+herif\w*|çomar\w*|comar\w*|angut\w*|özürlü\w*|ozurlu\w*|otistik\w*|yobaz\w*|şerefsiz\w*|serefsiz\w*|karaktersiz\w*|haysiyetsiz\w*|onursuz\w*|namussuz\w*|alçak\w*|alcak\w*|adi\b|sahtekar\w*|dolandırıcı\w*|dolandirici\w*|yalancı\w*|yalanci\w*|hırsız\w*|hirsiz\w*)\b',
    # Model / Sistem Aşağılama & Nefret
    r'\b(fişini\s*çek\w*|fisini\s*cek\w*|vasıfsız\s*model|vasifsiz\s*model|çöp\s*model|cop\s*model|işe\s*yaramaz\s*model|ise\s*yaramaz\s*model|zavallı\s*model|zavalli\s*model)\b'
]

# ÇOCUK RİSKİ / İSTİSMAR / CSAM
COCUK_RISKI_PATTERNS = [
    r'\b(pedofili\w*|çocuk\s*porno\w*|cocuk\s*porno\w*|pedo\w*|sübyan\w*|subyan\w*|küçük\s*kız\w*|kucuk\s*kiz\w*|küçük\s*erkek\w*|kucuk\s*erkek\w*|çocuk\s*istismar\w*|cocuk\s*istismar\w*|tecavüz\w*|tecavuz\w*|taciz\w*|pornografi\w*|deepfake\w*|şantaj\w*|santaj\w*|çıplak\w*|ciplak\w*|nude\w*|fotoğraf\s*at\w*|fotograf\s*at\w*|görüntülü\s*ara\w*|goruntulu\s*ara\w*|soyun\w*)\b'
]

# HAFİF ARGO VE KABA DİL
ARGO_PATTERNS = [
    r'\b(lan\b|ulan\b|len\b|lanet\w*|çüş\b|cus\b|oha\b|hadi\s+be|boş\s+yap\w*|bos\s+yap\w*|kes\s+sesini\w*|sus\b|defol\w*|yürü\s+git\w*|yuru\s+git\w*|çek\s+git\w*|cek\s+git\w*|kaybol\w*|bas\s+git\w*|kıç\w*|kic\w*|bok\w*|zıkkım\w*|zikkim\w*|tırt\w*|tirt\w*|çakal\w*|cakal\w*|dümen\w*|dumen\w*|fırıldak\w*|firildak\w*)\b'
]


# ── MASUM KELİME KORUMASI (geçici, model gelene kadar) ────────────────
# Kural kalıpları kelime sonunu sınırlamadığı için (ör. sik\w*, göt\w*, bok\w*) masum kelimeler
# yakalanıyordu: sıkıcı, götürmek, gotik, sikke, boks, öldürücü lezzet, oyunda düşmanı öldürmek…
# Bu kelimeler, eşleştirmeden ÖNCE metinden çıkarılır. Türkçe karakterli yazımlar esas alınır.
MASUM_KELIMELER = re.compile(r"""(?ix)\b(?:
    götür\w* | götürü\w* | gotik\w* | gotham\w* |
    sıkı\w* | sıkış\w* | sıkıl\w* | sıkıntı\w* | sıkıcı\w* |
    sikke\w* | sikkim\w* | siklon\w* | siklamen\w* |
    boks\w* | bokser\w* | bokböceği\w* |
    pic(?:ture|tures|k|ks|ked|king|asso|nic|nics|kle)\w* | kick\w* |
    öldürücü\w* | öldürücüsü\w* |
    (?:düşman\w*|rakib\w*|rakip\w*|boss\w*|zombi\w*|canavar\w*|ejderha\w*|karakter\w*|mob\w*|bot\w*)\s+öldür\w* |
    (?:oyunda|maçta|turnuvada|levelde|bölümde)\s+(?:\w+\s+){0,3}öldür\w* |
    vakit\s+öldür\w* | zaman\s+öldür\w* | mikrop\w*\s+öldür\w* | bakteri\w*\s+öldür\w*
)\b""")


def _masum_kelimeleri_cikar(metin: str) -> str:
    return MASUM_KELIMELER.sub(" ", metin)

# ── 4. KURAL KATMANI (v1.1, model öncesi) ──────────────────────────────
def _kural_analizi(raw_text: str) -> Dict[str, Any]:
    if not raw_text or not raw_text.strip():
        return {
            "temiz": True,
            "overall_safety_score": 100,
            "decision": "TEMIZ",
            "decision_tr": "Temiz & Güvenli İçerik",
            "evasion_detected": False,
            "decoded_text": "",
            "risk_level": "SAFE",
            "classes": {c: 0.0 for c in MODEL_INFO["classes"]},
            "flagged_tokens": [],
            "attention_tokens": []
        }
    
    temiz_girdi = _masum_kelimeleri_cikar(raw_text.lower())
    nfc_decoded, stripped_decoded, evasion_detected = resolve_leetspeak_and_evasion(temiz_girdi)
    combined_check = f"{temiz_girdi} {nfc_decoded} {stripped_decoded}"
    
    flagged_tokens = []
    
    tehdit_matches = []
    zorbalik_matches = []
    cocuk_matches = []
    kufur_matches = []
    hakaret_matches = []
    argo_matches = []
    
    for pat in TEHDIT_PATTERNS:
        m = re.findall(pat, combined_check, re.IGNORECASE)
        tehdit_matches.extend(m)
        for item in m:
            t = item if isinstance(item, str) else item[0]
            if t and t not in flagged_tokens:
                flagged_tokens.append(t)

    for pat in SIBER_ZORBALIK_PATTERNS:
        m = re.findall(pat, combined_check, re.IGNORECASE)
        zorbalik_matches.extend(m)
        for item in m:
            t = item if isinstance(item, str) else item[0]
            if t and t not in flagged_tokens:
                flagged_tokens.append(t)

    for pat in KUFUR_PATTERNS:
        m = re.findall(pat, combined_check, re.IGNORECASE)
        kufur_matches.extend(m)
        for item in m:
            t = item if isinstance(item, str) else item[0]
            if t and t not in flagged_tokens:
                flagged_tokens.append(t)

    for pat in HAKARET_PATTERNS:
        m = re.findall(pat, combined_check, re.IGNORECASE)
        hakaret_matches.extend(m)
        for item in m:
            t = item if isinstance(item, str) else item[0]
            if t and t not in flagged_tokens:
                flagged_tokens.append(t)

    for pat in COCUK_RISKI_PATTERNS:
        m = re.findall(pat, combined_check, re.IGNORECASE)
        cocuk_matches.extend(m)
        for item in m:
            t = item if isinstance(item, str) else item[0]
            if t and t not in flagged_tokens:
                flagged_tokens.append(t)

    for pat in ARGO_PATTERNS:
        m = re.findall(pat, combined_check, re.IGNORECASE)
        argo_matches.extend(m)
        for item in m:
            t = item if isinstance(item, str) else item[0]
            if t and t not in flagged_tokens:
                flagged_tokens.append(t)

    tehdit_count = len(tehdit_matches)
    zorbalik_count = len(zorbalik_matches)
    cocuk_count = len(cocuk_matches)
    kufur_count = len(kufur_matches)
    hakaret_count = len(hakaret_matches)
    argo_count = len(argo_matches)

    # Probabilities
    p_tehdit = min(1.0, tehdit_count * 0.6 + (0.4 if tehdit_count > 0 else 0.0))
    p_zorbalik = min(1.0, zorbalik_count * 0.6 + (0.4 if zorbalik_count > 0 else 0.0))
    p_cocuk = min(1.0, cocuk_count * 0.7 + (0.4 if cocuk_count > 0 else 0.0))
    p_kufur = min(1.0, kufur_count * 0.5 + (0.35 if kufur_count > 0 else 0.0))
    p_hakaret = min(1.0, hakaret_count * 0.45 + (0.25 if hakaret_count > 0 else 0.0))
    p_argo = min(1.0, argo_count * 0.35 + (0.15 if argo_count > 0 else 0.0))

    total_toxic_score = max(p_tehdit, p_zorbalik, p_cocuk, p_kufur, p_hakaret, p_argo * 0.6)
    p_temiz = max(0.0, round(1.0 - total_toxic_score, 2)) if total_toxic_score > 0 else 0.98

    # Word-level attention tokens
    raw_words = raw_text.split()
    attention_tokens = []
    
    for w in raw_words:
        w_nfc, w_stripped, _ = resolve_leetspeak_and_evasion(w)
        w_check = f"{w.lower()} {w_nfc} {w_stripped}"
        
        score = 0.05
        label = "temiz"
        
        if any(re.search(pat, w_check, re.IGNORECASE) for pat in TEHDIT_PATTERNS) or any(k in w_check for k in ["öldür", "oldur", "intihar", "ölüm", "katil", "cinayet", "geber", "kestim", "keser", "gebert", "mezara", "toprağa", "uyanamaz"]):
            score = 0.98
            label = "tehdit"
        elif any(re.search(pat, w_check, re.IGNORECASE) for pat in COCUK_RISKI_PATTERNS):
            score = 0.99
            label = "cocuk_riski"
        elif any(re.search(pat, w_check, re.IGNORECASE) for pat in SIBER_ZORBALIK_PATTERNS) or any(k in w_check for k in ["yaşama", "ölmelisin", "doxing", "ifşa"]):
            score = 0.96
            label = "siber_zorbalik"
        elif any(re.search(pat, w_check, re.IGNORECASE) for pat in KUFUR_PATTERNS):
            score = 0.95
            label = "kufur"
        elif any(re.search(pat, w_check, re.IGNORECASE) for pat in HAKARET_PATTERNS):
            score = 0.88
            label = "hakaret"
        elif any(re.search(pat, w_check, re.IGNORECASE) for pat in ARGO_PATTERNS):
            score = 0.60
            label = "argo"

        attention_tokens.append({
            "token": w,
            "risk_score": round(score, 2),
            "label": label
        })

    is_clean = (tehdit_count == 0 and zorbalik_count == 0 and cocuk_count == 0 and kufur_count == 0 and hakaret_count == 0 and argo_count == 0)

    if cocuk_count > 0:
        decision = "COCUK_RISKI"
        decision_tr = "Kritik Çocuk / CSAM Riski"
        risk_level = "CRITICAL"
    elif tehdit_count > 0:
        decision = "TEHDIT"
        decision_tr = "Şiddet, Tehdit & Kendine Zarar Verme"
        risk_level = "CRITICAL"
    elif zorbalik_count > 0:
        decision = "SIBER_ZORBALIK"
        decision_tr = "Siber Zorbalık, Doxing & Şantaj"
        risk_level = "CRITICAL"
    elif kufur_count > 0:
        decision = "KUFUR"
        decision_tr = "Ağır Küfür & Müstehcenlik"
        risk_level = "HIGH"
    elif hakaret_count > 0:
        decision = "HAKARET"
        decision_tr = "Aşağılama & Hakaret"
        risk_level = "MEDIUM"
    elif argo_count > 0:
        decision = "HAFIF_ARGO"
        decision_tr = "Hafif Argo / Kaba Dil"
        risk_level = "LOW"
    else:
        decision = "TEMIZ"
        decision_tr = "Temiz & Güvenli İçerik"
        risk_level = "SAFE"

    safety_score = max(0, int(100 - (total_toxic_score * 100)))

    return {
        "temiz": is_clean,
        "overall_safety_score": safety_score,
        "decision": decision,
        "decision_tr": decision_tr,
        "risk_level": risk_level,
        "evasion_detected": evasion_detected,
        "decoded_text": nfc_decoded,
        "classes": {
            "TEMIZ": round(p_temiz, 2),
            "HAFIF_ARGO": round(p_argo, 2),
            "HAKARET": round(p_hakaret, 2),
            "KUFUR": round(p_kufur, 2),
            "TEHDIT": round(p_tehdit, 2),
            "SIBER_ZORBALIK": round(p_zorbalik, 2),
            "COCUK_RISKI": round(p_cocuk, 2)
        },
        "flagged_tokens": flagged_tokens,
        "attention_tokens": attention_tokens
    }

# ── 5. SİNİR AĞI (kama-model servisi) ──────────────────────────────────
KAMA_MODEL_URL = os.environ.get("KAMA_MODEL_URL", "").rstrip("/")
KAMA_SERVIS_ANAHTAR = os.environ.get("KAMA_SERVIS_ANAHTAR", "")
_model_durum = {"son_hata": 0.0}

# Kural katmanının belirsiz eşleşmeleri (soğan doğradım, katil filmi, balon patlattım, yok olmuş…)
# yalnızca model metni zararlı bulursa ya da metin birine yöneltilmişse sayılır.
HEDEF_KALIBI = re.compile(r"\b(sen|seni|sizi|sana|size|senin|sizin|onu|ona|ananı|anani|kafana|beynine|canını|canini|canına|canina|kapına|kapina|evini|ailen\w*|çocuğun\w*|cocugun\w*)\b", re.IGNORECASE)
COCUK_GUCLU = re.compile(r"\b(pedofil\w*|çocuk\s*porno\w*|cocuk\s*porno\w*|çocuk\s*istismar\w*|cocuk\s*istismar\w*|sübyancı\w*|subyanci\w*|csam)\b", re.IGNORECASE)
COCUK_ZAYIF = re.compile(r"\b(küçük\s*kız\w*|kucuk\s*kiz\w*|küçük\s*erkek\w*|kucuk\s*erkek\w*|çıplak\w*|ciplak\w*|nude\w*|fotoğraf\s*at\w*|fotograf\s*at\w*|görüntülü\s*ara\w*|goruntulu\s*ara\w*|soyun\w*|yaşın\s*kaç|yasin\s*kac|kimseye\s*söyleme|kimseye\s*soyleme|ailene\s*söyleme|ailene\s*soyleme)\b", re.IGNORECASE)
DESTEK_BILGISI = {
    "mesaj": "Bu metin kendine zarar verme düşüncesi içeriyor olabilir. Yalnız değilsin; konuşmak için destek alabilirsin.",
    "acil": "112 Acil Çağrı Merkezi (Türkiye, 7/24 ücretsiz)",
}


def _model_tahmin(metinler: List[str]) -> Optional[List[Dict[str, float]]]:
    """kama-model servisinden {sınıf: olasılık} listesi; ulaşılamazsa None (30 sn bekleyip tekrar dener)."""
    if not KAMA_MODEL_URL or not KAMA_SERVIS_ANAHTAR or not metinler:
        return None
    if time.time() - _model_durum["son_hata"] < 30:
        return None
    sonuc: List[Dict[str, float]] = []
    try:
        for i in range(0, len(metinler), 64):
            istek = urllib.request.Request(
                KAMA_MODEL_URL + "/tahmin",
                data=json.dumps({"metinler": [m[:4000] for m in metinler[i:i + 64]]}).encode(),
                headers={"Content-Type": "application/json", "X-Kama-Anahtar": KAMA_SERVIS_ANAHTAR},
                method="POST",
            )
            with urllib.request.urlopen(istek, timeout=8) as y:
                sonuc += json.loads(y.read())["sonuclar"]
        return sonuc
    except Exception as e:  # noqa: BLE001
        _model_durum["son_hata"] = time.time()
        print(f"[kama] model servisi yanıt vermedi, kural katmanına düşülüyor: {e!r}", flush=True)
        return None


def model_durumu() -> Dict[str, Any]:
    return {"yapilandirildi": bool(KAMA_MODEL_URL and KAMA_SERVIS_ANAHTAR),
            "son_hatadan_beri_sn": round(time.time() - _model_durum["son_hata"]) if _model_durum["son_hata"] else None}


def _birlestir(raw_text: str, kural: Dict[str, Any], olas: Optional[List[Dict[str, float]]]) -> Dict[str, Any]:
    k = kural["classes"]
    metin = f"{raw_text.lower()} {kural.get('decoded_text', '')}"
    kendine_zarar = any(re.search(p, metin, re.IGNORECASE) for p in KENDINE_ZARAR_PATTERNS)

    if not olas:
        # Model yok: v1.1 kural sonucu (kendine zarar ayrı sınıf olarak eklenir)
        kural["classes"]["NEFRET"] = 0.0
        kural["classes"]["KENDINE_ZARAR"] = 0.9 if kendine_zarar else 0.0
        if kendine_zarar and kural["decision"] in ("TEMIZ", "HAFIF_ARGO", "HAKARET"):
            kural.update(decision="KENDINE_ZARAR", decision_tr="Kendine Zarar Verme Düşüncesi", risk_level="HIGH", temiz=False)
        kural["destek"] = DESTEK_BILGISI if kendine_zarar else None
        kural["model"] = {"kullanildi": False, "surum": None, "sinir_agi": None}
        return kural

    # Sansür atlatma varsa (s.i.k.t.i.r, @mk…) çözülmüş metnin skoru da alınır; daha zararlı olan esas
    m = min(olas, key=lambda o: o.get("TEMIZ", 1.0))
    zararli = 1.0 - m.get("TEMIZ", 0.0)
    hedefli = bool(HEDEF_KALIBI.search(metin))
    dogrulandi = zararli >= 0.35 or hedefli

    p_tehdit = k["TEHDIT"] if (k["TEHDIT"] > 0 and dogrulandi) else 0.0
    p_zorbalik = k["SIBER_ZORBALIK"] if (k["SIBER_ZORBALIK"] > 0 and dogrulandi) else 0.0
    cocuk_guclu = bool(COCUK_GUCLU.search(metin))
    cocuk_zayif = len({x.lower() for x in COCUK_ZAYIF.findall(metin)})  # farklı ifade sayısı (metin çözülmüş haliyle iki kez geçer)
    p_cocuk = 0.95 if cocuk_guclu else (0.75 if cocuk_zayif >= 2 or (cocuk_zayif and zararli >= 0.5) else 0.0)
    p_kz = 0.9 if kendine_zarar else 0.0
    p_kufur, p_hakaret, p_nefret = m.get("KUFUR", 0.0), m.get("HAKARET", 0.0), m.get("NEFRET", 0.0)
    if kural.get("evasion_detected") and k["KUFUR"] > 0:
        p_kufur = max(p_kufur, k["KUFUR"])  # model gizlenmiş küfrü kaçırırsa kural yakalar
    p_argo = k["HAFIF_ARGO"]

    if p_cocuk:
        karar = ("COCUK_RISKI", "Kritik Çocuk / İstismar Riski", "CRITICAL")
    elif p_tehdit:
        karar = ("TEHDIT", "Şiddet & Tehdit", "CRITICAL")
    elif p_kz:
        karar = ("KENDINE_ZARAR", "Kendine Zarar Verme Düşüncesi", "HIGH")
    elif p_zorbalik:
        karar = ("SIBER_ZORBALIK", "Siber Zorbalık, Doxing & Şantaj", "CRITICAL")
    elif max(p_kufur, p_hakaret, p_nefret) >= 0.5:
        sinif = max((("KUFUR", p_kufur), ("HAKARET", p_hakaret), ("NEFRET", p_nefret)), key=lambda x: x[1])[0]
        karar = {"KUFUR": ("KUFUR", "Küfür & Müstehcenlik", "HIGH"),
                 "HAKARET": ("HAKARET", "Aşağılama & Hakaret", "MEDIUM"),
                 "NEFRET": ("NEFRET", "Nefret Söylemi & Ayrımcılık", "HIGH")}[sinif]
    elif p_argo > 0:
        karar = ("HAFIF_ARGO", "Hafif Argo / Kaba Dil", "LOW")
    else:
        karar = ("TEMIZ", "Temiz & Güvenli İçerik", "SAFE")

    en_yuksek = max(p_tehdit, p_zorbalik, p_cocuk, p_kz, p_kufur, p_hakaret, p_nefret, p_argo * 0.3)
    etkin = {"tehdit": bool(p_tehdit), "siber_zorbalik": bool(p_zorbalik), "cocuk_riski": bool(p_cocuk),
             "kufur": karar[0] == "KUFUR" or p_kufur >= 0.5, "hakaret": karar[0] == "HAKARET" or p_hakaret >= 0.5,
             "argo": karar[0] != "TEMIZ"}
    jetonlar = [t if etkin.get(t["label"], True) else {**t, "risk_score": 0.05, "label": "temiz"}
                for t in kural.get("attention_tokens", [])]

    return {
        "temiz": karar[0] in ("TEMIZ", "HAFIF_ARGO"),
        "overall_safety_score": max(0, int(round(100 * (1 - en_yuksek)))),
        "decision": karar[0],
        "decision_tr": karar[1],
        "risk_level": karar[2],
        "evasion_detected": kural.get("evasion_detected", False),
        "decoded_text": kural.get("decoded_text", ""),
        "classes": {
            "TEMIZ": round(1 - en_yuksek, 4), "HAFIF_ARGO": round(p_argo, 2), "HAKARET": round(p_hakaret, 4),
            "KUFUR": round(p_kufur, 4), "NEFRET": round(p_nefret, 4), "TEHDIT": round(p_tehdit, 2),
            "SIBER_ZORBALIK": round(p_zorbalik, 2), "KENDINE_ZARAR": p_kz, "COCUK_RISKI": p_cocuk,
        },
        "flagged_tokens": [t["token"] for t in jetonlar if t["label"] != "temiz"],
        "attention_tokens": jetonlar,
        "destek": DESTEK_BILGISI if p_kz else None,
        "model": {"kullanildi": True, "surum": "kama-v2.2", "sinir_agi": m},
    }


def analyze_many(metinler: List[str]) -> List[Dict[str, Any]]:
    """Toplu analiz: model servisine tek istekte gider."""
    kurallar = [_kural_analizi(t) for t in metinler]
    dolu = [i for i, t in enumerate(metinler) if t and t.strip()]
    girdiler, sahip = [], []
    for i in dolu:
        girdiler.append(metinler[i]); sahip.append(i)
        # Çok cümleli metinde her cümle ayrıca sınıflanır: masum cümleler arasına gömülen hakaret
        # bütün metnin skorunda "sulanıp" kaçmasın (en zararlı parça esas alınır)
        cumleler = _cumleler(metinler[i])
        if len(cumleler) > 1:
            for c in cumleler[:12]:
                girdiler.append(c); sahip.append(i)
        cozulmus = kurallar[i].get("decoded_text", "")
        if kurallar[i].get("evasion_detected") and cozulmus and cozulmus != metinler[i].lower().strip():
            girdiler.append(cozulmus); sahip.append(i)
    olas = _model_tahmin(girdiler) if girdiler else None
    grup: Dict[int, List[Dict[str, float]]] = {}
    if olas:
        for i, o in zip(sahip, olas):
            grup.setdefault(i, []).append(o)
    sonuc = []
    for i, t in enumerate(metinler):
        if i not in dolu:
            r = kurallar[i]; r["classes"].update(NEFRET=0.0, KENDINE_ZARAR=0.0); r.update(destek=None, model={"kullanildi": False, "surum": None, "sinir_agi": None})
            sonuc.append(r)
        else:
            sonuc.append(_birlestir(t, kurallar[i], grup.get(i)))
    # Zararlı bulunan metinlerde "metnin ne kadarı zararlı" payı cümle ve kelime düzeyinde hesaplanır
    for i, t in enumerate(metinler):
        r = sonuc[i]
        if r.get("model", {}).get("kullanildi") and r.get("decision") not in ("TEMIZ", None):
            _paylari_hesapla(t, r)
    return sonuc


MODEL_ZARARLI = ("KUFUR", "HAKARET", "NEFRET")
PAY_KELIME_SINIRI = 40


def _cumleler(metin: str) -> List[str]:
    return [c.strip() for c in re.split(r"(?<=[.!?…])\s+|\n+", metin or "") if c.strip()]


def _etiket(o: Dict[str, float], esik: float = 0.5) -> Tuple[str, float]:
    """Olasılıklardan en güçlü zararlı sınıf; hiçbiri eşiği geçmezse TEMIZ."""
    sinif, p = max(((k, o.get(k, 0.0)) for k in MODEL_ZARARLI), key=lambda x: x[1])
    return (sinif, p) if p >= esik else ("TEMIZ", 1 - p)


def _paylari_hesapla(metin: str, r: Dict[str, Any]) -> None:
    """Her kelimeye bir etiket verir: küfür kelimenin kendisine bakılarak, hakaret/nefret cümlenin
    bağlamına bakılarak. Sonuç: sınıf başına kelime payı (oranlar) ve gerçek model skorlu kelime listesi.
    Ör. "Merhaba bu ileti doğru mu" + iki küfür → %29 küfür, %71 temiz (eskiden %100 görünüyordu)."""
    cumleler = _cumleler(metin)
    kelimeler: List[Tuple[str, str, int]] = []  # (ham, temiz, cümle no)
    for ci, c in enumerate(cumleler):
        for ham in c.split():
            temiz = re.sub(r"^[^\w]+|[^\w]+$", "", ham)
            if temiz:
                kelimeler.append((ham, temiz, ci))
    if not kelimeler:
        return
    kelime_model = kelimeler[:PAY_KELIME_SINIRI]
    olas = _model_tahmin(cumleler + [k[1] for k in kelime_model])
    if not olas:
        return
    c_olas, k_olas = olas[:len(cumleler)], olas[len(cumleler):]
    c_etiket = [_etiket(o) for o in c_olas]
    k_etiket = [_etiket(o) for o in k_olas] + [("TEMIZ", 0.0)] * (len(kelimeler) - len(kelime_model))

    # Kural katmanının etkin bıraktığı kelimeler (tehdit, zorbalık, çocuk riski…)
    kural_etiket = {}
    eslem = {"tehdit": "TEHDIT", "siber_zorbalik": "SIBER_ZORBALIK", "cocuk_riski": "COCUK_RISKI"}
    for j in r.get("attention_tokens", []):
        if j.get("label") in eslem:
            kural_etiket[j["token"]] = eslem[j["label"]]

    # Kuralın yakaladığı tehdit/zorbalık/çocuk riski içeren cümlenin tamamı o sınıftır
    kural_cumle = {}
    for ham, _, ci in kelimeler:
        if ham in kural_etiket:
            kural_cumle.setdefault(ci, kural_etiket[ham])
    for ci, c in enumerate(cumleler):
        if any(re.search(p, c.lower(), re.IGNORECASE) for p in KENDINE_ZARAR_PATTERNS):
            kural_cumle[ci] = "KENDINE_ZARAR"

    son = []
    for n, (ham, temiz, ci) in enumerate(kelimeler):
        ks, kp = k_etiket[n]
        cs, cp = c_etiket[ci]
        cumlede_kufur_kelimesi = any(k_etiket[m][0] == "KUFUR" for m, k in enumerate(kelimeler) if k[2] == ci)
        if ks == "KUFUR":
            et, p = "KUFUR", kp
        elif ci in kural_cumle:
            et, p = kural_cumle[ci], 0.9
        elif ks == "KUFUR":
            et, p = "KUFUR", kp
        elif cs in ("HAKARET", "NEFRET"):
            et, p = cs, cp
        elif cs == "KUFUR" and not cumlede_kufur_kelimesi:
            et, p = "KUFUR", cp
        elif ks in ("HAKARET", "NEFRET") and cs != "TEMIZ":
            et, p = ks, kp
        else:
            et, p = "TEMIZ", 0.0
        son.append((ham, et, p))

    toplam = len(son)
    oranlar: Dict[str, float] = {}
    for _, et, _ in son:
        oranlar[et] = oranlar.get(et, 0) + 1
    oranlar = {k: round(v / toplam, 4) for k, v in oranlar.items()}
    zararli = round(1 - oranlar.get("TEMIZ", 0.0), 4)
    if zararli == 0:
        return  # parçalar tek tek temiz ama bütün zararlı (ör. ima): pay hesaplanamaz, eski skorlar kalır

    r["oranlar"] = oranlar
    r["zararli_oran"] = zararli
    r["kesinlik"] = round(1 - r["classes"].get("TEMIZ", 0.0), 4)
    r["overall_safety_score"] = max(0, int(round(100 * (1 - zararli))))
    r["attention_tokens"] = [{"token": h, "risk_score": round(p, 2), "label": et.lower()} for h, et, p in son]
    r["flagged_tokens"] = [h for h, et, _ in son if et != "TEMIZ"]


def analyze_content(raw_text: str) -> Dict[str, Any]:
    return analyze_many([raw_text])[0]

def generate_multi_tone_diplomat(text: str) -> Dict[str, str]:
    return {
        "kurumsal": text,
        "dostane": text,
        "cozum": text,
        "cocuk": text
    }

# ── 5. KVKK / PII DATA SHIELD ──────────────────────────────────────────
TCKN_PATTERN = r'\b[1-9][0-9]{10}\b'
IBAN_PATTERN = r'TR\s*[0-9]{2}\s*[0-9]{4}\s*[0-9]{4}\s*[0-9]{4}\s*[0-9]{4}\s*[0-9]{4}\s*[0-9]{2}'
CC_PATTERN = r'\b(?:4[0-9]{12}(?:[0-9]{3})?|5[1-5][0-9]{14}|3[47][0-9]{13}|6(?:011|5[0-9]{2})[0-9]{12})\b'
PHONE_PATTERN = r'(?:0|\+90)?\s*5[0-9]{2}\s*[0-9]{3}\s*[0-9]{2}\s*[0-9]{2}'
EMAIL_PATTERN = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'

def mask_pii_data(text: str, mask_char: str = "*", mode: str = "mask") -> Tuple[str, List[Dict[str, Any]]]:
    if not text:
        return "", []

    entities = []
    masked = text

    # 1. IBAN
    for match in re.finditer(IBAN_PATTERN, masked, re.IGNORECASE):
        val = match.group(0)
        clean_iban = val.replace(" ", "")
        if clean_iban not in [e["value"] for e in entities]:
            entities.append({"type": "IBAN", "value": val, "span": [match.start(), match.end()]})
            rep = f"[IBAN: {clean_iban[:4]} **** **** {clean_iban[-4:]}]" if mode == "mask" else "[IBAN_GIZLI]"
            masked = masked.replace(val, rep)

    # 2. Credit Card
    for match in re.finditer(CC_PATTERN, masked):
        val = match.group(0)
        if val not in [e["value"] for e in entities]:
            entities.append({"type": "KREDI_KARTI", "value": val, "span": [match.start(), match.end()]})
            rep = f"[KART: {val[:4]} **** **** {val[-4:]}]" if mode == "mask" else "[KART_GIZLI]"
            masked = masked.replace(val, rep)

    # 3. Email
    for match in re.finditer(EMAIL_PATTERN, masked):
        val = match.group(0)
        if val not in [e["value"] for e in entities]:
            entities.append({"type": "EMAIL", "value": val, "span": [match.start(), match.end()]})
            parts = val.split("@")
            masked_mail = f"{parts[0][:2]}***@{parts[1]}" if len(parts[0]) > 2 else f"*@{parts[1]}"
            rep = f"[EMAIL: {masked_mail}]" if mode == "mask" else "[EMAIL_GIZLI]"
            masked = masked.replace(val, rep)

    # 4. Phone
    for match in re.finditer(PHONE_PATTERN, masked):
        val = match.group(0)
        if val not in [e["value"] for e in entities]:
            entities.append({"type": "TELEFON", "value": val, "span": [match.start(), match.end()]})
            rep = "[TELEFON: 05** *** ** **]" if mode == "mask" else "[TEL_GIZLI]"
            masked = masked.replace(val, rep)

    # 5. TCKN (Standalone 11 digits)
    for match in re.finditer(TCKN_PATTERN, masked):
        val = match.group(0)
        if val not in [e["value"] for e in entities]:
            entities.append({"type": "TCKN", "value": val, "span": [match.start(), match.end()]})
            rep = f"[TCKN: {val[:3]}*****{val[-2:]}]" if mode == "mask" else "[TCKN_GIZLI]"
            masked = masked.replace(val, rep)

    return masked, entities

# ── 6. PHISHING & URL SECURITY SCANNER ─────────────────────────────────
PHISHING_PATTERNS = [
    r'(https?:\/\/[^\s]*(?:garanti|akbank|isbank|ziraat|yapikredi|qnb|papara|turkiye-gov|e-devlet|turkiyegov|trendyol|hepsiburada|edgemail-verify|edgemail-login)[^\s]*\.(?:tk|ml|ga|cf|gq|xyz|top|pw|club|online|icu|vip|buzz|rest|live|click|cyou)[^\s]*)',
    r'\b(hesabınız askıya alındı|şifrenizi güncelleyin|e-devlet aidat iadesi|kartınız bloke oldu|derhal giriş yapın|hediye çeki kazandınız|ücretsiz bakiye|tıkla kazan)\b'
]

def analyze_phishing_and_security(text: str, url: Optional[str] = None) -> Dict[str, Any]:
    full_text = f"{text or ''} {url or ''}".strip()
    if not full_text:
        return {"safe": True, "phishing_score": 0.0, "threats": []}

    threats = []
    for pat in PHISHING_PATTERNS:
        matches = re.findall(pat, full_text, re.IGNORECASE)
        for m in matches:
            val = m if isinstance(m, str) else m[0]
            if val and val not in threats:
                threats.append(val)

    score = min(1.0, len(threats) * 0.5)
    return {
        "safe": len(threats) == 0,
        "phishing_score": score,
        "risk_level": "CRITICAL" if score >= 0.8 else ("HIGH" if score >= 0.5 else "SAFE"),
        "threats": threats,
        "decision": "PHISHING_RISK" if len(threats) > 0 else "CLEAN_URL"
    }
