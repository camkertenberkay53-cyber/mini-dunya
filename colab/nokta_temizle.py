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
    """Her kırmızı kumaşın içindeki kırmızı olmayan ya da belirgin açık renkli yerleri çevredeki kumaş rengiyle doldurur."""
    h = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); H, W = im.shape[:2]
    r = (((h[..., 0] < 11) | (h[..., 0] > 167)) & (h[..., 1] > 135) & (h[..., 2] > 40)).astype(np.uint8)
    r = cv2.morphologyEx(r, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); n, et, ist, _c = cv2.connectedComponentsWithStats(cv2.dilate(r, np.ones((9, 9), np.uint8))); x = im
    for i in range(1, n):
        X, Y, w, hh, al = ist[i]
        if al < 900 or al < .25 * w * hh: continue
        k = max(9, int(min(w, hh) * .45)) | 1; p = k; a, b, c, d = max(0, Y - p), min(H, Y + hh + p), max(0, X - p), min(W, X + w + p)
        q = (r[a:b, c:d] & (et[a:b, c:d] == i)).astype(np.uint8); v = h[a:b, c:d, 2].astype(np.float32)
        if q.sum() < 300: continue
        q &= (v < np.percentile(v[q == 1], 80) * 1.35).astype(np.uint8)
        dolu = cv2.morphologyEx(cv2.copyMakeBorder(q, k, k, k, k, cv2.BORDER_CONSTANT), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))[k:-k, k:-k]
        m = cv2.dilate(dolu & (1 - q), np.ones((3, 3), np.uint8)) & dolu
        if not m.any(): continue
        g = im[a:b, c:d].astype(np.float32); ag = cv2.erode(q, np.ones((3, 3), np.uint8)).astype(np.float32); s = max(4, k * .3)
        pay = cv2.GaussianBlur(g * ag[..., None], (0, 0), s); bol = cv2.GaussianBlur(ag, (0, 0), s)[..., None] + 1e-4
        y = np.maximum(cv2.GaussianBlur(m.astype(np.float32), (0, 0), 1.2), m * .95)[..., None]
        if x is im: x = im.copy()
        x[a:b, c:d] = np.clip(g * (1 - y) + pay / bol * y, 0, 255).astype(np.uint8)
    return x


YOL = {"F07_0": [(.2, 933, 753), (.7, 927, 748), (1.2, 888, 740), (1.7, 881, 728), (2.2, 855, 715), (2.7, 796, 698), (3.3, 755, 681), (4, 713, 661), (4.7, 665, 641)]}      # flamanın sn, x, y yolu


def flama(im, n, yol=YOL["F07_0"]):
    """Çimenin önünde tek duran küçük beyaz flamayı koyu kırmızıya çevirir; yalnız ölçülen yolun çevresindeki parçaya dokunur (sis ve miğferler dışarıda)."""
    T, PX, PY = zip(*yol); H, W = im.shape[:2]; cx, cy = np.interp(n / 24, T, PX), np.interp(n / 24, T, PY)
    a, b = int(.55 * H), int(.76 * H); p = im[a:b]; h = cv2.cvtColor(p, cv2.COLOR_BGR2HSV)
    beyaz = ((h[..., 1] < 95) & (h[..., 2] > 135)).astype(np.uint8); kir = (((h[..., 0] < 9) | (h[..., 0] > 168)) & (h[..., 1] > 90) & (h[..., 2] > 60)).astype(np.uint8)
    k, et, ist, mer = cv2.connectedComponentsWithStats(cv2.dilate(beyaz | kir, np.ones((3, 3), np.uint8))); x = im
    for i in range(1, k):
        if ist[i, 4] < 40 or ist[i, 2] > 70 or ist[i, 3] > 60 or abs(mer[i][0] - cx) > 40 or abs(mer[i][1] + a - cy) > 24 or not (beyaz[et == i].sum() > 12): continue
        if x is im: x = im.copy()
        m = cv2.GaussianBlur((et == i).astype(np.float32) * np.maximum(cv2.dilate(beyaz, np.ones((3, 3), np.uint8)), kir), (0, 0), .8)[..., None]; v = p.astype(np.float32).mean(2, keepdims=True) / 200
        x[a:b] = np.clip(x[a:b] * (1 - m) + v * np.float32([38, 32, 128]) * m, 0, 255).astype(np.uint8)
    if x is im: print("flama yok", n, end=" ")
    return x


