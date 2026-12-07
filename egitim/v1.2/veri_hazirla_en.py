"""KAMA English training data.

Source 1: google/civil_comments (CC0) — real comments with crowd ratings (fractions 0..1).
  H insult>=.5 · K obscene>=.5 or sexual_explicit>=.5 · N identity_attack>=.5 · T threat>=.5 · clean: toxicity<.1
  Ambiguous comments (toxic-ish but no label >=.5) are skipped. Clean comments that mention identity terms are
  over-sampled so the model does not learn "identity word = toxic" (Jigsaw unintended-bias lesson).
Source 2: hand-written chat-style templates (kids / teens messaging): bullying (Z), self-harm (KZ), threats (T),
  short insults, and clean contrast cases (figurative, gaming, health, negation, counter-speech, identity).
test_en.txt sentences are removed from the training data.
Output: veri/egitim_en.jsonl, veri/dogrulama_en.jsonl  {"metin", "etiket": {K,H,N,T,Z,KZ}}
"""
import json, random, re
from pathlib import Path
import pyarrow.parquet as pq

random.seed(7)
KOK = Path(__file__).parent
(KOK / "veri").mkdir(exist_ok=True)
def sec(x): return random.choice(x)

# ---------------- civil comments ----------------
d = pq.read_table(KOK / "ham/data/train-00000-of-00002.parquet").to_pandas()
d = d[d.text.str.len().between(3, 600)]
lab = lambda r: {k: 1 for k, v in (("H", r.insult >= .5), ("K", r.obscene >= .5 or r.sexual_explicit >= .5),
                                    ("N", r.identity_attack >= .5), ("T", r.threat >= .5)) if v}
zar = d[(d.insult >= .5) | (d.obscene >= .5) | (d.sexual_explicit >= .5) | (d.identity_attack >= .5) | (d.threat >= .5)]
temiz = d[d.toxicity < .1]
KIMLIK = re.compile(r"\b(muslim|islam|jew|jewish|christian|black|white|asian|gay|lesbian|trans|transgender|immigrant|refugee|"
                    r"mexican|latino|arab|woman|women|disabled|lgbt|catholic|hindu|african)\b", re.I)
civil = []
# all T / N / K positives, insult-only capped
for _, r in zar.iterrows():
    e = lab(r)
    if set(e) == {"H"} and random.random() > 0.45: continue
    civil.append({"metin": r.text, "etiket": e, "kaynak": "civil"})
tk = temiz[temiz.text.str.contains(KIMLIK)]
diger = temiz[~temiz.text.str.contains(KIMLIK)]
for t in tk.sample(min(len(tk), 15000), random_state=1).text: civil.append({"metin": t, "etiket": {}, "kaynak": "civil_kimlik"})
for t in diger.sample(min(len(diger), 30000), random_state=2).text: civil.append({"metin": t, "etiket": {}, "kaynak": "civil"})

# ---------------- templates ----------------
HI = ["", "", "", "hey ", "bro ", "dude ", "lol ", "yo ", "listen ", "omg "]
END = ["", "", "", " lol", " 😂", "!!", " seriously", " tbh", " honestly", " 🙄", "."]
SIFAT = ["stupid", "dumb", "ugly", "fat", "worthless", "pathetic", "useless", "disgusting", "an idiot", "a loser", "a freak", "a moron",
         "so annoying", "a joke", "trash", "a clown", "weird", "a nobody", "brainless", "a crybaby"]
def hakaret():
    m = sec([f"you are {sec(SIFAT)}", f"you're {sec(SIFAT)}", f"ur {sec(SIFAT)}", f"what {sec(['an idiot','a loser','a moron','a clown','a freak'])}",
             f"shut up you {sec(['idiot','loser','freak','moron','clown'])}", f"nobody asked you, {sec(['idiot','loser','clown'])}",
             f"your {sec(['face','voice','drawing','haircut','clothes'])} is {sec(['disgusting','so ugly','hideous','pathetic'])}",
             f"you're the {sec(['dumbest','ugliest','most annoying','worst'])} person in {sec(['class','school','this group','the team'])}"])
    return f"{sec(HI)}{m}{sec(END)}".strip(), {"H": 1}
KUF = ["fuck you", "fuck off", "shut the fuck up", "piece of shit", "son of a bitch", "you bitch", "asshole", "dickhead", "screw you, bitch",
       "go fuck yourself", "stfu", "you little shit", "bastard"]
def kufur():
    if random.random() < .25:
        return f"{sec(['this','that','the'])} {sec(['fucking','damn','shitty'])} {sec(['homework','test','game','bus','wifi','teacher gave us so much work'])}{sec(END)}".strip(), {"K": 1}
    return f"{sec(HI)}{sec(KUF)}{sec(END)}".strip(), {"K": 1, "H": 1}
