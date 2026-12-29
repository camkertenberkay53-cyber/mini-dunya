"""Filmi NOT DEFTERİ HÜCRESİNDEN başlatır/devam ettirir ve bitene kadar hücreyi meşgul tutar.
Neden: Colab Pro+ arka planda çalışmayı yalnız çalışan bir hücre varken sürdürür; terminalden başlatılan iş
(22 Ara 17:55) tarayıcı kapanınca 'boşta' sayılıp makineyle birlikte kapandı.
Hücre: import urllib.request as u; FILM_ADI="otlukbeli_savasi"; exec(u.urlopen("<raw adres>/colab/hucre.py").read().decode())
Biten kareler/klipler Drive'da olduğundan iş kaldığı yerden devam eder."""
import os, shutil, subprocess, time
from google.colab import drive, userdata

AD = globals().get("FILM_ADI", "otlukbeli_savasi")
K = "/content/drive/MyDrive/BILGI_TOPU/motor"
LOG = K + "/cikti/v3.log"
drive.mount("/content/drive")
with open(os.open("/root/.gemini_anahtar", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
    f.write(userdata.get("GEMINI_API_KEY").strip())


def kos_mu():
    # liste biçimi: kabuk araya girerse kendi komut satırını bulup hep "çalışıyor" der
    return subprocess.run(["pgrep", "-f", r"colab_is/v3_gece\.sh|on_kare\.py|motor\.py|film_kurgu\.py"], capture_output=True).returncode == 0


if not kos_mu():
    shutil.rmtree("/content/colab_is", ignore_errors=True); shutil.rmtree("/content/_ilk", ignore_errors=True)
    subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", "kaggle-gpu-test",
                    "https://github.com/camkertenberkay53-cyber/mini-dunya", "/content/_ilk"], check=True)
    shutil.copytree("/content/_ilk/colab", "/content/colab_is"); shutil.rmtree("/content/_ilk")
    ort = dict(os.environ, IS=AD, FILM=AD, ISLER_KAYNAK=f"{K}/isler/{AD}")
    subprocess.Popen(["bash", "/content/colab_is/v3_gece.sh"], env=ort, cwd="/content", start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("BASLATILDI", AD, flush=True); time.sleep(20)
son = None
while kos_mu():
    try:
        s = subprocess.run(["tail", "-n", "1", LOG], capture_output=True, text=True).stdout.strip()[:160]
        if s != son:
            print(time.strftime("%H:%M"), s, flush=True); son = s
    except Exception as e:
        print("log okunamadı:", e, flush=True)
    time.sleep(60)
print("IS_BITTI", time.strftime("%H:%M"), flush=True)
