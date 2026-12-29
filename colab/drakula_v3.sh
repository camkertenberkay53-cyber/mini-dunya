#!/bin/bash
# Drakula v3: v2'de yalnız "Abone ol" sahnesini (sisli_ova) yeni yazıyla yeniden kurar; gerisi yeniden kodlanmaz (dilimler /content/ku). bash colab/drakula_v3.sh KLIP_KLASORU
cd "$(dirname "$0")/.."; D=/content/drive/MyDrive/BILGI_TOPU/5_DRAKULA_1462; export FILM=drakula GECICI=/content/k2v3 KLIP_DIR=$1; rm -rf $GECICI; mkdir -p $GECICI
python3 - <<'P'
import sys, os, subprocess, json; sys.path.insert(0, "ai_motor"); import kurgu2 as K, marka
L, top, _, _ = K.zamanla(); i = next(i for i, o in enumerate(L) if o["ad"] == "sisli_ova"); o = L[i]; print(o); assert o["yol"], "klip yok"
p = K.parca(i, o, False, False); a = round(o["bas"] * 24); n = o["kare"]; d = 480; ilk, son = a // d, (a + n - 1) // d; print("kare", a, n, "dilim", ilk, son)
json.dump(dict(p=p, a=a, n=n, ilk=ilk, son=son), open("/content/v3.json", "w"))
P
python3 - <<'P'
import json, os, subprocess, sys; sys.path.insert(0, "ai_motor"); import numpy as np, marka
J = json.load(open("/content/v3.json")); W, H, d = 1920, 1080, 480; q = "/content/v3p.mp4"
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", J["p"], "-loop", "1", "-i", marka.LOGO, "-filter_complex", marka.logo_suzgec("0:v", "1:v", "v", H), "-map", "[v]", "-frames:v", str(J["n"]), "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-pix_fmt", "yuv420p", q], check=True)
oku = lambda y: subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", y, "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"], stdout=subprocess.PIPE); B = W * H * 3 // 2
yeni = oku(q); F = sorted(f for f in os.listdir("/content/ku") if f[:3].isdigit() and f.endswith(".mp4") and len(f) == 7)
for k in range(J["ilk"], J["son"] + 1):
    e = oku(f"/content/ku/{k:03d}.mp4"); c = f"/content/ku/yeni_{k:03d}.mp4"; f = k * d; r = 0
    y = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p", "-video_track_timescale", "24000", c], stdin=subprocess.PIPE)
    while True:
        h = e.stdout.read(B)
        if len(h) < B: break
        if J["a"] <= f < J["a"] + J["n"]: h = yeni.stdout.read(B); r += 1; assert len(h) == B
        y.stdin.write(h); f += 1
    y.stdin.close(); y.wait(); print("dilim", k, "değişen kare", r, "toplam", f - k * d, flush=True); F[k] = f"yeni_{k:03d}.mp4"
open("/content/ku/l3.txt", "w").write("".join(f"file '{x}'\n" for x in F))
P
ffmpeg -nostdin -v error -y -f concat -safe 0 -i /content/ku/l3.txt -i /content/dv2/v1.mp4 -map 0:v -map 1:a -c copy -movflags +faststart /content/dv2/v3.mp4
for v in v2 v3; do ffprobe -v error -select_streams v -show_entries stream=nb_frames,duration -of csv=p=0 /content/dv2/$v.mp4; done
A=$(python3 -c "import json;j=json.load(open('/content/v3.json'));print((j['a']+j['n']/2)/24)"); echo "sahne $A"; for v in v2 v3; do for t in -3 0 3; do ffmpeg -nostdin -v error -y -ss $(python3 -c "print($A+$t)") -i /content/dv2/$v.mp4 -frames:v 1 -vf scale=960:-2 /content/x_$v$t.jpg; done; done
ffmpeg -nostdin -v error -y -i /content/x_v2-3.jpg -i /content/x_v20.jpg -i /content/x_v23.jpg -i /content/x_v3-3.jpg -i /content/x_v30.jpg -i /content/x_v33.jpg -filter_complex "[0][1][2]hstack=3[a];[3][4][5]hstack=3[b];[a][b]vstack" /content/s1.jpg
cp /content/dv2/v3.mp4 "$D/5_FILM/DRAKULA_1462_v3.mp4"; ls -l "$D/5_FILM"; echo V3_BITTI
