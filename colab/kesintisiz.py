"""Kesintisiz birleştirme: zincir kliplerin başındaki ve sonundaki DURAN kısmı atar, ek yerini 4 karelik erimeyle saklar. python3 colab/kesintisiz.py CIKTI.mp4 KLIP.mp4[:bas-son] …   (bas-son elle verilirse saniye; başına ~ konan klip, öncekine hızlı kamera savrulmasıyla bağlanır)"""
import cv2, numpy as np, subprocess, sys
C, G = sys.argv[1], sys.argv[2:]; FPS, E = 24, 4; P = []; SAV = [g[0] == '~' for g in G]; G = [g.lstrip('~') for g in G]
for g in G:
    y, _, a = g.partition(":"); v = cv2.VideoCapture(y); n = int(v.get(7)); K = []
    while True:
        r, f = v.read()
        if not r: break
        K.append(cv2.GaussianBlur(cv2.cvtColor(cv2.resize(f, (240, 136), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY), (5, 5), 0).astype(np.float32))
    n = len(K); son = np.array([np.abs(k - K[-1]).mean() for k in K]); bas = np.array([np.abs(k - K[0]).mean() for k in K]); e = 0.22 * np.median(np.sort(son)[-n // 3:]); e = max(e, 3.5)
    i = 0 if g == G[0] else max(0, int(np.argmax(bas > 3.5)) - 1); j = int(np.max(np.where(son > e)[0], initial=n - 2)) + 2 if g != G[-1] else n
    if a: b, s = a.split("-"); i, j = int(float(b) * FPS), int(float(s) * FPS)
    j = min(j, n); P.append((y, i, j)); print(f"{y.split('/')[-1]}: {n} kare → {i / FPS:.2f}-{j / FPS:.2f} sn ({(j - i) / FPS:.2f})", flush=True)
F, V, A = "", "[v0]", "[a0]"; t = 0
for k, (y, i, j) in enumerate(P): F += f"[{k}:v]trim=start_frame={i}:end_frame={j},setpts=PTS-STARTPTS,fps={FPS},format=yuv420p,settb=AVTB[v{k}];[{k}:a]atrim={i / FPS}:{j / FPS},asetpts=PTS-STARTPTS[a{k}];"
t = (P[0][2] - P[0][1]) / FPS
for k in range(1, len(P)): d = (8 if SAV[k] else E) / FPS; F += f"{V}[v{k}]xfade=transition={'hblur' if SAV[k] else 'fade'}:duration={d}:offset={t - d}[x{k}];{A}[a{k}]acrossfade=d={d}[y{k}];"; V, A = f"[x{k}]", f"[y{k}]"; t += (P[k][2] - P[k][1]) / FPS - d
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y"] + sum([["-i", p[0]] for p in P], []) + ["-filter_complex", F.rstrip(";"), "-map", V, "-map", A, "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", C], check=True); print("TAMAM", C, round(t, 2), "sn")
