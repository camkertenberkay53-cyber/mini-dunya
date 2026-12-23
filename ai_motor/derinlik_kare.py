"""DERİNLİKLİ KARE: sabit kareye gerçek kamera hareketi — yakın nesne çok, ufuk az kayar (düz yakınlaştırma yerine).
Derinlik: Depth Anything V2 **Small** (Apache-2.0; Base/Large ticari kullanıma kapalı → KULLANMA). İşlemcide ~3 sn/kare.
Kullanım: python derinlik_kare.py KARE.jpg CIKTI.mp4 [SURE=5] [ic|dis|sol|sag] [EN BOY FPS]"""
import os, subprocess, sys
import cv2, numpy as np
MODEL = "depth-anything/Depth-Anything-V2-Small-hf"


def derinlik(jpg):
    """0 = ufuk, 1 = en yakın. Bir kez hesaplanır, karenin yanına yazılır."""
    y = jpg + ".derinlik.png"
    if os.path.exists(y) and os.path.getmtime(y) >= os.path.getmtime(jpg): return cv2.imread(y, 0).astype(np.float32) / 255
    # Ana kurulumla çakışmasın diye transformers ayrı klasörde ve ayrı süreçte çalışır
    k = os.environ.get("DERINLIK_KLASOR", "/content/derinlik_paket")
    if not os.path.isdir(os.path.join(k, "transformers")): subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", k, "--no-deps", "transformers", "huggingface_hub", "tokenizers", "safetensors", "hf-xet"], check=True)
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "--derinlik", jpg, y], env={**os.environ, "PYTHONPATH": k, "CUDA_VISIBLE_DEVICES": ""}, capture_output=True, text=True, timeout=600)
    if r.returncode: raise RuntimeError("derinlik modeli: " + r.stderr.strip()[-300:])
    return cv2.imread(y, 0).astype(np.float32) / 255


def _model(jpg, y):
    from PIL import Image; from transformers import pipeline
    d = pipeline("depth-estimation", model=MODEL, device=-1)(Image.open(jpg).convert("RGB"))["predicted_depth"].squeeze().float().numpy(); a, b = np.percentile(d, [1, 99.5])
    cv2.imwrite(y, (np.clip((d - a) / max(b - a, 1e-6), 0, 1) * 255).astype(np.uint8))


def yurut(img, d, u, hareket="ic", guc=1.0):
    """u: 0-1 klip içindeki konum. Delik açılmaz (geriye doğru örnekleme, sabit nokta yinelemesi)."""
    H, W = img.shape[:2]; h, w = d.shape; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); X, Y = (xx + .5) / w - .5, (yy + .5) / h - .5
    s = {"dis": 1 - u}.get(hareket, u); yan = {"sol": -1, "sag": 1}.get(hareket, 0) * (u - .5) * .045 * guc
    pay = 1.0 + .10 * s if not yan and hareket in ("ic", "dis") else 1.07; sx, sy = X / pay, Y / pay
    for _ in range(5):
        D = cv2.remap(d, (sx + .5) * w - .5, (sy + .5) * h - .5, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        k = 1 + (.10 * guc * (D - .35) * s if hareket in ("ic", "dis") else 0); sx, sy = X / (pay * k) - yan * (D - .35), Y / (pay * k)
    m = lambda a, n: np.clip(cv2.resize((a + .5) * n - .5, (W, H), interpolation=cv2.INTER_CUBIC), 0, n - 1)
    return cv2.remap(img, m(sx, W), m(sy, H), cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT)


def uret(jpg, cikti, sure=5.0, hareket="ic", W=1920, H=1080, fps=24, ek_vf="", d=None):
    im = cv2.imread(jpg)
    if im is None: raise ValueError("kare okunamadı: " + jpg)
    d = derinlik(jpg) if d is None else d; o = max(W / im.shape[1], H / im.shape[0]); d = cv2.resize(d, (im.shape[1], im.shape[0]))
    kirp = lambda a: a[(a.shape[0] - H) // 2:(a.shape[0] - H) // 2 + H, (a.shape[1] - W) // 2:(a.shape[1] - W) // 2 + W]
    boy = (max(W, round(im.shape[1] * o)), max(H, round(im.shape[0] * o))); im = kirp(cv2.resize(im, boy, interpolation=cv2.INTER_LANCZOS4)); d = cv2.resize(kirp(cv2.resize(d, boy)), (W // 3, H // 3), interpolation=cv2.INTER_AREA)
    c = max(3, W // 3 // 90) | 1; d = cv2.GaussianBlur(cv2.dilate(d, np.ones((c, c))), (0, 0), W / 3 / 130)      # sınır nesnenin dışına taşar: yüz/miğfer kenarı bükülmez
    n = int(round(sure * fps)); e = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-vf", (ek_vf + "," if ek_vf else "") + "format=yuv420p", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(fps), cikti], stdin=subprocess.PIPE)
    for i in range(n): e.stdin.write(yurut(im, d, i / max(1, n - 1), hareket).tobytes())
    e.stdin.close()
    if e.wait(): raise RuntimeError("ffmpeg hatası")
    return n


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "--derinlik": _model(a[2], a[3]); sys.exit()
    print("DERINLIK_TAMAM", uret(a[1], a[2], float(a[3]) if len(a) > 3 else 5, a[4] if len(a) > 4 else "ic", *map(int, a[5:8])), "kare")
