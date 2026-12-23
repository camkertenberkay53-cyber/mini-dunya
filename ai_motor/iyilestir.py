"""Yapay zekâ ile görüntü iyileştirme (GPU): Real-ESRGAN x4plus (BSD-3) ile her kareyi 4 kat büyütür, sonra 1080p'ye
iner — basit büyütmeye göre gerçek doku/detay (zırh pulları, kumaş, çimen) ekler.
Titreşimi azaltmak için: her kare bir önceki iyileştirilmiş kareyle hafifçe harmanlanır (ZAMAN_KARISIM, 0 = kapalı).
Kullanım: python iyilestir.py GIRDI.mp4 CIKTI.mp4
Çıktı: 1920x1080, girdinin kare hızı (ara kare/renk işi motor.py'de ffmpeg ile yapılır). Hata olursa çıkış kodu 1."""
import os, subprocess, sys, time, json, urllib.request

import numpy as np
import torch

GIRDI, CIKTI = (sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else (None, None)
OW, OH = (1080, 1920) if os.environ.get("DIKEY") == "1" else (1920, 1080)
KAT = int(os.environ.get("ESRGAN_KAT", "2"))      # 1280x704 → 1080p yalnız 1.53 kat: x2 yeter, x4'ten ~4 kat hızlı
MODEL_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/" + {2: "v0.2.1/RealESRGAN_x2plus.pth", 4: "v0.1.0/RealESRGAN_x4plus.pth"}[KAT]
MODEL_YOL = os.environ.get("ESRGAN_YOL", f"/content/modeller/RealESRGAN_x{KAT}plus.pth")
ZAMAN_KARISIM = float(os.environ.get("ZAMAN_KARISIM", "0.15"))
CIHAZ = "cuda" if torch.cuda.is_available() else "cpu"; DT = torch.float16 if CIHAZ == "cuda" else torch.float32


def bilgi(yol):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate", "-of", "json", yol], capture_output=True, text=True)
    s = json.loads(r.stdout)["streams"][0]
    a, b = s["r_frame_rate"].split("/")
    return int(s["width"]), int(s["height"]), float(a) / float(b)


def model_yukle():
    if not os.path.exists(MODEL_YOL):
        os.makedirs(os.path.dirname(MODEL_YOL), exist_ok=True)
        urllib.request.urlretrieve(MODEL_URL, MODEL_YOL + ".tmp"); os.replace(MODEL_YOL + ".tmp", MODEL_YOL)
    from spandrel import ModelLoader
    m = ModelLoader().load_from_file(MODEL_YOL)
    return m.model.eval().to(CIHAZ, DT)


@torch.inference_mode()
def buyut(model, x):      # x: 1x3xHxW yarım hassas; bellek yetmezse 2x2 karoyla
    try:
        return model(x)
    except torch.cuda.OutOfMemoryError:
        torch.cuda.empty_cache()
        _, _, h, w = x.shape; p = 16; s = KAT
        out = torch.zeros(1, 3, h * s, w * s, dtype=x.dtype, device=x.device)
        for y0, y1 in ((0, h // 2), (h // 2, h)):
            for x0, x1 in ((0, w // 2), (w // 2, w)):
                a, b = max(0, y0 - p), min(h, y1 + p); c, d = max(0, x0 - p), min(w, x1 + p)
                o = model(x[:, :, a:b, c:d])
                out[:, :, y0 * s:y1 * s, x0 * s:x1 * s] = o[:, :, (y0 - a) * s:(y0 - a + y1 - y0) * s, (x0 - c) * s:(x0 - c + x1 - x0) * s]
        return out


@torch.inference_mode()
def main(GIRDI=GIRDI, CIKTI=CIKTI, model=None):
    t = time.time()
    w, h, fps = bilgi(GIRDI)
    model = model or model_yukle()
    oku = subprocess.Popen(["ffmpeg", "-v", "error", "-i", GIRDI, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    yaz = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(fps),
                            "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p", CIKTI + ".tmp.mp4"],
                           stdin=subprocess.PIPE)
    # hedef en-boy: önce 4x büyüt, sonra 1080 yüksekliğe ölçekle ve ortadan 1920 genişliğe kırp
    oran = OH / (h * KAT); yw = max(OW, round(w * KAT * oran / 2) * 2)
    onceki, n = None, 0
    while True:
        b = oku.stdout.read(w * h * 3)
        if len(b) < w * h * 3:
            break
        x = torch.frombuffer(bytearray(b), dtype=torch.uint8).view(h, w, 3).permute(2, 0, 1)[None].to(CIHAZ, DT) / 255
        y = buyut(model, x).clamp(0, 1)
        y = torch.nn.functional.interpolate(y.float(), size=(OH, yw), mode="area")
        k0 = (yw - OW) // 2; y = y[:, :, :, k0:k0 + OW]
        if onceki is not None and ZAMAN_KARISIM > 0:
            y = y * (1 - ZAMAN_KARISIM) + onceki * ZAMAN_KARISIM
        onceki = y
        yaz.stdin.write((y[0].permute(1, 2, 0) * 255).round().byte().cpu().numpy().tobytes()); n += 1
    yaz.stdin.close(); yaz.wait(); oku.wait()
    if yaz.returncode or n == 0:
        raise RuntimeError("iyileştirme yazılamadı: " + GIRDI)
    os.replace(CIKTI + ".tmp.mp4", CIKTI)
    print(f"IYILESTIR_TAMAM {n} kare, {time.time() - t:.0f} sn -> {CIKTI}", flush=True)


if __name__ == "__main__":
    main()
