"""Colab'da Wan 2.2 A14B 4 adımlı (LightX2V) kurulumu: ayrı sanal ortam + model dosyaları.
Kullanım: python wan14_kur.py [HEDEF_KOK=/content]
Kurar: /content/lx_env (LightX2V), /content/Wan2.2-I2V-A14B (yalnız T5/VAE/tokenizer; ~12 GB),
/content/Wan2.2-Distill (FP8 yüksek+düşük gürültü, ~30 GB). Ana (Wan 5B) ortama dokunmaz."""
import os, subprocess, sys

KOK = sys.argv[1] if len(sys.argv) > 1 else "/content"
ENV = f"{KOK}/lx_env"; LX = f"{KOK}/LightX2V"
TABAN = f"{KOK}/Wan2.2-I2V-A14B"; DAMITIK = f"{KOK}/Wan2.2-Distill"


def kos(k):
    print("$", k[:160], flush=True)
    r = subprocess.run(k, shell=True, capture_output=True, text=True)
    print((r.stdout or "")[-800:], (r.stderr or "")[-1500:], flush=True)
    return r.returncode


if not os.path.exists(f"{ENV}/bin/python"):
    kos("pip -q install virtualenv")
    kos(f"python -m virtualenv -q --system-site-packages {ENV}")
if not os.path.exists(LX):
    kos(f"git clone -q --depth 1 https://github.com/ModelTC/LightX2V.git {LX}")
    # sürüm sabit: 25 Aralık 2026 sabahı çalıştığı kanıtlı hâl (sonraki güncelleme fp8-triton çekirdeğini ayrı pakete taşıdı, üretim durdu)
    kos(f"cd {LX} && git fetch -q --shallow-since=2026-12-10 origin HEAD && git checkout -q $(git rev-list -1 --before='2026-12-25 05:15 +0000' FETCH_HEAD) && git log -1 --format=%h_%cI")
# Sunucu/bulut paketleri ve derleme isteyen çekirdekler gerekmez → süzülür; FP8 için triton (torch ile gelir) kullanılır
import re
ATLA = {"sgl-kernel", "comfy-kitchen", "alibabacloud_dypnsapi20170525", "redis", "tos", "pymongo", "aio-pika", "asyncpg",
        "aioboto3", "swanlab", "prometheus-client", "fastapi", "uvicorn", "python-multipart", "pyjwt", "zmq", "modelscope",
        "torch", "torchvision", "torchaudio", "torchao"}            # torch ailesi Colab'dakiyle ortak kalır
satirlar = []
for s in open(f"{LX}/requirements.txt").read().splitlines():
    s = s.strip()
    if not s or s.startswith("#"):
        continue
    ad = re.split(r"[<>=!~\[; ]", s, 1)[0].lower()
    if ad not in ATLA:
        satirlar.append(s)
open("/tmp/lx_req.txt", "w").write("\n".join(satirlar) + "\n")
kos(f"{ENV}/bin/pip -q install -r /tmp/lx_req.txt 2>&1 | tail -3")
kos(f"{ENV}/bin/pip -q install --no-deps -e {LX} 2>&1 | tail -2")
kos(f"{ENV}/bin/pip -q install sageattention 2>&1 | tail -1")   # olursa hızlanır; olmazsa torch_sdpa
kos(f"{ENV}/bin/python -c 'import lightx2v; from lightx2v import LightX2VPipeline; print(\"HAZIR: lightx2v\")'")

from huggingface_hub import list_repo_files, snapshot_download, hf_hub_download
# Taban: DiT ağırlıkları (high/low_noise_model, ~114 GB) İNMEZ; yalnız metin kodlayıcı, VAE, tokenizer, ayarlar
snapshot_download("Wan-AI/Wan2.2-I2V-A14B", local_dir=TABAN,
                  ignore_patterns=["high_noise_model/*.safetensors", "low_noise_model/*.safetensors", "assets/*", "examples/*"])   # config.json'lar iner (LightX2V dim/num_heads okur)
dosyalar = list_repo_files("lightx2v/Wan2.2-Distill-Models")
aday = [f for f in dosyalar if "i2v_A14b" in f and "scaled_fp8_e4m3" in f and "4step" in f and "comfyui" not in f
        and "split" not in f and f.endswith(".safetensors") and "/" not in f]
sec = []
for gurultu in ("high_noise", "low_noise"):                 # her uzman için yalnız EN YENİ sürüm (tarih soneki büyük olan)
    g_ = sorted([f for f in aday if gurultu in f], key=lambda f: (re.findall(r"_(\d{3,6})\.safetensors$", f) or ["0"])[0])
    if g_: sec.append(g_[-1])
print("FP8 dosyaları:", sec, flush=True)
for f in sec:
    hf_hub_download("lightx2v/Wan2.2-Distill-Models", f, local_dir=DAMITIK)
os.environ.setdefault("WAN14_SURUM", "720p_260412")         # varsayılan sürüm (A/B testinde en iyi)
if os.environ.get("WAN14_SURUM"):                           # yeni 720p damıtma (topluluk FP8 dönüşümü)
    d_ = os.environ.get("WAN14_SURUM_DEPO", "gufisha/WAN2.2")
    for f in [f for f in list_repo_files(d_) if os.environ["WAN14_SURUM"] in f and f.endswith("_fp8.safetensors")]:
        hf_hub_download(d_, f, local_dir=DAMITIK); print("yeni sürüm:", f, flush=True)
if os.environ.get("HAREKET_LORA") == "1":
    for f in [f for f in list_repo_files("rzgar/Wan2.2_I2V_LightX2V_Slow-Mo_Fix") if "motion_fix" in f and f.endswith(".safetensors")]:
        hf_hub_download("rzgar/Wan2.2_I2V_LightX2V_Slow-Mo_Fix", f, local_dir=os.environ.get("HAREKET_DIR", "/content/hareket_lora"))
        print("hareket LoRA:", f, flush=True)
os.makedirs(f"{TABAN}/high_noise_model", exist_ok=True); os.makedirs(f"{TABAN}/low_noise_model", exist_ok=True)
print("WAN14_KURULUM_TAMAM", TABAN, DAMITIK, flush=True)
