"""LTX ile tek çekim üretir (görüntüden videoya). Wan ile bağımlılık çakışmasın diye AYRI sanal ortamda çalışır
(Colab: /content/ltx_env; motor.py LTX_PY ortam değişkeniyle o Python'u çağırır).
Aday sırası: LTX_MODEL (elle) → LTX-2.3 Distilled (diffusers formatı, 8 adım; ancak RAM yeterliyse) → LTX-Video (hafif yedek).
Kullanım: python ltx_uret.py GIRDI_JPG CIKTI_MP4 "ISTEM" "NEGATIF" SURE_SN GENISLIK YUKSEKLIK"""
import gc, os, sys, time, traceback
import numpy as np
import torch

GIRDI, CIKTI, ISTEM, NEG = sys.argv[1:5]
SURE, W, H = float(sys.argv[5]), int(sys.argv[6]), int(sys.argv[7])
W, H = W // 32 * 32, H // 32 * 32
FPS = 24
KARE = int(SURE * FPS) // 8 * 8 + 1                  # LTX: 8k+1 kare


def ram_gb():
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1e9
    except Exception:
        return 0


def kareleri_al(out):
    """Farklı LTX boru hatlarının çıktısını (PIL listesi / numpy / tensör) uint8 kare listesine çevirir."""
    fr = out.frames if hasattr(out, "frames") else out[0]
    if isinstance(fr, (list, tuple)) or getattr(fr, "ndim", 0) == 5:   # toplu çıktı → ilk video
        fr = fr[0]
    if isinstance(fr, torch.Tensor):
        fr = fr.float().cpu().numpy()
    if isinstance(fr, np.ndarray):
        if fr.ndim == 4 and fr.shape[1] in (1, 3) and fr.shape[-1] not in (1, 3):   # (T,C,H,W) → (T,H,W,C)
            fr = fr.transpose(0, 2, 3, 1)
        if fr.dtype != np.uint8:
            fr = (np.clip(fr, 0, 1) * 255).astype(np.uint8) if fr.max() <= 1.01 else np.clip(fr, 0, 255).astype(np.uint8)
        return list(fr)
    return [np.asarray(k) for k in fr]


from diffusers.utils import export_to_video, load_image
img = load_image(GIRDI).resize((W, H))
RAM = ram_gb()
adaylar = []
if os.environ.get("LTX_MODEL"):
    adaylar.append(os.environ["LTX_MODEL"])
if RAM >= 75 or os.environ.get("LTX23_ZORLA"):        # 19B DiT + Gemma-3 12B metin kodlayıcı: ~60 GB RAM ister
    adaylar.append("diffusers/LTX-2.3-Distilled-Diffusers")
else:
    print(f"LTX-2.3 atlandı: RAM {RAM:.0f} GB (≥75 GB gerekir; zorlamak için LTX23_ZORLA=1)", flush=True)
adaylar.append("Lightricks/LTX-Video")
son_hata = None
for mid in adaylar:
    pipe = None
    try:
        t = time.time()
        if "LTX-2" in mid:
            from diffusers import DiffusionPipeline
            pipe = DiffusionPipeline.from_pretrained(mid, torch_dtype=torch.bfloat16)
        else:
            from diffusers import LTXImageToVideoPipeline
            pipe = LTXImageToVideoPipeline.from_pretrained(mid, torch_dtype=torch.bfloat16)
        print(f"LTX yüklendi: {mid} → {type(pipe).__name__} ({round(time.time() - t)} sn)", flush=True)
        pipe.enable_model_cpu_offload()
        try:
            pipe.vae.enable_tiling()
        except Exception:
            pass
        kw = dict(image=img, prompt=ISTEM, negative_prompt=NEG, width=W, height=H, num_frames=KARE)
        if "Distilled" in mid:                       # damıtılmış model: 8 adım, CFG yok (model kartının önerisi)
            try:
                from diffusers.pipelines.ltx2.utils import DISTILLED_SIGMA_VALUES
                kw.update(sigmas=DISTILLED_SIGMA_VALUES)
            except Exception:
                pass
            kw.update(num_inference_steps=8, guidance_scale=1.0)
            kw.pop("negative_prompt")
        try:
            out = pipe(**kw, frame_rate=FPS)
        except TypeError:
            out = pipe(**kw)
        kareler = kareleri_al(out)
        export_to_video(kareler, CIKTI, fps=FPS)
        print(f"LTX_TAMAM model={mid} kare={len(kareler)} sure_sn={round(time.time() - t)}", flush=True)
        sys.exit(0)
    except SystemExit:
        raise
    except Exception as e:
        son_hata = f"{mid}: {type(e).__name__}: {str(e)[:400]}"
        print("LTX denemesi başarısız →", son_hata, flush=True)
        traceback.print_exc(limit=3)
        del pipe
        gc.collect(); torch.cuda.empty_cache()
print("LTX_HATA", son_hata, file=sys.stderr); sys.exit(1)
