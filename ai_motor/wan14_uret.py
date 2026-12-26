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
H, W = H // 16 * 16, W // 16 * 16                   # istenen çözünürlük (720p ya da hızlı 832x480 → SeedVR2/ESRGAN ile 1080p)


def bul(desen):
    d = sorted(f for f in glob.glob(os.path.join(DAMITIK, "**", desen), recursive=True) if "split" not in f)
    if not d:
        raise FileNotFoundError(f"{desen} bulunamadı: {DAMITIK}")
    return d[0]


SURUM = os.environ.get("WAN14_SURUM", "720p_260412")   # A/B (22 Ara): yeni 720p damıtma 60.5 > eski 55.3 → varsayılan; eski için WAN14_SURUM=""
try:
    if not SURUM:
        raise FileNotFoundError("eski sürüm istendi")
    yuksek = bul(f"*i2v_A14b_high_noise*{SURUM}*fp8*.safetensors")
    dusuk = bul(f"*i2v_A14b_low_noise*{SURUM}*fp8*.safetensors")
except FileNotFoundError:                          # yeni sürüm indirilemediyse eski damıtmaya düş (üretim durmaz)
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
    "rope_type": "torch_real_rope", "modulate_type": "torch", "layer_norm_type": "torch", "rms_norm_type": "torch",   # ek çekirdek paketi gerektirmez
    "t5_cpu_offload": True, "vae_cpu_offload": False,
    "use_image_encoder": False, "boundary_step_index": 2, "denoising_step_list": [1000, 750, 500, 250],
    "use_tiling_vae": True, "unload_modules": True,    # VAE parça parça; uzmanlar sırayla RAM\'e alınıp bırakılır (tepe ~1 uzman)
    "dit_quantized": True, "dit_quant_scheme": QUANT, "t5_quantized": False,
    "high_noise_quantized_ckpt": yuksek, "low_noise_quantized_ckpt": dusuk,
    "request_defaults": {"num_frames": KARE, "size": [H, W]},
}
METIN_ONCE = False
# Büyük kart (G4 96 GB / A100 80 GB / H100): her şey GPU'da kalsın — boşaltma ve parça VAE yavaşlatır
try:
    import torch
    _vram = torch.cuda.get_device_properties(0).total_memory / 2**30
except Exception:
    _vram = 0
if _vram >= 60 and os.environ.get("BUYUK_KART", "1") == "1":
    config.update({"cpu_offload": False, "t5_cpu_offload": False, "unload_modules": False, "use_tiling_vae": False})
    print(f"Büyük kart modu: {_vram:.0f} GB VRAM, boşaltma kapalı", flush=True)
# RTX 5090 sınıfı (28-59 GB VRAM) + ≥55 GB RAM: uzman modeller RAM'de hazır bekler, sırayla BÜTÜN olarak karta alınır (blok blok taşımadan hızlı); klipler arasında yeniden yüklenmez
elif _vram >= 28 and os.environ.get("ORTA_KART", "1") == "1":
    try: _ram = min(int(open("/sys/fs/cgroup/memory.max").read()) / 2**30, os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30)   # kiralık kutuda gerçek sınır cgroup'tadır
    except Exception: _ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    if GIRDI == "--liste": config.update({"offload_granularity": "model", "unload_modules": False, "t5_cpu_offload": False}); METIN_ONCE = True     # bütün istemler baştan karta alınan T5 ile işlenir, sonra T5 bellekten atılır: 62 GB RAM iki uzmana yeter
    elif _ram >= 85: config.update({"offload_granularity": "model", "unload_modules": False})
    print(f"Orta kart modu: {_vram:.0f} GB VRAM, {_ram:.0f} GB RAM, bütün model taşıma", flush=True)
# SVI 2.0 Pro (Stable Video Infinity, MIT): devam çekimlerinde (önceki klibin son karesinden) kayma/bozulma birikmeden
# uzun kesintisiz plan — düello, takip eden hücum. Varsayılan açık (SVI=0 kapatır); yalnız girdi '_son.jpg' (devam) iken LoRA yüklenir.
if os.environ.get("SVI", "1") == "1" and os.path.basename(GIRDI).endswith("_son.jpg"):
    svi_dir = os.environ.get("SVI_DIR", "/content/svi")
    def _svi(ad):
        y = sorted(glob.glob(os.path.join(svi_dir, "**", f"*Wan2.2*{ad}*pro*.safetensors"), recursive=True))
        if not y:
            from huggingface_hub import list_repo_files, hf_hub_download
            f = [x for x in list_repo_files("vita-video-gen/svi-model") if "Wan2.2" in x and ad in x and "pro" in x.lower() and x.endswith(".safetensors")]
            if f:
                y = [hf_hub_download("vita-video-gen/svi-model", f[0], local_dir=svi_dir)]
        return y[0] if y else None
    try:
        yl, dl = _svi("high_noise"), _svi("low_noise")
        if yl and dl:
            guc = float(os.environ.get("SVI_GUC", "1.0"))
            config["lora_configs"] = [{"name": "high_noise_model", "path": yl, "strength": guc},
                                      {"name": "low_noise_model", "path": dl, "strength": guc}]
            config["lora_mode"] = "separate"
            print(f"SVI açık: {os.path.basename(yl)} / {os.path.basename(dl)} güç={guc}", flush=True)
    except Exception as e:
        print("SVI yüklenemedi, normal devam:", type(e).__name__, str(e)[:160], flush=True)
