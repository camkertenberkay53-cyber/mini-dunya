"""RIFE 4.25 (Practical-RIFE, MIT) ile ara kare: 16 fps üretimi hedef fps'e GERÇEK zaman konumlarıyla çıkarır.
ffmpeg minterpolate'in hareketli nesne kenarlarında yaptığı lekelenme/erimenin yerine öğrenilmiş akış kullanılır.
Kullanım: python rife_ara.py GIRDI.mp4 CIKTI.mp4 HEDEF_FPS
Çıkış kodu ≠ 0 ise çağıran eski yönteme (minterpolate) döner."""
import glob, os, subprocess, sys, zipfile

import numpy as np
import torch

GIRDI, CIKTI, HEDEF = sys.argv[1], sys.argv[2], float(sys.argv[3])
KOK = os.environ.get("RIFE_KOK", "/content/Practical-RIFE")
SURUM = os.environ.get("RIFE_SURUM", "4.25")


def kur():
    if not os.path.exists(os.path.join(KOK, "model")):
        subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/hzwer/Practical-RIFE", KOK], check=True)
    tl = os.path.join(KOK, "train_log")
    if not os.path.exists(os.path.join(tl, "flownet.pkl")):
        from huggingface_hub import hf_hub_download
        z = hf_hub_download(os.environ.get("RIFE_DEPO", "anon0077/RIFE-Models"), f"RIFE_v{SURUM}.zip", local_dir="/content/rife_zip")
        with zipfile.ZipFile(z) as f:
            f.extractall("/content/rife_zip/ac")
        os.makedirs(tl, exist_ok=True)
        for p in glob.glob("/content/rife_zip/ac/**/*", recursive=True):
            if os.path.isfile(p) and (p.endswith(".py") or p.endswith(".pkl")):
                os.replace(p, os.path.join(tl, os.path.basename(p)))
    if not os.path.exists(os.path.join(tl, "flownet.pkl")):
        raise RuntimeError("RIFE ağırlıkları bulunamadı")


def bilgi(yol):
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                        "-of", "csv=p=0", yol], capture_output=True, text=True).stdout.strip().split(",")
    w, h, r = int(o[0]), int(o[1]), o[2]
    a, b = (r.split("/") + ["1"])[:2]
    return w, h, float(a) / float(b or 1)


kur()
sys.path.insert(0, KOK)
os.chdir(KOK)
from train_log.RIFE_HDv3 import Model  # noqa: E402

cihaz = torch.device("cuda" if torch.cuda.is_available() else "cpu")
torch.set_grad_enabled(False)
model = Model(); model.load_model("train_log", -1); model.eval(); model.device()

W, H, KAYNAK_FPS = bilgi(GIRDI)
ham = subprocess.run(["ffmpeg", "-v", "error", "-i", GIRDI, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
kareler = np.frombuffer(ham, np.uint8).reshape(-1, H, W, 3)
n = len(kareler)
if n < 2:
    sys.exit(2)
olcek = 0.5 if W * H > 1400 * 800 else 1.0      # 1080p'de akışı yarım çözünürlükte tahmin et (RIFE önerisi)
KT = int(64 / olcek)                            # yarım ölçekte kenar 128'in katı olmalı (1088 çöküyordu)
ph, pw = ((H - 1) // KT + 1) * KT, ((W - 1) // KT + 1) * KT


def tensor(a):
    t = torch.from_numpy(a.copy()).to(cihaz).permute(2, 0, 1).unsqueeze(0).float() / 255.0
    return torch.nn.functional.pad(t, (0, pw - W, 0, ph - H))


sure = n / KAYNAK_FPS
cikis_n = max(1, int(round(sure * HEDEF)))
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", f"{HEDEF:.6f}",
                      "-i", "-", "-c:v", "libx264", "-crf", "12", "-preset", "medium", "-pix_fmt", "yuv420p", CIKTI], stdin=subprocess.PIPE)
onbellek = {}
for k in range(cikis_n):
    s = k / HEDEF * KAYNAK_FPS                      # kaynak kare cinsinden konum
    i = min(int(s), n - 1); t = s - i
    if t < 1e-3 or i >= n - 1:
        kare = kareler[i]
    else:
        for x in (i, i + 1):
            if x not in onbellek:
                onbellek[x] = tensor(kareler[x])
        for x in [x for x in onbellek if x < i]:
            del onbellek[x]
        orta = model.inference(onbellek[i], onbellek[i + 1], timestep=t, scale=olcek)
        kare = (orta[0, :, :H, :W].clamp(0, 1) * 255).byte().permute(1, 2, 0).cpu().numpy()
    p.stdin.write(np.ascontiguousarray(kare).tobytes())
p.stdin.close(); p.wait()
sys.exit(0 if p.returncode == 0 and os.path.exists(CIKTI) else 3)
