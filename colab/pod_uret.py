"""Kiralık kartta klipleri toplu üretir: tek yüklemeyle bütün üretim → toplu netleştirme → ara kare. Devam çekimleri (…u_0) kendi asılları bitince ikinci turda.
python3 colab/pod_uret.py KLIP…      girdi: /content/kare/<klip>.jpg   çıktı: /content/cikti/drone_<klip>.mp4   (biten atlanır, yarıda kesilirse aynı komutla sürer)"""
import glob, json, os, re, subprocess, sys, time
K, D, S, C = "/content/kare", "/content/dv", "/content/sv", "/content/cikti"; [os.makedirs(x, exist_ok=True) for x in (K, D, S, C)]; os.chdir("/content/md2")
T = {}
for f in sorted(glob.glob("ai_motor/kutuphane/duzenler/ankara_film.json") + glob.glob("ai_motor/kutuphane/duzenler/ankara_ana*.json")): [T.setdefault(x["id"], x["h"]) for x in json.load(open(f))]      # ilk eşleşen: Colab'daki sırayla aynı
NEG = re.search(r'NEG="([^"]+)"', open("colab/drone_film_gece.sh").read())[1]; SON = ", real footage, natural speed, realistic motion, steady smooth aerial shot, live-action fifteenth-century Ottoman and Timurid historical epic film"
O = dict(os.environ, HAREKET_LORA="1", HAREKET_GUC="0.35", PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True"); kos = lambda k, **e: subprocess.run(k, env=dict(O, **e), text=True, capture_output=True)
SV = "/content/seedvr2"; MODEL = "seedvr2_ema_7b_fp8_e4m3fn_mixed_block35_fp16.safetensors"


def uret(L):
    t = time.time(); json.dump([dict(girdi=f"{K}/{k}.jpg", cikti=f"{D}/{k}.mp4", istem=T[k.rsplit("_", 1)[0]] + SON) for k in L], open("/content/liste.json", "w"))
    p = subprocess.Popen(["/content/lx_env/bin/python", "ai_motor/wan14_uret.py", "--liste", "/content/liste.json", "-", NEG, "5", "1280", "720"], env=O, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    with open("/content/wan.log", "a") as g:
        for s in p.stdout:
            g.write(s)
            if re.search(r"^KLIP|kart modu|yüklendi|WAN14 ayar|Error|OutOfMemory", s): print(time.strftime("%H:%M:%S"), s.strip()[:220], flush=True)
    p.wait(); print(f"ÜRETİM {round(time.time() - t)} sn", flush=True)


HAM = os.environ.get("YALNIZ_URETIM") == "1"      # ucuz yol: kiralık kart yalnız üretir, netleştirme Colab'da (colab/pod_netle.sh)


def ham_tur(L):
    L = [k for k in L if not os.path.exists(f"{D}/{k}.mp4") and not os.path.exists(f"{C}/drone_{k}.mp4")]
    for k in L:
        a = k.replace("u_0", "_0")
        if k.endswith("u_0") and not os.path.exists(f"{K}/{k}.jpg") and os.path.exists(f"{D}/{a}.mp4"): kos(["ffmpeg", "-nostdin", "-v", "error", "-y", "-sseof", "-0.12", "-i", f"{D}/{a}.mp4", "-update", "1", "-q:v", "1", f"{K}/{k}.jpg"]); kos(["python3", "colab/renk_sabitle.py", "kare", f"{D}/{a}.mp4", f"{K}/{k}.jpg"])
    yok = [k for k in L if not os.path.exists(f"{K}/{k}.jpg") or k.rsplit("_", 1)[0] not in T]; L = [k for k in L if k not in yok]; print("KLİP", len(L), "· eksik kare/istem:", *yok, flush=True)
    return L


def tur(L):
    if HAM: L = ham_tur(L); return uret(L) if L else None
    L = [k for k in L if not os.path.exists(f"{C}/drone_{k}.mp4")]
    for k in L:
        a = k.replace("u_0", "_0")
        if k.endswith("u_0") and not os.path.exists(f"{K}/{k}.jpg") and os.path.exists(f"{C}/drone_{a}.mp4"): kos(["ffmpeg", "-nostdin", "-v", "error", "-y", "-sseof", "-0.12", "-i", f"{C}/drone_{a}.mp4", "-update", "1", "-q:v", "1", f"{K}/{k}.jpg"]); kos(["python3", "colab/renk_sabitle.py", "kare", f"{C}/drone_{a}.mp4", f"{K}/{k}.jpg"])
    yok = [k for k in L if not os.path.exists(f"{D}/{k}.mp4") and (not os.path.exists(f"{K}/{k}.jpg") or k.rsplit("_", 1)[0] not in T)]; L = [k for k in L if k not in yok]; print("KLİP", len(L), "· eksik kare/istem:", *yok, flush=True)
    if not L: return
    E = [k for k in L if not os.path.exists(f"{D}/{k}.mp4")]; E and uret(E); t = time.time()
    G = "/content/sv_girdi"; subprocess.run(["rm", "-rf", G]); os.makedirs(G); [os.link(f"{D}/{k}.mp4", f"{G}/{k}.mp4") for k in L if os.path.exists(f"{D}/{k}.mp4") and not os.path.exists(f"{S}/{k}.mp4")]
    if os.listdir(G):
        r = subprocess.run([SV + "_env/bin/python", "inference_cli.py", G, "--resolution", "1080", "--batch_size", "21", "--temporal_overlap", "4", "--vae_encode_tiled", "--vae_decode_tiled", "--video_backend", "ffmpeg", "--dit_model", MODEL, "--dit_offload_device", "cpu", "--vae_offload_device", "cpu", "--cache_dit", "--cache_vae", "--output", S], cwd=SV, env=O, text=True, capture_output=True)
        open("/content/sv.log", "a").write(r.stdout + r.stderr)
        if r.returncode: print("NETLEŞTİRME HATASI", (r.stderr or r.stdout)[-500:], flush=True)
    print(f"NETLEŞTİRME {round(time.time() - t)} sn", flush=True); t = time.time()
    if os.environ.get("YALNIZ_NETLE") == "1": return      # ara kareyi Colab yapar
    for k in L:
        y = f"{S}/{k}.mp4"
        if not os.path.exists(y): print("OLMADI", k, flush=True); continue
        kos(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", y, "-vf", "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,format=yuv420p", "-an", "-c:v", "libx264", "-crf", "14", "-preset", "medium", f"/content/a_{k}.mp4"])
        r = kos(["python3", "ai_motor/rife_ara.py", f"/content/a_{k}.mp4", f"/content/b_{k}.mp4", "24"])
        if not os.path.exists(f"/content/b_{k}.mp4"): print("ARA KARE HATASI", k, (r.stderr or r.stdout)[-300:], flush=True); continue
        kos(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"/content/b_{k}.mp4", "-vf", "scale=1920:1080:flags=lanczos,eq=saturation=0.96:contrast=1.03", "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", f"/content/g_{k}.mp4"]); os.replace(f"/content/g_{k}.mp4", f"{C}/drone_{k}.mp4"); os.remove(f"/content/a_{k}.mp4"); os.remove(f"/content/b_{k}.mp4")
    print(f"ARA KARE {round(time.time() - t)} sn · hazır {len(os.listdir(C))}", flush=True)


t0 = time.time(); A = sys.argv[1:]
if os.environ.get("YALNIZ_NETLE") == "1": tur(A); print("NETLEŞTİRME PAYI BİTTİ", flush=True); sys.exit()
B = [k for k in A if not k.endswith("u_0") or (not HAM and os.path.exists(f"{D}/{k}.mp4"))]; tur(B); tur([k for k in A if k not in B]); print(f"HEPSİ BİTTİ {round(time.time() - t0)} sn", flush=True)
