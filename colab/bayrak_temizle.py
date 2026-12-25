"""Beyaz bayrakta beliren işareti siler (GPU yok). Kullanım: bayrak_temizle.py GIRDI CIKTI KART.jpg '[[kare,x0,y0,x1,y1],...]' (1080x1920 koordinat; ara kareler doğrusal)"""
import json, subprocess, sys
import cv2, numpy as np
g, c, kart, B = sys.argv[1], sys.argv[2], sys.argv[3], np.array(json.loads(sys.argv[4]), float)
v = cv2.VideoCapture(g); fps = v.get(5); W, H = int(v.get(3)), int(v.get(4))
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "13", "-pix_fmt", "yuv420p", c], stdin=subprocess.PIPE)
n, K = 0, []
while True:
    ok, f = v.read()
    if not ok: break
    x0, y0, x1, y1 = [int(np.clip(np.interp(n, B[:, 0], B[:, i]), 0, W if i % 2 else H)) for i in (1, 2, 3, 4)]
    r = f[y0:y1, x0:x1]
    if n >= B[0, 0] and r.size:
        h = cv2.cvtColor(r, cv2.COLOR_BGR2HSV); m = ((h[..., 2] > 150) & (h[..., 1] < 70)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)); k, L, S, _ = cv2.connectedComponentsWithStats(m)
        if k > 1:
            b = 1 + int(np.argmax(S[1:, 4])); cs, _ = cv2.findContours((L == b).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            hull = np.zeros_like(m); cv2.fillConvexPoly(hull, cv2.convexHull(np.vstack(cs)), 1); hull = cv2.erode(hull, np.ones((9, 9), np.uint8))
            koyu = ((h[..., 2] < 135) & (hull > 0)).astype(np.uint8); koyu = cv2.dilate(koyu, np.ones((11, 11), np.uint8)) & hull
            r[:] = cv2.inpaint(r, koyu * 255, 7, cv2.INPAINT_TELEA)
    if n % 11 == 0: K.append(cv2.resize(f[700:1150], None, fx=.55, fy=.55))
    p.stdin.write(f.tobytes()); n += 1
p.stdin.close(); p.wait(); K = K[:9]; K += [K[-1] * 0] * (9 - len(K)); cv2.imwrite(kart, np.vstack([np.hstack(K[i:i + 3]) for i in (0, 3, 6)])); print("TEMIZ", n, W, H)
