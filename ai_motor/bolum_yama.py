"""Bitmiş bir kurgu bölümünü (bol_NN.mp4) aynı süreyle, klibin yalnız iyi kısmını kullanarak yeniden çizer (film baştan kurulmaz).
Birleştirmeden ÖNCE çalıştırılırsa film kendiliğinden yenisini alır. İsim kartlı bölümde kullanma.
Kullanım: python bolum_yama.py KURGU_KLASORU NN KLIP_1080p.mp4 BAS SON"""
import os, shutil, subprocess, sys, tempfile
import film_kurgu as fk
K, nn, kay, a, b = sys.argv[1], int(sys.argv[2]), sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
hedef = os.path.join(K, f"bol_{nn:02d}.mp4"); sn = fk.sure_olc(hedef); d = tempfile.mkdtemp(); tam = 81 / 16; k = tam / (b - a)
fk.kos(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", kay, "-an", "-c:v", "libx264", "-crf", "10", d + "/1.mp4"])
subprocess.run([sys.executable, os.path.join(fk.BURASI, "rife_ara.py"), d + "/1.mp4", d + "/2.mp4", f"{16 * k:.4f}"], check=True)
fk.kos(["ffmpeg", "-v", "error", "-y", "-i", d + "/2.mp4", "-vf", f"setpts={k:.5f}*PTS,fps=16", "-an", "-c:v", "libx264", "-crf", "10", d + "/3.mp4"])
fk.bolum_klip(d + "/3.mp4", "iyi", sn, d + "/son.mp4", nn == 0, False)
os.makedirs(os.path.join(K, "_eski"), exist_ok=True); shutil.copy(hedef, os.path.join(K, "_eski", os.path.basename(hedef)))
shutil.copy(d + "/son.mp4", hedef + ".yeni"); os.replace(hedef + ".yeni", hedef); print("YAMA_TAMAM", hedef, sn, fk.sure_olc(hedef))
