"""Dikey Shorts kapağı: python3 colab/short_kapak.py KLIP_KLASORU CIKTI.jpg  (üstte yüz, altta top ateşi, ortada duman geçişi ve kısa soru)"""
import subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont
K, O = sys.argv[1:3]; W, H = 1080, 1920
def kare(ad, t, x, z, cy, w, h):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(t), "-i", f"{K}/_iyi_film_{ad}.mp4", "-frames:v", "1", "/tmp/sk.png"], check=True); m = Image.open("/tmp/sk.png").convert("RGB")
    ch = m.height * z; cw = ch * w / h
    if cw > m.width: cw = m.width; ch = cw * h / w
    a = min(max(m.width * x - cw / 2, 0), m.width - cw); b = min(max(m.height * cy - ch / 2, 0), m.height - ch); return m.crop((int(a), int(b), int(a + cw), int(b + ch))).resize((w, h), Image.LANCZOS).filter(ImageFilter.UnsharpMask(3, 60, 2))
F, B = 1150, 1000
u = np.asarray(ImageEnhance.Contrast(kare("s076", 4.2, .5, 1.0, .5, W, F)).enhance(1.12)).astype(np.float32) * np.array([.96, 1, 1.07], np.float32)
a = np.asarray(ImageEnhance.Contrast(kare("s085", 1.75, .6, 1.0, .5, W, B)).enhance(1.18)).astype(np.float32) * np.array([1.12, 1.0, .88], np.float32)
c = np.zeros((H, W, 3), np.float32); c[:F] = u; g = F - (H - B); m = np.linspace(0, 1, g)[:, None, None]; m = m * m * (3 - 2 * m)
c[H - B:F] = c[H - B:F] * (1 - m) + a[:g] * m; c[F:] = a[g:]
yy = np.arange(H)[:, None, None]; c *= 1 - .45 * np.exp(-((yy - 1130) / 190.0) ** 2); c *= 1 - .35 * np.clip((yy - 1700) / 220, 0, 1); im = Image.fromarray(c.clip(0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
def yaz(s, y, b, r, ko):
    f = ImageFont.truetype("ai_motor/yazitipi/Cinzel.ttf", b); f.set_variation_by_axes([900])
    while d.textlength(s, font=f) > W - 110: b -= 4; f = ImageFont.truetype("ai_motor/yazitipi/Cinzel.ttf", b); f.set_variation_by_axes([900])
    d.text((W / 2, y), s, font=f, fill=r, anchor="mm", stroke_width=ko, stroke_fill=(10, 7, 5))
yaz("TOPLARA KARŞI ATLI", 1060, 110, (255, 250, 238), 9); yaz("NEDEN?", 1215, 210, (255, 190, 50), 13)
im.save(O, quality=94); print("KAPAK_TAMAM")
