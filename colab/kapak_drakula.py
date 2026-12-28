"""Drakula kapakları (üç ayrı düzen; Ankara'da yüz sağda yazı sol alttaydı). python3 colab/kapak_drakula.py KARE_KOKU CIKTI_KLASORU"""
import glob, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
B = os.path.dirname(os.path.abspath(__file__)) + "/../ai_motor/"; W, H = 1920, 1080; KOK, C = sys.argv[1:3]; os.makedirs(C, exist_ok=True)
KREM, ALTIN, KIZIL = (255, 250, 238), (255, 196, 64), (236, 52, 36)
def f(b): q = ImageFont.truetype(B + "yazitipi/Cinzel.ttf", b); q.set_variation_by_axes([900]); return q
def ham(ad, ayna=False, parlak=1.5, kes=(0, 0, 1, 1)):
    L = sorted(glob.glob(f"{KOK}/**/{ad}*.jpg", recursive=True), key=lambda y: ("_2K" not in y, y)); im = Image.open(L[0]).convert("RGB"); w, h = im.size; k = max(8, w // 130); im = im.crop((k, k, w - k, h - k)); w, h = im.size
    im = im.crop((int(kes[0] * w), int(kes[1] * h), int(kes[2] * w), int(kes[3] * h))); im = ImageOps.fit(im, (W, H), Image.LANCZOS, centering=(.5, .3)); im = ImageOps.mirror(im) if ayna else im
    a = np.asarray(im.filter(ImageFilter.UnsharpMask(2.2, 70, 2)), np.float32) / 255; a = np.clip(a, 0, 1) ** (1 / parlak); a = np.clip((a - .5) * 1.16 + .5, 0, 1); a[:, :, 0] *= 1.06; g = a.mean(2, keepdims=True); a = np.clip(g + (a - g) * 1.2, 0, 1); return Image.fromarray((a * 255).astype(np.uint8))
def karart(im, fn): y, x = np.mgrid[0:1:H * 1j, 0:1:W * 1j]; a = np.asarray(im, np.float32) * (1 - np.clip(fn(x, y), 0, .88))[..., None]; return Image.fromarray(a.astype(np.uint8))
def yaz(T, s, x, y, b, renk, en, an="mm"):
    while f(b).getlength(s) > en: b -= 3
    g = Image.new("RGBA", (W, H)); ImageDraw.Draw(g).text((x, y), s, font=f(b), fill=(0, 0, 0, 255), anchor=an, stroke_width=22, stroke_fill=(0, 0, 0, 255)); g = g.filter(ImageFilter.GaussianBlur(18)); T.paste(g, (0, 0), g); ImageDraw.Draw(T).text((x, y), s, font=f(b), fill=renk, anchor=an, stroke_width=9, stroke_fill=(10, 7, 5))
def bitir(T, ad): l = Image.open(B + "marka/hs_logo.png").convert("RGBA").resize((120, 120), Image.LANCZOS); T.paste(l, (W - 150, H - 150), l); T.save(f"{C}/{ad}.jpg", quality=93); return T
G = []
for ek, (d, h1, h2, g1, g2, b1, b2) in dict(TR=("DRAKULA", "TEK HEDEF", "FATİH", "O GECE", "1462", "GECE BASKINI", "DRAKULA FATİH'İN ORDUGÂHINDA"), EN=("DRACULA", "ONE TARGET", "THE SULTAN", "THAT NIGHT", "1462", "THE NIGHT RAID", "DRACULA vs THE SULTAN")).items():
    T = karart(ham("Man_staring_by_torch_light", True, 1.75), lambda x, y: .8 * np.clip((x - .45) / .2, 0, 1) * np.clip((.72 - y) / .2, 0, 1)); yaz(T, d, 1390, 190, 230, KIZIL, 980); yaz(T, h1, 1390, 400, 130, KREM, 860); yaz(T, h2, 1390, 560, 190, ALTIN, 860); G.append(bitir(T, "1_" + ek))
    T = karart(ham("Rider_holding_torch_in_camp", False, 1.7), lambda x, y: .75 * np.clip((.36 - y) / .3, 0, 1)); yaz(T, d, W / 2, 165, 260, KREM, 1700); yaz(T, g1 + " · " + g2, W / 2, 985, 130, ALTIN, 1500); G.append(bitir(T, "2_" + ek))
    T = karart(ham("Riders_gallop_through_tent_lane", False, 1.55), lambda x, y: .85 * np.clip((y - .62) / .28, 0, 1)); yaz(T, b1, W / 2, 860, 210, KREM, 1640); yaz(T, b2, W / 2, 1005, 90, ALTIN, 1500); G.append(bitir(T, "3_" + ek))
s = Image.new("RGB", (1920, 730)); [s.paste(q.resize((636, 358), Image.LANCZOS), (642 * (i % 3), 365 * (i // 3))) for i, q in enumerate(G)]; s.save(C + "/hepsi.jpg", quality=92)
