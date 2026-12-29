# Tek hücre: Ankara'nın 4 günlük Shorts'u (TR görüntü + EN ses + altyazılar). GPU kullanmaz.
import glob, json, os, shutil, subprocess
from google.colab import drive, userdata
drive.mount("/content/drive")
if not os.path.exists("/root/.gemini_anahtar"):
    with open(os.open("/root/.gemini_anahtar", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: f.write(userdata.get("GEMINI_API_KEY").strip())
R = "/content/bt3"; M = "/content/drive/MyDrive/"; I = M + "BILGI_TOPU/motor/cikti/prova/izle/"; C = M + "BILGI_TOPU/2_ANKARA_1402/8_SHORTS/"; K = "/content/ak"; O = "/content/ao"; [os.makedirs(x, exist_ok=True) for x in (C, K, O)]
if not os.path.isdir(R): subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", "bilgi-topu", "https://github.com/camkertenberkay53-cyber/mini-dunya", R], check=True)
subprocess.run("git fetch -q --depth 1 origin bilgi-topu && git reset -q --hard origin/bilgi-topu", shell=True, cwd=R, check=True)
MZ = "/content/mz.wav"; os.path.exists(MZ) or shutil.copy(M + "BILGI_TOPU/motor/cikti/otlukbeli_savasi/_kurgu_otlukbeli_savasi/muzik.wav", MZ)
for n in (1, 2, 3, 4):
    j = f"{R}/ai_motor/kutuphane/dublaj/short_ankara_{n}.json"; o = f"{O}/ANKARA_SHORT_{n}"; eks = []
    for s in json.load(open(j))["satir"]:
        for k in s["klip"]:
            y = f"{K}/{k['ad']}.mp4"
            if not os.path.exists(y):
                q = next((x for x in (I + f"drone_{k['ad']}.mp4", I + f"{k['ad']}.mp4") if os.path.exists(x)), None); shutil.copy(q, y) if q else eks.append(k["ad"])
    if eks: print(n, "EKSIK", eks, flush=True); continue
    r = subprocess.run(["python3", "colab/short_hikaye.py", j, K, MZ, o], cwd=R, capture_output=True, text=True); print(r.stdout[-700:], r.stderr[-700:], flush=True)
    if r.returncode: continue
    subprocess.run(["python3", "colab/short_bitir.py", o + ".mp4", o + "_SON.mp4", "ai_motor/marka/son_kart_9x16_film.png"], cwd=R, check=True); shutil.copy(o + "_SON.mp4", C + f"ANKARA_SHORT_{n}.mp4")
    for x in ("_EN_SES.m4a", "_tr.srt", "_en.srt"): shutil.copy(o + x, C + f"ANKARA_SHORT_{n}{x}")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", o + "_SON.mp4", "-vf", "fps=1/2.4,scale=130:-2,tile=14x1", "-frames:v", "1", f"/content/a{n}.jpg"])
    from IPython.display import Image, display; display(Image(f"/content/a{n}.jpg"))
print("SHORTS_BITTI", sorted(os.listdir(C)))
