"""Blender → yapay zekâ kontrollü üretim: Blender'ın verdiği DERİNLİK videosu (ordunun yeri, formasyonu, kamera hareketi)
+ başlangıç karesi + istem → Wan 2.2 Fun Control A14B (Apache-2.0) gerçekçi görüntü giydirir.
Böylece sahnenin düzenini Blender, görüntü kalitesini yapay zekâ belirler. 4 adım (lightx2v LoRA), FP8, ComfyUI (başsız).
Kurulum: kontrol_kur.py. Kullanım:
python kontrol_uret.py DERINLIK_MP4 BASLANGIC_JPG CIKTI_MP4 "ISTEM" "NEGATIF" [GENISLIK YUKSEKLIK KARE]"""
import json, os, shutil, subprocess, sys, time, urllib.request, uuid

DER, BAS, CIKTI, ISTEM, NEG = sys.argv[1:6]
W = int(sys.argv[6]) if len(sys.argv) > 6 else 1280
H = int(sys.argv[7]) if len(sys.argv) > 7 else 704
KARE = int(sys.argv[8]) if len(sys.argv) > 8 else 81            # 16 fps'de ~5 sn (4k+1)
W, H, KARE = W // 16 * 16, H // 16 * 16, (KARE - 1) // 4 * 4 + 1
CF = os.environ.get("COMFY_DIZIN", "/content/ComfyUI")
PY = os.environ.get("COMFY_PY", sys.executable)
URL = "http://127.0.0.1:8188"
D = json.load(open(os.path.join(CF, "mini_dunya_modeller.json")))   # kontrol_kur.py yazar: gerçek dosya adları


def api(yol, veri=None):
    r = urllib.request.Request(URL + yol, data=json.dumps(veri).encode() if veri is not None else None,
                               headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=30).read())


def sunucu():
    try:
        api("/system_stats"); return None
    except Exception:
        p = subprocess.Popen(f"cd {CF} && {PY} main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch",
                             shell=True, stdout=open("/tmp/comfy.log", "a"), stderr=subprocess.STDOUT)
        for _ in range(180):
            time.sleep(2)
            try:
                api("/system_stats"); return p
            except Exception:
                pass
        raise RuntimeError("ComfyUI açılmadı: " + open("/tmp/comfy.log").read()[-2000:])


ad = uuid.uuid4().hex[:8]
os.makedirs(f"{CF}/input", exist_ok=True)
shutil.copy(DER, f"{CF}/input/der_{ad}.mp4"); shutil.copy(BAS, f"{CF}/input/bas_{ad}.jpg")
SHIFT, ADIM, SINIR = 8.0, 4, 2                                       # 4 adım: 2 yüksek gürültü + 2 düşük gürültü uzmanı
g = {
    "1": {"class_type": "UNETLoader", "inputs": {"unet_name": D["yuksek"], "weight_dtype": "default"}},
    "2": {"class_type": "UNETLoader", "inputs": {"unet_name": D["dusuk"], "weight_dtype": "default"}},
    "3": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": D["lora_yuksek"], "strength_model": 1.0}},
    "4": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["2", 0], "lora_name": D["lora_dusuk"], "strength_model": 1.0}},
    "5": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["3", 0], "shift": SHIFT}},
    "6": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["4", 0], "shift": SHIFT}},
    "7": {"class_type": "CLIPLoader", "inputs": {"clip_name": D["metin"], "type": "wan", "device": "default"}},
    "8": {"class_type": "VAELoader", "inputs": {"vae_name": D["vae"]}},
    "9": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["7", 0], "text": ISTEM}},
    "10": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["7", 0], "text": NEG}},
    "11": {"class_type": "LoadImage", "inputs": {"image": f"bas_{ad}.jpg"}},
    "12": {"class_type": "LoadVideo", "inputs": {"file": f"der_{ad}.mp4"}},
    "13": {"class_type": "GetVideoComponents", "inputs": {"video": ["12", 0]}},
    "14": {"class_type": "WanFunControlToVideo", "inputs": {"positive": ["9", 0], "negative": ["10", 0], "vae": ["8", 0],
           "width": W, "height": H, "length": KARE, "batch_size": 1, "start_image": ["11", 0], "control_video": ["13", 0]}},
    "15": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["5", 0], "add_noise": "enable", "noise_seed": int(os.environ.get("TOHUM", 42)),
           "steps": ADIM, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "positive": ["14", 0], "negative": ["14", 1],
           "latent_image": ["14", 2], "start_at_step": 0, "end_at_step": SINIR, "return_with_leftover_noise": "enable"}},
    "16": {"class_type": "KSamplerAdvanced", "inputs": {"model": ["6", 0], "add_noise": "disable", "noise_seed": 0,
           "steps": ADIM, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "positive": ["14", 0], "negative": ["14", 1],
           "latent_image": ["15", 0], "start_at_step": SINIR, "end_at_step": 10000, "return_with_leftover_noise": "disable"}},
    "17": {"class_type": "VAEDecode", "inputs": {"samples": ["16", 0], "vae": ["8", 0]}},
    "18": {"class_type": "CreateVideo", "inputs": {"images": ["17", 0], "fps": 16.0}},
    "19": {"class_type": "SaveVideo", "inputs": {"video": ["18", 0], "filename_prefix": f"kontrol/{ad}", "format": "mp4", "codec": "h264"}},
}
t = time.time(); p = sunucu()
try:
    pid = api("/prompt", {"prompt": g, "client_id": ad})["prompt_id"]
    while True:
        time.sleep(5)
        h = api(f"/history/{pid}")
        if pid in h:
            st = h[pid].get("status", {})
            if st.get("status_str") == "error":
                raise RuntimeError("ComfyUI hata: " + json.dumps(st.get("messages", []))[-2000:])
            if st.get("completed"):
                break
    import glob
    son = sorted(glob.glob(f"{CF}/output/kontrol/{ad}*.mp4"))
    if not son:
        raise RuntimeError("çıktı yok: " + json.dumps(h[pid].get("outputs", {}))[:800])
    shutil.copy(son[-1], CIKTI)
    print(f"KONTROL_TAMAM {W}x{H} kare={KARE} sure_sn={round(time.time() - t)}", flush=True)
finally:
    if p is not None and not os.environ.get("COMFY_ACIK_KALSIN"):
        p.terminate()
