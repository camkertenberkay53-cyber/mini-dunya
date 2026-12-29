"""İkinci makine hücresi: import urllib.request as u; exec(u.urlopen("<raw>/colab/hucre_ikinci.py").read().decode())
Eksik klipleri sondan üretir; iş bitince birim harcamasın diye makineyi kendisi kapatır."""
import os, shutil, subprocess, time
from google.colab import drive, runtime, userdata

AD = globals().get("FILM_ADI", "otlukbeli_savasi")
K = "/content/drive/MyDrive/BILGI_TOPU/motor"; LOG = K + "/cikti/v3_b.log"
print(subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip() or "GPU YOK")
drive.mount("/content/drive")
try:
    with open(os.open("/root/.gemini_anahtar", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        f.write(userdata.get("GEMINI_API_KEY").strip())
except Exception as e:
    print("Gemini anahtarı verilmedi (kalite hakemi olmadan sürer):", type(e).__name__)
shutil.rmtree("/content/_ilk", ignore_errors=True)
subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", "kaggle-gpu-test", "https://github.com/camkertenberkay53-cyber/mini-dunya", "/content/_ilk"], check=True)
p = subprocess.Popen(["bash", "/content/_ilk/colab/ikinci.sh"], env=dict(os.environ, IS=AD), cwd="/content", start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("BASLATILDI_B", AD, flush=True); son = None
while p.poll() is None:
    try:
        s = subprocess.run(["tail", "-n", "1", LOG], capture_output=True, text=True).stdout.strip()[:160]
        if s != son:
            print(time.strftime("%H:%M"), s, flush=True); son = s
    except Exception as e:
        print("log okunamadı:", e, flush=True)
    time.sleep(60)
print("IS_BITTI_B", time.strftime("%H:%M"), flush=True)
drive.flush_and_unmount(); runtime.unassign()
