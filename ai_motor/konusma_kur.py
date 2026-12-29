"""Konuşan karakter motoru kurulumu (Colab): InfiniteTalk (MeiGen-AI, Apache-2.0) — tek portre + ses → dudak senkronlu,
baş/beden hareketli video. Altyapı: Wan2.1-I2V-14B-480P (Apache-2.0) + chinese-wav2vec2-base ses kodlayıcı +
lightx2v 4 adımlı damıtma LoRA'sı (Apache-2.0) + InfiniteTalk FP8 ağırlıkları.
Ayrı sanal ortam (/content/it_env): InfiniteTalk torch 2.4.1 ister; ana ortam ve Wan 2.2 ortamı bozulmaz.
Kullanım: python ai_motor/konusma_kur.py [/content]   → başarıda /content/it_hazir dosyası; çıktı satırı KONUSMA_KUR_TAMAM"""
import json, os, shutil, subprocess, sys, time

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


def yer_ac():
    """Ön çekim bitti: yalnız orada kullanılan dev modeller (Qwen kare/kimlik, ~75 GB) silinir; yoksa disk kurgu ve müzikte dolar."""
    if subprocess.run(["pgrep", "-f", r"on_kare\.py"], capture_output=True).returncode == 0:
        return
    hub = os.path.join(os.environ.get("HF_HOME", os.path.expanduser("~/.cache/huggingface")), "hub")
    for ad in ("models--Qwen--Qwen-Image-2512", "models--ovedrive--Qwen-Image-Edit-2511-4bit", "models--ovedrive--Qwen-Image-Edit-2509-4bit"):
        if os.path.isdir(os.path.join(hub, ad)):
            # hf-hub 2.x ağırlıkları modeller arası ortak <hub>/blobs altında tutar; model klasörü yalnız kısayoldur → hedefleri de sil
            ortak = os.path.realpath(os.path.join(hub, "blobs")) + os.sep
            for kok_, _, ds in os.walk(os.path.join(hub, ad)):
                for d in ds:
                    h = os.path.realpath(os.path.join(kok_, d))
                    if h.startswith(ortak) and os.path.isfile(h):
                        os.remove(h)
            shutil.rmtree(os.path.join(hub, ad), ignore_errors=True); print("disk açıldı:", ad, flush=True)


def diyaloglari_uret():
    """Zincirde ön çekimden hemen sonra (GPU boşken) filmin diyalog çekimlerini üretir; motor hazır dosyayı görüp atlar.
    Böylece konuşma sorunu sabahki kurguda değil akşamdan görünür. Ayrıntı: Drive cikti/konusma.log"""
    ad = os.environ.get("IS")
    K = "/content/drive/MyDrive/BILGI_TOPU/motor/cikti"
    isy = f"{KOK}/md/ai_motor/isler/{ad}.json"
    if not ad or not os.path.exists(isy) or subprocess.run(["pgrep", "-f", r"on_kare\.py"], capture_output=True).returncode == 0:
        return
    with open(f"{K}/konusma.log", "a") as g:
        for i, c in enumerate(json.load(open(isy))["cekimler"]):
            hedef, kare = f"{K}/{ad}/{i:02d}_{c['ad']}.mp4", f"{K}/{ad}/{i:02d}_kare.jpg"
            if not c.get("konusma") or os.path.exists(hedef) or not os.path.exists(kare) or not os.path.exists(c["konusma"]):
                continue
            t = time.time()
            r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "konusma_uret.py"), kare,
                                c["konusma"], c.get("istem", ""), hedef], capture_output=True, text=True, env=dict(os.environ, KONUSMA_PY=PY))
            m = f"DIYALOG {c['ad']}: {'tamam' if os.path.exists(hedef) else 'HATA'} ({round(time.time() - t)} sn) {(r.stdout + r.stderr)[-500:]}"
            print(m, flush=True); g.write(time.strftime("%H:%M ") + m + "\n"); g.flush()


yer_ac()
if os.path.exists(HAZIR):
    diyaloglari_uret()
    print("KONUSMA_KUR_TAMAM (zaten kurulu)"); sys.exit(0)
if not os.path.exists(DEPO):
    kos(f"git clone -q --depth 1 https://github.com/MeiGen-AI/InfiniteTalk {DEPO}")
# torch 2.4.1 Python 3.13'te (Colab) yok → uv ile Python 3.10 ortamı. Sürümler 22 Ara'da birlikte denendi (içe aktarma sorunsuz).
kos("pip -q install uv")
if not os.path.exists(PY):
    kos(f"uv venv -q --python 3.10 --seed {ENV}")
open("/tmp/it_kisit.txt", "w").write("torch==2.4.1\ntorchvision==0.19.1\ntorchaudio==2.4.1\nxformers==0.0.28\ntransformers==4.49.0\n"
                                     "diffusers==0.33.1\nxfuser==0.4.1\nhuggingface_hub<1.0\nnumpy<2\nsetuptools<81\n")
