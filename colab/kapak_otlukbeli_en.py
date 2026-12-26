"""İki komutanlı kapak: python kapak_ikili.py CIKTI_KLASORU HEDEF_ONEK  → 3 seçenek (1920x1080)"""
import glob, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
O, H = sys.argv[1:3]; W, HH = 1920, 1080; YT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ai_motor", "yazitipi")
def kare(ad, t):
    y = f"{O}/_iyi_film_{ad}.mp4"; y = y if os.path.exists(y) else glob.glob(f"{O}/[0-9]*_{ad}.mp4")[0]
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(t), "-i", y, "-frames:v", "1", "/tmp/kk.png"], check=True); return Image.open("/tmp/kk.png").convert("RGB")
def kirp(im, cx, cy, z, w, h, ters=False):
    """cx, cy: yüz merkezi (oran); z: karenin ne kadarı alınır (yükseklik oranı)."""
    ch = im.height * z; cw = ch * w / h; x = min(max(im.width * cx - cw / 2, 0), im.width - cw); y = min(max(im.height * cy - ch * 0.42, 0), im.height - ch)
    im = im.crop((int(x), int(y), int(x + cw), int(y + ch))).resize((w, h), Image.LANCZOS); return im.transpose(Image.FLIP_LEFT_RIGHT) if ters else im
def yazi(d, s, x, y, b, renk, kont=10):
    f = ImageFont.truetype(YT + "/Cinzel.ttf", b)
    try: f.set_variation_by_axes([900])
    except Exception: pass
    d.text((x, y), s, font=f, fill=renk, anchor="mm", stroke_width=kont, stroke_fill=(8, 6, 5))
def yap(n, f, u, arka, ust, alt):
    zem = arka.resize((W, HH), Image.LANCZOS); a = np.asarray(zem).astype(np.float32) * 0.75; w = 1060; xs = np.linspace(0, 1, w)
    for im, sol, ton in ((f, True, (1.10, 0.97, 0.86)), (u, False, (0.88, 0.98, 1.14))):
        k = np.asarray(ImageEnhance.Contrast(im).enhance(1.15)).astype(np.float32) * np.array(ton, np.float32) * 1.06; m = np.clip((1 - xs) / 0.24, 0, 1) if sol else np.clip(xs / 0.24, 0, 1); m = (m * m * (3 - 2 * m))[None, :, None].astype(np.float32)
        s = slice(0, w) if sol else slice(W - w, W); a[:, s] = a[:, s] * (1 - m) + k * m
    yy, xx = np.mgrid[0:HH, 0:W].astype(np.float32); g = np.exp(-((xx - W / 2) / 130) ** 2)[..., None] * np.array([90, 42, 12], np.float32); a += g
    kar = np.clip((yy - 640) / 380, 0, 1)[..., None]; a *= 1 - 0.80 * kar; im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    yazi(d, ust, W / 2, 830, 150, (255, 250, 238), 12); yazi(d, alt, W / 2, 978, 104, (255, 196, 64), 10)
    lg = Image.open(os.path.join(YT, "..", "marka", "hs_logo.png")).convert("RGBA").resize((130, 130), Image.LANCZOS); im.paste(lg, (30, 30), lg)
    im.save(f"{H}{n}.jpg", quality=93)
A = kare("u097", 2.4); M = kare("e_meydan", 4.0)
def g(n, ft, fz, ut, uz, arka, ust, alt): yap(n, kirp(kare("s084", ft), fz[0], fz[1], fz[2], 1060, HH, fz[3]), kirp(kare(*ut), uz[0], uz[1], uz[2], 1060, HH), arka, ust, alt)
g(1, 2.6, (0.60, 0.30, 0.72, True), ("s093", 7.5), (0.5, 0.45, 1.0), A, "OTTOMANS 1473", "CANNONS VS CAVALRY")
g(2, 6.5, (0.55, 0.32, 0.80, False), ("s093", 5.0), (0.5, 0.45, 1.0), M, "OTTOMANS 1473", "THE FINAL SHOWDOWN")
yap(3, kirp(kare("s002", 4.0), 0.5, 0.42, 1.0, 1060, HH), kirp(kare("s093", 6.5), 0.5, 0.45, 1.0, 1060, HH), A, "OTTOMANS 1473", "THE FINAL SHOWDOWN")
s = Image.new("RGB", (960, 1620)); [s.paste(Image.open(f"{H}{n}.jpg").resize((960, 540)), (0, 540 * (n - 1))) for n in (1, 2, 3)]; s.save(H + "hepsi.jpg", quality=90); print("KAPAK_TAMAM")
