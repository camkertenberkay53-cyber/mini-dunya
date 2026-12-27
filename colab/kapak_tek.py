"""Tek yüzlü kapak: yüz sağda, yazı sol altta iki satır. python3 colab/kapak_tek.py HAM.png CIKTI.jpg "ESİR" "PADİŞAH" "ANKARA 1402"
Karşılıklı iki yüz kalıbı yalnız Otlukbeli'de; art arda iki film aynı kalıbı kullanmaz (kullanıcı, 27 Aralık)."""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
B = os.path.dirname(os.path.abspath(__file__)) + "/../ai_motor/"; W, H = 1920, 1080; ham, cik, u1, u2, alt = sys.argv[1:6]
im = Image.open(ham).convert("RGB"); w, h = im.size; k = 14; im = im.crop((k, k, w - k, h - k)); w, h = im.size; im = im.crop((0, 0, w, min(h, int(w * 9 / 16)))).resize((W, H), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2.2, 70, 2))
a = np.asarray(im, np.float32); x = np.linspace(0, 1, W)[None, :, None]; y = np.linspace(0, 1, H)[:, None, None]
a = (a - 105) * 1.12 + 116; a[:, :, 0] *= 1.05; a *= 1 - .72 * np.clip((y - .50) / .25, 0, 1) * np.clip((.60 - x) / .16, 0, 1); T = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
def f(b, a=900): q = ImageFont.truetype(B + "yazitipi/Cinzel.ttf", b); q.set_variation_by_axes([a]); return q
S = [(u1, (255, 250, 238)), (u2, (255, 250, 238)), (alt, (255, 196, 64))]; bo = []
for t, _ in S[:2]:
    b = 230
    while f(b).getlength(t) > 1000: b -= 3
    bo.append(b)
b2 = min(bo[1], 190); b1 = min(bo[0], b2) if len(u1) > 4 else min(bo[0], int(b2 * 1.15)); b3 = int(b2 * .5); Y3 = 1000; Y2 = Y3 - b3 * .75 - b2 * .48; Y1 = Y2 - b2 * .48 - b1 * .5
for n, (t, c, b, Y) in enumerate([(u1, S[0][1], b1, Y1), (u2, S[1][1], b2, Y2), (alt, S[2][1], b3, Y3)]):
    g = Image.new("RGBA", (W, H)); ImageDraw.Draw(g).text((70, Y), t, font=f(b), fill=(0, 0, 0, 255), anchor="lm", stroke_width=20, stroke_fill=(0, 0, 0, 255)); g = g.filter(ImageFilter.GaussianBlur(18)); T.paste(g, (0, 0), g); ImageDraw.Draw(T).text((70, Y), t, font=f(b), fill=c, anchor="lm", stroke_width=8, stroke_fill=(10, 7, 5))
l = Image.open(B + "marka/hs_logo.png").convert("RGBA").resize((126, 126), Image.LANCZOS); T.paste(l, (28, 28), l); T.save(cik, quality=93)
