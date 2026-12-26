"""Bir karakterin referansı + filmde geçtiği kareler tek sayfada. python3 colab/karakter_bak.py KLASOR fatih CIKTI.jpg"""
import glob, json, os, sys
from PIL import Image, ImageDraw
K, ad, C = sys.argv[1:4]; Y = [f"{K}/ref_{ad}.jpg"]
for j in sorted(glob.glob(K + "/*_kare.jpg.kimlik.json")):
    if ad in open(j).read(): Y.append(j[:-len(".kimlik.json")])
Y = [y for y in Y if os.path.exists(y)][:12]; print(len(Y), [os.path.basename(y) for y in Y], [Image.open(y).size for y in Y[:3]])
S = Image.new("RGB", (4 * 640, -(-len(Y) // 4) * 640)); d = ImageDraw.Draw(S)
for i, y in enumerate(Y):
    im = Image.open(y).convert("RGB"); im.thumbnail((640, 620)); S.paste(im, (i % 4 * 640, i // 4 * 640)); d.text((i % 4 * 640 + 8, i // 4 * 640 + 622), os.path.basename(y), fill="white")
S.save(C, quality=92)
