"""GERÇEK ÇEKİM RÖTUŞU: 3B ordu videosu → Wan 2.2 (düşük gürültü uzmanı, Apache-2.0) ile kısmi yeniden çizim.
Düzen, hareket ve kamera 3B'den gelir; doku, ışık ve doğa gerçek çekime döner. Güç küçükse 3B'ye, büyükse yapay zekâya yaklaşır.
Kurulum: python rotus_uret.py --kur   ·   Kullanım: python rotus_uret.py GIRDI.mp4 CIKTI.mp4 "ISTEM" [GUC=0.30] [EN BOY KARE BAS]"""
import json, os, re, shutil, subprocess, sys, time, urllib.request, uuid

KOK = os.environ.get("COMFY_KOK", "/content"); CF, ENV = f"{KOK}/ComfyUI", f"{KOK}/comfy_env"; URL = "http://127.0.0.1:8188"
NEG = "video game, CGI, 3d render, plastic, cartoon, painting, oversaturated, blurry, low quality, deformed bodies, extra legs, melted horses, modern objects, text, watermark, flicker"


def kur():
    k = lambda c: print("$", c[:120], subprocess.run(c, shell=True, capture_output=True, text=True).stderr[-400:], flush=True)
    if not os.path.exists(CF): k(f"git clone -q --depth 1 https://github.com/comfyanonymous/ComfyUI.git {CF}")
    if not os.path.exists(f"{ENV}/bin/python"): k("pip -q install virtualenv"); k(f"python3 -m virtualenv -q --system-site-packages {ENV}")
    r = [s for s in open(f"{CF}/requirements.txt").read().splitlines() if s.strip() and not s.startswith("#") and re.split(r"[<>=!~\[; ]", s.strip(), maxsplit=1)[0].lower() not in ("torch", "torchvision", "torchaudio")]; open("/tmp/cr.txt", "w").write("\n".join(r)); k(f"{ENV}/bin/pip -q install -r /tmp/cr.txt")
    from huggingface_hub import hf_hub_download, list_repo_files; D = {}
    for repo, d, kl, a in (("Comfy-Org/Wan_2.2_ComfyUI_Repackaged", r"t2v_low_noise_14B_fp8_scaled\.safetensors$", "diffusion_models", "model"), ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged", r"t2v_lightx2v_4steps_lora.*low_noise\.safetensors$", "loras", "lora"),
                           ("Comfy-Org/Wan_2.2_ComfyUI_Repackaged", r"vae/wan_2\.1_vae\.safetensors$", "vae", "vae"), ("Comfy-Org/Wan_2.1_ComfyUI_repackaged", r"umt5_xxl_fp8_e4m3fn_scaled\.safetensors$", "text_encoders", "metin")):
        f = sorted(x for x in list_repo_files(repo) if re.search(d, x))[-1]; y = hf_hub_download(repo, f, local_dir=f"{KOK}/hf_indir"); h = f"{CF}/models/{kl}/{os.path.basename(f)}"; os.makedirs(os.path.dirname(h), exist_ok=True); os.path.lexists(h) or os.symlink(y, h); D[a] = os.path.basename(f); print(a, f, flush=True)
    json.dump(D, open(f"{CF}/rotus_modeller.json", "w")); print("ROTUS_KURULDU", flush=True)


def api(y, v=None): return json.loads(urllib.request.urlopen(urllib.request.Request(URL + y, data=json.dumps(v).encode() if v is not None else None, headers={"Content-Type": "application/json"}), timeout=30).read())


def sunucu():
    try: api("/system_stats"); return
    except Exception: subprocess.Popen(f"cd {CF} && {ENV}/bin/python main.py --listen 127.0.0.1 --port 8188 --disable-auto-launch", shell=True, stdout=open("/tmp/comfy.log", "a"), stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(150):
        time.sleep(2)
        try: api("/system_stats"); return
        except Exception: pass
    raise RuntimeError("ComfyUI açılmadı: " + open("/tmp/comfy.log").read()[-1500:])


def uret(gir, cik, istem, guc=.30, W=1280, H=720, kare=49, bas=0, adim=5, shift=3.0, tohum=42):
    D = json.load(open(f"{CF}/rotus_modeller.json")); W, H, kare = W // 16 * 16, H // 16 * 16, (kare - 1) // 4 * 4 + 1; ad = uuid.uuid4().hex[:8]; g_ = f"{CF}/input/g_{ad}.mp4"; os.makedirs(f"{CF}/input", exist_ok=True); fps = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=avg_frame_rate", "-of", "csv=p=0", gir], capture_output=True, text=True).stdout.strip(); a, b = map(int, fps.split("/"))
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", gir, "-vf", f"select='between(n,{bas},{bas + kare - 1})',setpts=N/FRAME_RATE/TB,scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}", "-c:v", "libx264", "-crf", "6", "-pix_fmt", "yuv420p", g_], check=True); N = lambda t, **k: {"class_type": t, "inputs": k}
    g = {"1": N("UNETLoader", unet_name=D["model"], weight_dtype="default"), "2": N("LoraLoaderModelOnly", model=["1", 0], lora_name=D["lora"], strength_model=1.0), "3": N("ModelSamplingSD3", model=["2", 0], shift=shift), "4": N("CLIPLoader", clip_name=D["metin"], type="wan", device="default"), "5": N("VAELoader", vae_name=D["vae"]), "6": N("CLIPTextEncode", clip=["4", 0], text=istem), "7": N("CLIPTextEncode", clip=["4", 0], text=NEG),
         "8": N("LoadVideo", file=os.path.basename(g_)), "9": N("GetVideoComponents", video=["8", 0]), "10": N("VAEEncodeTiled", pixels=["9", 0], vae=["5", 0], tile_size=512, overlap=64, temporal_size=64, temporal_overlap=8), "11": N("KSampler", model=["3", 0], seed=tohum, steps=adim, cfg=1.0, sampler_name="euler", scheduler="simple", positive=["6", 0], negative=["7", 0], latent_image=["10", 0], denoise=guc),
         "12": N("VAEDecodeTiled", samples=["11", 0], vae=["5", 0], tile_size=512, overlap=64, temporal_size=64, temporal_overlap=8), "13": N("CreateVideo", images=["12", 0], fps=a / b), "14": N("SaveVideo", video=["13", 0], filename_prefix=f"rotus/{ad}", format="mp4", codec="h264")}
    t = time.time(); sunucu(); p = api("/prompt", {"prompt": g, "client_id": ad})["prompt_id"]
    while True:
        time.sleep(3); h = api(f"/history/{p}")
        if p in h:
            s = h[p]["status"]
            if s.get("status_str") == "error": raise RuntimeError(json.dumps(s["messages"])[-1800:])
            if s.get("completed"): break
    import glob; shutil.copy(sorted(glob.glob(f"{CF}/output/rotus/{ad}*.mp4"))[-1], cik); print(f"ROTUS_TAMAM guc={guc} {W}x{H} kare={kare} sn={time.time() - t:.0f}", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "--kur": kur()
    else: a = sys.argv; uret(a[1], a[2], a[3], float(a[4]) if len(a) > 4 else .30, *map(int, a[5:9]))
