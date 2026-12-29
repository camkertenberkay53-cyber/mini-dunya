#!/bin/bash
# 33 karelik (16 fps) kısa klip çizer, ayrı rötuş güçlerini yan yana koyar. bash rotus_dene.sh PLAN "GUCLER" ORNEK
cd /content/bt2; P=${1:-ankara_karsilasma}; J=ai_motor/kutuphane/duzenler/$P.json; I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; D=/content/rd; rm -rf $D; mkdir -p $D/s
/content/b3/bin/python -W ignore ai_motor/ordu3b.py $J $D/k --kare $(seq -s, 24 56) --boy 1280x720 --ornek ${3:-32} --gpu 2>&1 | grep -E 'GOK|Error|TAMAM|line '
ffmpeg -nostdin -v error -y -framerate 16 -start_number 24 -i $D/k/k%04d.png -c:v libx264 -crf 8 -pix_fmt yuv420p $D/ham.mp4; IS=$(python3 -c "import json;print(json.load(open('$J'))['rotus'])")
ffmpeg -nostdin -v error -y -ss 1 -i $D/ham.mp4 -frames:v 1 $D/s/a.png
for g in ${2:-0.18 0.26 0.34}; do python3 ai_motor/rotus_uret.py $D/ham.mp4 $D/r_$g.mp4 "$IS" $g 1280 720 33 0 2>&1 | tail -2 | cut -c1-600; ffmpeg -nostdin -v error -y -ss 1 -i $D/r_$g.mp4 -frames:v 1 $D/s/b_$g.png; done
ffmpeg -nostdin -v error -y -pattern_type glob -i "$D/s/*.png" -vf 'tile=2x2' -frames:v 1 -q:v 2 $I/rotus_${4:-2}.jpg; echo RD_BITTI
