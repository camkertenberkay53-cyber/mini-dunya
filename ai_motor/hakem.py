"""AI hakem: bir klibin sinematik kalitesini puanlar (0-100). Kullanım: python hakem.py KLIP.mp4 "ISTEM"
Ölçütler (her biri 0-1):
  istem   — kareler istemle ne kadar örtüşüyor (CLIP)
  estetik — "sinematik film karesi" ↔ "bulanık / bozuk / çizgi film" ayrımı (CLIP)
  akis    — ardışık kareler tutarlı mı: çok düşükse bozulma/titreme, 1'e çok yakınsa donuk görüntü
  netlik  — Laplace varyansı (bulanıklık)
  pozlama — orta tonlar, patlamış/çökmüş kare yok
Çıktı: son satırda HAKEM {json}"""
import json, subprocess, sys, tempfile, os

import numpy as np
import torch
from PIL import Image

KLIP, ISTEM = sys.argv[1], sys.argv[2]
tmp = tempfile.mkdtemp()
subprocess.run(f"ffmpeg -v error -y -i '{KLIP}' -vf fps=2,scale=448:-2 {tmp}/k_%03d.jpg", shell=True, check=True)
yollar = sorted(os.path.join(tmp, f) for f in os.listdir(tmp))[:12]
kareler = [Image.open(p).convert("RGB") for p in yollar]

import open_clip
cihaz = "cuda" if torch.cuda.is_available() else "cpu"
model, _, on = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k", device=cihaz)
tok = open_clip.get_tokenizer("ViT-B-32"); model.eval()
with torch.no_grad():
    E = model.encode_image(torch.stack([on(k) for k in kareler]).to(cihaz)); E = E / E.norm(dim=-1, keepdim=True)
    def m(ts):
        t = model.encode_text(tok(ts).to(cihaz)); return t / t.norm(dim=-1, keepdim=True)
    T = m([ISTEM[:300]])
    IYI = m(["a cinematic film still, professional cinematography, photorealistic, highly detailed",
             "an epic historical movie scene with dramatic lighting"])
    KOTU = m(["a blurry distorted low quality image", "a deformed melted ai artifact image", "a cartoon or video game screenshot",
              "an image with text and watermark"])
istem = float((E @ T.T).mean()); istem_p = float(np.clip((istem - 0.18) / 0.17, 0, 1))
lg = torch.cat([E @ IYI.T, E @ KOTU.T], 1) * 100
estetik = float(torch.softmax(lg, 1)[:, :2].sum(1).mean())
ard = [float(E[i] @ E[i + 1]) for i in range(len(E) - 1)] or [1.0]
a = float(np.mean(ard)); akis = float(np.clip(1 - abs(a - 0.93) / 0.12, 0, 1))
gri = [np.asarray(k.convert("L"), dtype=np.float32) for k in kareler]
def lap(g):
    return float(np.var(g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]))
netlik = float(np.clip(np.median([lap(g) for g in gri]) / 600.0, 0, 1))
ort = float(np.mean([g.mean() for g in gri])) / 255.0
patlak = float(np.mean([((g > 250) | (g < 5)).mean() for g in gri]))
pozlama = float(np.clip(1 - abs(ort - 0.45) / 0.35, 0, 1) * (1 - min(1.0, patlak * 4)))
puan = 100 * (0.25 * istem_p + 0.30 * estetik + 0.20 * akis + 0.15 * netlik + 0.10 * pozlama)
print("HAKEM " + json.dumps({"puan": round(puan, 1), "istem": round(istem_p, 3), "estetik": round(estetik, 3),
                             "akis": round(akis, 3), "ardisik_benzerlik": round(a, 3), "netlik": round(netlik, 3),
                             "pozlama": round(pozlama, 3)}))
