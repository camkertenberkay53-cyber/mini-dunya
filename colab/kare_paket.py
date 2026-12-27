"""Flow'dan inen kareleri başlığından tanır, çekim adına çevirir (1920x1088), sayfa ve kart paketi yapar. python3 colab/kare_paket.py KLASOR ESLEME.json CIKTI_AD
ESLEME: {"cekim": "dosya adının başı"}; aynı baştan birden çoksa en yenisi. Paket: /content/CIKTI_AD.tar, sayfa: KLASOR/../CIKTI_AD.jpg"""
import glob, json, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageOps
K, E, A = sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3]; C = f"/content/{A}"; os.makedirs(C, exist_ok=True)
sade = lambda t: re.sub(r"[^a-z0-9]+", " ", os.path.basename(t).lower()).strip()
D = [f for f in glob.glob(K + "/*") if f.lower().endswith((".jpg", ".jpeg", ".png"))]; n = len(E); S = Image.new("RGB", (4 * 480, -(-n // 4) * 272)); yok = []; L = []
for i, (ad, b) in enumerate(E.items()):
    uzun = [c for c in E.values() if c != b and c.startswith(b)]                          # daha uzun başlık başka çekime aitse karışmasın
    y = sorted((f for f in D if sade(f).startswith(b) and not any(sade(f).startswith(c) for c in uzun)), key=lambda f: ("_2k" in f.lower(), os.path.getmtime(f)))                # 2K kopya 1K kopyanın önüne geçer
    if not y: yok.append(ad); continue
    im = Image.open(y[-1]).convert("RGB"); k = ImageOps.fit(im, (1920, 1088), Image.LANCZOS); k.save(f"{C}/{ad}.jpg", quality=97); L.append(f"{ad} {im.size} x (1 aday)"); print(ad, im.size, os.path.basename(y[-1])[:50], "(%d aday)" % len(y))
    k = k.resize((480, 272)); ImageDraw.Draw(k).text((8, 6), ad, fill="yellow"); S.paste(k, (i % 4 * 480, i // 4 * 272))
open(f"{C}/boyut.txt", "w").write("\n".join(L)); S.save(f"{K}/../{A}.jpg", quality=92); subprocess.run(f"cd {C} && tar -cf /content/{A}.tar *.jpg boyut.txt", shell=True, check=True); print("PAKET", n - len(yok), "YOK:", yok)
