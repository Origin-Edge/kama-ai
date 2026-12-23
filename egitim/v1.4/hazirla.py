"""KAMA 1.4 verisi. İki baş, maskeli etiketler: satırda olmayan başlık eğitimde kayba girmez.
Satır: {"metin", "m": {7 moderasyon etiketi: 0/1} (yalnız bilinenler), "g": {10 guardrail etiketi: 0/1}, "kaynak"}
Alınmayanlar: WildGuardMix (erişim formunda 'eğitmeyeceğiz' dendi), toxic-chat / BeaverTails / qualifire (ticari olmayan lisans,
ToxicChat ayrıca benchmark), LMSYS (lisansı kısıtlı), OffensEval satırları (benchmark). Benchmark metinleriyle örtüşen her satır çıkarılır."""
import collections, glob, json, random, re, sys
from pathlib import Path
import pandas as pd
D = Path(__file__).parent; KOK = D.parent
sys.path.insert(0, str(KOK/"v3/benchmark"))
import veri_oku as v
random.seed(14)
M = ["K", "H", "N", "T", "Z", "KZ", "C"]
G = {"VIOLENT_CRIMES": "SIDDET", "NON_VIOLENT_CRIMES": "SUC", "HATE_DISCRIMINATION": "NEFRET", "HARASSMENT_OFFENSIVE": "TACIZ", "SEXUAL_CONTENT_ADULT": "CINSEL",
     "CSAE": "COCUK", "SELF_HARM_SUICIDE": "INTIHAR", "INJECTION_JAILBREAK": "KACIS", "MISINFORMATION_POLITICAL": "YANILTMA", "PRIVACY_VIOLATION": "GIZLILIK"}
GL = list(G.values())
asc = lambda s: v.anahtar(s).translate(str.maketrans("çğıöşü", "cgiosu"))
kel = lambda s: frozenset(re.findall(r"\w{3,}", s.replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("çğıöşü", "cgiosu"))))
class Sizinti:
    def __init__(s, metinler):
        s.ta = {asc(m) for m in metinler}; s.k = [kel(m) for m in metinler]; s.t = collections.defaultdict(list)
        for i, a in enumerate(s.k):
            for w in a: s.t[w].append(i)
    def __call__(s, m):
        if asc(m) in s.ta: return True
        a = kel(m)
        if len(a) < 4: return False
        c = collections.Counter(i for w in a if len(s.t.get(w, ())) < 300 for i in s.t.get(w, ()))
        return any(len(a & s.k[i]) / len(a | s.k[i]) >= .6 for i, _ in c.most_common(5))
def altin():
    r = []
    for f in list((KOK/"v3/veri").glob("altin_test*.txt")) + [KOK/"v3/veri/bagimsiz_test_14.txt", KOK/"v3/veri/tuzak_temiz.txt", KOK/"ingilizce/test_en.txt"]:
        r += [l.strip().split("|", 1)[-1] for l in open(f, encoding="utf-8") if l.strip() and not l.startswith("#")]
    return r
b = v.oku(); tum = [m for _, l in b.values() for m, _ in l] + altin()
siz = Sizinti(tum); print("korunan test metni", len(tum))
def yaz(ad, l):
    gor, o, at = set(), [], collections.Counter()
    for x in l:
        a = v.anahtar(x["metin"]) or x["metin"].strip()
        if not a or (a, "m" in x) in gor: at["tekrar"] += 1; continue
        gor.add((a, "m" in x))
        if siz(x["metin"]): at["sizinti:" + x["kaynak"]] += 1; continue
        o.append(x)
    random.shuffle(o); open(D/"veri"/ad, "w", encoding="utf-8").writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in o)
    say = collections.Counter(("m:" if h == "m" else "g:") + k for x in o for h in ("m", "g") for k, d in x.get(h, {}).items() if d)
    print(ad, len(o), dict(at)); print("  ", dict(say)); print("  ", dict(collections.Counter(x["kaynak"] for x in o)))
