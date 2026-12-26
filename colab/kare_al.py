"""Kliplerin istenen saniyesindeki kareyi 1920x1080 alır; Drive'a tek tek koyar. python3 colab/kare_al.py CIKTI ad:sn …"""
import os, subprocess, sys
os.chdir("/content/md2"); sys.path.insert(0, "ai_motor"); import kurgu2 as K
C = sys.argv[1]; os.makedirs(C, exist_ok=True)
for a in sys.argv[2:]:
    ad, s = a.split(":"); y = K.klip(ad); subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", s, "-i", y, "-frames:v", "1", "-vf", "scale=1920:1080:flags=lanczos", "-q:v", "1", f"{C}/{ad}.jpg"], check=True); print(ad, y, round(K.sure(y), 2))
