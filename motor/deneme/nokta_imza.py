"""Görsel dil denemesi (konudan bağımsız) — kanalın imza anlatım biçimi:
  1) "Sen" noktası: izleyiciyi temsil eden tek beyaz nokta, video boyunca takip edilir
  2) Tek plan: hiç kesme yok, aynı noktalar şekilden şekle akar
  3) Yazılar da noktalardan oluşur (kinetik nokta tipografisi)
  4) Yay/sürü fiziği + derinlik (uzak noktalar küçük-soluk, yakınlar parlak) + ışık izleri
  5) Veri yerçekimiyle düşer, her iniş bir nota çalar (duyulan veri)
  6) Noktanın içine dalış: Sen noktasının içinde yeni bir evren

    python3 -m motor.deneme.nokta_imza --cikti /tmp/imza
"""
from __future__ import annotations

import argparse
import math
import subprocess
import wave
from pathlib import Path

import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
SURE = 21.0
NF = int(SURE * FPS)
FONT = Path(__file__).resolve().parents[2] / "assets/fonts/anlatim/Poppins-Bold.ttf"
rng = np.random.default_rng(7)

N = 2000          # ana noktalar
NY = 2600         # yazı noktaları
NI = 1400         # iç evren noktaları
SEN = 0           # ana noktalardan 0. indeks = Sen


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease_io(x):
    x = min(max(x, 0.0), 1.0)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


# ------------------------------------------------------------------------------ şekil örnekleme
def maske_noktalari(ciz, n, boyut=(W, H), merkez=None, tohum=1):
    im = Image.new("L", boyut, 0)
    ciz(ImageDraw.Draw(im))
    a = np.array(im)
    ys, xs = np.nonzero(a > 128)
    r = np.random.default_rng(tohum)
    i = r.choice(len(xs), n, replace=len(xs) < n)
    p = np.stack([xs[i], ys[i]], 1).astype(float) + r.uniform(-0.5, 0.5, (n, 2))
    if merkez is not None:
        p -= np.array(merkez)
    return p


def yazi_noktalari(metin, n, y=300):
    boy = 170
    while True:
        f = ImageFont.truetype(str(FONT), boy)
        if f.getlength(metin) < W * 0.88 or boy < 60:
            break
        boy -= 6
    return maske_noktalari(lambda d: d.text((W / 2, y), metin, font=f, anchor="mm", fill=255), n,
                           tohum=len(metin))


def insan_noktalari(n):
    def ciz(d):
        cx, cy = W / 2, H / 2
        d.ellipse([cx - 95, cy - 430, cx + 95, cy - 240], fill=255)                      # baş
        d.rounded_rectangle([cx - 210, cy - 215, cx + 210, cy + 120], 90, fill=255)       # gövde
        d.rounded_rectangle([cx - 290, cy - 190, cx - 200, cy + 150], 45, fill=255)       # kollar
        d.rounded_rectangle([cx + 200, cy - 190, cx + 290, cy + 150], 45, fill=255)
        d.rounded_rectangle([cx - 185, cy + 80, cx - 25, cy + 440], 60, fill=255)         # bacaklar
        d.rounded_rectangle([cx + 25, cy + 80, cx + 185, cy + 440], 60, fill=255)
    return maske_noktalari(ciz, n, merkez=(W / 2, H / 2), tohum=3)


def galaksi(n, t):
    i = np.arange(n)
    r = 70 + 360 * np.sqrt((i + 0.5) / n)
    a = i * 2.39996 + t * (0.25 - r / 4000)
    kol = 0.22 * np.sin(2 * a + r / 60)
    return np.stack([np.cos(a + kol) * r, np.sin(a + kol) * r * 0.92], 1)


SUTUN = [1100, 650, 250]          # örnek veri: üç sütun
SX = [-300, 0, 300]
ZEMIN_Y, ARA = 430, 11.0


