"""Ankara üretim hücresi: taze makinede her şeyi tek başına kurar ve üretir.
Hücre: import urllib.request as u; exec(u.urlopen("<raw>/bilgi-topu/colab/hucre_ankara.py").read().decode())"""
import os, subprocess, time
from google.colab import drive, userdata
print(subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip() or "GPU YOK", flush=True)
drive.mount("/content/drive")
try:
    with open(os.open("/root/.gemini_anahtar", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: f.write(userdata.get("GEMINI_API_KEY").strip())
except Exception as e: print("Gemini anahtarı atlandı:", type(e).__name__)              # kare ve klip üretimi için gerekmez
try:                                                                                 # yalnız LTX-2.5 denemesi için; yoksa sorun değil
    _t = userdata.get("HF_TOKEN").strip(); os.makedirs("/root/.cache/huggingface", exist_ok=True)
    with open(os.open("/root/.cache/huggingface/token", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: f.write(_t)
except Exception as e: print("HF_TOKEN yok:", type(e).__name__)
if not os.path.exists("/content/bt2"): subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", "bilgi-topu", "https://github.com/camkertenberkay53-cyber/mini-dunya", "/content/bt2"], check=True)
if subprocess.run(["pgrep", "-f", r"film_gece\.sh"], capture_output=True).returncode != 0:
    subprocess.Popen(["bash", "/content/bt2/colab/ankara_film_gece.sh"], cwd="/content/bt2", start_new_session=True, stdin=subprocess.DEVNULL, stdout=open("/content/ankara.log", "a"), stderr=subprocess.STDOUT); print("ANKARA_BASLADI", flush=True); time.sleep(20)
if subprocess.run(["pgrep", "-f", "drive_duzen"], capture_output=True).returncode != 0:      # Drive'daki BILGI_TOPU klasörünü 20 dakikada bir günceller
    subprocess.Popen(["bash", "-c", "while true; do nice -n 15 python3 colab/drive_duzen.py; sleep 1200; done"], cwd="/content/bt2", start_new_session=True, stdin=subprocess.DEVNULL, stdout=open("/content/duzen.log", "a"), stderr=subprocess.STDOUT)
son = None
while subprocess.run(["pgrep", "-f", r"film_gece\.sh"], capture_output=True).returncode == 0:
    s = subprocess.run("grep -aE 'VIDEO |KARE |KUR_TAMAM|ANA_KARE|OLMADI|rror' /content/drone.log | tail -n 1", shell=True, capture_output=True, text=True).stdout.strip()[:160]
    if s != son: print(time.strftime("%H:%M"), s, flush=True); son = s
    time.sleep(60)
print("IS_BITTI", flush=True)
