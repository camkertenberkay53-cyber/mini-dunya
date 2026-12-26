"""Ham üretimleri (dv/) netleştirmeden önce denetleme sayfası: klip başına 5 kare (ilk … son), sayfada 4 klip. python3 colab/ham_denetle.py CIKTI_KLASORU [klip…]  (denetlenenler .bakildi ile atlanır)"""
import glob, os, subprocess, sys
Z = sys.argv[1]; os.makedirs(Z, exist_ok=True); D = "/content/dv"; B = "/content/bakildi"; os.makedirs(B, exist_ok=True); T = "/tmp/hd"
K = sys.argv[2:] or [os.path.basename(y)[:-4] for y in sorted(glob.glob(D + "/*.mp4"), key=os.path.getmtime) if not y.count("_sv") and not os.path.exists(f"{B}/{os.path.basename(y)[:-4]}")]
subprocess.run(["rm", "-rf", T]); os.makedirs(T); n0 = len(glob.glob(Z + "/HAM_*.jpg"))
for i, k in enumerate(K):
    for j, t in enumerate((0, 1.25, 2.5, 3.75, 4.95)): subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", str(t), "-i", f"{D}/{k}.mp4", "-frames:v", "1", "-vf", f"scale=640:360,drawtext=text='{k} {t}':fontsize=26:fontcolor=yellow:box=1:boxcolor=black:x=4:y=4", "-q:v", "2", f"{T}/{i // 4:02d}_{i % 4}_{j}.jpg"])
    open(f"{B}/{k}", "w").close()
for n in range((len(K) + 3) // 4): subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-framerate", "1", "-pattern_type", "glob", "-i", f"{T}/{n:02d}_*.jpg", "-vf", "tile=5x4", "-frames:v", "1", "-q:v", "2", f"{Z}/HAM_{n0 + n + 1:02d}.jpg"])
print("SAYFA", (len(K) + 3) // 4, "klip", len(K), *K)
