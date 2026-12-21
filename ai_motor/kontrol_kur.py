"""Colab'da Blender-kontrollü üretim kurulumu: ComfyUI (başsız) + Wan 2.2 Fun Control A14B FP8 (Apache-2.0)
+ lightx2v 4 adım LoRA'ları + umt5 metin kodlayıcı + Wan VAE. Ayrı sanal ortam: /content/comfy_env.
Kullanım: python kontrol_kur.py [KOK=/content]  → KOK/ComfyUI/mini_dunya_modeller.json yazar (kontrol_uret.py okur)."""
import json, os, re, subprocess, sys

KOK = sys.argv[1] if len(sys.argv) > 1 else "/content"
CF, ENV = f"{KOK}/ComfyUI", f"{KOK}/comfy_env"


def kos(k):
    print("$", k[:160], flush=True)
    r = subprocess.run(k, shell=True, capture_output=True, text=True)
    print((r.stdout or "")[-600:], (r.stderr or "")[-1200:], flush=True)
    return r.returncode


if not os.path.exists(CF):
    kos(f"git clone -q --depth 1 https://github.com/comfyanonymous/ComfyUI.git {CF}")
if not os.path.exists(f"{ENV}/bin/python"):
    kos("pip -q install virtualenv")
    kos(f"python -m virtualenv -q --system-site-packages {ENV}")
# torch ailesi Colab'dakiyle ortak; geri kalan ComfyUI bağımlılıkları ayrı ortama
istek = [s.strip() for s in open(f"{CF}/requirements.txt").read().splitlines()
         if s.strip() and not s.startswith("#") and re.split(r"[<>=!~\[; ]", s.strip(), 1)[0].lower() not in ("torch", "torchvision", "torchaudio")]
open("/tmp/comfy_req.txt", "w").write("\n".join(istek) + "\n")
kos(f"{ENV}/bin/pip -q install -r /tmp/comfy_req.txt 2>&1 | tail -3")

from huggingface_hub import list_repo_files, hf_hub_download
D = {}


def al(repo, desen, klasor, anahtar, hariç=()):
    adaylar = [f for f in list_repo_files(repo) if re.search(desen, f) and not any(h in f for h in hariç)]
    if not adaylar:
        raise FileNotFoundError(f"{repo}: {desen}")
    f = sorted(adaylar)[0]
    yol = hf_hub_download(repo, f, local_dir=f"{KOK}/hf_indir")
    hedef = f"{CF}/models/{klasor}/{os.path.basename(f)}"
    os.makedirs(os.path.dirname(hedef), exist_ok=True)
    if not os.path.exists(hedef):
        os.symlink(yol, hedef)
    D[anahtar] = os.path.basename(f)
    print(f"  {anahtar}: {f}", flush=True)


R22 = "Comfy-Org/Wan_2.2_ComfyUI_Repackaged"
al(R22, r"fun_control_high_noise_14B_fp8_scaled\.safetensors$", "diffusion_models", "yuksek")
al(R22, r"fun_control_low_noise_14B_fp8_scaled\.safetensors$", "diffusion_models", "dusuk")
al(R22, r"i2v_lightx2v_4steps_lora.*high_noise\.safetensors$", "loras", "lora_yuksek")
al(R22, r"i2v_lightx2v_4steps_lora.*low_noise\.safetensors$", "loras", "lora_dusuk")
al(R22, r"vae/wan_2\.1_vae\.safetensors$", "vae", "vae")
al("Comfy-Org/Wan_2.1_ComfyUI_repackaged", r"umt5_xxl_fp8_e4m3fn_scaled\.safetensors$", "text_encoders", "metin")
json.dump(D, open(f"{CF}/mini_dunya_modeller.json", "w"), indent=1)
print("KONTROL_KURULUM_TAMAM", json.dumps(D), flush=True)
