"""TOP / TÜFEK ATEŞİ KATMANI: klibin ya da karenin üstüne namlu alevi, barut dumanı, çevre aydınlanması ve sarsıntı ekler.
Yapay zekâ videoda topu ateşletemediğinde kullanılır (kod üretir; hazır stok ya da lisans gerekmez).
Kullanım: python alev_katmani.py GIRDI(.mp4|.jpg) CIKTI.mp4 '[{"an":0.6,"x":0.44,"y":0.55,"aci":180,"boy":0.16}, ...]' [SURE_SN=5]
an: saniye; x,y: namlu ağzı (0-1); aci: alevin yönü (derece, 0=sağa, 180=sola, 90=yukarı); boy: alev uzunluğu / kare genişliği."""
import json, math, os, subprocess, sys
import cv2, numpy as np

FPS = 16


def gurultu(rng, n, kat=5):
    g = np.zeros((n, n), np.float32)
    for k in range(kat): g += cv2.resize(rng.random((2 ** (k + 2), 2 ** (k + 2)), dtype=np.float32), (n, n), interpolation=cv2.INTER_CUBIC) / 1.8 ** k
    return (g - g.min()) / (np.ptp(g) + 1e-6)


def ucgen(v): return (47.5 - np.abs(np.mod(v, 190) - 95) * .5 + 23).clip(0, 95).astype(np.float32)   # dikişsiz tekrar


def puf(rng, n=256):
    """Tek duman yumağı: kenarı parçalı alfa + içten ışıklı hacim hissi."""
    y, x = np.mgrid[-1:1:n * 1j, -1:1:n * 1j].astype(np.float32); r = np.sqrt(x * x + y * y); g = gurultu(rng, n)
    a = np.clip(1.15 - r * 1.25 - (g - .5) * 1.1, 0, 1) ** 1.1 * np.clip((1 - r) * 5, 0, 1); isik = np.clip(.93 - .1 * y - .05 * x + (g - .5) * .2, .74, 1.03)
    return a, isik


def yapistir(img, a, renk, cx, cy, cap, aci, guc):
    H, W = img.shape[:2]; n = a.shape[0]; M = cv2.getRotationMatrix2D((n / 2, n / 2), aci, 2 * cap / n); M[:, 2] += [cx - n / 2, cy - n / 2]
    x0, x1, y0, y1 = max(0, int(cx - cap * 1.5)), min(W, int(cx + cap * 1.5) + 1), max(0, int(cy - cap * 1.5)), min(H, int(cy + cap * 1.5) + 1)
    if x1 <= x0 or y1 <= y0 or guc <= 0: return
    M[:, 2] -= [x0, y0]; A = (cv2.warpAffine(a, M, (x1 - x0, y1 - y0)) * guc)[..., None]; R = cv2.warpAffine(renk, M, (x1 - x0, y1 - y0), borderMode=cv2.BORDER_REPLICATE)[..., None] * np.array([246, 247, 244], np.float32)
    k = img[y0:y1, x0:x1]; k[:] = k * (1 - A) + R * A


