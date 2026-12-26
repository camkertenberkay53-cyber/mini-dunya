"""Yeniden çekilecek Ankara kliplerinin temiz ilk karelerini hazırlar (kırpar, küçük lekeyi siler) → /content/ek_kareler.tar"""
import os, cv2, numpy as np, subprocess
T, C = "/content/tk", "/content/ek_kare"; os.makedirs(C, exist_ok=True)
E = {"F23v": ("F23u_0", (0, 0, 1, 1), []), "nb16v": ("nb16_0", (0, 0, 1, 1), []), "F22v": ("F22u_0", (.15, .07, 1, .92), []),
     "kle7v": ("kle7_0", (0, .17, .60, .77), [(.322, .35, .35, .39), (.37, .35, .412, .395)]), "kle5v": ("kle5_0", (.08, .165, .915, 1), []), "kv06v": ("kv06_0", (0, 0, 1, 1), [])}
S = []
for a, (k, (x0, y0, x1, y1), L) in E.items():
    im = cv2.imread(f"{T}/{k}.jpg"); H, W = im.shape[:2]
    for p in L:
        m = np.zeros((H, W), np.uint8); m[int(p[1] * H):int(p[3] * H), int(p[0] * W):int(p[2] * W)] = 255; h = im[int(p[1] * H) + 45:int(p[3] * H) + 45, int(p[0] * W):int(p[2] * W)]
        im = cv2.seamlessClone(im[int(p[1] * H) + 40:int(p[3] * H) + 40, int(p[0] * W):int(p[2] * W)], im, 255 * np.ones(h.shape, np.uint8), (int((p[0] + p[2]) / 2 * W), int((p[1] + p[3]) / 2 * H)), cv2.NORMAL_CLONE)
    k = cv2.resize(im[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)], (1920, 1088), interpolation=cv2.INTER_LANCZOS4); cv2.imwrite(f"{C}/{a}.jpg", k, [1, 97]); S.append(cv2.resize(k, (640, 363)))
cv2.imwrite("/content/ek_sayfa.jpg", np.vstack([np.hstack(S[:3]), np.hstack(S[3:])])); subprocess.run(f"cd {C} && tar -cf /content/ek_kareler.tar *.jpg", shell=True, check=True); print("EK_PAKET", len(E))
