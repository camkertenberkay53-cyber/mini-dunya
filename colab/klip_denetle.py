"""Kurgudaki her klibin KULLANILAN saniyelerinden 4 kare (son kare dahil) → 7_KONTROL/DENETIM_n.jpg. python3 colab/klip_denetle.py [klip ...]"""
import glob, json, os, re, subprocess, sys
D = os.path.dirname(os.path.abspath(__file__)) + "/../ai_motor/kutuphane/duzenler/"; I = "/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle"; Z = "/content/drive/MyDrive/BILGI_TOPU/2_ANKARA_1402/7_KONTROL"; T = "/tmp/dn"
S = []
for p, v in json.load(open(D + "ankara_kurgu2.json")).items():
    for m in v.split():
        if m[:2] == "H:": continue
        for q in (m.split(":")[3].split(",") if m[:2] == "K:" else [m]):
            a = re.match(r"([^+:]+)(?::([\d.]+)-([\d.]+))?", q.split("+")[0]); S.append((p, a[1], float(a[2] or 0), float(a[3] or 99)))
if sys.argv[1:]: S = [x for x in S if x[1] in sys.argv[1:]]
S = [x for x in S if os.path.exists(f"{I}/drone_{x[1]}.mp4")]; subprocess.run(["rm", "-rf", T]); os.makedirs(T); [os.remove(f) for f in glob.glob(Z + "/DENETIM_*.jpg")]
N = 4; print(len(S), "klip")
for i, (p, k, a, b) in enumerate(S):
    y = f"{I}/drone_{k}.mp4"; d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", y], capture_output=True, text=True).stdout); b = min(b, d - .1)
    for j in range(4): t = a + .08 + (b - a - .16) * j / 3; subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", y, "-frames:v", "1", "-vf", f"scale=720:404,drawtext=text='{p} {k} {t:.1f}':fontsize=30:fontcolor=yellow:box=1:boxcolor=black:x=4:y=4", "-q:v", "2", f"{T}/{i // N:02d}_{i % N:02d}_{j}.jpg"])
for n in range((len(S) + N - 1) // N): subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-framerate", "1", "-pattern_type", "glob", "-i", f"{T}/{n:02d}_*.jpg", "-vf", f"tile=4x{N}", "-frames:v", "1", "-q:v", "2", f"{Z}/DENETIM_{n + 1:02d}.jpg"])
print("DENETIM HAZIR", len(glob.glob(Z + "/DENETIM_*.jpg")))
