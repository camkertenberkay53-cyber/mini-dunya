"""Çekim planını LTX-2.5 ile üretir (kiralık kart; önce ltx_kart.sh kurulumu). python3 colab/ltx_parti.py PLAN.json KARELER CIKTI
Tek denemeli çekim 1080p; riskli çekim 720p'de iki tohum (iyisi FlashVSR'a gider, çünkü aynı tohum 1080p'de BAŞKA sahne veriyor). İsteme yalnız HAREKET yazılır, görünüm karede."""
import json, os, subprocess, sys, time
D = "/content/ltx25"; M = D + "/models/"; P = json.load(open(sys.argv[1])); KR, C = map(os.path.abspath, sys.argv[2:4]); os.makedirs(C, exist_ok=True)
Y = {"--transformer-path": "diffusion_models/ltx-2.5-22b-distilled-transformer-bf16", "--text-encoder-path": "text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16", "--video-vae-path": "vae/ltx-2.5-video-vae-bf16", "--audio-vae-path": "vae/ltx-2.5-audio-vae-bf16",
     "--duration-head-path": "model_patches/ltx-2.5-duration-head-bf16", "--spatial-upsampler-path": "latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0"}


def komut(x, n):
    en, boy = (1920, 1088) if x["deneme"] == 1 or os.environ.get("HD") else (1280, 704)      # HD=1: iki deneme de 1080p (netleştirme gerekmez, iki 720p + FlashVSRdan ucuz)
    if P.get("dikey"): en, boy = boy, en
    k = ["flock", "/content/ekran.kilit", D + "/.venv/bin/python", "-m", "ltx_pipelines.distilled"]
    for a, b in Y.items(): k += [a, f"{M}{b}.safetensors"]
    k += ["--image", f"{KR}/{x['id']}.jpg", "0", "1.0"]
    for ad, t in x.get("ara", []): k += ["--image", f"{KR}/{ad}.jpg", str(int(t * 24)), str(x.get("guc", 0.7)), "guide"]      # ara ana kareler: [ad, saniye]
    if os.path.exists(f"{KR}/{x['id']}_son.jpg"): k += ["--image", f"{KR}/{x['id']}_son.jpg", str(x["sure"] * 24), str(x.get("son_guc", 0.9)), "guide"]      # son kare varsa bitişi sabitler
    return k + ["--prompt", x["hareket"], "--width", str(en), "--height", str(boy), "--num-frames", str(x["sure"] * 24 + 1), "--frame-rate", "24", "--seed", str(41 + n), "--quantization", "fp8-cast", *os.environ.get("EK", "").split(), "--output-path", f"{C}/{x['id']}_{n}.mp4"]


if __name__ == "__main__":
    for n in (1, 2):                                             # önce her çekimin ilk denemesi, sonra riskli olanların ikincisi
        for x in P["cekim"]:
            if n > x["deneme"]: continue
            o = f"{C}/{x['id']}_{n}.mp4"
            if os.path.exists(o): continue
            if x.get("onceki"):                                  # kesintisiz film: bu klip, önceki klibin son karesinden başlar
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-sseof", "-0.5", "-i", f"{C}/{x['onceki']}_1.mp4", "-update", "1", "-q:v", "1", f"{KR}/{x['id']}.jpg"])
            if not os.path.exists(f"{KR}/{x['id']}.jpg"): print("KARE YOK", x["id"], flush=True); continue
            t = time.time(); r = subprocess.run(komut(x, n), cwd=D, capture_output=True, text=True, env=dict(os.environ, PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True"))
            print("TAMAM" if os.path.exists(o) else "OLMADI " + r.stderr[-300:], x["id"], n, round(time.time() - t), "sn", flush=True)
    print("PARTI_BITTI", flush=True)
