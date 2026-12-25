"""Videoya özel yapay zekâ büyütme: SeedVR2 (ByteDance, Apache 2.0) — tek adımlı, zamansal tutarlı video onarım/büyütme.
Real-ESRGAN kare kare çalıştığı için titreşebilir; SeedVR2 kareleri birlikte işler. 3B FP8 model (L4'e sığar).
Kullanım: python seedvr_uret.py GIRDI.mp4 CIKTI.mp4   → 1920x1080 (kısa kenar 1080, ortadan kırpma), girdinin kare hızı.
Hata olursa çıkış kodu 1 (çağıran Real-ESRGAN'a düşer)."""
import glob, os, subprocess, sys

GIRDI, CIKTI = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
KOK = os.environ.get("SEEDVR_KOK", "/content/seedvr2")
ENV = KOK + "_env"


def kos(k):
    print("$", k[:160], flush=True)
    return subprocess.run(k, shell=True).returncode


def main():
    if not os.path.exists(f"{KOK}/inference_cli.py"):
        if kos(f"git clone -q --depth 1 https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler {KOK}"):
            sys.exit(1)
    if not os.path.exists(f"{ENV}/bin/python"):   # ayrı ortam: ana ortamın paket sürümleri bozulmasın; torch ortak
        kos(f"pip -q install virtualenv && python -m virtualenv -q --system-site-packages {ENV}")
        kos(f"grep -viE '^(torch|torchvision|torchaudio)([=<> ]|$)' {KOK}/requirements.txt > /tmp/seedvr_req.txt; {ENV}/bin/pip -q install -r /tmp/seedvr_req.txt 2>&1 | tail -2")
    gecici = CIKTI + ".sv.mp4"
    temel = [f"{ENV}/bin/python", "inference_cli.py", GIRDI, "--resolution", "1080", "--batch_size", "21",
             "--temporal_overlap", "4", "--vae_encode_tiled", "--vae_decode_tiled", "--video_backend", "ffmpeg", "--output", gecici]   # karolu VAE: L4'te bellek taşıyordu
    # 7B (FP8, ~8 GB): 3B'den belirgin daha yüksek doğruluk (Apache-2.0). Bayrak/sürüm uymazsa varsayılan 3B ile tekrar.
    model = os.environ.get("SEEDVR_MODEL", "seedvr2_ema_7b_fp8_e4m3fn_mixed_block35_fp16.safetensors")
    r = subprocess.run(temel + (["--dit_model", model] if model else []), cwd=KOK, capture_output=True, text=True)
    if r.returncode and model:
        print("SeedVR2 7B olmadı → varsayılan model:", (r.stderr or r.stdout)[-300:], flush=True)
        r = subprocess.run(temel, cwd=KOK, capture_output=True, text=True)
    out = gecici if os.path.exists(gecici) else (sorted(glob.glob(f"{KOK}/output/*.mp4"), key=os.path.getmtime) or [None])[-1]
    if r.returncode or not out or not os.path.exists(out):
        print("SEEDVR_HATA", (r.stderr or r.stdout)[-600:], flush=True); sys.exit(1)
    k = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out, "-vf", ("scale=1080:-2:flags=lanczos,crop=1080:1920,format=yuv420p" if os.environ.get("DIKEY") == "1" else "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,format=yuv420p"),
                        "-an", "-c:v", "libx264", "-crf", "14", "-preset", "medium", CIKTI])
    if out != gecici:
        os.remove(out)
    elif os.path.exists(gecici):
        os.remove(gecici)
    if k.returncode or not os.path.exists(CIKTI) or os.path.getsize(CIKTI) < 10000:                # boş dosya = arıza (opencv yazıcısı)
        os.path.exists(CIKTI) and os.remove(CIKTI); print('SEEDVR_HATA boş çıktı', (r.stderr or r.stdout)[-400:], flush=True); sys.exit(1)
    print("SEEDVR_TAMAM", CIKTI, flush=True)


if __name__ == "__main__":
    main()
