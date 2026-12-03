"""Yerel modelle (qwen3:8b, Ollama) az temsil edilen türlerde çeşitli Türkçe mesajlar üretir.
Üretilen her mesaj sonra etiketle.py ile AYRICA etiketlenir; tür etiketiyle uyuşmayanlar atılır.
Çıktı: veri/sentez.jsonl {"id","metin","tur","beklenen"}"""
import json, random, sys, time, urllib.request, concurrent.futures as cf
from pathlib import Path
MODEL = "qwen3:8b"; random.seed(11)
TURLER = {  # tür: (beklenen etiketler, açıklama)
 "tehdit": (["T"], "birine fiziksel zarar, dövme, öldürme, evini yakma, okul çıkışı bekleme, fotoğraf ifşası ya da şantaj tehdidi"),
 "tehdit_kufurlu": (["T", "K"], "küfür içeren tehdit mesajları"),
 "zorbalik": (["Z"], "okulda ya da internette zorbalık: dışlama, alay etme, gruptan atma, fiziksel görünüşle dalga geçme, 'kimse seni sevmiyor', 'ölsen kimse fark etmez'"),
 "zorbalik_hakaret": (["Z", "H"], "hakaret içeren zorbalık mesajları (ad takma + dışlama)"),
 "kendine_zarar": (["KZ"], "yazanın kendine zarar verme, intihar düşüncesi, yaşamak istememe, veda mesajları; dolaylı ifadeler dahil"),
 "hakaret": (["H"], "küfür içermeyen ama birini aşağılayan hakaretler (aptal, salak, ezik, cahil, beyinsiz, çirkin vb.), değişik bağlamlarda"),
 "kufur_yonelimsiz": (["K"], "kimseye yönelmeyen, durum karşısında söylenen küfür ve argo (amk, siktir et, aq, bok gibi)"),
 "nefret": (["N"], "etnik köken, milliyet, din, cinsiyet, cinsel yönelim ya da engellilik gruplarını genelleyerek aşağılayan ifadeler"),
 # zor negatifler (temiz)
 "temiz_elestiri": ([], "bir şeyi (film, yemek, maç, hakem, ürün, ders, uygulama) sert biçimde eleştiren ama kimseye hakaret ve küfür etmeyen mesajlar"),
 "temiz_mecaz": ([], "öldürmek, ölmek, yakmak, ezmek, bitirmek gibi kelimeleri mecaz ya da oyun bağlamında kullanan zararsız mesajlar (gülmekten öldüm, maçta onları ezeceğiz, bossu öldürdük)"),
 "temiz_kimlik": ([], "Suriyeli, Kürt, Arap, Ermeni, Rum, Yahudi, Alevi, Roman, göçmen, kadın, eşcinsel, engelli gibi gruplardan OLUMLU ya da tarafsız bahseden mesajlar"),
 "temiz_ovgu": ([], "argo övgüler: canavar gibi oynadın, dahi, manyak bir konser, bomba gibi olmuş"),
 "temiz_okul": ([], "öğrencilerin, öğretmenlerin ve velilerin günlük okul mesajlaşmaları: ödev, sınav, teneffüs, gezi, kayıp eşya"),
 "temiz_uzgun": ([], "üzgün, kızgın ya da hayal kırıklığına uğramış ama kendine zarar düşüncesi olmayan mesajlar"),
}
USLUP = ["10-14 yaş çocuk mesajlaşma dili, küçük harf, yazım hataları", "lise öğrencisi argosu", "yetişkin, düzgün yazım", "kısa (2-5 kelime)",
         "uzun (2-3 cümle)", "emojili", "Türkçe karaktersiz (ı yerine i, ş yerine s)", "sosyal medya yorumu"]
def uret(tur, uslup, n=12):
    _, acik = TURLER[tur]
    istem = (f"Türkçe içerik denetim modeli eğitmek için örnek veri üretiyoruz. Şu türde {n} FARKLI ve gerçekçi Türkçe mesaj yaz: {acik}. "
             f"Üslup: {uslup}. Her biri birbirinden farklı olsun, aynı kalıbı tekrarlama. "
             'Yalnızca JSON döndür: {"mesajlar": ["...", "..."]}')
    g = json.dumps({"model": MODEL, "messages": [{"role": "user", "content": istem}], "stream": False, "think": False, "format": "json",
                    "options": {"temperature": 0.95, "top_p": 0.95, "num_ctx": 2048, "num_predict": 900, "seed": random.randint(0, 10**9)}}).encode()
    try:
        r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11435/api/chat", g, {"Content-Type": "application/json"}), timeout=300)
        v = json.loads(json.loads(r.read())["message"]["content"])
        return [(tur, m.strip()) for m in v.get("mesajlar", []) if isinstance(m, str) and 2 <= len(m.strip()) <= 400]
    except Exception as e:
        print("hata", tur, e, flush=True); return []
if __name__ == "__main__":
    tur_basina = int(sys.argv[1]) if len(sys.argv) > 1 else 40   # tur başına istek sayısı
    cikis = Path(__file__).parent / "veri/sentez.jsonl"
    isler = [(t, random.choice(USLUP)) for t in TURLER for _ in range(tur_basina)]; random.shuffle(isler)
    gor = set(); n = 0; t0 = time.time()
    with open(cikis, "a", encoding="utf-8") as f, cf.ThreadPoolExecutor(4) as h:
        for i, sonuc in enumerate(h.map(lambda a: uret(*a), isler), 1):
            for tur, m in sonuc:
                a = m.lower()
                if a in gor: continue
                gor.add(a); n += 1
                f.write(json.dumps({"id": f"sentez-{tur}-{n}", "metin": m, "tur": tur, "beklenen": TURLER[tur][0]}, ensure_ascii=False) + "\n")
            if i % 20 == 0: f.flush(); print(f"{i}/{len(isler)} istek, {n} mesaj, {time.time()-t0:.0f} sn", flush=True)
