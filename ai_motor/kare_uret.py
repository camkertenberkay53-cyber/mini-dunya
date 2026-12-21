"""Başlangıç karesi üretici: videonun ilk karesini açık görsel modelle (FLUX.1-schnell, Apache-2.0, 4 adım) üretir.
Wan/LTX görüntüden videoya çalıştığı için ilk karenin kalitesi videonun kalitesini belirler.
Yeni diffusers ister → LTX ile aynı ayrı ortamda çalışır (LTX_PY). Kullanım:
python kare_uret.py CIKTI_JPG "ISTEM" GENISLIK YUKSEKLIK [TOHUM]"""
import os, sys, time
import torch

CIKTI, ISTEM = sys.argv[1], sys.argv[2]
W, H = int(sys.argv[3]) // 16 * 16, int(sys.argv[4]) // 16 * 16
TOHUM = int(sys.argv[5]) if len(sys.argv) > 5 else 7
# Sinematik/tarihî üslup eki: her karede aynı "film dili" (tutarlılık)
USLUP = (" Shot on ARRI Alexa 65 with anamorphic lens, cinematic historical epic film still, natural volumetric light, "
         "atmospheric haze, realistic period-accurate costumes and armor, practical effects, rich film color grading, "
         "fine film grain, highly detailed, photorealistic, no text, no logo, no modern objects.")
MODEL = os.environ.get("KARE_MODEL", "black-forest-labs/FLUX.1-schnell")
t = time.time()
from diffusers import DiffusionPipeline
pipe = DiffusionPipeline.from_pretrained(MODEL, torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()
try:
    pipe.vae.enable_tiling()
except Exception:
    pass
schnell = "schnell" in MODEL.lower()
kw = dict(prompt=ISTEM + USLUP, width=W, height=H, generator=torch.Generator("cpu").manual_seed(TOHUM))
kw.update(num_inference_steps=4, guidance_scale=0.0, max_sequence_length=256) if schnell else kw.update(num_inference_steps=30)
img = pipe(**kw).images[0]
os.makedirs(os.path.dirname(os.path.abspath(CIKTI)), exist_ok=True)
img.convert("RGB").save(CIKTI, quality=95)
print(f"KARE_TAMAM model={MODEL} {W}x{H} sure_sn={round(time.time() - t)}", flush=True)
