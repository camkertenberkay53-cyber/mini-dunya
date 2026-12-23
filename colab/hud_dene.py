"""Etiketleri kareler üzerinde dener: python hud_dene.py CIKTI HEDEF_ONEK [ad ...]"""
import glob, os, subprocess, sys
import numpy as np, cv2
sys.path.insert(0, "ai_motor"); import hud, json
from bilgi_ekrani import yazitiplerini_kur
yazitiplerini_kur(); O, H = sys.argv[1:3]; L = sys.argv[3:] or list(json.load(open(hud.SPEC))); R = []
for ad in L:
    y = glob.glob(f"{O}/[0-9]*_{ad}.mp4")[0]; sn = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", y], capture_output=True, text=True).stdout); s = []
    for u in (0.24, 0.44, 0.75):
        b = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{u * sn:.2f}", "-i", y, "-frames:v", "1", "-vf", "scale=1920:1080", "-f", "rawvideo", "-pix_fmt", "bgra", "-"], capture_output=True).stdout
        k = np.frombuffer(b, np.uint8).reshape(1080, 1920, 4).copy(); hud.ciz(hud.tanim(ad), k, u, u * sn, sn); s.append(cv2.resize(k[:, :, :3], (800, 450), interpolation=cv2.INTER_AREA))
    R.append(np.hstack(s))
for n in range(0, len(R), 4): cv2.imwrite(f"{H}{n // 4 + 1}.jpg", np.vstack(R[n:n + 4]), [1, 88])
print("DENE_TAMAM", len(R))
