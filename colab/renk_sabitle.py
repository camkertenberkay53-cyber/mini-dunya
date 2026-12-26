"""Devam çekimlerinde (…u) renk kaymasını ölçer / düzeltir: asıl klibin renk dengesi hedef alınır (Lab ortalama+yayılım, yumuşak, sınırlı).
python3 colab/renk_sabitle.py olc              bütün …u kliplerin kayması
python3 colab/renk_sabitle.py duzelt KLIP…     örn. g6u nb34u  (eskisi /content/dv_eski/RENK_…)"""
import cv2, glob, numpy as np, os, shutil, subprocess, sys
I = "/content/drive/MyDrive/ai_video_motoru/cikti/prova/izle"; E = "/content/dv_eski"; os.makedirs(E, exist_ok=True)


def olc(kare): x = cv2.cvtColor(cv2.resize(kare, (320, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32); return np.concatenate([x.mean(0), x.std(0)])


def dizi(yol, adim=6):
    c = cv2.VideoCapture(yol); r = []; i = 0
    while True:
        ok, k = c.read()
        if not ok: return np.array(r)
        if i % adim == 0: r.append(olc(k))
        i += 1


def asil(u): return next((y for y in (f"{I}/drone_{u[:-1]}_{n}.mp4" for n in (0, 1)) if os.path.exists(y)), None)


if sys.argv[1] == "olc":
    s = []
    for y in glob.glob(f"{I}/drone_*u_0.mp4"):
        u = os.path.basename(y)[6:-6]; a = asil(u)
        if a: A = dizi(a, 24)[:3].mean(0); B = dizi(y, 24)[-3:].mean(0); s.append((abs(B[0] - A[0]) + abs(B[3] - A[3]) + abs(B[2] - A[2]), u, B - A))
    for t, u, d in sorted(s, key=lambda z: -z[0]): print(f"{u:7s} {t:5.1f}  parlaklık {d[0]:+5.1f}  kontrast {d[3]:+5.1f}  kırmızı {d[1]:+4.1f}  sarı {d[2]:+4.1f}")
else:
    for u in sys.argv[2:]:
        y = f"{I}/drone_{u}_0.mp4"; H = dizi(asil(u), 12)[:6].mean(0); S = dizi(y, 1); N = len(S); w = np.hanning(25); w /= w.sum()
        P = np.stack([np.convolve(np.pad(S[:, k], 12, mode="edge"), w, "valid") for k in range(6)], 1); g = np.clip(H[3:] / np.maximum(P[:, 3:], 1), 0.6, 1.45)
        c = cv2.VideoCapture(y); f = c.get(cv2.CAP_PROP_FPS); W, Hh = int(c.get(3)), int(c.get(4)); c2 = f"/content/renk_{u}.mp4"
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{Hh}", "-r", str(f), "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p", c2], stdin=subprocess.PIPE)
        x = np.arange(256, dtype=np.float32)
        for i in range(N):
            ok, k = c.read()
            if not ok: break
            L = cv2.cvtColor(k, cv2.COLOR_BGR2LAB); t = np.stack([np.clip((x - P[i, j]) * g[i, j] + H[j], 0, 255) for j in range(3)], 1).round().astype(np.uint8)[None]
            p.stdin.write(cv2.cvtColor(cv2.LUT(L, t), cv2.COLOR_LAB2BGR).tobytes())
        p.stdin.close(); p.wait(); shutil.copy(y, f"{E}/RENK_{os.path.basename(y)}"); shutil.copy(c2, y); print("DÜZELDİ", u, "kontrast çarpanı son:", g[-1].round(2), flush=True)
