"""Kliplerden kontrol sayfası: her klip bir satırda N kare. python3 colab/sayfa.py CIKTI.jpg N KLIP.mp4 …"""
import cv2, numpy as np, os, sys
C, N = sys.argv[1], int(sys.argv[2]); S = []
for y in sys.argv[3:]:
    v = cv2.VideoCapture(y); n = int(v.get(7)); q = []
    for i in range(N):
        v.set(1, int((n - 3) * i / (N - 1))); r, im = v.read(); im = im if r else np.zeros((1080, 1920, 3), np.uint8); h = 540 if im.shape[0] > im.shape[1] else 360; q.append(cv2.resize(im, (int(im.shape[1] * h / im.shape[0]), h), interpolation=cv2.INTER_AREA))
    z = np.hstack(q); cv2.putText(z, os.path.basename(y)[:-4], (8, 28), 0, .9, (0, 255, 255), 2); S.append(z)
w = max(z.shape[1] for z in S); cv2.imwrite(C, np.vstack([cv2.copyMakeBorder(z, 0, 4, 0, w - z.shape[1], cv2.BORDER_CONSTANT) for z in S]), [1, 90]); print("SAYFA", C, len(S))
