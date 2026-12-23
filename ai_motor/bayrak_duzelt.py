"""Arka plandaki kırmızı bayrakların üstündeki beyaz sembolleri (haç, daire...) bayrağın kendi kırmızısıyla kapatır.
23 Ara: model Otlukbeli ordugâhına beyaz haçlı ve beyaz daireli kırmızı bayraklar çizdi; tarihe aykırı ve yayınlanamaz.
Kullanım: python bayrak_duzelt.py GIRDI(.jpg|.mp4) CIKTI x,y,w,h [x,y,w,h ...]   (kutu yalnız bayrağı içersin)"""
import subprocess, sys
import cv2, numpy as np


def duzelt(im, kutular):
    for x, y, w, h in kutular:
        p = im[y:y + h, x:x + w]
        hsv = cv2.cvtColor(p, cv2.COLOR_BGR2HSV)
        k = (((hsv[..., 0] < 13) | (hsv[..., 0] > 165)) & (hsv[..., 1] > 85) & (hsv[..., 2] > 35)).astype(np.uint8)
        k = cv2.morphologyEx(k, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        n, et, ist, _ = cv2.connectedComponentsWithStats(k, connectivity=8)
        nok = [np.argwhere(et == i)[:, ::-1] for i in range(1, n) if ist[i, cv2.CC_STAT_AREA] >= max(8, w * h * 0.002)]
        if not nok:
            continue
        # satır satır doldur: bayrak kumaşı aynı satırdaki en sol ve en sağ kırmızı arasındadır (gökyüzüne taşmaz)
        dolu = np.zeros_like(k); hepsi = np.zeros_like(k)
        for q in nok:
            hepsi[q[:, 1], q[:, 0]] = 1
        for r in range(h):
            c = np.flatnonzero(hepsi[r])
            if len(c) > 1:
                dolu[r, c[0]:c[-1] + 1] = 1
        for c in range(w):
            r = np.flatnonzero(hepsi[:, c])
            if len(r) > 1:
                dolu[r[0]:r[-1] + 1, c] = 1
        delik = cv2.dilate(((dolu == 1) & (hsv[..., 1] < 150) & (hepsi == 0)).astype(np.uint8), np.ones((3, 3), np.uint8)) & cv2.dilate(dolu, np.ones((3, 3), np.uint8))
        if delik.any():
            im[y:y + h, x:x + w] = cv2.inpaint(p, delik * 255, 4, cv2.INPAINT_TELEA)
    return im


def main():
    g, c = sys.argv[1:3]; kutu = [tuple(map(int, a.split(","))) for a in sys.argv[3:]]
    if not g.endswith(".mp4"):
        cv2.imwrite(c, duzelt(cv2.imread(g), kutu), [cv2.IMWRITE_JPEG_QUALITY, 96]); return
    v = cv2.VideoCapture(g); fps = v.get(5); W, H = int(v.get(3)), int(v.get(4))
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                          "-i", g, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "12", "-preset", "slow", "-pix_fmt", "yuv420p",
                          "-c:a", "copy", c], stdin=subprocess.PIPE)
    while True:
        r, im = v.read()
        if not r:
            break
        p.stdin.write(duzelt(im, kutu).tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit("ffmpeg hatası")


if __name__ == "__main__":
    main()
