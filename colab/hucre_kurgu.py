"""Kurgu makinesi hücresi: bütün klipler Drive'da hazırken taze makinede tam kalite kurgu (netleştirme + efekt sesi) yapar.
Hücre: import urllib.request as u; FILM_ADI="otlukbeli_savasi"; exec(u.urlopen("<raw>/colab/hucre_kurgu.py").read().decode())"""
import os, shutil, subprocess, time
from google.colab import drive, userdata

AD = globals().get("FILM_ADI", "otlukbeli_savasi")
K = "/content/drive/MyDrive/BILGI_TOPU/motor"; LOG = K + "/cikti/film.log"
print(subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip() or "GPU YOK", flush=True)
drive.mount("/content/drive")
with open(os.open("/root/.gemini_anahtar", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
    f.write(userdata.get("GEMINI_API_KEY").strip())
if subprocess.run(["pgrep", "-f", r"film_gece\.sh"], capture_output=True).returncode != 0:
    shutil.rmtree("/content/_ilk", ignore_errors=True)
    subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", "kaggle-gpu-test", "https://github.com/camkertenberkay53-cyber/mini-dunya", "/content/_ilk"], check=True)
    subprocess.Popen(["bash", "/content/_ilk/colab/film_gece.sh"], env=dict(os.environ, IS=AD, PLAN=AD, ISLER_KAYNAK=f"{K}/isler/{AD}"),
                     cwd="/content", start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("KURGU_BASLATILDI", AD, flush=True); time.sleep(20)
son = None
while subprocess.run(["pgrep", "-f", r"film_gece\.sh"], capture_output=True).returncode == 0:
    try:
        s = subprocess.run(["tail", "-n", "1", LOG], capture_output=True, text=True).stdout.strip()[:160]
        if s != son:
            print(time.strftime("%H:%M"), s, flush=True); son = s
    except Exception as e:
        print("log okunamadı:", e, flush=True)
    time.sleep(60)
print("IS_BITTI", time.strftime("%H:%M"), flush=True)
