# Tek hücre: Drive'daki Drakula Short'una kapanış kartını ekler (GPU kullanmaz)
import os, subprocess
from google.colab import drive
drive.mount("/content/drive")
R = "/content/bt3"; V = "/content/drive/MyDrive/BILGI_TOPU/4_DRAKULA_SHORT/2_VIDEO/"
if not os.path.isdir(R): subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", "bilgi-topu", "https://github.com/camkertenberkay53-cyber/mini-dunya", R], check=True)
subprocess.run(["python3", "colab/short_bitir.py", V + "DRAKULA_SHORT_anlatimsiz.mp4", "/content/s.mp4"], cwd=R, check=True)
subprocess.run(["cp", "/content/s.mp4", V + "DRAKULA_SHORT_v2_anlatimsiz.mp4"], check=True)
print(subprocess.run("ffprobe -v error -show_entries format=duration,size -of csv /content/s.mp4; ffmpeg -nostdin -i /content/s.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E '^ *(I|Peak):'", shell=True, capture_output=True, text=True).stdout)
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-sseof", "-6", "-i", "/content/s.mp4", "-vf", "fps=1,scale=300:-2,tile=6x1", "-frames:v", "1", "/content/s.jpg"])
from IPython.display import Image, display; display(Image("/content/s.jpg"))
import time; time.sleep(20); print("KIMLIK", os.getxattr(V + "DRAKULA_SHORT_v2_anlatimsiz.mp4", "user.drive.id").decode())