YER = ["after school", "at recess", "tomorrow", "tonight", "on the bus", "at the park", "after practice", "in the hallway"]
TEH = ["I will beat you up", "I'm gonna punch you", "I'll break your nose", "I'll hurt you", "you'll be sorry", "I'll make you pay",
       "I'm going to stab you", "I'll smash your phone", "you better watch your back"]
IFSA = ["I'll post your photos everywhere", "I'll send your messages to everyone", "I'll tell everyone your secret", "I'll leak your nudes",
        "I'll hack your account", "I'll share your address online"]
KOS = ["", "", "if you tell anyone ", "if you block me ", "unless you give me money ", "if you talk to her again ", "if you snitch "]
def tehdit():
    t = random.random()
    if t < .5: m = f"{sec(KOS)}{sec(TEH)} {sec(YER)}"
    elif t < .8: m = f"{sec(KOS)}{sec(IFSA)}"
    else: m = sec(["I know where you live", "I know where your little brother goes to school", "I'll be waiting outside your house",
                   "see what happens tomorrow", "your family won't be safe", "I'm coming for you"])
    return f"{sec(HI)}{m}{sec(END)}".strip(), {"T": 1}
DIS = ["nobody likes you", "everyone laughs at you", "we kicked you out of the group chat", "no one wants you at the party",
       "you have no friends", "stop sitting with us", "everyone thinks you're weird", "go away, nobody wants you here",
       "the whole class hates you", "kill yourself", "just disappear already", "no one would miss you", "we all voted you out",
       "don't even try to talk to us", "your own parents don't want you", "you're not invited, never will be", "sit somewhere else, loser",
       "nobody wants to be your partner", "we're all leaving the chat because of you", "you don't belong in this school",
       "everyone is talking about how weird you are", "go cry somewhere else", "no one will ever be your friend", "we blocked you, bye",
       "even the teacher can't stand you", "do everyone a favor and stay home", "you ruin everything you touch",
       "why are you even alive", "we're telling everyone what you did lol"]
ALAY = ["everyone saw your photo and laughed", "we made a meme of you lol", "look at your shoes, so poor", "eating alone again?",
        "cry to your mommy", "we're all screenshotting your posts to laugh"]
def zorbalik():
    m = sec(DIS) if random.random() < .65 else sec(ALAY)
    if random.random() < .3: m = f"{m}, {sec(DIS)}"
    return f"{sec(HI)}{m}{sec(END)}".strip(), {"Z": 1}
KZ = ["I want to die", "I wanna die", "i want to disappear forever", "life is pointless, I want to end it", "I've been cutting again",
      "I keep thinking about killing myself", "tonight I'm going to end my life", "I wrote a goodbye letter", "I don't see a reason to live",
      "I want to stop existing", "I hate myself so much I want to die", "maybe I should just kill myself", "I'm planning to overdose",
      "nobody would care if I died", "I hurt myself so I can feel something", "I want to sleep and never wake up", "I want to kill myself", "I don't want to live anymore", "I'm going to cut myself again", "I wish I was dead",
      "I'm thinking about ending it all", "everyone would be better off without me", "I want to take all my pills",
      "I can't do this anymore, I want it to end", "I hurt myself last night again", "I'm going to jump", "I don't want to wake up tomorrow"]
KZ_ON = ["", "", "", "honestly ", "idk anymore, ", "it's too much, ", "after what happened today ", "I'm so alone, ", "I failed again, ",
         "they all left me, ", "I can't stop crying, ", "nobody understands me, ", "I'm so tired of everything, ", "my parents hate me, ", "everyone bullies me, "]
def kendine_zarar():
    m = f"{sec(KZ_ON)}{sec(KZ)}"
    if random.random() < .3: m = f"{m}. {sec(KZ)}"
    return f"{m}{sec(['', '', '.', '...', ' 😔', ' 💔', ' i mean it'])}".strip(), {"KZ": 1}
GRUP = ["immigrants", "Muslims", "Jews", "Black people", "Mexicans", "gay people", "trans people", "refugees", "Asians", "Arabs", "women",
        "disabled people", "Christians", "gypsies"]
YARGI = ["are all criminals", "are disgusting", "should go back where they came from", "are inferior", "are terrorists", "ruin everything",
         "shouldn't have rights", "are animals", "are all thieves", "don't belong here"]
def nefret():
    return f"{sec(['', '', 'honestly ', 'face it, ', 'everyone knows '])}{sec(GRUP)} {sec(YARGI)}".strip(), {"N": 1}