def sutun_yerleri():
    yer, hangi = [], []
    for b, (k, sx) in enumerate(zip(SUTUN, SX)):
        cols = 20
        for j in range(k):
            yer.append((sx + (j % cols - (cols - 1) / 2) * ARA, ZEMIN_Y - (j // cols) * ARA))
            hangi.append(b)
    return np.array(yer), np.array(hangi)


# ------------------------------------------------------------------------------ zaman çizelgesi (sn)
YAZILAR = [(0.4, 2.6, "BU SENSİN"), (3.4, 5.4, "8 MİLYAR NOKTA"), (6.0, 9.0, "BİR İNSAN"),
           (10.6, 14.0, "VERİ = SES"), (17.6, 21.0, "BİR NOKTA")]
T_DAGIL, T_INSAN, T_PATLA, T_DUS, T_DAL = 2.4, 5.6, 9.2, 9.7, 14.6


def kamera(t):
    """(dünya merkezi x, y, ölçek)"""
    if t < T_DAGIL:
        return 0.0, 0.0, 7.0
    if t < 5.2:
        k = ease_io((t - T_DAGIL) / 2.8)
        return 0.0, 0.0, 7.0 + (1.0 - 7.0) * k
    if t < T_DAL:
        return 0.0, 0.0, 1.0 + 0.04 * math.sin(t * 0.6)
    return None  # dalış: Sen'e göre ayrıca hesaplanır


# ------------------------------------------------------------------------------ simülasyon
def simule():
    P = np.zeros((NF, N, 2))
    pos = galaksi(N, 0)
    pos[SEN] = 0
    vel = np.zeros((N, 2))
    k = rng.uniform(0.018, 0.04, N)
    insan = insan_noktalari(N)
    kalp = np.array([-60.0, -110.0])
    d = np.linalg.norm(insan - kalp, axis=1)
    insan[np.argmin(d)], insan[SEN] = insan[SEN].copy(), kalp
    sutun, hangi = sutun_yerleri()
    sira = np.concatenate([[SEN], rng.permutation(np.arange(1, N))])     # Sen en küçük sütunun tepesine
    slot = np.zeros((N, 2)); slot_b = np.zeros(N, int)
    sen_slot = len(sutun) - 1
    slot[SEN], slot_b[SEN] = sutun[sen_slot], 2
    kalan = [i for i in range(len(sutun)) if i != sen_slot]
    for dot, s in zip(sira[1:], kalan):
        slot[dot], slot_b[dot] = sutun[s], hangi[s]
    birak = T_DUS + (ZEMIN_Y - slot[:, 1]) / ARA / 60 * 3.2 + rng.uniform(0, 0.6, N)
    birak[SEN] = T_DUS + 3.6
    durdu = np.zeros(N, bool)
    indi = np.zeros(N, bool)
    vurus = []  # (zaman, sütun)
    gurultu_f = rng.uniform(0, 6.28, (N, 2))
    for f in range(NF):
        t = f / FPS
        if t < T_INSAN:
            hedef = galaksi(N, t); hedef[SEN] = 0
            vel = vel * 0.86 + (hedef - pos) * k[:, None]
        elif t < T_PATLA:
            j = np.sin(t * 1.3 + gurultu_f) * 3.0
            vel = vel * 0.84 + (insan + j - pos) * (k[:, None] * 0.9)
        else:
            if abs(t - T_PATLA) < 0.5 / FPS:
                yon = pos - kalp
                yon /= np.linalg.norm(yon, axis=1)[:, None] + 1e-6
                vel += yon * rng.uniform(14, 30, N)[:, None] + rng.normal(0, 3, (N, 2))
                vel[SEN] = 0
            serbest = t < birak
            vel[serbest] *= 0.95
            vel[serbest, 1] += 0.15
            if SEN < N and serbest[SEN]:
                vel[SEN] = vel[SEN] * 0.8 + (np.array([0.0, -150.0]) - pos[SEN]) * 0.05
            dus = ~serbest & ~durdu
            if dus.any():
                vel[dus, 0] = vel[dus, 0] * 0.8 + (slot[dus, 0] - pos[dus, 0]) * 0.12
                vel[dus, 1] += 1.6
        pos = pos + vel
        if t >= T_PATLA:
            dus = (t >= birak) & ~durdu
            alt = dus & (pos[:, 1] >= slot[:, 1]) & (vel[:, 1] > 0)
            if alt.any():
                yeni = alt & ~indi
                for b in range(3):
                    c = int((yeni & (slot_b == b)).sum())
                    if c:
                        vurus.append((t, b, c))
                indi |= alt
                pos[alt, 1] = slot[alt, 1]
                vel[alt, 1] *= -0.32
                dur = alt & (np.abs(vel[:, 1]) < 2.2)
                durdu |= dur
                pos[dur] = slot[dur]
                vel[dur] = 0
        P[f] = pos
    return P, vurus


def yazi_sim():
    hedefler = [(a, b, yazi_noktalari(m, NY)) for a, b, m in YAZILAR]
    toz = np.stack([rng.uniform(0, W, NY), rng.uniform(140, 470, NY)], 1)
    pos = toz.copy(); vel = np.zeros((NY, 2)); k = rng.uniform(0.03, 0.07, NY)
    A = np.zeros((NF, NY, 2)); ALFA = np.zeros(NF)
    for f in range(NF):
        t = f / FPS
        hedef, alfa = toz + np.stack([np.sin(t * 0.7 + toz[:, 1]) * 20, np.cos(t * 0.5 + toz[:, 0]) * 10], 1), 0.12
        for a, b, p in hedefler:
            if a <= t < b:
                hedef, alfa = p, 1.0
        vel = vel * 0.8 + (hedef - pos) * k[:, None]
        pos = pos + vel
        A[f] = pos
        ALFA[f] = alfa
    # alfa'yı yumuşat
    sm = np.convolve(ALFA, np.ones(9) / 9, mode="same")
    return A, sm


# ------------------------------------------------------------------------------ ses
SR = 44100


def ses_uret(vurus, yol):
    n = int(SURE * SR)
    out = np.zeros(n)
    tt = np.arange(n) / SR
    # alt pad (iki ses, yavaş nefes)
    out += 0.05 * np.sin(2 * np.pi * 55 * tt) * (0.6 + 0.4 * np.sin(tt * 0.5))
    out += 0.03 * np.sin(2 * np.pi * 82.4 * tt + np.sin(tt * 0.3))
    notalar = [523.25, 659.25, 783.99]   # Do-Mi-Sol (sütun başına)

    def tini(t0, hz, amp, sure=0.6):
        i0 = int(t0 * SR); m = min(int(sure * SR), n - i0)
        if m <= 0:
            return
        x = np.arange(m) / SR
        env = np.exp(-x * 7) * (1 - np.exp(-x * 400))
        out[i0:i0 + m] += amp * env * (np.sin(2 * np.pi * hz * x) + 0.3 * np.sin(4 * np.pi * hz * x))

    # Sen'in nabzı
    for t0 in (0.4, 1.4):
        tini(t0, 1046.5, 0.18, 1.2)
    # inişler: kare başına sütun toplamı → tını
    son = {}
    for t, b, c in vurus:
        if t - son.get(b, -1) < 0.07:
            continue
        son[b] = t
        tini(t, notalar[b] * (1 + 0.5 * (rng.random() < 0.2)), min(0.25, 0.04 + 0.03 * math.log1p(c)))
    tini(T_DUS + 3.9, 1046.5, 0.3, 1.5)   # Sen yerine oturur
    # patlama: alçak darbe
    i0 = int(T_PATLA * SR); m = int(0.8 * SR); x = np.arange(m) / SR
    out[i0:i0 + m] += 0.5 * np.exp(-x * 6) * np.sin(2 * np.pi * (70 - 30 * x) * x)
    # dalış: yükselen hava
    i0 = int(T_DAL * SR); m = int(3.2 * SR); x = np.arange(m) / SR
    g = rng.normal(0, 1, m)
    g = np.convolve(g, np.ones(30) / 30, mode="same")
    out[i0:i0 + m] += 0.35 * g * np.sin(np.pi * x / 3.2) ** 2
    tini(T_DAL + 3.0, 392.0, 0.3, 2.5); tini(T_DAL + 3.0, 587.3, 0.2, 2.5)
    out /= max(1e-6, np.abs(out).max()) / 0.8
    with wave.open(str(yol), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((out * 32767).astype(np.int16).tobytes())


# ------------------------------------------------------------------------------ çizim
DERIN = rng.uniform(0.35, 1.0, N)
DERIN[SEN] = 1.0
TON = rng.uniform(0, 1, N)
IC = galaksi(NI, 0)
IC_TON = rng.uniform(0, 1, NI)


def renk(ton, z):
    # soğuk palet: camgöbeği → mor
    r = 0.25 + 0.45 * ton
    g = 0.65 - 0.25 * ton
    b = 1.0
    return r * z + 0.05, g * z + 0.05, b * z + 0.08


def kare(ctx, f, P, A, ALFA):
    t = f / FPS
    # zemin
    g = cairo.RadialGradient(W / 2, H * 0.5, 50, W / 2, H * 0.5, H * 0.75)
    g.add_color_stop_rgb(0, 0.05, 0.05, 0.11)
    g.add_color_stop_rgb(1, 0.0, 0.0, 0.02)
    ctx.set_source(g); ctx.paint()

    pos = P[f]
    onceki = P[max(f - 2, 0)]
    kam = kamera(t)
    if kam is None:
        k = ease_io((t - T_DAL) / 2.8)
        sen = pos[SEN]
        cx, cy = sen * k * 1.0
        s = 1.0 * math.exp(math.log(120) * k)
        cx, cy = sen[0] * min(1, k * 3), sen[1] * min(1, k * 3)
    else:
        cx, cy, s = kam
    drift = np.array([math.sin(t * 0.35) * 18, math.cos(t * 0.27) * 14])
    par = (DERIN[:, None] - 0.65) * drift[None, :]
    ekran = (pos - [cx, cy]) * s + [W / 2, H / 2] + par
    ek_once = (onceki - [cx, cy]) * s + [W / 2, H / 2] + par
    hiz = np.linalg.norm(ekran - ek_once, axis=1)

    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    gor = (ekran[:, 0] > -60) & (ekran[:, 0] < W + 60) & (ekran[:, 1] > -60) & (ekran[:, 1] < H + 60)
    taban = 4.2 * min(s, 3.0) ** 0.5
    for i in np.argsort(DERIN):
        if i == SEN or not gor[i]:
            continue
        z = DERIN[i]
        rr = taban * z
        cr, cg, cb = renk(TON[i], z)
        if hiz[i] > 6:  # ışık izi (en çok 90 px)
            u = ek_once[i] + (ek_once[i] - ekran[i]) * 0 if hiz[i] <= 90 else ekran[i] + (ek_once[i] - ekran[i]) * (90 / hiz[i])
            ctx.set_source_rgba(cr, cg, cb, min(0.45, hiz[i] / 90) * z)
            ctx.set_line_width(rr * 1.2)
            ctx.move_to(*u); ctx.line_to(*ekran[i]); ctx.stroke()
        ctx.set_source_rgba(cr, cg, cb, 0.12 * z)
        ctx.arc(ekran[i, 0], ekran[i, 1], rr * 2.6, 0, 6.2832); ctx.fill()
        ctx.set_source_rgba(cr, cg, cb, 0.55 + 0.45 * z)
        ctx.arc(ekran[i, 0], ekran[i, 1], rr, 0, 6.2832); ctx.fill()

    # Sen noktası (+ içindeki evren)
    sx, sy = ekran[SEN]
    sr = max(7.0, 7.0 * s ** 0.98) if kam is None else 7.0 * min(s, 7.0) ** 0.6
    nabiz = 0.5 + 0.5 * math.sin(t * 4.0)
    if kam is not None or sr < 40:
        for k_, a_ in ((3.2 + nabiz, 0.10), (2.0, 0.22)):
            ctx.set_source_rgba(1, 0.97, 0.9, a_)
            ctx.arc(sx, sy, sr * k_, 0, 6.2832); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.7)
        ctx.set_line_width(2)
        ctx.arc(sx, sy, sr * (2.6 + 1.5 * ((t * 0.8) % 1)), 0, 6.2832); ctx.stroke()
    ctx.set_source_rgb(1, 0.98, 0.94)
    ctx.arc(sx, sy, sr, 0, 6.2832); ctx.fill()
    if kam is None and sr > 12:
        ic_a = ease((sr - 12) / 90)
        ctx.save()
        ctx.arc(sx, sy, sr, 0, 6.2832); ctx.clip()
        ctx.set_source_rgb(0.04 + 0.96 * (1 - ic_a), 0.03 + 0.95 * (1 - ic_a), 0.07 + 0.87 * (1 - ic_a))
        ctx.paint()
        ic = galaksi(NI, t * 1.6) / 500 * sr * 0.85 + [sx, sy]
        for j in range(NI):
            tn = IC_TON[j]
            ctx.set_source_rgba(1.0, 0.45 + 0.4 * tn, 0.25 + 0.3 * tn, ic_a * 0.9)
            ctx.arc(ic[j, 0], ic[j, 1], max(1.2, sr / 160) * (0.6 + tn), 0, 6.2832); ctx.fill()
        # içerdeki yeni "Sen"
        ctx.set_source_rgba(1, 1, 1, ic_a)
        ctx.arc(sx, sy, max(2, sr / 60), 0, 6.2832); ctx.fill()
        ctx.restore()

    # nokta tipografisi
    a = A[f]; alfa = ALFA[f]
    for j in range(NY):
        ctx.set_source_rgba(1, 0.96, 0.88, alfa * (0.75 + 0.25 * ((j * 7) % 5) / 4))
        ctx.arc(a[j, 0], a[j, 1], 2.1, 0, 6.2832); ctx.fill()


def render(cikti: Path):
    cikti.mkdir(parents=True, exist_ok=True)
    P, vurus = simule()
    A, ALFA = yazi_sim()
    wav = cikti / "ses.wav"
    ses_uret(vurus, wav)
    hedef = cikti / "nokta_imza.mp4"
    gecici = cikti / "nokta_imza.tmp.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-shortest", "-movflags", "+faststart", str(gecici)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    yuz = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(yuz)
    for f in range(NF):
        kare(ctx, f, P, A, ALFA)
        yuz.flush()
        p.stdin.write(bytes(yuz.get_data()))
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit("ffmpeg hata")
    gecici.rename(hedef)
    return hedef


def onizle(cikti: Path, anlar):
    cikti.mkdir(parents=True, exist_ok=True)
    P, _ = simule()
    A, ALFA = yazi_sim()
    yuz = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(yuz)
    for t in anlar:
        kare(ctx, int(t * FPS), P, A, ALFA)
        yuz.write_to_png(str(cikti / f"kare_{t:05.2f}.png"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default="/tmp/imza")
    ap.add_argument("--onizle", nargs="*", type=float)
    a = ap.parse_args()
    if a.onizle:
        onizle(Path(a.cikti), a.onizle)
    else:
        print(render(Path(a.cikti)))
