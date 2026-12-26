"""Eksik sahnelerin ilk karesini KENDİ çizicimiz (Z-Image-Turbo) yapar: python f_kare.py ISTEM.json KLASOR SAYFA_ONEKI — id başına ADAY kadar aday (<id>_z0.jpg…), 6 sahnelik sayfalar."""
import json, os, sys, time
import torch; from diffusers import DiffusionPipeline; from PIL import Image, ImageDraw
P = json.load(open(sys.argv[1])); K = sys.argv[2]; os.makedirs(K, exist_ok=True); n = int(os.environ.get("ADAY", "3")); S = os.environ.get("SEC", "").split(); P = [s for s in P if not S or s["id"] in S]
p = DiffusionPipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo", torch_dtype=torch.bfloat16); p.enable_model_cpu_offload(); T = []
EK = " Shot on 35mm motion-picture film on a real location with real extras and real horses, natural skin and cloth texture, true-to-life scale, subtle motion blur, not CGI, not a video game, not a painting."
for s in P:
    A = []
    for a in range(n):
        y = f"{K}/{s['id']}_z{a}.jpg"; t = time.time()
        if not os.path.exists(y): p(prompt=s["istem"] + EK, width=1536, height=864, num_inference_steps=9, guidance_scale=0.0, generator=torch.Generator("cpu").manual_seed(41 + 1000 * a)).images[0].save(y, quality=96); print("KARE", s["id"], a, round(time.time() - t, 1), flush=True)
        i = Image.open(y).resize((640, 360)); ImageDraw.Draw(i).text((8, 6), f"{s['id']}_z{a}", fill=(255, 230, 0), font_size=30); A.append(i)
    T.append(A)
for j in range(0, len(T), 5):
    B = T[j:j + 5]; W = Image.new("RGB", (640 * n, 360 * len(B))); [W.paste(i, (640 * x, 360 * y)) for y, A in enumerate(B) for x, i in enumerate(A)]; W.save(f"{sys.argv[3]}_{j // 5 + 1}.jpg", quality=90)
print("F_KARE_TAMAM", flush=True)
