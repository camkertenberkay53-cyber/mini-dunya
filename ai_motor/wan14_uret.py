"""Wan 2.2 I2V-A14B, 4 adımlı damıtılmış (lightx2v, Apache-2.0) ile tek çekim üretir — LightX2V çerçevesiyle.
24 GB kart (L4) için: FP8 DiT + blok blok CPU'ya boşaltma, T5 CPU'da. Ayrı sanal ortamda çalışır (LX_PY).
Kullanım: python wan14_uret.py GIRDI_JPG CIKTI_MP4 "ISTEM" "NEGATIF" SURE_SN GENISLIK YUKSEKLIK
Ortam: WAN14_TABAN (Wan2.2-I2V-A14B: T5/VAE/tokenizer), WAN14_DAMITIK (iki FP8 dosyanın klasörü)."""
import glob, os, sys, time

GIRDI, CIKTI, ISTEM, NEG = sys.argv[1:5]
SURE, W, H = float(sys.argv[5]), int(sys.argv[6]), int(sys.argv[7])
TABAN = os.environ.get("WAN14_TABAN", "/content/Wan2.2-I2V-A14B")
DAMITIK = os.environ.get("WAN14_DAMITIK", "/content/Wan2.2-Distill")
FPS = 16                                            # A14B 16 kare/sn üretir (motor birleştirirken 24'e çevirir)
KARE = max(17, int(SURE * FPS) // 4 * 4 + 1)        # Wan: 4k+1 kare (5 sn → 81)
H, W = (720, 1280) if W >= H else (1280, 720)       # 720p (damıtılmış 720p eğitimli)


def bul(desen):
    d = sorted(f for f in glob.glob(os.path.join(DAMITIK, "**", desen), recursive=True) if "split" not in f)
    if not d:
        raise FileNotFoundError(f"{desen} bulunamadı: {DAMITIK}")
    return d[0]


yuksek = bul("*i2v_A14b_high_noise_scaled_fp8_e4m3*4step*.safetensors")
dusuk = bul("*i2v_A14b_low_noise_scaled_fp8_e4m3*4step*.safetensors")
try:
    import sageattention  # noqa: F401
    ATTN = "sage_attn2"
except Exception:
    ATTN = "torch_sdpa"                              # her yerde çalışır (biraz daha yavaş)
QUANT = os.environ.get("WAN14_QUANT", "fp8-triton")  # Ada (L4) FP8; ek çekirdek paketi gerektirmez

config = {
    "model_path": TABAN, "model_cls": "wan2.2_moe", "task": "i2v",
    "infer_steps": 4, "distill_method": "dmd2", "text_len": 512,
    "self_attn_1_type": ATTN, "cross_attn_1_type": ATTN,
    "sample_guide_scale": [3.5, 3.5], "sample_shift": 5.0, "enable_cfg": False,
    "cpu_offload": True, "offload_granularity": "block",
    "lazy_load": False,                                 # diskten blok okuma çok yavaştı (L4: adım başı ~10 dk)
    "rope_type": "torch_real_rope", "modulate_type": "torch", "layer_norm_type": "torch", "rms_norm_type": "torch",   # ek çekirdek paketi (flashinfer vb.) gerektirmez           # DiT blokları diskten gerektikçe okunur: iki 15 GB uzman RAM'e sığmıyordu (52 GB RAM → OOM) "t5_cpu_offload": True, "vae_cpu_offload": False,
    "use_image_encoder": False, "boundary_step_index": 2, "denoising_step_list": [1000, 750, 500, 250],
    "use_tiling_vae": True, "unload_modules": True,    # uzmanlar sırayla RAM'e alınıp bırakılır: tepe RAM ~1 uzman (15 GB) → 52 GB'a sığar, hız RAM'den   # VAE parça parça çözer → kod çözmede bellek taşmaz (5B'de 35 dk sonra OOM yaşandı)
    "dit_quantized": True, "dit_quant_scheme": QUANT, "t5_quantized": False,
    "high_noise_quantized_ckpt": yuksek, "low_noise_quantized_ckpt": dusuk,
    "request_defaults": {"num_frames": KARE, "size": [H, W]},
}
print(f"WAN14 ayar: {H}x{W}, {KARE} kare, dikkat={ATTN}, nicemleme={QUANT}", flush=True)
t = time.time()
from lightx2v import LightX2VPipeline
with LightX2VPipeline(config) as pipe:
    print(f"WAN14 yüklendi ({round(time.time() - t)} sn)", flush=True)
    t1 = time.time()
    pipe.generate(seed=int(os.environ.get("TOHUM", "42")), image_path=GIRDI, prompt=ISTEM,
                  negative_prompt=NEG, save_result_path=CIKTI)
print(f"WAN14_TAMAM uretim_sn={round(time.time() - t1)} toplam_sn={round(time.time() - t)}", flush=True)
sys.exit(0 if os.path.exists(CIKTI) else 1)
