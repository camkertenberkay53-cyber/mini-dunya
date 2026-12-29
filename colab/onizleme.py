"""Temiz klipleri savaş sırasıyla kısa önizlemeye birleştirir (sessiz, 1080p 24 fps, yumuşak geçiş). onizleme.py CIKTI ad[:hız] ..."""
import os, subprocess, sys
I = "/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle"; G = .5; L = []
for a in sys.argv[2:]:
    ad, _, h = a.partition(":"); y = f"{I}/{ad}.mp4"
    if not os.path.exists(y): y = f"{I}/drone_{ad}.mp4"
    if not os.path.exists(y): print("yok", ad); continue
    s = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", y], capture_output=True, text=True).stdout); L.append((y, float(h or 1), s / float(h or 1)))
K = []; f = ""; t = 0
for i, (y, h, s) in enumerate(L): K += ["-i", y]; f += f"[{i}]setpts=(PTS-STARTPTS)/{h},fps=24,scale=1920:1080,format=yuv420p,settb=AVTB[v{i}];"
o = "v0"; t = L[0][2]
for i in range(1, len(L)): f += f"[{o}][v{i}]xfade=duration={G}:offset={t - G:.3f}[x{i}];"; o = f"x{i}"; t += L[i][2] - G
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *K, "-filter_complex", f + f"[{o}]null[o]", "-map", "[o]", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-movflags", "+faststart", f"{I}/{sys.argv[1]}.mp4"], check=True); print("ONIZLEME_TAMAM", len(L), "klip", round(t, 1), "sn")
