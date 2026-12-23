"""ÇARPMA KATMANI: kalabalik.py'nin yazdığı vuruş/düşüş anlarına (OLAY.json) çelik kıvılcımı ve toz koyar. Kan yok (YouTube yaş sınırı).
Kullanım: python carpma_katmani.py GIRDI.mp4 CIKTI.mp4 OLAY.json"""
import json, math, subprocess, sys
import cv2, numpy as np


def main(girdi, cikti, olay, kivilcim_orani=.6):
    olay = [o for o in olay if o.get("gorunur", True)]; c = cv2.VideoCapture(girdi); W, H, fps = int(c.get(3)), int(c.get(4)), c.get(5); rng = np.random.default_rng(7)
    e = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", girdi, "-map", "0:v", "-map", "1:a?", "-c:a", "copy", "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-pix_fmt", "yuv420p", cikti], stdin=subprocess.PIPE)
    K, T = [], []
    for o in olay:
        m = o["boy"] * H                                   # 1 metrenin piksel karşılığı
        if o["tip"] == "vurus" and rng.random() < kivilcim_orani:
            K += [(o["an"] + rng.uniform(0, .03), o["x"] * W, o["y"] * H, m * rng.uniform(1.5, 5), rng.uniform(-math.pi, .3), rng.uniform(.10, .28), m) for _ in range(rng.integers(9, 18))]
        T += [(o["an"] + rng.uniform(0, .1), o["x"] * W + rng.normal(0, .4) * m, o["y"] * H + (0 if o["tip"] == "dusus" else 1.7 * m), m, rng.uniform(-.4, .4), 1.0 if o["tip"] == "dusus" else .35) for _ in range(5 if o["tip"] == "dusus" else 1)]
    doku = cv2.GaussianBlur(rng.random((256, 256)).astype(np.float32), (0, 0), 9); doku = cv2.normalize(doku, None, 0, 1, cv2.NORM_MINMAX); n = 0
    yy, xx = np.mgrid[-1:1:256j, -1:1:256j].astype(np.float32); puf = np.clip(1 - (xx * xx + yy * yy), 0, 1) ** 1.3 * (.35 + .9 * doku)
    while True:
        ok, f = c.read()
        if not ok: break
        t = n / fps; n += 1; al = np.zeros((H // 2, W // 2), np.float32)
        for a, x, y, m, sx, g in T:
            u = (t - a) / 1.6
            if not 0 <= u < 1: continue
            b = m * (.5 + 1.5 * u ** .6) * (.6 + .4 * g); X, Y, B = x + sx * m * u, y - .7 * m * u, max(4, int(b)); x0, y0 = int(X / 2) - B // 2, int(Y / 2) - B // 2
            P = cv2.resize(puf, (B, B), interpolation=cv2.INTER_AREA) * (.38 * g * min(1, u * 8) * (1 - u) ** 1.2); xa, ya, xb, yb = max(0, x0), max(0, y0), min(W // 2, x0 + B), min(H // 2, y0 + B)
            if xa < xb and ya < yb: al[ya:yb, xa:xb] = 1 - (1 - al[ya:yb, xa:xb]) * (1 - np.clip(P[ya - y0:yb - y0, xa - x0:xb - x0], 0, .8))
        if al.max() > .01:
            A = cv2.resize(cv2.GaussianBlur(al, (0, 0), 1.5), (W, H))[..., None]; ren = np.float32(cv2.mean(f[int(H * .6):])[:3]) * .5 + np.float32([125, 150, 170]) * .5; f = (f * (1 - A) + ren * A).astype(np.uint8)
        L = np.zeros_like(f)
        for a, x, y, v, ac, om, m in K:
            u = t - a
            if not 0 <= u < om: continue
            q = lambda s: (int((x + v * math.cos(ac) * s) * 8), int((y + v * math.sin(ac) * s + 4.9 * m * s * s) * 8)); g = 1 - u / om
            cv2.line(L, q(max(0, u - .03)), q(u + .012), (int(90 * g + 40), int(190 * g + 30), 255), max(1, round(m * .03)), cv2.LINE_AA, 3)
        if L.any(): f = cv2.add(f, cv2.add(L, cv2.GaussianBlur(L, (0, 0), 4)))
        e.stdin.write(f.tobytes())
    e.stdin.close(); e.wait(); return len(K), len(T)


if __name__ == "__main__":
    k, t = main(sys.argv[1], sys.argv[2], json.load(open(sys.argv[3]))); print(f"CARPMA_TAMAM {k} kıvılcım {t} toz")
