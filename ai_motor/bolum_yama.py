"""Bitmiş bir kurgu bölümünü (bol_NN.mp4) aynı süreyle, klibin yalnız iyi kısmını kullanarak yeniden çizer (film baştan kurulmaz).
Birleştirmeden ÖNCE çalıştırılırsa film kendiliğinden yenisini alır. İsim kartlı bölümde kullanma.
Kullanım: python bolum_yama.py KURGU_KLASORU NN KLIP_1080p.mp4 BAS SON [BAS2 SON2 ...]"""
import os, shutil, subprocess, sys, tempfile
import film_kurgu as fk
K, nn, kay = sys.argv[1], int(sys.argv[2]), sys.argv[3]; ar = list(map(float, sys.argv[4:])); ar = list(zip(ar[::2], ar[1::2]))   # birden çok aralık: aralarında temiz kesme
hedef = os.path.join(K, f"bol_{nn:02d}.mp4"); sn = fk.sure_olc(hedef); d = tempfile.mkdtemp(); k = 81 / 16 / sum(b - a for a, b in ar); L = []
for n, (a, b) in enumerate(ar):
    fk.kos(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", kay, "-an", "-c:v", "libx264", "-crf", "10", f"{d}/a{n}.mp4"])
    subprocess.run([sys.executable, os.path.join(fk.BURASI, "rife_ara.py"), f"{d}/a{n}.mp4", f"{d}/b{n}.mp4", f"{30 * k * 1.3:.4f}"], check=True)
    fk.kos(["ffmpeg", "-v", "error", "-y", "-i", f"{d}/b{n}.mp4", "-vf", f"setpts={k:.5f}*PTS,fps=39", "-an", "-c:v", "libx264", "-crf", "10", f"{d}/c{n}.mp4"]); L.append(f"file '{d}/c{n}.mp4'\n")
open(d + "/l.txt", "w").write("".join(L)); fk.kos(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", d + "/l.txt", "-c", "copy", d + "/3.mp4"])
fk.bolum_klip(d + "/3.mp4", "iyi", sn, d + "/son.mp4", nn == 0, False)
os.makedirs(os.path.join(K, "_eski"), exist_ok=True); y = os.path.join(K, "_eski", os.path.basename(hedef)); os.path.exists(y) or shutil.copy(hedef, y)
shutil.copy(d + "/son.mp4", hedef + ".yeni"); os.replace(hedef + ".yeni", hedef); print("YAMA_TAMAM", hedef, sn, fk.sure_olc(hedef))