class Cisim:
    """İlk karede cismi yanındaki toprakla örter; o temiz kareyi, izlenen yüzeyin hareketiyle (afin) her kareye taşır."""
    def __init__(s, x, y, w, h): s.k = [x, y, w, h]; s.once = None; s.A = np.eye(3); s.v = np.eye(3)[:2]
    def maske(s, W, H, b=1.0):
        m = np.zeros((H, W), np.float32); cv2.ellipse(m, (tuple(s.c0), tuple(s.b0 * b), 0), 1, -1); return m
    def __call__(s, im, _):
        H, W = im.shape[:2]; g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        if s.once is None:
            x, y, w, h = s.k; s.c0 = np.array([x * W, y * H]); s.b0 = np.array([w * W, h * H]); s.once = g
            ms = cv2.GaussianBlur(s.maske(W, H), (0, 0), 9)[..., None]; src = cv2.warpAffine(im, np.float32([[1, 0, -s.b0[0] * 1.15], [0, 1, 0]]), (W, H), borderMode=cv2.BORDER_REFLECT)
            hal = (s.maske(W, H, 1.35) - s.maske(W, H, 1.05)) > 0; s.temiz = np.clip(im * (1 - ms) + (src + np.median(im[hal], 0) - np.median(src[hal], 0)) * ms, 0, 255).astype(np.float32)
            s.ms = cv2.GaussianBlur(s.maske(W, H, .97), (0, 0), 9); s.hal = hal.astype(np.uint8); return s.temiz.astype(np.uint8)
        m = (cv2.warpAffine(s.maske(W, H, 1.7), s.A[:2], (W, H)) > .5).astype(np.uint8) * 255
        p = cv2.goodFeaturesToTrack(s.once, 500, .0008, 5, mask=m) if m.any() else None
        if p is not None and len(p) > 12:
            q, st, _e = cv2.calcOpticalFlowPyrLK(s.once, g, p, None, winSize=(31, 31), maxLevel=4); ok = st[:, 0] == 1
            A, _i = cv2.estimateAffine2D(p[ok], q[ok], ransacReprojThreshold=1.5)
            if A is not None: s.v = A
        s.A = np.vstack([s.v, [0, 0, 1]]) @ s.A; s.once = g; ms = cv2.warpAffine(s.ms, s.A[:2], (W, H))
        if ms.max() < .01: return im
        src = cv2.warpAffine(s.temiz, s.A[:2], (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT); hal = cv2.warpAffine(s.hal, s.A[:2], (W, H)) > 0
        f = (np.median(im[hal], 0) - np.median(src[hal], 0)) if hal.sum() > 500 else getattr(s, "f", 0); s.f = f if _ == 1 else .85 * getattr(s, "f", f) + .15 * f
        return np.clip(im * (1 - ms[..., None]) + (src + s.f) * ms[..., None], 0, 255).astype(np.uint8)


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
elif sys.argv[1] == "kirp":                                                      # kirp KLIP x0 y0 x1 y1 : kenardaki yabancı cismi kadraj dışında bırakır
    a, b, c, d = map(float, sys.argv[3:7])
    def kirp(im, _): H, W = im.shape[:2]; return cv2.resize(im[int(b * H):int(d * H), int(a * W):int(c * W)], (W, H), interpolation=cv2.INTER_LANCZOS4)
    isle(sys.argv[2], kirp)
elif sys.argv[1] == "pus":                                                       # pus KLIP x0 x1 y yarıçap güç : uzak ufuk şeridini gökyüzü rengindeki pusla örter
    a, b, y, r, g = map(float, sys.argv[3:8])
    def pus(im, _):
        H, W = im.shape[:2]; Y = np.exp(-((np.arange(H) / H - y) / r) ** 2)[:, None]; X = np.clip(np.minimum(np.arange(W) / W - a, b - np.arange(W) / W) / .06 + 1, 0, 1)[None]
        m = (g * Y * X)[..., None].astype(np.float32); c = np.median(im[int((y - 3 * r) * H):int((y - 2 * r) * H) + 2, int(max(0, a) * W):int(min(1, b) * W)].reshape(-1, 3), 0)
        return np.clip(im * (1 - m) + (c * .97) * m, 0, 255).astype(np.uint8)
    isle(sys.argv[2], pus)
elif sys.argv[1] == "flama": [isle(a, flama) for a in sys.argv[2:]]
else: isle(sys.argv[2], Cisim(*map(float, sys.argv[3:7])))
