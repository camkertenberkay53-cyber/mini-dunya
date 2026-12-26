"""Sancaklardaki simgeyi kapatır: Grounding DINO sancakların kutusunu her 5 karede bir verir, aradaki kareler aradeğerlenir, kutunun içinde kumaşın kendi rengi bulunup kumaş olmayan iç kısım o renkle doldurulur.
python3 colab/sancak_duz.py KLIP…      asıl kopya /content/dv_eski/SANCAK_<ad>; önce/sonra sayfası /content/sancak/<ad>.jpg"""
import os, shutil, subprocess, sys
import cv2, numpy as np
os.chdir("/content/md2"); sys.path.insert(0, "ai_motor"); import kurgu2 as K
E, C = "/content/dv_eski", "/content/sancak"; os.makedirs(E, exist_ok=True); os.makedirs(C, exist_ok=True); AR = 8


_M = {}


def kutular(F, W, H):
    """Grounding DINO (Apache-2.0, Colab kartında, ücretsiz): her 5 karede bir bütün sancaklar. Düz sancağa duzle() zaten dokunmaz (kapalı ve ayrı renkli iç bölge yoktur)."""
    import torch
    from transformers import AutoModelForZeroShotObjectDetection as A, AutoProcessor as P
    if not _M: _M["p"] = P.from_pretrained("IDEA-Research/grounding-dino-base"); _M["m"] = A.from_pretrained("IDEA-Research/grounding-dino-base").to("cuda").eval()
    idx = list(range(0, len(F), AR)); B = []
    from torchvision.ops import nms
    for n in idx:
        K_ = []; S_ = []
        for x0, y0, w, h in [(0, 0, W, H)] + [(x, y, W // 2, H // 2) for y in (0, H // 2) for x in (0, W // 4, W // 2)]:      # tüm kare + 6 yakın parça (uzaktaki küçük sancaklar)
            im = cv2.cvtColor(F[n][y0:y0 + h, x0:x0 + w], cv2.COLOR_BGR2RGB); g = _M["p"](images=im, text="a flag. a banner. a pennant.", return_tensors="pt").to("cuda")
            with torch.no_grad(), torch.autocast("cuda", torch.float16): o = _M["m"](**g)
            sk = o.logits.float().sigmoid().max(-1)[0][0]; bx = o.pred_boxes.float()[0]; ok = sk > .30
            for (cx, cy, bw, bh), q in zip(bx[ok].tolist(), sk[ok].tolist()):
                k = [x0 + (cx - bw / 2) * w, y0 + (cy - bh / 2) * h, x0 + (cx + bw / 2) * w, y0 + (cy + bh / 2) * h]
                if (k[2] - k[0]) < .3 * W and (k[3] - k[1]) < .45 * H and min(k[2] - k[0], k[3] - k[1]) > 9: K_.append(k); S_.append(q)
        B.append([np.array(K_[i]) for i in nms(torch.tensor(K_), torch.tensor(S_), .45).tolist()] if K_ else [])
    return idx, B


def ara(idx, B, n):
    i = min(n // AR, len(idx) - 1); A = B[i]
    if i + 1 >= len(idx): return A
    f = (n - idx[i]) / AR; o, kul = [], set()
    for a in A:
        ma = (a[:2] + a[2:]) / 2; s = [(np.hypot(*((b[:2] + b[2:]) / 2 - ma)), j) for j, b in enumerate(B[i + 1]) if j not in kul]; b = min(s) if s else None
        if b and b[0] < 2.2 * max(a[2] - a[0], a[3] - a[1]) + 30: kul.add(b[1]); o.append(a * (1 - f) + B[i + 1][b[1]] * f)
        elif f <= .5: o.append(a)
    return o + [b for j, b in enumerate(B[i + 1]) if j not in kul and f > .5]


def duzle(im, k):
    """Kutudaki kumaşın rengini bulur, kapalı alanın içinde o renkten sapanı komşu kumaşla doldurur."""
    H, W = im.shape[:2]; w, h = k[2] - k[0], k[3] - k[1]; p = .18 * max(w, h) + 4; x0, y0, x1, y1 = int(max(0, k[0] - p)), int(max(0, k[1] - p)), int(min(W, k[2] + p)), int(min(H, k[3] + p)); g = im[y0:y1, x0:x1]
    if min(w, h) < 20: return 0                                                      # uzaktaki minik sancakta simge okunmaz, dokunma
    L = cv2.cvtColor(g.astype(np.float32) / 255, cv2.COLOR_BGR2LAB); gh, gw = g.shape[:2]; ic = np.zeros((gh, gw), bool); ic[int(p):gh - int(p), int(p):gw - int(p)] = True; cev = np.median(L[~ic], 0)
    q = L * np.array([.45, 1, 1], np.float32); v = q[ic].reshape(-1, 3)
    if len(v) < 60: return 0
    _a, et, m = cv2.kmeans(v, 4, None, (3, 20, .5), 2, cv2.KMEANS_PP_CENTERS); say = np.bincount(et[:, 0], minlength=4); u = np.linalg.norm(m - cev * [.45, 1, 1], axis=1); s = say * np.clip(u - 4, 0, 25)
    r = m[int(np.argmax(s))]; d = np.linalg.norm(q - r, axis=2); kum = ((d < 11) & (d < np.linalg.norm(q - cev * [.45, 1, 1], axis=2))).astype(np.uint8)
    n, e2, ist, _c = cv2.connectedComponentsWithStats(cv2.morphologyEx(kum, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)))
    if n < 2: return 0
    j = 1 + int(np.argmax(ist[1:, 4])); 
    if ist[j, 4] < .16 * w * h: return 0
    kum &= (e2 == j).astype(np.uint8); z = max(3, int(min(w, h) * .42)) | 1; dolu = cv2.copyMakeBorder(kum, z, z, z, z, cv2.BORDER_CONSTANT); dolu = cv2.morphologyEx(dolu, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (z, z)))[z:-z, z:-z]
    kn, _h = cv2.findContours(dolu, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); dolu[:] = 0; cv2.drawContours(dolu, kn, -1, 1, -1)
    ark = ((np.linalg.norm(q - cev * [.45, 1, 1], axis=2) < 9) & (kum == 0)).astype(np.uint8); _n, ea = cv2.connectedComponents(ark, connectivity=4); dis = set(np.unique(np.concatenate([ea[0], ea[-1], ea[:, 0], ea[:, -1]]))) - {0}
    ek = dolu & (1 - kum) & (~np.isin(ea, list(dis))).astype(np.uint8); ek = cv2.dilate(ek, np.ones((3, 3), np.uint8)) & cv2.erode(dolu, np.ones((3, 3), np.uint8))
    al = float(dolu.sum()); hu = cv2.convexHull(np.vstack(kn)) if kn else None                 # yalnız kumaşla çevrili, kutunun ortasında, küçük delikler; aksi hâlde komşu cisim (araba, çit) boyanıyor
    if hu is None or al < .62 * cv2.contourArea(hu): return 0
    nk, ke, ki, km = cv2.connectedComponentsWithStats(ek); tem = np.zeros_like(ek)
    for t in range(1, nk):
        X, Y, bw, bh, alan = ki[t]; c0 = (ke == t).astype(np.uint8); hal = cv2.dilate(c0, np.ones((7, 7), np.uint8)) & (1 - cv2.dilate(c0, np.ones((3, 3), np.uint8)))
        mx, my = (km[t][0] - (k[0] - x0)) / w, (km[t][1] - (k[1] - y0)) / h
        if .012 * al < alan < .34 * al and .16 < mx < .84 and .16 < my < .84 and X > k[0] - x0 + 1 and Y > k[1] - y0 + 1 and X + bw < k[2] - x0 - 1 and Y + bh < k[3] - y0 - 1 and (hal & kum).sum() > .72 * hal.sum(): tem |= c0
    ek = tem
    if ek.sum() < 3: return 0
    ag = cv2.erode(kum, np.ones((3, 3), np.uint8)) if min(w, h) > 26 else kum; ag = (ag & (1 - ek)).astype(np.float32); sg = max(2., min(w, h) * .16); f = g.astype(np.float32)
    c = cv2.GaussianBlur(f * ag[..., None], (0, 0), sg) / (cv2.GaussianBlur(ag, (0, 0), sg)[..., None] + 1e-4); az = cv2.GaussianBlur(ag, (0, 0), sg) < 1e-3; c[az] = f[kum > 0].mean(0)
    y = np.maximum(cv2.GaussianBlur(ek.astype(np.float32), (0, 0), .9), ek * .97)[..., None]; im[y0:y1, x0:x1] = np.clip(f * (1 - y) + c * y, 0, 255).astype(np.uint8); return int(ek.sum())


def isle(ad):
    y = K.klip(ad); b = os.path.basename(y); asil = f"{E}/SANCAK_{b}"
    if not os.path.exists(asil): shutil.copy2(y, asil)
    v = cv2.VideoCapture(asil); fps = v.get(5); F = []
    while True:
        r, im = v.read()
        if not r: break
        F.append(im)
    H, W = F[0].shape[:2]; idx, B = kutular(F, W, H); c = f"/content/sancak/{b}"; top = 0; S = []
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", asil, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "12", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", c], stdin=subprocess.PIPE)
    for n, im in enumerate(F):
        o = im.copy() if n in (4, len(F) // 2, len(F) - 6) else None; A = ara(idx, B, n)
        SX = [k for k in A if duzle(im, k) > 0]; top += len(SX)
        if o is not None:
            for k in sorted(SX, key=lambda k: -(k[2] - k[0]) * (k[3] - k[1]))[:4]:
                m = (k[:2] + k[2:]) / 2; r = max(45, max(k[2] - k[0], k[3] - k[1]) * .9); q = [int(max(0, m[0] - r)), int(max(0, m[1] - r)), int(min(W, m[0] + r)), int(min(H, m[1] + r))]
                S.append(np.vstack([cv2.resize(z[q[1]:q[3], q[0]:q[2]], (240, 240), interpolation=cv2.INTER_CUBIC) for z in (o, im)]))
        p.stdin.write(im.tobytes())
    p.stdin.close()
    if p.wait(): sys.exit("ffmpeg")
    if S: S = S[:8] + [np.zeros_like(S[0])] * (8 - len(S[:8])) if len(S) < 12 else S[:12:1][:8]; q = np.hstack(S); cv2.putText(q, ad, (8, 28), 0, .9, (0, 255, 255), 2); cv2.imwrite(f"{C}/{ad}.jpg", q, [1, 92])
    shutil.copy(c, y); print(ad, W, H, "kare", len(F), "kutu", sum(map(len, B)), "işlenen", top, flush=True)


if __name__ == "__main__":
    for a in sys.argv[1:]:
        try: isle(a)
        except (Exception, SystemExit) as h: print("OLMADI", a, type(h).__name__, str(h)[:200], flush=True)
