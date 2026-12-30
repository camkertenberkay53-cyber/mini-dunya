"""Planları sırayla çeker: ham kare → 1920x1088 jpg → LTX-2.5 (colab/ltx_surekli.py) → 5 karelik kontrol sayfası. Plan: {"cekim":[{"id","sure","deneme":1,"hareket"}]}"""
import glob, json, os, subprocess, threading, time
from PIL import Image
K = "/content/bt"; R = "/content/bt2"; KR = K + "/kare"; C = K + "/klip"; SY = K + "/sayfa"
for d in (KR, C, SY): os.makedirs(d, exist_ok=True)


def hazirla(ad, kay=None):
    a = Image.open(f"{K}/ham/{kay or ad}").convert("RGB"); W, H = 1920, 1088; o = max(W / a.width, H / a.height); a = a.resize((round(a.width * o), round(a.height * o)), Image.LANCZOS)
    x, y = (a.width - W) // 2, (a.height - H) // 2; a.crop((x, y, x + W, y + H)).save(f"{KR}/{ad}.jpg", quality=97)


def sure(f):
    return subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.strip() or "5"


def sayfala():
    while True:
        for f in glob.glob(C + "/*_1.mp4"):
            o = f"{SY}/{os.path.basename(f)[:-6]}.jpg"
            if not os.path.exists(o): subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f, "-vf", f"fps=10/{sure(f)},scale=480:-1,tile=5x2", "-frames:v", "1", o])
        time.sleep(4)


def bekci(saat):      # çekim bu saate sığmazsa durur, film eldekilerle kurulur
    time.sleep(max(0, saat - time.time())); open(K + "/kes", "w").write("1"); subprocess.run(["pkill", "-f", "ltx_surekli|ltx_parti|ltx_pipelines"])


def muzik(l):      # [[ad, saniye, istem]] → klip klasörüne muzik_ad_1.mp4 (ACE-Step 1.5, MIT)
    for ad, sn, ist in l:
        w = f"/content/mz_{ad}.wav"; r = subprocess.run(["python3", R + "/ai_motor/muzik_uret.py", w, str(sn), ist])
        if not os.path.exists(w): print("MUZIK OLMADI", ad, r.returncode, flush=True); continue
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=64x64:r=24", "-i", w, "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "320k", f"{C}/.mz_{ad}.mp4"]); os.replace(f"{C}/.mz_{ad}.mp4", f"{C}/muzik_{ad}_1.mp4"); print("MUZIK TAMAM", ad, flush=True)


def film():      # kurgu, klip klasörüne konur; Drive taşıyıcısı oradan alır, alınca makine silinir
    eski = int(open(K + "/bitis").read() or 0)      # önce oku, sonra yaz: 29 Aralık'ta "w" dosyayı boşalttı, makine kurgudan önce silindi
    open(K + "/bitis.g", "w").write(str(max(eski, int(time.time()) + 7200))); os.replace(K + "/bitis.g", K + "/bitis")
    print("FILM BASLA", time.strftime("%T"), flush=True); f = "/content/film.mp4"
    for n in range(2):
        r = subprocess.run(["python3", R + "/bilgi_topu/kurgu.py", C, f], env=dict(os.environ, PARALEL="5"))
        if r.returncode == 0 and os.path.exists(f): break
    if not os.path.exists(f): return print("FILM OLMADI", flush=True)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f, "-vf", "scale=1280:-2", "-c:v", "libx264", "-preset", "fast", "-crf", "24", "-c:a", "copy", "-movflags", "+faststart", "/content/kucuk.mp4"])
    for a, o in (("/content/kucuk.mp4", "FILM_v1_720p"), (f, "FILM_v1_1080p")):
        if os.path.exists(a): subprocess.run(["cp", a, f"{C}/.{o}"]); os.replace(f"{C}/.{o}", f"{C}/{o}_1.mp4")
    print("FILM HAZIR", time.strftime("%T"), flush=True); en_gec = int(time.time()) + 7200      # teslim alınmadan silinmez, en çok 2 saat bekler
    if time.time() < en_gec: open(K + "/bitis", "w").write(str(en_gec))
    while time.time() < en_gec and not all(os.path.exists(f"{K}/verildi_{o}_1.mp4") for o in ("FILM_v1_720p", "FILM_v1_1080p")): time.sleep(5)
    time.sleep(240); open(K + "/bitis", "w").write("0")


if __name__ == "__main__":
    threading.Thread(target=sayfala, daemon=True).start(); print("ISCI HAZIR", flush=True)
    while True:
        for p in sorted(glob.glob(K + "/is/*.json")):
            j = json.load(open(p))
            if j.get("son_saat"): threading.Thread(target=bekci, args=(j["son_saat"],), daemon=True).start()
            for x in ([] if j.get("konusma") else j["cekim"]):
                for ad, kay in ((x["id"], x.get("kaynak", x["id"])), (x["id"] + "_son", x.get("son_kaynak", x["id"] + "_son"))):      # kaynak: aynı kareden başka adla (uzun) klip
                    if os.path.exists(f"{K}/ham/{kay}"): hazirla(ad, kay)
                if x.get("yenile"):
                    for f in (f"{C}/{x['id']}_1.mp4", f"{SY}/{x['id']}.jpg"):
                        if os.path.exists(f): os.replace(f, f + ".eski")
            if j.get("konusma"):      # dudağı sese uyan sahneler: ortak motor
                for ad in {a for x in j["cekim"] for a in [x["kaynak"], *(y[0] for y in x.get("ara", []))]}: hazirla(ad)
                subprocess.run(["/content/ltx25/.venv/bin/python", "/content/ortak/konusma.py", p, KR, K + "/ses", C]); os.path.exists(p) and os.replace(p, p + ".bitti"); print("KONUSMA BITTI", time.strftime("%T"), flush=True); continue
            e = dict(os.environ, HD="1")
            r = subprocess.run(["/content/ltx25/.venv/bin/python", R + "/colab/ltx_surekli.py", p, KR, C], env=e)
            if r.returncode and os.path.exists(p) and not os.path.exists(K + "/kes"): subprocess.run(["python3", R + "/colab/ltx_parti.py", p, KR, C], env=e)
            os.path.exists(p) and os.replace(p, p + ".bitti"); print("PLAN BITTI", time.strftime("%T"), flush=True)
            if j.get("muzik"): muzik(j["muzik"])
            if j.get("film"): film()
        time.sleep(3)
