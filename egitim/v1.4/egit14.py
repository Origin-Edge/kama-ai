import argparse, json, math, random, time
import torch
from transformers import get_cosine_schedule_with_warmup
from kama14 import MOD, GRD, taban, duzelt
a = argparse.ArgumentParser()
for x in ("temel", "egitim", "dogrulama", "cikti"): a.add_argument("--" + x, required=True)
a.add_argument("--kucuk", action="store_true"); a.add_argument("--tur", type=int, default=3); a.add_argument("--uzunluk", type=int, default=256)
a.add_argument("--jeton", type=int, default=6144); a.add_argument("--oran", type=float, default=2e-5); a.add_argument("--adim", type=int, default=0)
a = a.parse_args(); random.seed(14); torch.manual_seed(14); torch.set_float32_matmul_precision("high")
E = MOD + GRD; NM = len(MOD); C = "cuda"
model, tok = taban(a.temel); model.to(C)
def oku(y, n=0):
    o = [json.loads(l) for l in open(y, encoding="utf-8")]
    if n: o = o[:n]
    r = []
    for i in range(0, len(o), 4000):
        k = tok([duzelt(x["metin"], a.kucuk) for x in o[i:i+4000]], truncation=True, max_length=a.uzunluk)["input_ids"]
        for ids, x in zip(k, o[i:i+4000]):
            m, g = x.get("m", {}), x.get("g", {})
            r.append((ids, [m.get(e, -1) for e in MOD] + [g.get(e, -1) for e in GRD]))
    return r
eg, dg = oku(a.egitim, 4000 if a.adim else 0), oku(a.dogrulama, 1500 if a.adim else 0)
Y = torch.tensor([y for _, y in eg]); poz = (Y == 1).sum(0); bil = (Y >= 0).sum(0)
pw = (bil / poz.clamp(min=1)).sqrt().div(2).clamp(1, 6).to(C)
print(torch.cuda.get_device_name(0), "eğitim", len(eg), "doğrulama", len(dg), dict(zip(E, poz.tolist())), flush=True)
def partiler(v, jeton, karis):
    s = list(range(len(v)))
    if karis: random.shuffle(s)
    p = []
    for i in range(0, len(s), 4096):
        b = sorted(s[i:i+4096], key=lambda j: len(v[j][0])); g = []
        for j in b:
            if g and (len(g) + 1) * len(v[j][0]) > jeton or len(g) >= 64: p.append(g); g = []
            g.append(j)
        if g: p.append(g)
    if karis: random.shuffle(p)
    return p
def kur(v, g):
    u = math.ceil(max(len(v[j][0]) for j in g) / 8) * 8
    x = torch.full((len(g), u), tok.pad_token_id); m = torch.zeros_like(x)
    for i, j in enumerate(g): n = len(v[j][0]); x[i, :n] = torch.tensor(v[j][0]); m[i, :n] = 1
    return x.to(C), m.to(C), torch.tensor([v[j][1] for j in g], dtype=torch.float32)
@torch.no_grad()
def olas(v):
    model.eval(); P = torch.zeros(len(v), len(E))
    for g in partiler(v, 24576, False):
        x, m, _ = kur(v, g)
        with torch.autocast(C, dtype=torch.bfloat16): P[g] = model(x, m).float().sigmoid().cpu()
    return P
def f1(p, y, e): t = p >= e; tp = (t & (y == 1)).sum().item(); return 2 * tp / max(1, t.sum().item() + (y == 1).sum().item())
IZ = [i / 100 for i in range(10, 96, 2)]
def olc(P, Y):
    es, f = {}, {}
    for j, e in enumerate(E):
        b = Y[:, j] >= 0
        if (Y[b, j] == 1).sum() < 5: es[e] = .5; continue
        f[e], es[e] = max((f1(P[b, j], Y[b, j], i), i) for i in IZ)
    b = (Y[:, NM:] >= 0).any(1); z = (Y[b, NM:] == 1).any(1).int(); mx = P[b, NM:].max(1).values
    gf, ge = max((f1(mx, z, i), i) for i in IZ)
    return es, {k: round(v, 4) for k, v in f.items()}, round(gf, 4), ge
sade = [p for n, p in model.named_parameters() if n.startswith("kodlayici") and p.ndim > 1]; norm = [p for n, p in model.named_parameters() if n.startswith("kodlayici") and p.ndim <= 1]
bas = [p for n, p in model.named_parameters() if not n.startswith("kodlayici")]
opt = torch.optim.AdamW([{"params": sade, "weight_decay": .01}, {"params": norm, "weight_decay": 0}, {"params": bas, "lr": 1e-4}], lr=a.oran, fused=True)
par = [partiler(eg, a.jeton, True) for _ in range(a.tur)]; N = sum(map(len, par)); plan = get_cosine_schedule_with_warmup(opt, int(N * .05), N)
en, gec, t0, n = -1, [], time.time(), 0
for tur, p in enumerate(par, 1):
    model.train(); top = 0; tb = time.time()
    for i, g in enumerate(p, 1):
        x, m, y = kur(eg, g); y = y.to(C); mk = (y >= 0).float()
        with torch.autocast(C, dtype=torch.bfloat16): lg = model(x, m)
        k = torch.nn.functional.binary_cross_entropy_with_logits(lg.float(), y.clamp(min=0), pos_weight=pw, reduction="none") * mk
        kayip = k[:, :NM].sum() / mk[:, :NM].sum().clamp(min=1) + k[:, NM:].sum() / mk[:, NM:].sum().clamp(min=1)
        opt.zero_grad(set_to_none=True); kayip.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); plan.step()
        top += kayip.item(); n += len(g)
        if i % 250 == 0 or a.adim: print(f"tur {tur} {i}/{len(p)} kayıp {top/i:.4f} {n/(time.time()-t0):.0f} örnek/sn", flush=True)
        if a.adim and i >= a.adim: break
    P = olas(dg); es, f, gf, ge = olc(P, torch.tensor([y for _, y in dg]))
    sk = (sum(f.values()) / max(1, len(f)) + gf) / 2
    gec.append({"tur": tur, "kayip": round(top / i, 4), "f1": f, "guardrail_ikili_f1": gf, "secim": round(sk, 4), "sn": round(time.time() - tb)})
    print("TUR", json.dumps(gec[-1]), flush=True)
    if sk > en:
        en = sk; model.kaydet(a.cikti, tok, {"esikler": es, "guardrail_esik": ge, "kucuk": a.kucuk, "uzunluk": a.uzunluk, "temel": a.temel.split("/")[-1], "gecmis": gec})
    if a.adim: break
print(f"BITTI {(time.time()-t0)/60:.1f} dk, bellek {torch.cuda.max_memory_allocated()/1e9:.1f} GB", flush=True)