kos(f"grep -vE '^(gradio|dashscope)' {DEPO}/requirements.txt > /tmp/it_req.txt && uv pip install -q --python {PY} -c /tmp/it_kisit.txt "
    "torch torchvision torchaudio xformers transformers diffusers xfuser huggingface_hub numpy einops librosa soundfile pyloudnorm "
    "'misaki[en]' ninja psutil packaging wheel setuptools -r /tmp/it_req.txt")
# flash_attn derlemesi yerine PyTorch SDPA: depo flash_attn yoksa assert ile çöküyor (SDPA'ya kendiliğinden DÜŞMÜYOR)
DIKKAT = f"{DEPO}/wan/modules/attention.py"
if "SDPA_YAMASI" not in open(DIKKAT).read():
    open(DIKKAT, "a").write("""

# SDPA_YAMASI (Harp Sineması): flash_attn gerektirmeyen eşdeğer
def flash_attention(q, k, v, q_lens=None, k_lens=None, dropout_p=0., softmax_scale=None, q_scale=None, causal=False,
                    window_size=(-1, -1), deterministic=False, dtype=torch.bfloat16, version=None):
    yarim = (torch.float16, torch.bfloat16)
    cikis = q.dtype
    v = v if v.dtype in yarim else v.to(dtype)
    q, k = q.to(v.dtype), k.to(v.dtype)
    if q_scale is not None:
        q = q * q_scale
    maske = None
    if k_lens is not None and int(k_lens.min()) < k.size(1):
        if k.size(0) == 1:
            k, v = k[:, :int(k_lens[0])], v[:, :int(k_lens[0])]
        else:
            maske = (torch.arange(k.size(1), device=q.device)[None] < k_lens.to(q.device)[:, None])[:, None, None]
    x = torch.nn.functional.scaled_dot_product_attention(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2),
                                                         attn_mask=maske, is_causal=causal, scale=softmax_scale)
    return x.transpose(1, 2).contiguous().type(cikis)
""")

INDIR = r"""
import os, sys
from huggingface_hub import snapshot_download, hf_hub_download, list_repo_files
AG = sys.argv[1]
# Nicemlenmiş ağırlık kullanıldığından taban DiT (~65 GB) ve T5 .pth (~11 GB) İNMEZ
snapshot_download("Wan-AI/Wan2.1-I2V-14B-480P", local_dir=f"{AG}/Wan2.1-I2V-14B-480P",
                  ignore_patterns=["diffusion_pytorch_model*", "models_t5*", "assets/*", "examples/*"])
snapshot_download("TencentGameMate/chinese-wav2vec2-base", local_dir=f"{AG}/chinese-wav2vec2-base",
                  ignore_patterns=["*fairseq*"])
hf_hub_download("TencentGameMate/chinese-wav2vec2-base", "model.safetensors", revision="refs/pr/1", local_dir=f"{AG}/chinese-wav2vec2-base")
D = "MeiGen-AI/InfiniteTalk"
var = set(list_repo_files(D))
al = lambda q, ek: [f"quant_models/infinitetalk_single_{q}{ek}.safetensors", f"quant_models/infinitetalk_single_{q}{ek}.json"]
for q, ek in (("int8", "_lora"), ("fp8", "_lora"), ("fp8", ""), ("int8", "")):   # LoRA gömülü = az adım; yoksa çok adımlı
    if set(al(q, ek)) <= var:
        # depoda t5_int8 yok; T5 nicemleme haritası dosyadan okunduğu için fp8 olanı aynı işi görür → bağ kurulur
        tq = q if f"quant_models/t5_{q}.safetensors" in var else "fp8"
        for f in al(q, ek) + [f"quant_models/t5_{tq}.safetensors", f"quant_models/t5_map_{tq}.json"]:
            hf_hub_download(D, f, local_dir=f"{AG}/InfiniteTalk")
        if tq != q:
            for u in ("t5_{}.safetensors", "t5_map_{}.json"):
                h = f"{AG}/InfiniteTalk/quant_models/" + u.format(q)
                if not os.path.lexists(h):
                    os.symlink(u.format(tq), h)
        print("INDIRILEN", q + ek, "t5:", tq); break
else:
    sys.exit("uygun nicemlenmiş ağırlık yok: " + str(sorted(x for x in var if "quant" in x)))
print("INDIRME_TAMAM")
"""
open("/tmp/it_indir.py", "w").write(INDIR)
kos(f"{PY} /tmp/it_indir.py {AG}")
kos(f"cd {DEPO} && {PY} generate_infinitetalk.py --help > /tmp/it_yardim.txt 2>&1 || (tail -5 /tmp/it_yardim.txt; false)")
open(HAZIR, "w").write("ok")
diyaloglari_uret()
print("KONUSMA_KUR_TAMAM", flush=True)
