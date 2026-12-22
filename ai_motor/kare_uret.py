"""Başlangıç karesi üretici: videonun ilk karesini açık görsel modelle (Z-Image-Turbo; yedek FLUX.1-schnell) üretir.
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
         "realistic period-accurate costumes and armor, practical effects, rich film color grading, "
         "fine film grain, highly detailed, photorealistic, no text, no logo, no modern objects.")
# AÇIK HAVA modu (varsayılan): sarı/puslu değil — berrak hava, mavi gök, nötr beyaz dengesi, keskin detay
if os.environ.get("ACIK_HAVA", "1") == "1":
    # Anti-CGI: "8K / ultra sharp / epic render" kelimeleri oyun-CGI görünümüne iter; gerçek çekim dokusu tarif edilir
    USLUP = (" Live-action historical film still photographed on 35mm motion-picture film (Kodak Vision3), real location, "
             "crystal clear air, deep blue sky with crisp white clouds, neutral daylight white balance, natural true-to-life colors, "
             "real people with natural skin texture and sweat, real horses, weathered worn costumes and armor with dust, mud and "
             "scratches, subtle natural motion blur, true-to-life scale, layered composition with rich foreground, midground and "
             "background detail, never an empty plain, period-accurate, no CGI, no video game look, no text, no logo, no modern objects.")
else:
    USLUP = (" Shot on ARRI Alexa 65 with anamorphic lens, cinematic historical epic film still, natural volumetric light, "
             "atmospheric haze," + USLUP)
MODEL = os.environ.get("KARE_MODEL", "Tongyi-MAI/Z-Image-Turbo")   # FLUX.1-schnell HF girişi istiyor (kapılı); Z-Image-Turbo açık, 6B, foto-gerçekçi
t = time.time()
from diffusers import DiffusionPipeline
pipe = DiffusionPipeline.from_pretrained(MODEL, torch_dtype=torch.bfloat16)
pipe.enable_model_cpu_offload()
try:
    pipe.vae.enable_tiling()
except Exception:
    pass
kw = dict(prompt=ISTEM + USLUP, width=W, height=H, generator=torch.Generator("cpu").manual_seed(TOHUM))
if "schnell" in MODEL.lower():
    kw.update(num_inference_steps=4, guidance_scale=0.0, max_sequence_length=256)
elif "turbo" in MODEL.lower():
    kw.update(num_inference_steps=9, guidance_scale=0.0)          # Z-Image-Turbo: 8 NFE, CFG yok
else:
    kw.update(num_inference_steps=30)
# Aday seçimi: görüntü ucuzdur (~10 sn) → KARE_ADAY kadar aday üretilir, Gemini görsel hakem en iyisini seçer
# (canlı çekim gerçekliği, oyun görünümü cezası, anatomi, dönem, kompozisyon derinliği, ışık). Video yine TEK üretim.
ADAY = max(1, int(os.environ.get("KARE_ADAY", "3")))
os.makedirs(os.path.dirname(os.path.abspath(CIKTI)), exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
en_iyi, en_puan, rapor = None, -1.0, []
for a in range(ADAY):
    kw["generator"] = torch.Generator("cpu").manual_seed(TOHUM + 1000 * a)
    img = pipe(**kw).images[0].convert("RGB")
    if ADAY == 1:
        en_iyi = img; break
    gec = CIKTI + f".aday{a}.jpg"; img.save(gec, quality=95)
    try:
        import kare_hakem
        p_ = kare_hakem.puanla(gec, ISTEM)
    except Exception as e:
        p_ = None; print("hakem hatası:", e, flush=True)
    puan = p_["puan"] if p_ else (5.0 if a == 0 else -1)   # hakem yoksa ilk aday
    rapor.append({"aday": a, "puan": puan, "sorunlar": (p_ or {}).get("sorunlar", [])})
    if puan > en_puan:
        en_iyi, en_puan = img, puan
    os.remove(gec)
    if p_ is None:
        break                                              # hakem çalışmıyorsa boşuna aday üretme
    if puan >= float(os.environ.get("KARE_YETER", "8.6")):
        break                                              # yeterince iyi: erken dur
en_iyi.save(CIKTI, quality=95)
if rapor:
    import json as _j
    _j.dump(rapor, open(CIKTI + ".hakem.json", "w"), ensure_ascii=False, indent=1)
print(f"KARE_TAMAM model={MODEL} {W}x{H} aday={len(rapor) or 1} puan={en_puan} sure_sn={round(time.time() - t)}", flush=True)
