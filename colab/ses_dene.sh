#!/bin/bash
# Savaşın başladığı 28 saniye: gerçek klipler + harita + anlatım + sahne sesleri (müziksiz) → BILGI_TOPU/2_ANKARA_1402/7_KONTROL
cd /content/bt2; A=/content/drive/MyDrive/BILGI_TOPU/motor; I=$A/cikti/prova/izle; H=$A/isler/ankara_1402; Z=/content/drive/MyDrive/BILGI_TOPU/2_ANKARA_1402/7_KONTROL; T=/tmp/sd; mkdir -p $T $Z
B=334; python3 ai_motor/ses_katman.py ai_motor/kutuphane/duzenler/ankara_ses.json $H/anlatim_sure.json $T/y.wav $B 362 || exit 1
f="scale=1280:720,fps=24,setsar=1,format=yuv420p"
nice ffmpeg -nostdin -v error -y -t 4 -i $I/drone_nb41_0.mp4 -t 4.4 -i $I/drone_kv06_0.mp4 -t 8 -i $H/harita/ilk_hamle.mp4 -t 5 -i $I/drone_v28_0.mp4 -t 5 -i $I/drone_v05_0.mp4 -t 4 -i $I/drone_nb01_0.mp4 -ss $(python3 -c "print($B-1.5)") -t 28 -i $I/ANKARA_SES2.mp3 -i $T/y.wav \
 -filter_complex "[0:v]$f[a];[1:v]$f[b];[2:v]$f[c];[3:v]$f[d];[4:v]$f[e];[5:v]$f[g];[a][b][c][d][e][g]concat=n=6:v=1[v];[6:a]aresample=48000,pan=stereo|c0=c0|c1=c0,volume=1.6,asplit[n1][n2];[7:a]volume=11dB[y];[y][n1]sidechaincompress=threshold=0.03:ratio=2.5:attack=60:release=500[yk];[yk][n2]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[s]" \
 -map "[v]" -map "[s]" -t 28 -c:v libx264 -preset veryfast -crf 21 -c:a aac -b:a 192k -movflags +faststart $Z/ANKARA_SES_DENEMESI_2.mp4 && ffprobe -v error -show_entries stream=codec_type,duration -of csv=p=0 $Z/ANKARA_SES_DENEMESI_2.mp4
python3 - <<'P'
import subprocess, numpy as np
for ad, f in (("yatak", "/tmp/sd/y.wav"), ("tam", "/content/drive/MyDrive/BILGI_TOPU/2_ANKARA_1402/7_KONTROL/ANKARA_SES_DENEMESI_2.mp4")):
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-af", "highpass=f=250", "-ac", "1", "-ar", "8000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32); print(ad, [round(20 * np.log10(np.sqrt((x[i * 8000:(i + 2) * 8000] ** 2).mean()) + 1e-9)) for i in range(0, 28, 2)])
P
sleep 6; python3 -c "import os;print(os.getxattr('$Z/ANKARA_SES_DENEMESI_2.mp4','user.drive.id').decode())"
