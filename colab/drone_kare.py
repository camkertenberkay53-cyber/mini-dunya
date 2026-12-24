"""Drone planı başlangıç kareleri: model bir kez yüklenir, her plan için 3 aday, hakem seçer; hepsi tek sayfada. python drone_kare.py PLAN.json KLASOR"""
import json, os, sys, time; sys.path[:0] = ["ai_motor"]
import torch; from diffusers import DiffusionPipeline; from PIL import Image
os.path.exists("/root/.gemini_anahtar") and os.environ.setdefault("GEMINI_API_KEY", open("/root/.gemini_anahtar").read().strip())
BAS = "Real aerial drone photograph taken from about sixty metres up, looking down at a shallow angle with the horizon and a wide blue sky with small white clouds visible, early 15th century central Anatolia, vast pale dry steppe with bare limestone hills and worn dirt tracks: "
SON = ". Tiny individual soldiers and horses with real shadows, natural muted colours, bright clear daylight, crisp ground texture, light haze far away, true documentary drone footage of a big-budget live-action film shot on real location with thousands of extras, not CGI, not a video game, not a miniature, no crescent, no symbols on banners, no text, no modern objects, no buildings"
SY = ". Real location, real horses and riders, natural motion blur, 35mm motion picture film, bright daylight, natural colours, live-action historical epic film still, not CGI, not a video game, no text, no symbols, no modern objects"
YB = "Breathtaking real cinematic aerial photograph from a helicopter about one hundred metres up, horizon and sky visible, early 15th century Anatolia: "
YS = " Dense real crowds with real shadows, spectacular natural landscape with depth, rich natural colours, crisp ultra detailed ground texture, light haze far away, big-budget live-action historical film shot on real location, sharp focus, not CGI, not a video game, not a miniature, no symbols on banners, no crescent, no text, no modern objects"
P = json.load(open(sys.argv[1])); K = sys.argv[2]; os.makedirs(K, exist_ok=True); p = DiffusionPipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo", torch_dtype=torch.bfloat16); p.enable_model_cpu_offload(); T = []
for s in P:
    A = []
    for a in range(int(os.environ.get("ADAY", "3"))):
        y = f"{K}/{s['id']}_{a}.jpg"
        if not os.path.exists(y): p(prompt=(YB + s["k"] + YS) if s.get("yeni") else ("" if s.get("yakin") else BAS) + s["k"] + (SY if s.get("yakin") else SON), width=1280, height=720, num_inference_steps=9, guidance_scale=0.0, generator=torch.Generator("cpu").manual_seed(100 + 1000 * a)).images[0].save(y, quality=95)
        A.append(Image.open(y).resize((640, 360)))
    T.append(A); print("KARE", s["id"], flush=True)
N_ = len(T[0]); W = Image.new("RGB", (640 * N_, 360 * len(T))); [W.paste(i, (640 * x, 360 * y)) for y, A in enumerate(T) for x, i in enumerate(A)]; W.save(sys.argv[3], quality=90); print("DRONE_KARE_TAMAM", flush=True)