# Hareket düzeltme LoRA'sı (Apache-2.0): 4 adımlı damıtmanın "ağır çekim" eğilimini giderir — HAREKET_LORA=1
if os.environ.get("HAREKET_LORA") == "1":
    hl = sorted(glob.glob(os.path.join(os.environ.get("HAREKET_DIR", "/content/hareket_lora"), "**", "*motion_fix_*.safetensors"), recursive=True))
    hy, hd = [x for x in hl if "high" in x], [x for x in hl if "low" in x]
    if hy and hd:
        g_ = float(os.environ.get("HAREKET_GUC", "1.0"))
        config.setdefault("lora_configs", []).extend([{"name": "high_noise_model", "path": hy[0], "strength": g_},
                                                      {"name": "low_noise_model", "path": hd[0], "strength": g_}])
        config["lora_mode"] = "separate"
        print(f"Hareket LoRA açık: güç={g_}", flush=True)
# Başlangıç + bitiş karesi (FLF): manevrayı biz belirleriz, model arayı doldurur — SON_KARE=yol
SON_KARE = os.environ.get("SON_KARE", "")
if SON_KARE:
    config["task"] = "flf2v"
print(f"WAN14 ayar: {H}x{W}, {KARE} kare, dikkat={ATTN}, nicemleme={QUANT}", flush=True)
t = time.time()
from lightx2v import LightX2VPipeline
# NAG: damıtılmış 4 adımda negatif istemi (bozulma/oyun görüntüsü) yeniden etkin kılar — NAG=0 kapatır
if os.environ.get("NAG", "0") == "1" and NEG.strip():   # A/B E testi sonucuna göre açılacak
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import nag_yama
        nag_yama.uygula(float(os.environ.get("NAG_OLCEK", "3.0")), float(os.environ.get("NAG_TAU", "2.0")),
                        float(os.environ.get("NAG_ALFA", "0.2")))
    except Exception as e:
        print("NAG yüklenemedi:", e, flush=True)


def metin_once():
    """Toplu kipte metin kodlayıcı yalnız bir kez çalışır; sonuçlar saklanır, model silinir."""
    import gc, json, torch
    from lightx2v.models.runners.wan.wan_runner import Wan22MoeRunner as R
    asil = R.load_text_encoder; istem = list(dict.fromkeys(i["istem"] for i in json.load(open(CIKTI, encoding="utf-8"))))

    class Hazir:
        def __init__(self, d): self.d = d
        def infer(self, metinler): return [self.d[m].cuda() for m in metinler]

    def yukle(self):
        t3 = time.time(); e = asil(self); d = {}
        with torch.no_grad():
            for m in istem: d[m] = e[0].infer([m])[0].float().cpu().to(torch.bfloat16)
        e.clear(); gc.collect(); torch.cuda.empty_cache(); print(f"KLIP metinleri hazır: {len(d)} ({round(time.time() - t3)} sn)", flush=True); return [Hazir(d)]
    R.load_text_encoder = yukle


def uret(cfg):
    if METIN_ONCE: metin_once()
    with LightX2VPipeline(cfg) as pipe:
        print(f"WAN14 yüklendi ({round(time.time() - t)} sn)", flush=True)
        if GIRDI == "--liste":                          # toplu kip: [{"girdi","cikti","istem"}…] tek yüklemeyle peş peşe; hatalı klip diğerlerini durdurmaz
            import json
            for it in json.load(open(CIKTI, encoding="utf-8")):
                if os.path.exists(it["cikti"]): continue
                t2 = time.time(); g2 = it["cikti"][:-4] + ".g.mp4"
                try:
                    pipe.generate(seed=int(os.environ.get("TOHUM", "42")), image_path=it["girdi"], prompt=it["istem"], negative_prompt=NEG, save_result_path=g2); os.replace(g2, it["cikti"])
                    print(f"KLIP {os.path.basename(it['cikti'])} {round(time.time() - t2)} sn", flush=True)
                except Exception as e:
                    print(f"KLIP_HATA {os.path.basename(it['cikti'])} {type(e).__name__} {str(e)[:300]}", flush=True)
            return
        pipe.generate(seed=int(os.environ.get("TOHUM", "42")), image_path=GIRDI, prompt=ISTEM,
                      negative_prompt=NEG, save_result_path=CIKTI, **({"last_frame_path": SON_KARE} if SON_KARE else {}))


t1 = time.time()
try:
    uret(config)
except Exception as e:
    if not config.get("lora_configs"):
        raise
    print("SVI ile üretim başarısız, LoRA'sız yeniden:", type(e).__name__, str(e)[:200], flush=True)
    config.pop("lora_configs"); config.pop("lora_mode", None)
    import gc, torch
    gc.collect(); torch.cuda.empty_cache()
    uret(config)
print(f"WAN14_TAMAM uretim_sn={round(time.time() - t1)} toplam_sn={round(time.time() - t)}", flush=True)
sys.exit(0 if os.path.exists(CIKTI) else 1)
