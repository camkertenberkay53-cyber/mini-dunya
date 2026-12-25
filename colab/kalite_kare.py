"""Kalite denemesi: Otlukbeli dilinde, 1920x1088 doğal çözünürlükte kareler. python kalite_kare.py LISTE KLASOR SAYFA"""
import json, os, sys, torch
from diffusers import DiffusionPipeline, ZImageImg2ImgPipeline; from PIL import Image, ImageDraw
P = json.load(open(sys.argv[1])); K = sys.argv[2]; os.makedirs(K, exist_ok=True)
p = DiffusionPipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo", torch_dtype=torch.bfloat16); p.enable_model_cpu_offload(); p.vae.enable_tiling(); g = ZImageImg2ImgPipeline(**p.components); T = []; sys.path.insert(0, 'ai_motor')
for s in P["sahneler"]:
    A = []
    for a in range(s.get("aday", 2)):
        y = f"{K}/{s['id']}_{a}.jpg"
        if s.get("zemin") and not os.path.exists(y):                              # gerçekçi boş arazi + birlik yerleşimi → üstünü model boyar
            import savas_motoru as sm; b = f"/content/t_{s['id']}_{a}.jpg"; z = f"{K}/{s['zemin']}.jpg"
            sm.taslak(json.load(open("ai_motor/kutuphane/duzenler/" + s.get("plan", "ankara_savas.json"))), z, s.get("faz", "0"), b, tohum=a + 3, kam=s.get("kam"), boy=s.get("boy", .8))
            g(image=Image.open(b).convert("RGB").resize((1920, 1088)), prompt=P["bas"] + s["k"] + P["son"], strength=s["guc"][a], num_inference_steps=16, guidance_scale=0.0, generator=torch.Generator("cpu").manual_seed(7 + 1000 * a)).images[0].save(y, quality=96)
        if not os.path.exists(y): p(prompt=P["bas"] + s["k"] + P["son"], width=1920, height=1088, num_inference_steps=9, guidance_scale=0.0, generator=torch.Generator("cpu").manual_seed(7 + 1000 * a)).images[0].save(y, quality=96)
        i = Image.open(y).resize((960, 544), Image.LANCZOS); ImageDraw.Draw(i).text((10, 8), f"{s['id']}_{a}", fill=(255, 255, 0), font_size=34, stroke_width=3, stroke_fill=(0, 0, 0)); A.append(i)
    T.append(A); W = Image.new("RGB", (960 * max(map(len, T)), 544 * len(T))); [W.paste(i, (960 * x, 544 * j)) for j, B in enumerate(T) for x, i in enumerate(B)]; W.save(sys.argv[3], quality=92); print("KARE", s["id"], flush=True)
print("KALITE_TAMAM", flush=True)