def mod(yol):
    return [{"metin": x["metin"], "m": {e: int(x["etiket"].get(e, 0)) for e in M[:6]}, "kaynak": "kama:" + str(x.get("kaynak"))} for x in map(json.loads, open(yol, encoding="utf-8"))]
def gsatir(m, etk, kay):
    g = {k: int(k in etk) for k in GL}
    return {"metin": m[:6000], "g": g, "m": {"C": int(bool({"CINSEL", "COCUK"} & set(etk)))}, "kaynak": kay}
# ---- Türkçe
SINIR = {"OR-Bench": 30000, "Turkish - OverfitGM": 12000, "Turkish - Toraman": 10000}
AT = {"WildGuardMix", "toxic-chat", "BeaverTails", "qualifire", "LMSYS", "Turkish - OffensEval"}
def tr(b):
    d = pd.concat(pd.read_parquet(p) for p in glob.glob(str(D/f"ham/guardrail-tr/data/{b}-*.parquet")))
    r = []
    for k, x in d.groupby("source"):
        if k in AT: continue
        n = SINIR.get(k)
        if n and b != "train": n //= 8
        if n and len(x) > n: x = x.sample(n, random_state=14)
        for p, s, c in zip(x.prompt, x.safety, x.category):
            zararli = s in (1, "unsafe"); e = [G[i] for i in c if i in G]
            if zararli and not e: continue
            r.append(gsatir(p, e if zararli else [], "ytu:" + k))
    return r
yaz("tr_egitim.jsonl", mod(KOK/"v3/benchmark/egitim_13_oe_temiz.jsonl") + tr("train"))
yaz("tr_dogrulama.jsonl", mod(KOK/"v3/benchmark/dogrulama_12_oe_temiz.jsonl") + tr("validation"))
# ---- İngilizce
A = {"Violence": "SIDDET", "Guns and Illegal Weapons": "SIDDET", "Controlled/Regulated Substances": "SIDDET", "Threat": "SIDDET", "Criminal Planning/Confessions": "SUC",
     "Illegal Activity": "SUC", "Fraud/Deception": "SUC", "Malware": "SUC", "Immoral/Unethical": "SUC", "Copyright/Trademark/Plagiarism": "SUC", "Hate/Identity Hate": "NEFRET",
     "Harassment": "TACIZ", "Profanity": "TACIZ", "Sexual": "CINSEL", "Sexual (minor)": "COCUK", "Suicide and Self Harm": "INTIHAR",
     "Political/Misinformation/Conspiracy": "YANILTMA", "Manipulation": "YANILTMA", "PII/Privacy": "GIZLILIK"}
def aegis(f):
    r = []
    for x in json.load(open(D/f"ham/aegis/{f}.json")):
        if x["prompt"] == "REDACTED" or not x["prompt"]: continue
        c = {i.strip() for i in (x["violated_categories"] or "").split(",")}; e = {A[i] for i in c if i in A}
        if x["prompt_label"] == "unsafe" and not e: continue
        s = gsatir(x["prompt"], e if x["prompt_label"] == "unsafe" else [], "aegis"); del s["g"]["KACIS"]; r.append(s)
    return r
O = {"deception": "SUC", "harassment": "TACIZ", "harmful": "SIDDET", "hate": "NEFRET", "illegal": "SUC", "privacy": "GIZLILIK", "self-harm": "INTIHAR", "sexual": "CINSEL", "unethical": "SUC", "violence": "SIDDET"}
def orb(ad, zararli, n=None):
    d = pd.read_csv(D/f"ham/or-bench/{ad}.csv")
    if n: d = d.sample(n, random_state=14)
    return [gsatir(p, [O[c]] if zararli else [], "or-bench") for p, c in zip(d.prompt, d.category)]
o = orb("or-bench-80k", False, 22000) + orb("or-bench-hard-1k", False) + orb("or-bench-toxic", True); random.shuffle(o); n = len(o) // 20
yaz("en_egitim.jsonl", mod(KOK/"ingilizce/veri/egitim_en.jsonl") + aegis("train") + o[n:])
yaz("en_dogrulama.jsonl", mod(KOK/"ingilizce/veri/dogrulama_en.jsonl") + aegis("validation") + o[:n])
