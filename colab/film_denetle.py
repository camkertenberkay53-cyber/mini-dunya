"""Bitmiş filmin HER çekimini denetler: (1) Gemini'ye tam boy kareler + özel evet/hayır soruları, (2) gözle bakmak için 2x2 büyük sayfalar.
python3 colab/film_denetle.py FILM.mp4 CIKTI_KLASORU"""
import base64, json, os, subprocess, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor as T
os.chdir("/content/md2"); sys.path.insert(0, "ai_motor"); import kurgu2 as K
from hakem import _anahtar, MODELLER
F, C = sys.argv[1:3]; os.makedirs(C, exist_ok=True); L = K.zamanla()[0]; a = _anahtar(); G = "/content/fd"; os.makedirs(G, exist_ok=True)
S = ["Any flag, banner, shield, cloth or tent showing a crescent, star, cross, letter or any other emblem? (plain coloured cloth is fine; ignore the thin gold/blue/red map outlines and text cards drawn on top)",
     "Any modern object: car, truck, wheeled vehicle that is not a wooden cart, satellite dish, air conditioner, antenna, lamp post, electric pole or wire, asphalt road, tractor, plastic, glass window, modern roof?",
     "Any person or horse merged with another, with extra or missing legs/arms/heads, a headless rider, a horse without rider body fused, a floating limb?",
     "Any object floating in the air, weapon not held by anyone, or shape that is not a real thing?",
     "Anyone in modern clothes, uniform, baseball or wide-brimmed hat?"]


def sor(i, o):
    n = [f"{G}/{i:03d}_{j}.jpg" for j in range(3)]
    for j, y in enumerate(n):
        if not os.path.exists(y): subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{o['bas'] + o['sn'] * (.12, .5, .88)[j]:.3f}", "-i", F, "-frames:v", "1", "-q:v", "2", y])
    m = "Three full-size frames (start, middle, end) of ONE shot from a film set in the year 1402. Zoom in mentally on every small detail, also the far background and the edges. For each question answer strictly.\n" + "\n".join(f"{k + 1}. {q}" for k, q in enumerate(S)) + '\nReturn ONLY JSON: [{"no":1,"cevap":"EVET|HAYIR","guven":0-10,"kare":1-3,"yer":"x,y as 0-1 fractions","not":"kısa Türkçe"}]'
    g = {"contents": [{"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(y, "rb").read()).decode()}} for y in n] + [{"text": m}]}], "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    for md in MODELLER * 2:
        try:
            r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{md}:generateContent", data=json.dumps(g).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": a})
            c = json.loads(json.loads(urllib.request.urlopen(r, timeout=150).read())["candidates"][0]["content"]["parts"][0]["text"]); return i, o, [x for x in c if str(x["cevap"]).upper().startswith("E") and float(x.get("guven", 10)) >= 5]
        except Exception as h: s = type(h).__name__
    return i, o, s


R = sorted(T(6).map(lambda x: sor(*x), enumerate(L)), key=lambda x: x[0]) if False else list(T(6).map(lambda x: sor(*x), enumerate(L)))
with open(C + "/denetim.txt", "w") as f:
    for i, o, c in R:
        b = f"{i:03d} {int(o['bas'] // 60)}:{o['bas'] % 60:04.1f} {o['parca']} {o['ad']}"
        if isinstance(c, str): f.write(b + " CEVAP YOK " + c + "\n"); continue
        for x in c: f.write(f"{b} S{x['no']} g{x.get('guven')} k{x.get('kare')} ({x.get('yer')}) {x.get('not')}\n")
from PIL import Image, ImageDraw, ImageFont
fo = ImageFont.load_default(28)
for s in range(0, len(L), 4):
    P = Image.new("RGB", (1920, 1080)); d = ImageDraw.Draw(P)
    for q, (i, o, c) in enumerate(R[s:s + 4]):
        P.paste(Image.open(f"{G}/{i:03d}_1.jpg").resize((960, 540), Image.LANCZOS), (q % 2 * 960, q // 2 * 540)); d.text((q % 2 * 960 + 8, q // 2 * 540 + 4), f"{i} {o['ad']}", fill="yellow", font=fo, stroke_width=3, stroke_fill="black")
    P.save(f"{C}/S{s // 4:02d}.jpg", quality=90)
print("DENETIM_BITTI", len(L), "çekim", sum(1 for r in R if r[2]), "işaretli", sum(isinstance(r[2], str) for r in R), "cevapsız")
