"""KAMA 1.4 ağı: kodlayıcı 768 → CLS → Dropout 0.1 → Linear 768→256 → GELU → 7 moderasyon + 10 guardrail → sigmoid (17 olasılık)."""
import json
from pathlib import Path
import torch
from transformers import AutoConfig, AutoModel, AutoTokenizer
MOD = ["K", "H", "N", "T", "Z", "KZ", "C"]
GRD = ["SIDDET", "SUC", "NEFRET", "TACIZ", "CINSEL", "COCUK", "INTIHAR", "KACIS", "YANILTMA", "GIZLILIK"]

class Kama14(torch.nn.Module):
    def __init__(s, kodlayici, gizli=256, birak=0.1):
        super().__init__()
        s.kodlayici = kodlayici; b = kodlayici.config.hidden_size
        s.birak = torch.nn.Dropout(birak); s.ara = torch.nn.Linear(b, gizli); s.gelu = torch.nn.GELU()
        s.moderasyon = torch.nn.Linear(gizli, len(MOD)); s.guardrail = torch.nn.Linear(gizli, len(GRD))
    def forward(s, input_ids, attention_mask):
        h = s.kodlayici(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state[:, 0]
        h = s.gelu(s.ara(s.birak(h)))
        return torch.cat([s.moderasyon(h), s.guardrail(h)], -1)
    def kaydet(s, d, tok, ek):
        from safetensors.torch import save_file
        d = Path(d); d.mkdir(parents=True, exist_ok=True)
        save_file({k: v.detach().cpu().contiguous().clone() for k, v in s.state_dict().items()}, str(d/"model.safetensors"))
        s.kodlayici.config.save_pretrained(d); tok.save_pretrained(d)
        (d/"kama14.json").write_text(json.dumps({"moderasyon": MOD, "guardrail": GRD, **ek}, ensure_ascii=False, indent=1))

def taban(yol):
    k = {"add_pooling_layer": False} if AutoConfig.from_pretrained(yol).model_type in ("bert", "roberta") else {}
    return Kama14(AutoModel.from_pretrained(yol, dtype=torch.float32, attn_implementation="sdpa", **k)), AutoTokenizer.from_pretrained(yol)

def yukle(d):
    from safetensors.torch import load_file
    c = AutoConfig.from_pretrained(d); k = {"add_pooling_layer": False} if c.model_type in ("bert", "roberta") else {}
    m = Kama14(AutoModel.from_config(c, attn_implementation="sdpa", **k)); m.load_state_dict(load_file(str(Path(d)/"model.safetensors")))
    return m.eval(), AutoTokenizer.from_pretrained(d), json.loads((Path(d)/"kama14.json").read_text())

def duzelt(s, kucuk):
    s = " ".join((s or "").split())
    return s.replace("İ", "i").replace("I", "ı").lower() if kucuk else s