def atis(img, t, A, P):
    """t: ateşten beri geçen sn. Sıra: duman → alev → çevre ışığı."""
    H, W = img.shape[:2]; ux, uy = math.cos(math.radians(A["aci"])), -math.sin(math.radians(A["aci"])); L = A["boy"] * W; x, y = A["x"] * W, A["y"] * H
    if t < 0: return
    for p in P:
        yas = t - p["gec"]
        if yas <= 0: continue
        yol = L * p["uz"] * (1 - math.exp(-yas * 3.2)); cap = L * p["cap"] * (.25 + 1.15 * (1 - math.exp(-yas * 1.5)))
        yapistir(img, p["a"], p["i"], x + ux * yol - uy * p["yan"] * cap * .6 + p["ruz"] * W * yas, y + uy * yol + ux * p["yan"] * cap * .6 - .035 * H * yas, cap, p["aci"] + p["don"] * yas,
                 min(1, yas * 9) * p["g"] * math.exp(-max(0, yas - .8) * .42))
    s = 1.0 if t < 1.4 / FPS else .55 if t < 2.4 / FPS else .18 if t < 3.4 / FPS else 0
    if s:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); a = (xx - x) * ux + (yy - y) * uy; b = -(xx - x) * uy + (yy - y) * ux; u = a / L; g = cv2.resize(P[0]["ham"], (W, H)); ince = cv2.remap(P[1]["ham"], ucgen(u * 34 - t * 260), ucgen(b / L * 85 + 48), cv2.INTER_LINEAR)
        gen = L * (.05 + .34 * np.clip(u, 0, 1) ** .7) * (.6 + .55 * g + .55 * (ince - .5) * np.clip(u * 3, 0, 1) + .2); ic = np.clip(1 - np.abs(b) / np.maximum(gen, 1), 0, 1) * np.clip(u * 14 + 1, 0, 1) * np.clip((1.05 - u + (g - .5) * .5) * 2.2, 0, 1)
        hale = np.exp(-((a - L * .35) ** 2 + b ** 2) / (2 * (L * .55) ** 2)); isik = np.exp(-((a - L * .3) ** 2 + b ** 2) / (2 * (L * 1.7) ** 2))
        img *= 1 + (.3 * s * isik)[..., None] * np.array([.35, .7, 1.0], np.float32)
        img += s * hale[..., None] * np.array([4, 28, 60], np.float32)
        ic = ic * np.clip(.62 + .9 * (ince - .3) + .5 * (1 - np.clip(u * 1.6, 0, 1)), .15, 1.15)
        al = (np.clip(ic * 1.9, 0, 1) * min(1, s * 1.3))[..., None]; c = np.clip(ic * 1.25, 0, 1)[..., None]      # alev örtücüdür: parlak gökte de görünür
        renk = np.array([20, 95, 235], np.float32) * (1 - c) + np.array([120, 215, 255], np.float32) * c; renk = renk + (c ** 4) * np.array([110, 35, 0], np.float32)
        img[:] = img * (1 - al) + renk * al


def main(girdi, cikti, atislar, sure=5.0):
    A = json.loads(atislar) if isinstance(atislar, str) else atislar; durgun = girdi.lower().endswith((".jpg", ".png", ".jpeg"))
    if durgun:
        r = cv2.resize(cv2.imread(girdi), (1280, 704), interpolation=cv2.INTER_AREA); K = lambda n: r; N = int(sure * FPS) + 1
    else:
        c = cv2.VideoCapture(girdi); F = []
        while True:
            ok, k = c.read()
            if not ok: break
            F.append(k)
        K, N = (lambda n: F[n]), len(F)
    H, W = K(0).shape[:2]; rng = np.random.default_rng(11); D = []
    for a in A:
        ham = gurultu(rng, 96); P = [dict(zip("ai", puf(rng)), ham=ham, gec=rng.uniform(0, .28) * (k / 22), uz=rng.uniform(.1, 1.25), cap=rng.uniform(.16, .4), yan=rng.uniform(-1, 1), aci=rng.uniform(0, 360),
                                       don=rng.uniform(-14, 14), g=rng.uniform(.6, .95), ruz=a.get("ruzgar", .012)) for k in range(26)]
        D.append((a, P))
    e = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", cikti], stdin=subprocess.PIPE)
    for n in range(N):
        t = n / FPS; img = K(n).astype(np.float32); sar = 0.0
        for a, P in D:
            atis(img, t - a["an"], a, P); q = t - a["an"]
            if q >= 0: sar += a["boy"] * math.exp(-q * 7) * 1.4
        img = np.clip(img, 0, 255).astype(np.uint8); z = 1 + (.03 if durgun else .012) + (.035 * n / N if durgun else 0)
        M = cv2.getRotationMatrix2D((W / 2, H / 2), sar * 1.5 * math.sin(n * 2.3), z); M[:, 2] += [sar * W * .02 * math.sin(n * 2.9), sar * W * .02 * math.cos(n * 3.7)]
        e.stdin.write(cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).tobytes())
    e.stdin.close(); e.wait(); print("ALEV_TAMAM", cikti, N, "kare", len(A), "atış")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 5.0)
