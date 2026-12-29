#!/bin/bash
# Hannibal'ın üç Shorts'u: filmin klipleriyle dikey video, TR + EN ses, altyazılar. GPU kullanmaz. bash colab/short_hannibal_uc.sh [ad ...]
cd "$(dirname "$0")/.."; D=/content/drive/MyDrive/BILGI_TOPU/7_HANNIBAL; KL=/content/hdv; O=/content/hds; C=$D/8_SHORTS; mkdir -p $KL $O $C
[ -s /root/.gemini_anahtar ] || { echo ANAHTAR_YOK; exit 1; }
MZ=/content/kh/muzik.wav; [ -s $MZ ] || { echo MUZIK_YOK; exit 1; }
for a in ${@:-fil okuz tuzak}; do
  J=ai_motor/kutuphane/dublaj/short_hannibal_$a.json
  python3 - $J $KL "$D/klipler" <<'P' || { echo "EKSIK_KLIP $a"; continue; }
import json, os, shutil, sys
J, K, D = sys.argv[1:]; e = []
for s in json.load(open(J))["satir"]:
    for k in s["klip"]:
        y = f"{K}/{k['ad']}.mp4"
        if os.path.exists(y): continue
        q = next((x for x in (f"{K}/{k['ad']}_1.mp4", f"{D}/{k['ad']}_1.mp4", f"{D}/{k['ad']}.mp4") if os.path.exists(x)), None)
        shutil.copy(q, y) if q else e.append(k["ad"])
print("eksik:", e); sys.exit(bool(e))
P
  P=$O/HANNIBAL_SHORT_$a
  python3 colab/short_hikaye.py $J $KL $MZ $P 2>&1 | tail -6; [ -s $P.mp4 ] || { echo "OLMADI $a"; continue; }
  python3 colab/short_bitir.py $P.mp4 ${P}_SON.mp4 ai_motor/marka/son_kart_9x16_film.png && cp ${P}_SON.mp4 $C/HANNIBAL_SHORT_$a.mp4; for x in _EN_SES.m4a _tr.srt _en.srt; do cp $P$x $C/HANNIBAL_SHORT_$a$x; done
  ffmpeg -nostdin -v error -y -i ${P}_SON.mp4 -vf "fps=2/3,scale=150:-2,tile=12x2" -frames:v 1 /content/hds_$a.jpg; ffprobe -v error -show_entries format=duration,size -of csv=p=0 ${P}_SON.mp4
done
ffmpeg -nostdin -v error -y $(for a in fil okuz tuzak; do [ -s /content/hds_$a.jpg ] && echo "-i /content/hds_$a.jpg"; done) -filter_complex "vstack=inputs=$(ls /content/hds_*.jpg | wc -l)" -frames:v 1 /content/hs/shorts.jpg; ls -l $C; echo SHORTS_BITTI $(date +%T)
