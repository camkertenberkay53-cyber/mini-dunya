"""Bitmiş klipte tek kusuru kare kare temizler (yeniden üretmeden).
yildiz KLIP…        : kırmızı kumaş üstündeki beyaz simgeyi (yıldız, haç) kumaşın kendi kırmızısıyla kapatır
cisim KLIP x y w h  : ilk karede verilen kutudaki cismi (0–1 oran) izler, yanındaki toprakla örter
Aslı /content/dv_eski/NOKTA_<ad> olarak kalır."""
import os, shutil, subprocess, sys
import cv2, numpy as np
E = "/content/dv_eski"
sys.path.insert(0, "/content/md2/ai_motor"); os.chdir("/content/md2")
import kurgu2 as K; I = K.KLIP


def yildiz(im, _):
    h = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); H, W = im.shape[:2]
    r = (((h[..., 0] < 12) | (h[..., 0] > 166)) & (h[..., 1] > 110) & (h[..., 2] > 45)).astype(np.uint8)
    r = cv2.morphologyEx(r, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); n, et, ist, _c = cv2.connectedComponentsWithStats(r)
    beyaz = ((h[..., 1] < 120) & (h[..., 2] > 95)).astype(np.uint8); delik = np.zeros((H, W), np.uint8)
    for i in range(1, n):
        if ist[i, 4] < 250: continue
        q = np.argwhere(et == i)[:, ::-1].astype(np.int32); d = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(d, cv2.convexHull(q), 1); delik |= d & beyaz
    if not delik.any(): return im
    delik = cv2.dilate(delik, np.ones((7, 7), np.uint8)); x = im.copy(); say = 0
    ic = cv2.dilate(r, np.ones((3, 3), np.uint8)); n, et, ist, _c = cv2.connectedComponentsWithStats(delik); m = np.zeros((H, W), np.uint8)
    for i in range(1, n):
        b = (et == i).astype(np.uint8); hal = cv2.dilate(b, np.ones((9, 9), np.uint8)) & (1 - b)
        if (ic & hal).sum() > .6 * hal.sum(): m |= b; say += 1      # simgenin çevresi çoğunlukla kumaşsa simge kumaşın üstündedir
    if not say: return im
    src = im.copy(); src[(m == 0) & (r == 0)] = 0; ag = ((m == 0) & (r == 1)).astype(np.float32)
    pay = cv2.GaussianBlur(im.astype(np.float32) * ag[..., None], (0, 0), 7); bol = cv2.GaussianBlur(ag, (0, 0), 7)[..., None] + 1e-4
    y = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.2)[..., None]; y = np.maximum(y, m[..., None] * .92)
    return np.clip(im * (1 - y) + pay / bol * y, 0, 255).astype(np.uint8)


class Cisim:
    def __init__(s, x, y, w, h): s.k = [x, y, w, h]; s.once = None
    def __call__(s, im, _):
        H, W = im.shape[:2]; g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        if s.once is None:
            x, y, w, h = s.k; s.c = np.array([x * W, y * H]); s.b = np.array([w * W, h * H])
        else:
            m = np.zeros((H, W), np.uint8); a = (s.c - s.b).astype(int); b = (s.c + s.b).astype(int); m[max(0, a[1]):max(0, b[1]), max(0, a[0]):max(0, b[0])] = 255
            p = cv2.goodFeaturesToTrack(s.once, 200, .01, 5, mask=m) if m.any() else None
            if p is not None and len(p) > 8:
                q, st, _e = cv2.calcOpticalFlowPyrLK(s.once, g, p, None, winSize=(31, 31), maxLevel=4); ok = st[:, 0] == 1
                A, _i = cv2.estimateAffinePartial2D(p[ok], q[ok], ransacReprojThreshold=2)
                if A is not None: s.v = A
            s.c = s.v[:, :2] @ s.c + s.v[:, 2]; s.b = s.b * np.hypot(s.v[0, 0], s.v[1, 0])
        s.once = g; cx, cy = s.c; w, h = s.b
        if cy - h * .7 > H or cx - w * .7 > W: return im
        dx = w * 1.15; ms = np.zeros((H, W), np.float32); cv2.ellipse(ms, ((cx, cy), (w, h), 0), 1, -1); ms = cv2.GaussianBlur(ms, (0, 0), w * .05)
        M = np.float32([[1, 0, -dx], [0, 1, 0]]); src = cv2.warpAffine(im, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        hal = np.zeros((H, W), np.uint8); cv2.ellipse(hal, ((cx, cy), (w * 1.35, h * 1.35), 0), 1, -1); cv2.ellipse(hal, ((cx, cy), (w * 1.05, h * 1.05), 0), 0, -1)
        fark = (np.median(im[hal == 1], 0) - np.median(src[hal == 1], 0)) if hal.any() else 0
        return np.clip(im * (1 - ms[..., None]) + (src + fark) * ms[..., None], 0, 255).astype(np.uint8)


def isle(ad, f):
    y = f"{I}/drone_{ad}.mp4"; asil = f"{E}/NOKTA_drone_{ad}.mp4"
    if not os.path.exists(asil): shutil.copy2(y, asil)
    v = cv2.VideoCapture(asil); W, H = int(v.get(3)), int(v.get(4)); c = f"/content/nokta_{ad}.mp4"; n = d = 0
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(v.get(5)), "-i", "-", "-i", asil, "-map", "0:v", "-map", "1:a?",
                          "-c:v", "libx264", "-crf", "11", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", c], stdin=subprocess.PIPE)
    while True:
        r, im = v.read()
        if not r: break
        o = f(im, n); d += o is not im; n += 1; p.stdin.write(o.tobytes())
    p.stdin.close()
    if p.wait(): sys.exit("ffmpeg hatası")
    shutil.copy(c, y); print(ad, W, H, "kare", n, "değişen", d, flush=True)


if sys.argv[1] == "yildiz": [isle(a, yildiz) for a in sys.argv[2:]]
else: isle(sys.argv[2], Cisim(*map(float, sys.argv[3:7])))
