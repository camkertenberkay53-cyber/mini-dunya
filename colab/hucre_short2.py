# Tek hücre: Drakula Short'u anlatıcı sesiyle (TR + EN) kurar, kapanış kartını ekler, Drive'a koyar. GPU kullanmaz.
import glob, os, shutil, subprocess
from google.colab import drive, userdata
drive.mount("/content/drive")
with open(os.open("/root/.gemini_anahtar", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: f.write(userdata.get("GEMINI_API_KEY").strip())
R = "/content/bt3"; M = "/content/drive/MyDrive/"; S = M + "BILGI_TOPU/4_DRAKULA_SHORT/"; V = S + "2_VIDEO/"
if not os.path.isdir(R): subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", "bilgi-topu", "https://github.com/camkertenberkay53-cyber/mini-dunya", R], check=True)
subprocess.run("git fetch -q --depth 1 origin bilgi-topu && git reset -q --hard origin/bilgi-topu", shell=True, cwd=R, check=True)
mz = subprocess.run(["find", M + "BILGI_TOPU/motor", M + "BILGI_TOPU", "-iname", "*muzik*.wav", "-size", "+5M"], capture_output=True, text=True).stdout.split("\n")[:-1]; print("MUZIK", *mz, sep="\n  ", flush=True)
if not mz: raise SystemExit("MUZIK_YOK")
MZ = next((x for x in mz if "ankara" in x.lower()), mz[0]); K = "/content/dk"; O = "/content/so"; os.makedirs(K, exist_ok=True); os.makedirs(O, exist_ok=True)
for x in glob.glob(S + "3_KLIPLER/*.mp4"): os.path.exists(K + "/" + os.path.basename(x)) or shutil.copy(x, K)
shutil.copy(MZ, "/content/mz.wav"); print("SECILEN", MZ, flush=True)
r = subprocess.run(["python3", "colab/short_hikaye.py", "ai_motor/kutuphane/dublaj/short_drakula.json", K, "/content/mz.wav", O + "/DRAKULA"], cwd=R, capture_output=True, text=True); print(r.stdout[-1500:], r.stderr[-1500:], flush=True)
subprocess.run(["python3", "colab/short_bitir.py", O + "/DRAKULA.mp4", O + "/SON.mp4"], cwd=R, check=True)
shutil.copy(O + "/SON.mp4", V + "DRAKULA_SHORT_SESLI.mp4")
for x in ("_EN_SES.m4a", "_tr.srt", "_en.srt"): shutil.copy(O + "/DRAKULA" + x, V + "DRAKULA_SHORT" + x)
shutil.copytree(O + "/DRAKULA_ses", S + "4_SES", dirs_exist_ok=True)
print(subprocess.run(f"ffprobe -v error -show_entries format=duration,size -of csv {O}/SON.mp4; ffmpeg -nostdin -i {O}/SON.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E '^ *(I|Peak):'", shell=True, capture_output=True, text=True).stdout)
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", O + "/SON.mp4", "-vf", "fps=1/3,scale=150:-2,tile=8x2", "-frames:v", "1", "/content/s2.jpg"])
from IPython.display import Image, display; display(Image("/content/s2.jpg"))
import time; time.sleep(25); print("KIMLIK", os.getxattr(V + "DRAKULA_SHORT_SESLI.mp4", "user.drive.id").decode())