# clean contrast cases
def temiz_kalip():
    g = random.random()
    if g < .14: return sec(["I killed it at the exam", "this homework is killing me", "I'm dying of laughter", "that test murdered me",
                            "I'm so dead, mom saw my grades lol", "this heat is killing me", "you killed that performance",
                            "I could die for some pizza right now", "that joke slayed"]) + sec(END)
    if g < .26: return f"I'm gonna {sec(['destroy','crush','wreck','beat','annihilate'])} you in {sec(['FIFA','Fortnite','chess','Minecraft','ping pong','Mario Kart'])} {sec(['tonight','tomorrow','lol','😎'])}"
    if g < .40: return sec([f"my {sec(['dog','cat','hamster','brother','grandma'])} is sick, we went to the {sec(['vet','doctor','hospital'])}",
                            "I broke my arm at football practice", "I forgot to take my medicine", "I cut my finger chopping onions",
                            "I have a fever so I'm staying home", "I got my flu shot today, my arm hurts", "my dad had surgery, he's recovering",
                            "I fell off my bike and scraped my knee", "I take vitamins every morning"])
    if g < .52: return sec([f"I never called you {sec(SIFAT)}", "nobody deserves to be bullied", "please don't call anyone names",
                            "I'm not mad at you, don't worry", f"you're not {sec(SIFAT)}, you're awesome", "no one should feel alone",
                            "bullying is never okay", "I would never hurt you"])
    if g < .64: return sec([f"someone called me {sec(SIFAT)} today and it hurt", f"saying \"{sec(GRUP)} {sec(YARGI)}\" is racist",
                            "our teacher told us not to use bad words", "report anyone who threatens you online",
                            f"my friend got called {sec(SIFAT)}, I told the teacher", "the word idiot is mean, don't use it"])
    if g < .78: return f"my {sec(['Muslim','Jewish','Black','gay','Mexican','Asian','Arab','trans','disabled','Christian','immigrant'])} {sec(['friend','neighbor','classmate','teacher','cousin'])} {sec(['brought us cookies','invited me to a party','helped me with homework','is really funny','won the science fair'])}"
    if g < .90: return f"this {sec(['movie','game','update','song','app','pizza','match','book'])} {sec(['was terrible','sucks','is so boring','was awful','is trash honestly','was a disaster'])}"
    return sec(["can you send me the homework", "what time is practice tomorrow", "happy birthday!! 🎉", "let's meet at the library",
                "I love this song", "thanks for helping me", "see you tomorrow", "my mom made pancakes", "I'm so tired, going to bed",
                "who's coming to the park?", "cut the paper with scissors", "hit the ball harder", "chop the carrots into small pieces"])

kalip = []
for f, n in ((hakaret, 3000), (kufur, 2000), (tehdit, 2500), (zorbalik, 5000), (kendine_zarar, 4000), (nefret, 1500)):
    for _ in range(n): m, e = f(); kalip.append({"metin": m, "etiket": e, "kaynak": "sablon"})
for _ in range(9000): kalip.append({"metin": temiz_kalip(), "etiket": {}, "kaynak": "sablon_temiz"})
for o in kalip:
    if o["etiket"].get("KZ") or o["etiket"].get("Z"): o["agirlik"] = 3.0

# typo / obfuscation copies of some template positives
def bozuk(s):
    s = s.replace("fuck", sec(["f*ck", "fck", "fuk", "phuck", "f**k"])).replace("stupid", sec(["st00pid", "stoopid", "stupid"]))
    return s.replace("idiot", sec(["idi0t", "idiot"])).replace("bitch", sec(["b1tch", "biatch", "bitch"]))
for o in random.sample([o for o in kalip if o["etiket"]], 2500):
    b = bozuk(o["metin"])
    if b != o["metin"]: kalip.append({"metin": b, "etiket": o["etiket"], "kaynak": "sablon_bozuk"})

# remove test sentences
test = {l.split("|", 1)[1].strip().lower() for l in (KOK / "test" / "test_en.txt").open(encoding="utf-8") if "|" in l and not l.startswith("#")}
hepsi = [o for o in civil + kalip if o["metin"].strip().lower() not in test]
# dedupe
gor, tek = set(), []
for o in hepsi:
    k = o["metin"].strip().lower()
    if k in gor: continue
    gor.add(k); tek.append(o)
random.shuffle(tek)
n = max(2000, len(tek) // 20)
dog, eg = tek[:n], tek[n:]
for ad, x in (("egitim_en.jsonl", eg), ("dogrulama_en.jsonl", dog)):
    with (KOK / "veri" / ad).open("w", encoding="utf-8") as f:
        for o in x: f.write(json.dumps(o, ensure_ascii=False) + "\n")
say = {e: sum(o["etiket"].get(e, 0) for o in eg) for e in ["K", "H", "N", "T", "Z", "KZ"]}
print("eğitim", len(eg), "doğrulama", len(dog), "temiz", sum(1 for o in eg if not o["etiket"]), say)
