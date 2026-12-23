"""Uzak arka plandaki modern yerleşimi (beton evler, ağaç sıraları) siler: öndeki kişi/at ayrılır (rembg), arka planın verilen
bandındaki küçük parlak/koyu benekler arazi rengine eritilir, üstüne ince toz pusu biner → boş bozkır/uzak sis görünümü.
Kullanım: python uzak_temizle.py GIRDI(.jpg|.mp4) CIKTI UST ALT [PUS=0.35]   (UST/ALT: bandın 0–1 yükseklik oranı)
Ortam: UST2/ALT2 = videonun son karesindeki bant (kamera hareketi), X0/X1 = yalnız bu yatay aralık (0–1), X2 = son karedeki X0."""
KOY = lambda ad, v: float(os.environ.get(ad, v))
import os, subprocess, sys
import cv2, numpy as np
from rembg import new_session, remove

OT = new_session(os.environ.get("REMBG", "isnet-general-use"))


def on_plan(im):
    m = np.asarray(remove(cv2.cvtColor(im, cv2.COLOR_BGR2RGB), session=OT, only_mask=True))
    if m.ndim == 3:
        m = m[..., 0]
    return cv2.GaussianBlur(cv2.dilate((m > 60).astype(np.uint8) * 255, np.ones((5, 5), np.uint8)), (0, 0), 1.6).astype(np.float32) / 255


def temizle(im, ust, alt, pus, m=None, x0=0.0, x1=1.0):
    H, W = im.shape[:2]; o = H / 704
    m = on_plan(im) if m is None else m
    # ön plan rengi arka plana bulaşmasın: maske içi önce doldurulur (küçük ölçekte inpaint)
    k = 4; kucuk = cv2.resize(im, (W // k, H // k), interpolation=cv2.INTER_AREA)
    mk = (cv2.resize(m, (W // k, H // k)) > 0.05).astype(np.uint8) * 255
    dolu = cv2.resize(cv2.inpaint(kucuk, mk, 5, cv2.INPAINT_TELEA), (W, H), interpolation=cv2.INTER_CUBIC)
    zemin = (im * (1 - m[..., None]) + dolu * m[..., None]).astype(np.uint8)
    n = int(round(15 * o)) | 1
    cek = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, max(3, (n * 2 // 3) | 1)))
    a = cv2.morphologyEx(zemin, cv2.MORPH_OPEN, cek); a = cv2.morphologyEx(a, cv2.MORPH_CLOSE, cek)
    a = cv2.GaussianBlur(a, (0, 0), 5 * o).astype(np.float32)
    # yatayda uzun yumuşatma = uzak ova katmanı; ince doku için hafif tane
    a = 0.55 * a + 0.45 * cv2.GaussianBlur(a, (0, 0), sigmaX=40 * o, sigmaY=6 * o)
    b0, b1 = int(ust * H), int(alt * H)
    toz = np.median(a[b0:b1].reshape(-1, 3), axis=0) * 0.6 + np.array([190, 205, 214], np.float32) * 0.4
    a = a * (1 - pus) + toz * pus
    a += np.random.default_rng(5).normal(0, 2.2, (H, W, 1)).astype(np.float32)
    y = np.arange(H, dtype=np.float32); f = max(6, 0.045 * H)
    bant = np.clip((y - b0) / f + 0.5, 0, 1) * np.clip((b1 - y) / (f * 1.4) + 0.5, 0, 1)
    x = np.arange(W, dtype=np.float32) / W
    yat = (np.clip((x - x0) / 0.04 + 0.5, 0, 1) if x0 > 0 else 1.0) * (np.clip((x1 - x) / 0.04 + 0.5, 0, 1) if x1 < 1 else 1.0) * np.ones(W, np.float32)
    al = (bant[:, None] * yat[None, :] * (1 - m))[..., None]
    return np.clip(im * (1 - al) + a * al, 0, 255).astype(np.uint8)


def main():
    g, c = sys.argv[1:3]; ust, alt = float(sys.argv[3]), float(sys.argv[4]); pus = float(sys.argv[5]) if len(sys.argv) > 5 else 0.35
    if not g.endswith(".mp4"):
        cv2.imwrite(c, temizle(cv2.imread(g), ust, alt, pus, None, KOY("X0", 0), KOY("X1", 1)), [cv2.IMWRITE_JPEG_QUALITY, 96]); return
    v = cv2.VideoCapture(g); fps = v.get(5); kare = []
    while True:
        r, im = v.read()
        if not r:
            break
        kare.append(im)
    ms = [on_plan(x) for x in kare]
    ms = [np.mean(ms[max(0, i - 1):i + 2], axis=0) for i in range(len(ms))]      # maske titremesin
    H, W = kare[0].shape[:2]
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                          "-c:v", "libx264", "-crf", "12", "-preset", "slow", "-pix_fmt", "yuv420p", c], stdin=subprocess.PIPE)
    u2, a2, xa, xb = KOY("UST2", ust), KOY("ALT2", alt), KOY("X0", 0), KOY("X2", os.environ.get("X0", 0))
    for i, (im, m) in enumerate(zip(kare, ms)):
        t = i / max(1, len(kare) - 1)
        p.stdin.write(temizle(im, ust + (u2 - ust) * t, alt + (a2 - alt) * t, pus, m, xa + (xb - xa) * t, KOY("X1", 1)).tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit("ffmpeg hatası")


if __name__ == "__main__":
    main()
