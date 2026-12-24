#!/bin/bash
# Tam sahne: 3B çizim → yapay zekâ rötuşu → bilgi kutuları. bash sahne_film_gece.sh PLAN GUC ORNEK
cd /content/md2; exec > /content/sahne.log 2>&1; P=$1; G=${2:-0.38}; OR=${3:-28}; J=ai_motor/kutuphane/duzenler/$P.json; D=/content/s_$P; I=/content/drive/MyDrive/ai_video_motoru/cikti/prova/izle; rm -rf $D; mkdir -p $D
time /content/b3/bin/python -W ignore ai_motor/ordu3b.py $J $D/k --boy 1280x720 --ornek $OR --gpu 2>&1 | grep -E 'GOK|Error|TAMAM|line '
ffmpeg -nostdin -v error -y -framerate 24 -i $D/k/k%04d.png -c:v libx264 -crf 8 -pix_fmt yuv420p $D/ham.mp4
IS=$(python3 -c "import json;print(json.load(open('$J'))['rotus'])"); python3 ai_motor/rotus_uret.py $D/ham.mp4 $D/r.mp4 "$IS" $G 1280 720 121 0 2>&1 | tail -4 | cut -c1-900
python3 ai_motor/bilgi_kutusu.py $J $D/r.mp4 $I/ANKARA_DENEME_2.mp4; ffmpeg -nostdin -v error -y -i $I/ANKARA_DENEME_2.mp4 -vf 'fps=1.2,scale=960:-2,tile=2x3' -frames:v 1 -q:v 2 $I/ank_d2.jpg; echo SAHNE_BITTI; date; sleep 5400
