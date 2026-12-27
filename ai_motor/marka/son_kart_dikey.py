"""Shorts kapanış kartı (1080x1920): HS mührü, HARP SİNEMASI, ABONE OLUN. python3 ai_motor/marka/son_kart_dikey.py → son_kart_9x16.png
Alt ~%20 ve sağ kenar YouTube düğmelerine ayrılır; yazılar ortada."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
B = os.path.dirname(os.path.abspath(__file__)); Y = B + "/../yazitipi/"; W, H = 1080, 1920
def yt(ad, boy, kal):
    f = ImageFont.truetype(Y + ad, boy); f.set_variation_by_axes([kal]); return f
r = np.random.default_rng(1402)
def sis(n, sg): return np.asarray(Image.fromarray((r.random((n * 16 // 9, n)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(sg)), np.float32) / 255
s = sis(9, 30) * .6 + sis(26, 12) * .4; y = np.linspace(0, 1, H)[:, None]; kor = np.clip((y - .66) / .34, 0, 1) ** 1.5
im = np.stack([20 + 16 * s + kor * (150 * s + 45), 19 + 15 * s + kor * (62 * s + 12), 18 + 15 * s + kor * (32 * s + 3)], -1)
im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8)); k = Image.new("RGB", (W, H)); d = ImageDraw.Draw(k)
for _ in range(170):
    a, b = r.integers(0, W), int(H * (1 - .5 * r.random() ** 1.5)); q = r.choice([1, 1, 2, 3]); d.ellipse([a - q, b - q, a + q, b + q], fill=(225, 150, 75))
im = Image.fromarray(np.clip(np.asarray(im, np.int16) + np.asarray(k.filter(ImageFilter.GaussianBlur(5)), np.int16) + (np.asarray(k, np.int16) * .7).astype(np.int16), 0, 255).astype(np.uint8))
l = Image.open(B + "/hs_logo.png").convert("RGBA").resize((400, 400), Image.LANCZOS); im.paste(l, ((W - 400) // 2, 430), l); d = ImageDraw.Draw(im)
def orta(t, cy, f, c, ar=0):
    g = [f.getlength(h) for h in t]; x = (W - sum(g) - ar * (len(t) - 1)) / 2
    for h, w in zip(t, g): d.text((x, cy), h, font=f, fill=c, anchor="lm"); x += w + ar
ALT, KREM = (222, 184, 112), (246, 240, 226)
orta("HARP SİNEMASI", 930, yt("Cinzel.ttf", 98, 700), KREM, 5); d.line([(W / 2 - 230, 1010), (W / 2 + 230, 1010)], fill=ALT, width=3)
A, E, C = (sys.argv[1:4] + [None] * 3)[:3]; orta(A or "Filmi yakında bu kanalda", 1074, yt("EBGaramond.ttf", 58, 500), ALT)
d.rounded_rectangle([W / 2 - 270, 1160, W / 2 + 270, 1282], 61, fill=(178, 30, 28), outline=ALT, width=3); orta("ABONE OLUN", 1220, yt("Cinzel.ttf", 60, 700), (255, 255, 255), 3)
orta(E or "Subscribe for the full film", 1334, yt("EBGaramond.ttf", 42, 500), (200, 190, 172)); im.save(B + "/" + (C or "son_kart_9x16") + ".png")
