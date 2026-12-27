"""Ankara kapakları: python3 colab/kapak_ankara.py HAM.png CIKTI_KLASORU  (1920x1080; alt yazı bölgesi karartılır, iki yan sıcak/soğuk)"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
B = os.path.dirname(os.path.abspath(__file__)) + "/../ai_motor/"; W, H = 1920, 1080
im = Image.open(sys.argv[1]).convert("RGB"); w, h = im.size; k = 14; im = im.crop((k, k, w - k, h - k)); w, h = im.size; hh = int(w * 9 / 16); im = im.crop((0, 0, w, min(h, hh))).resize((W, H), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2.2, 70, 2))
a = np.asarray(im, np.float32); x = np.linspace(0, 1, W)[None, :, None]; y = np.linspace(0, 1, H)[:, None, None]; m = np.clip((x - .38) / .24, 0, 1)
a = a * (np.array([1.10, 1.0, .88]) * (1 - m) + np.array([.90, 1.0, 1.12]) * m); a = (a - 118) * 1.13 + 114; a *= 1 - .86 * np.clip((y - .60) / .30, 0, 1) ** 1.2; a *= 1 - .22 * np.clip((.14 - y) / .14, 0, 1); T = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
def f(b):
    q = ImageFont.truetype(B + "yazitipi/Cinzel.ttf", b); q.set_variation_by_axes([900]); return q
def yap(ad, ust, alt, bu=150, ba=92):
    g = T.copy(); gl = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(gl)
    while f(bu).getlength(ust) > W - 160: bu -= 4
    while f(ba).getlength(alt) > W - 260: ba -= 3
    d.text((W / 2, 850), ust, font=f(bu), fill=(0, 0, 0, 255), anchor="mm", stroke_width=26, stroke_fill=(0, 0, 0, 255)); g.paste(gl.filter(ImageFilter.GaussianBlur(20)), (0, 0), gl.filter(ImageFilter.GaussianBlur(20))); d = ImageDraw.Draw(g)
    d.text((W / 2, 850), ust, font=f(bu), fill=(255, 250, 238), anchor="mm", stroke_width=9, stroke_fill=(10, 7, 5)); d.text((W / 2, 985), alt, font=f(ba), fill=(255, 196, 64), anchor="mm", stroke_width=8, stroke_fill=(10, 7, 5))
    l = Image.open(B + "marka/hs_logo.png").convert("RGBA").resize((126, 126), Image.LANCZOS); g.paste(l, (28, 28), l); g.save(f"{sys.argv[2]}/{ad}.jpg", quality=94); return g
G = [yap("kapak_1", "ESİR DÜŞEN PADİŞAH", "ANKARA 1402"), yap("kapak_2", "YILDIRIM vs TİMUR", "ANKARA SAVAŞI 1402"), yap("kapak_3", "NEDEN KAÇMADI?", "YILDIRIM BAYEZİD · 1402")]; yap("kapak_EN", "THE CAPTURED SULTAN", "OTTOMANS vs TAMERLANE")
s = Image.new("RGB", (960, 1640)); [s.paste(q.resize((960, 540), Image.LANCZOS), (0, 550 * i)) for i, q in enumerate(G)]; s.save(sys.argv[2] + "/kapaklar.jpg", quality=92)
