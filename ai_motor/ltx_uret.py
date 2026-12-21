"""LTX ile tek çekim üretir (görüntüden videoya). Önce LTX-2.x (topluluk lisansı: yıllık geliri 10 M$ altına ücretsiz),
sığmazsa/yüklenemezse LTX-Video 0.9 (2B, hafif) denenir. Kullanım:
python ltx_uret.py GIRDI_JPG CIKTI_MP4 "ISTEM" "NEGATIF" SURE_SN GENISLIK YUKSEKLIK"""
import gc, os, sys, time
import torch
from PIL import Image

GIRDI, CIKTI, ISTEM, NEG = sys.argv[1:5]
SURE, W, H = float(sys.argv[5]), int(sys.argv[6]), int(sys.argv[7])
W, H = W // 32 * 32, H // 32 * 32
FPS = 24
KARE = int(SURE * FPS) // 8 * 8 + 1                  # LTX: 8k+1 kare
from diffusers.utils import export_to_video, load_image
img = load_image(GIRDI).resize((W, H))
adaylar = [m for m in (os.environ.get("LTX_MODEL"), "Lightricks/LTX-2.3", "Lightricks/LTX-Video") if m]
son_hata = None
for mid in adaylar:
    try:
        t = time.time()
        if "LTX-2" in mid:
            from diffusers import DiffusionPipeline
            pipe = DiffusionPipeline.from_pretrained(mid, torch_dtype=torch.bfloat16)
        else:
            from diffusers import LTXImageToVideoPipeline
            pipe = LTXImageToVideoPipeline.from_pretrained(mid, torch_dtype=torch.bfloat16)
        pipe.enable_model_cpu_offload()
        try:
            pipe.vae.enable_tiling()
        except Exception:
            pass
        kw = dict(image=img, prompt=ISTEM, negative_prompt=NEG, width=W, height=H, num_frames=KARE)
        try:
            out = pipe(**kw, frame_rate=FPS)
        except TypeError:
            out = pipe(**kw)
        kareler = out.frames[0]
        export_to_video(kareler, CIKTI, fps=FPS)
        print(f"LTX_TAMAM model={mid} kare={len(kareler)} sure_sn={round(time.time() - t)}", flush=True)
        sys.exit(0)
    except SystemExit:
        raise
    except Exception as e:
        son_hata = f"{mid}: {type(e).__name__}: {str(e)[:400]}"
        print("LTX denemesi başarısız →", son_hata, flush=True)
        for v in ("pipe",):
            globals().pop(v, None)
        gc.collect(); torch.cuda.empty_cache()
print("LTX_HATA", son_hata); sys.exit(1)
