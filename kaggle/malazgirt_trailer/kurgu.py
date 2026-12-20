"""Fragman kurgusu: 3 çekim (cekim_A/B/C.mp4) + başlık kartları (cairo) + sentez ses (efekt.py) → fragman.mp4
Kullanım: python kurgu.py GIRDI_KLASORU CIKTI.mp4"""
import math, os, subprocess, sys, wave
import cairo
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from motor.anlatim import efekt

G, CIKTI = sys.argv[1], sys.argv[2]
W, H, FPS, SR = 1920, 1080, 24, 48000
T = "/tmp/kurgu"; os.makedirs(T, exist_ok=True)
FONT = "DejaVu Serif"

def kart(ad, satirlar, boy=(W, H), zemin=None):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, *boy); c = cairo.Context(s)
    if zemin:
        c.set_source_rgba(*zemin); c.paint()
    for metin, olcek, y, renk, kalin, hiza in satirlar:
        c.select_font_face(FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if kalin else cairo.FONT_WEIGHT_NORMAL)
        c.set_font_size(olcek)
        e = c.text_extents(metin)
        x = (boy[0] - e.width) / 2 - e.x_bearing if hiza == "orta" else 110
        c.move_to(x + 3, y + 3); c.set_source_rgba(0, 0, 0, 0.55); c.show_text(metin)
        c.move_to(x, y); c.set_source_rgba(*renk); c.show_text(metin)
    p = f"{T}/{ad}.png"; s.write_to_png(p); return p

ALTIN, BEYAZ, GRI = (0.93, 0.80, 0.50, 1), (1, 1, 1, 0.95), (0.85, 0.85, 0.85, 0.85)
acilis = kart("acilis", [("26 AĞUSTOS 1071", 64, H * 0.47, ALTIN, True, "orta"),
                         ("DOĞU ANADOLU · MALAZGİRT OVASI", 30, H * 0.56, GRI, False, "orta")], zemin=(0, 0, 0, 1))
alt_a = kart("alt_a", [("MALAZGİRT OVASI", 44, H * 0.86, BEYAZ, True, "sol"),
                       ("gerçek arazi verisi · temsilî canlandırma", 24, H * 0.91, GRI, False, "sol")])
alt_b = kart("alt_b", [("SELÇUKLU SÜVARİSİ", 44, H * 0.86, BEYAZ, True, "sol"),
                       ("hilal düzeni · kanatlar ileri", 24, H * 0.91, GRI, False, "sol")])
alt_c = kart("alt_c", [("BİZANS ORDUSU", 44, H * 0.86, BEYAZ, True, "sol"),
                       ("IV. Romen Diyojen komutasında", 24, H * 0.91, GRI, False, "sol")])
kapanis = kart("kapanis", [("MALAZGİRT", 120, H * 0.48, ALTIN, True, "orta"),
                           ("1071", 56, H * 0.58, BEYAZ, True, "orta"),
                           ("TARİH SAHNESİ · YAKINDA", 28, H * 0.68, GRI, False, "orta")], zemin=(0, 0, 0, 1))

# çekimler: her biri 6 sn; aralarda 0,6 sn çapraz geçiş
D = 0.6
gir = ["-loop", "1", "-t", "2.2", "-i", acilis]
for c in "ABC":
    gir += ["-i", os.path.join(G, f"cekim_{c}.mp4")]
gir += ["-loop", "1", "-t", "3.6", "-i", kapanis]
for p in (alt_a, alt_b, alt_c):
    gir += ["-loop", "1", "-t", "6", "-i", p]
fc = []
for i in range(5):
    fc.append(f"[{i}:v]scale={W}:{H},fps={FPS},format=yuv420p,setsar=1[v{i}]")
for j, (k, bas) in enumerate(((1, 0.8), (2, 0.8), (3, 0.8))):   # alt yazılar: 0,8 sn sonra belirir, sona doğru söner
    fc.append(f"[{4 + k}:v]format=rgba,fade=t=in:st={bas}:d=0.6:alpha=1,fade=t=out:st=4.8:d=0.6:alpha=1[t{k}]")
    fc.append(f"[v{k}][t{k}]overlay=0:0:shortest=1[w{k}]")
fc.append(f"[v0][w1]xfade=transition=fade:duration={D}:offset={2.2 - D}[x1]")
o = 2.2 - D + 6 - D
fc.append(f"[x1][w2]xfade=transition=fade:duration={D}:offset={o}[x2]")
o += 6 - D
fc.append(f"[x2][w3]xfade=transition=fade:duration={D}:offset={o}[x3]")
o += 6 - D
fc.append(f"[x3][v4]xfade=transition=fade:duration={D}:offset={o},format=yuv420p[son]")
TOPLAM = o + 3.6

# ses: alçak uğultu + rüzgâr + savaş davulları + vuruşlar
n = int(TOPLAM * SR); t = np.arange(n) / SR
rng = np.random.default_rng(7)
ugultu = 0.10 * np.sin(2 * np.pi * 55 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * t)) + 0.05 * np.sin(2 * np.pi * 82.4 * t)
ruzgar = np.convolve(rng.standard_normal(n), np.ones(400) / 400, mode="same") * 0.6
ruzgar *= 0.5 + 0.5 * np.sin(2 * np.pi * 0.11 * t + 1.3)
ses = ugultu + ruzgar
ses *= np.clip(t / 2.0, 0, 1) * np.clip((TOPLAM - t) / 1.5, 0, 1)
olaylar = []
for k in range(int(2.4 / 0.75), int((TOPLAM - 3.0) / 0.75)):   # 0,75 sn aralıkla savaş davulu
    zaman = k * 0.75
    if zaman > 2.4:
        olaylar.append((zaman, "davul"))
for zaman in (2.2 - D, 2.2 - D + 6 - D, 2.2 - D + 2 * (6 - D)):
    olaylar.append((zaman, "vuus"))
olaylar.append((o, "gumbur")); olaylar.append((o + 0.05, "darbe"))
ses = ses + efekt.yerlestir(n, SR, olaylar) * 2.2
ses = np.tanh(ses * 1.2) * 0.8
with wave.open(f"{T}/ses.wav", "wb") as wv:
    wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(SR)
    wv.writeframes((np.clip(ses, -1, 1) * 32767).astype(np.int16).tobytes())
gir += ["-i", f"{T}/ses.wav"]
k = ["ffmpeg", "-v", "error", "-y"] + gir + ["-filter_complex", ";".join(fc), "-map", "[son]", "-map", f"{8}:a",
     "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
     "-shortest", "-movflags", "+faststart", CIKTI]
subprocess.run(k, check=True)
print("fragman:", CIKTI, round(TOPLAM, 1), "sn")
