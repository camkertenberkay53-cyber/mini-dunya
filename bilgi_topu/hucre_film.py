"""Colab hücresi: Drive'daki kliplerden filmi kurar, Drive'a koyar, kontrol sayfalarını hücrede gösterir. Önce drive.mount yapılmış olmalı."""
import glob, os, shutil, subprocess, time
from IPython.display import Image, display
D = "/content/drive/MyDrive/BILGI_TOPU/01_GUNES_30_GUN"; L = "/content/kl"; os.makedirs(L, exist_ok=True); t = time.time()
print(os.cpu_count(), "islemci", flush=True)
for f in glob.glob(D + "/klipler/*.mp4"):
    if not os.path.exists(L + "/" + os.path.basename(f)): shutil.copy(f, L)
print("KLIP", len(os.listdir(L)), round(time.time() - t), "sn", flush=True)
subprocess.run(["pip", "-q", "install", "pillow"])
p = subprocess.Popen(["python3", "/content/bt/bilgi_topu/kurgu.py", L, "/content/film.mp4"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(os.environ, ONAYAR=os.environ.get("ONAYAR", "veryfast"), PARALEL=str(max(2, os.cpu_count() // 2))))
for s in p.stdout: print(s.rstrip(), flush=True)
p.wait(); print("kurgu", round(time.time() - t), "sn", flush=True)
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", "/content/film.mp4", "-vf", "scale=1280:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-c:a", "copy", "-movflags", "+faststart", "/content/f720.mp4"])
shutil.copy("/content/film.mp4", D + "/BT_GUNES_FILM_v1_1080p.mp4"); shutil.copy("/content/f720.mp4", D + "/BT_GUNES_FILM_v1_720p.mp4"); shutil.copy("/content/film_harita.txt", D + "/BT_GUNES_FILM_v1_harita.txt")
print("DRIVE TAMAM", os.path.getsize("/content/film.mp4") // 10**6, "MB", round(time.time() - t), "sn", flush=True)
subprocess.run("ffprobe -v error -show_entries stream=codec_type,duration -of csv=p=0 /content/film.mp4; ffmpeg -nostdin -i /content/f720.mp4 -af volumedetect,silencedetect=-50dB:1.5 -vf blackdetect=d=1.2 -f null - 2>&1 | grep -E 'mean_volume|max_volume|silence_start|black_start'", shell=True)
