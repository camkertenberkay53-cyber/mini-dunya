"""Flow'dan inen 1K kareleri (Drive kökü) başlıklarından tanır, iş klasörüne <id>_0.jpg olarak koyar, kontrol sayfası çıkarır ve sırayı kurar.
python3 colab/f_yerlestir.py        (asıl dosyalara dokunmaz; aynı başlıktan birden çoksa en yenisi)"""
import glob, os, subprocess, json, re
M = "/content/drive/MyDrive"; K = M + "/BILGI_TOPU/motor/isler/ankara_1402/drone"; I = M + "/BILGI_TOPU/motor/cikti/prova/izle"
B = {"g1": "ottoman army waiting on", "g2": "timur army waiting", "g3": "cavalry charging on dry", "g4": "ottoman horsemen on dry", "F01": "ottoman ruler observing", "F02": "ruler on horse", "F03": "messenger arriving",
     "F04": "anatolian lords", "F06": "ottoman soldiers at dried", "F07": "ottoman line and", "F08": "ottoman janissaries hammering", "F09": "ottoman cavalry waiting", "F10": "horsemen waiting on rocky", "F11": "horsemen waiting behind",
     "F12": "ottoman column stopped", "F13": "horsemen advancing", "F14": "ottoman cavalry chasing", "F17": "cavalry archers attacking", "F18": "ottoman horsemen riding in", "F20": "man walking toward", "F21": "horses grazing on empty",
     "F22": "guards at seljuk", "F23": "ottoman army marching toward", "F24": "ruler riding through"}
D = [(re.sub(r"[^a-z0-9]+", " ", os.path.basename(f).lower()).strip(), f) for f in [f for d in (M, M + "/BILGI_TOPU/2_ANKARA_1402/4_GORSELLER/Flow_resimleri") for e in ("jp*g", "png") for f in glob.glob(f"{d}/*.{e}")]]; yok, var = [], []
os.makedirs("/tmp/fk", exist_ok=True); [os.remove(f) for f in glob.glob("/tmp/fk/*")]
for i, b in B.items():
    A = sorted((f for a, f in D if a.startswith(b)), key=os.path.getmtime)
    if not A: yok.append(i); continue
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", A[-1], "-vf", "scale=1920:1088:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1088,eq=saturation=0.93:contrast=0.98", "-q:v", "1", f"{K}/{i}_0.jpg"], check=True); var.append(i)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{K}/{i}_0.jpg", "-vf", f"scale=640:-2,drawtext=text={i}:fontsize=44:fontcolor=yellow:box=1:boxcolor=black:x=8:y=8", f"/tmp/fk/{i}.jpg"], check=True)
if var: subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-framerate", "1", "-pattern_type", "glob", "-i", "/tmp/fk/*.jpg", "-vf", "tile=5x5", "-frames:v", "1", "-q:v", "3", I + "/F_SAYFA.jpg"], check=True)
print("GELEN", len(var), " YOK:", *yok)
once = [s for s in open("/content/secim.txt").read().split() if s[0] not in "Fg"]
F = [f"{i}_0" for i in "g1 g2 g3 g4 F01 F06 F17 F14 F18 F08 F09 F10 F02 F21 F20 F23 F24 F04 F03 F13 F07 F11 F12 F22".split() if i in var and not os.path.exists(f"{I}/drone_{i}_0.mp4")]
ilk, geri = once[:1], once[1:]; sira = []
while F or geri: sira += F[:3] + geri[:1]; F, geri = F[3:], geri[1:]     # yeni sahneler önde, eski sıra aralarda
open("/content/secim_y.txt", "w").write("\n".join(ilk + sira) + "\n"); os.replace("/content/secim_y.txt", "/content/secim.txt"); subprocess.run(["cp", "/content/secim.txt", K + "/secim_yedek.txt"]); print("SIRA", len(ilk + sira), " ".join((ilk + sira)[:12]))
