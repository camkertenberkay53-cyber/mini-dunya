"""Kısa örnek: seçilen drone klipleri + belgesel katmanı + anlatım + müzik. python ornek_ankara.py CIKTI kare:ses_id ..."""
import json, os, subprocess, sys
sys.path[:0] = ["ai_motor", "."]; import numpy as np, soundfile as sf
D = "/content/drive/MyDrive/BILGI_TOPU/motor"; I = f"{D}/cikti/prova/izle"; T = "/content/orn"; os.makedirs(T, exist_ok=True)
k = lambda *a: subprocess.run([str(x) for x in a], check=True); S = {s["id"]: s for s in json.load(open(f"{D}/isler/ankara_1402/anlatim_sure.json"))}; A, sr = sf.read("/content/anlatim.wav"); V, ses, t = [], [], 0.0
for q in sys.argv[2:]:
    kr, sid = q.split(":"); ad = kr.split("_")[0]; s = S[sid]; h, y, c = f"{T}/{kr}_30.mp4", f"{T}/{ad}_y.mp4", f"{T}/{ad}_c.mp4"
    k("python3", "ai_motor/rife_ara.py", f"/content/dv/{kr}_sv.mp4", h, 30)
    k("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", h, "-vf", "setpts=1.25*PTS,fps=24,scale=1920:1080:flags=lanczos,eq=saturation=0.97:contrast=1.04", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", y)
    k("python3", "ai_motor/belge_katman.py", "ai_motor/kutuphane/duzenler/ankara_katman.json", y, c); d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", c], capture_output=True, text=True).stdout)
    n_ = int(min(s["sure"], d - .3) * sr); a = A[int(s["bas"] * sr):int(s["bas"] * sr) + n_].copy(); f = int(.15 * sr)
    if s["sure"] > d - .3:                                  # cümle ortasında kesme: son belirgin duraklamada bitir
        w = int(.05 * sr); e = [np.sqrt((a[i:i + w] ** 2).mean()) < .006 for i in range(0, len(a) - w, w)]; u = [i for i in range(7, len(e)) if all(e[i - 6:i + 1])]
        if u: a = a[:(u[-1] - 3) * w]
    print("SES", sid, round(len(a) / sr, 2), "sn")
    a[-f:] *= np.linspace(1, 0, f); ses.append((t + .25, a)); t += d; V.append(c)
X = np.zeros(int(t * sr)); [X.__setitem__(slice(int(b * sr), int(b * sr) + len(a)), X[int(b * sr):int(b * sr) + len(a)] + a[:len(X) - int(b * sr)]) for b, a in ses]; sf.write(f"{T}/s.wav", X, sr); open(f"{T}/l.txt", "w").write("".join(f"file '{v}'\n" for v in V)); m = f"{D}/cikti/otlukbeli_savasi/fragman_muzik.wav"
k("ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", 0, "-i", f"{T}/l.txt", "-i", f"{T}/s.wav", "-ss", 4, "-i", m, "-filter_complex", f"[1]aresample=48000,volume=1.6[a];[2]aresample=48000,volume=0.16,afade=t=out:st={t-1.2:.2f}:d=1.2[b];[a][b]amix=2:duration=first:normalize=0,loudnorm=I=-15:TP=-1.5[s]", "-map", "0:v", "-map", "[s]", "-c:v", "libx264", "-crf", 17, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{t:.2f}", "-movflags", "+faststart", f"{I}/{sys.argv[1]}.mp4")
k("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{I}/{sys.argv[1]}.mp4", "-vf", "fps=0.65,scale=960:-2,tile=2x4", "-frames:v", 1, "-q:v", 2, f"{I}/{sys.argv[1]}.jpg"); print("ORNEK_TAMAM", round(t, 1), [(q, S[q.split(':')[1]]['sure']) for q in sys.argv[2:]])
