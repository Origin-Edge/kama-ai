"""Toygar 'saldırgan' örneklerine türünü mevcut modelle atar (TEMIZ hariç en olası sınıf).
Model 'zararsız' bulduğu (TEMIZ olasılığı > 0.9) örnekler belirsiz sayılıp atlanır."""
import json, torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer
yol = "model/kama-v2"
tok = AutoTokenizer.from_pretrained(yol); m = AutoModelForSequenceClassification.from_pretrained(yol).eval().cuda()
S = [m.config.id2label[i] for i in range(m.config.num_labels)]
kucuk = lambda s: s.replace("İ", "i").replace("I", "ı").lower()
v = [json.loads(l) for l in open("veri/toygar_saldirgan_etiketsiz.jsonl", encoding="utf-8")]
cikti, atlanan, say = [], 0, {}
with torch.inference_mode():
    for i in range(0, len(v), 128):
        parca = v[i:i+128]
        k = tok([kucuk(x["metin"]) for x in parca], padding=True, truncation=True, max_length=128, return_tensors="pt").to("cuda")
        for x, p in zip(parca, torch.softmax(m(**k).logits.float(), -1).tolist()):
            if p[0] > 0.9: atlanan += 1; continue
            j = 1 + max(range(3), key=lambda a: p[1 + a]); x["etiket"] = S[j]; say[S[j]] = say.get(S[j], 0) + 1; cikti.append(x)
import random; random.seed(7); random.shuffle(cikti)
with open("veri/toygar_saldirgan_etiketli.jsonl", "w", encoding="utf-8") as f:
    for x in cikti: f.write(json.dumps(x, ensure_ascii=False) + "\n")
print("etiketlenen", len(cikti), say, "· atlanan (çok emin temiz)", atlanan)
