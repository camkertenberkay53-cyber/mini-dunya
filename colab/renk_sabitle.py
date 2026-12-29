"""Asıl klip + devam çekiminde (…u) renk kaymasını ölçer / düzeltir. Hedef: asıl klibin ilk karelerinin renk dengesi (Lab). İki klip aynı hedefe çekilir, ekleme yerinde sıçrama olmaz.
Kontrast ve renk tam, parlaklık yarım düzeltilir (toz/ışık değişimi doğal kalsın). Klasör: KLASOR ortam değişkeni.
python3 colab/renk_sabitle.py olc | duzelt KLIP… | duzelt hepsi | kare ASIL.mp4 KARE.jpg      örn. duzelt g6u nb34u  (eskisi dv_eski/RENK_…; ikinci kez çalışırsa eskiden başlar)"""
import cv2, glob, numpy as np, os, shutil, subprocess, sys
I = os.environ.get("KLASOR", "/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle"); E = "/content/dv_eski"; os.makedirs(E, exist_ok=True); X = np.arange(256, dtype=np.float32)


def olc(kare): x = cv2.cvtColor(cv2.resize(kare, (320, 180), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32); return np.concatenate([x.mean(0), x.std(0)])


def dizi(yol, adim=1):
    c = cv2.VideoCapture(yol); r = []; i = 0
    while True:
        ok, k = c.read()
        if not ok: return np.array(r)
        if i % adim == 0: r.append(olc(k))
        i += 1


def cek(kare, P, H):
    g = np.clip(H[3:] / np.maximum(P[3:], 1), 0.6, 1.45); m = np.array([0.5 * H[0] + 0.5 * P[0], H[1], H[2]])
    t = np.stack([np.clip((X - P[j]) * g[j] + m[j], 0, 255) for j in range(3)], 1).round().astype(np.uint8)[None]
    return cv2.cvtColor(cv2.LUT(cv2.cvtColor(kare, cv2.COLOR_BGR2LAB), t), cv2.COLOR_LAB2BGR)


def asil(u): return next((y for y in (f"{I}/drone_{u[:-1]}_{n}.mp4" for n in (0, 1)) if os.path.exists(y)), None)


def kaynak(y): e = f"{E}/RENK_{os.path.basename(y)}"; return e if os.path.exists(e) else y


def duzelt(y, H):
    k0 = kaynak(y); S = dizi(k0); w = np.hanning(25); w /= w.sum(); P = np.stack([np.convolve(np.pad(S[:, k], 12, mode="edge"), w, "valid") for k in range(6)], 1)
    if k0 == y: shutil.copy(y, f"{E}/RENK_{os.path.basename(y)}")
    c = cv2.VideoCapture(k0); f, W, B = c.get(cv2.CAP_PROP_FPS), int(c.get(3)), int(c.get(4)); ara = f"/content/renk_{os.path.basename(y)}"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{B}", "-r", str(f), "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p", ara], stdin=subprocess.PIPE); n = 0
    for i in range(len(S)):
        ok, k = c.read()
        if not ok: break
        p.stdin.write(cek(k, P[i], H).tobytes()); n += 1
    p.stdin.close()
    if p.wait() == 0 and n == len(S): shutil.copy(ara, y); print("DÜZELDİ", os.path.basename(y), "kontrast", round(float(S[0, 3]), 1), "→", round(float(S[-1, 3]), 1), "hedef", round(float(H[3]), 1), flush=True)
    else: print("OLMADI", y, flush=True)
    os.path.exists(ara) and os.remove(ara)


if __name__ == "__main__":
    if sys.argv[1] == "kare":      # devam çekiminin ilk karesini asıl klibin başlangıç rengine çeker
        H = dizi(sys.argv[2])[:12].mean(0); k = cv2.imread(sys.argv[3]); cv2.imwrite(sys.argv[3], cek(k, olc(k), H), [cv2.IMWRITE_JPEG_QUALITY, 98])
    else:
        U = [os.path.basename(y)[6:-6] for y in sorted(glob.glob(f"{I}/drone_*u_0.mp4"))]; s = []
        if sys.argv[1] == "olc":
            for u in U:
                if asil(u): A = dizi(asil(u), 24)[:2].mean(0); B = dizi(f"{I}/drone_{u}_0.mp4", 24)[-3:].mean(0); s.append((abs(B[3] - A[3]) + abs(B[2] - A[2]) + abs(B[1] - A[1]), u, B - A))
            for t, u, d in sorted(s, key=lambda z: -z[0]): print(f"{u:7s} {t:5.1f}  parlaklık {d[0]:+5.1f}  kontrast {d[3]:+5.1f}  kırmızı {d[1]:+4.1f}  sarı {d[2]:+4.1f}")
        else:
            for u in ([u for u in U if not os.path.exists(f"{E}/RENK_drone_{u}_0.mp4")] if sys.argv[2:] == ["hepsi"] else sys.argv[2:]):
                a = asil(u)
                if a: H = dizi(kaynak(a))[:12].mean(0); duzelt(a, H); duzelt(f"{I}/drone_{u}_0.mp4", H)
