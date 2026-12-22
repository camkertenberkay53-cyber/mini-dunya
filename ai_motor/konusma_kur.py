"""Konuşan karakter motoru kurulumu (Colab): InfiniteTalk (MeiGen-AI, Apache-2.0) — tek portre + ses → dudak senkronlu,
baş/beden hareketli video. Altyapı: Wan2.1-I2V-14B-480P (Apache-2.0) + chinese-wav2vec2-base ses kodlayıcı +
lightx2v 4 adımlı damıtma LoRA'sı (Apache-2.0) + InfiniteTalk FP8 ağırlıkları.
Ayrı sanal ortam (/content/it_env): InfiniteTalk torch 2.4.1 ister; ana ortam ve Wan 2.2 ortamı bozulmaz.
Kullanım: python ai_motor/konusma_kur.py [/content]   → başarıda /content/it_hazir dosyası; çıktı satırı KONUSMA_KUR_TAMAM"""
import os, subprocess, sys

KOK = sys.argv[1] if len(sys.argv) > 1 else "/content"
ENV, DEPO, AG = f"{KOK}/it_env", f"{KOK}/InfiniteTalk", f"{KOK}/it_agirlik"
PY, PIP = f"{ENV}/bin/python", f"{ENV}/bin/pip"
HAZIR = f"{KOK}/it_hazir"


def kos(k, zorunlu=True):
    print("$", k[:160], flush=True)
    r = subprocess.run(k, shell=True)
    if zorunlu and r.returncode:
        sys.exit(f"KONUSMA_KUR_HATA: {k[:120]}")
    return r.returncode == 0


if os.path.exists(HAZIR):
    print("KONUSMA_KUR_TAMAM (zaten kurulu)"); sys.exit(0)
if not os.path.exists(DEPO):
    kos(f"git clone -q --depth 1 https://github.com/MeiGen-AI/InfiniteTalk {DEPO}")
if not os.path.exists(PY):
    kos(f"pip -q install virtualenv && python -m virtualenv -q {ENV}")
kos(f"{PIP} -q install torch==2.4.1 torchvision==0.19.1 torchaudio==2.4.1 --index-url https://download.pytorch.org/whl/cu121")
kos(f"{PIP} -q install -U xformers==0.0.28 --index-url https://download.pytorch.org/whl/cu121", zorunlu=False)
kos(f"{PIP} -q install 'misaki[en]' ninja psutil packaging wheel librosa soundfile 'huggingface_hub<1.0' optimum-quanto", zorunlu=False)
# flash-attn hazır tekerlek yoksa derleme çok uzun sürer → atlanır (Wan kodu SDPA'ya düşer)
kos(f"MAX_JOBS=4 timeout 900 {PIP} -q install flash_attn==2.7.4.post1 --no-build-isolation", zorunlu=False)
kos(f"cd {DEPO} && grep -vE '^(torch|torchvision|torchaudio|xformers|flash.attn)' requirements.txt > /tmp/it_req.txt && {PIP} -q install -r /tmp/it_req.txt")

INDIR = r'''
import os, sys
from huggingface_hub import snapshot_download, hf_hub_download, list_repo_files
AG = sys.argv[1]
snapshot_download("Wan-AI/Wan2.1-I2V-14B-480P", local_dir=f"{AG}/Wan2.1-I2V-14B-480P")
snapshot_download("TencentGameMate/chinese-wav2vec2-base", local_dir=f"{AG}/chinese-wav2vec2-base")
try:
    hf_hub_download("TencentGameMate/chinese-wav2vec2-base", "model.safetensors", revision="refs/pr/1",
                    local_dir=f"{AG}/chinese-wav2vec2-base")
except Exception as e:
    print("wav2vec safetensors atlandı:", e)
snapshot_download("MeiGen-AI/InfiniteTalk", local_dir=f"{AG}/InfiniteTalk",
                  allow_patterns=["single/*", "quant_models/*single*fp8*", "*.json", "*.md"])
# 4 adımlı damıtma LoRA'sı (lightx2v, Apache-2.0): depodaki rank64 I2V LoRA dosyasını bul
depo = "lightx2v/Wan2.1-I2V-14B-480P-StepDistill-CfgDistill-Lightx2v"
try:
    ad = sorted([f for f in list_repo_files(depo) if "lora" in f.lower() and f.endswith(".safetensors")],
                key=lambda f: ("rank64" not in f, f))[0]
    p = hf_hub_download(depo, ad, local_dir=f"{AG}/lora")
    os.replace(p, f"{AG}/lora/lightx2v_i2v_480p.safetensors")
except Exception as e:
    print("LoRA indirilemedi (yavaş 40 adım kullanılacak):", e)
print("INDIRME_TAMAM")
'''
open("/tmp/it_indir.py", "w").write(INDIR)
kos(f"{PY} /tmp/it_indir.py {AG}")
open(HAZIR, "w").write("ok")
print("KONUSMA_KUR_TAMAM", flush=True)
