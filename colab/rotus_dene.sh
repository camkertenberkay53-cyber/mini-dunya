#!/bin/bash
# 25 karelik kısa klip çizer, üç ayrı rötuş gücünü yan yana koyar.
cd /content/md2; P=${1:-ankara_karsilasma}; I=/content/drive/MyDrive/ai_video_motoru/cikti/prova/izle; D=/content/rd; rm -rf $D; mkdir -p $D
L=$(seq -s, 60 84); /content/b3/bin/python -W ignore ai_motor/ordu3b.py ai_motor/kutuphane/duzenler/$P.json $D/k --kare $L --boy 1280x720 --ornek 40 --gpu 2>&1 | grep -E 'GOK|Error|TAMAM'
ffmpeg -nostdin -v error -y -framerate 24 -start_number 60 -i $D/k/k%04d.png -c:v libx264 -crf 8 -pix_fmt yuv420p $D/ham.mp4
IS="Aerial helicopter shot from a live-action historical epic film, 1402, Anatolian steppe. Thousands of Ottoman foot soldiers in dark red caftans with white felt caps, pointed steel helmets, round shields and tall spears stand in dense ranks in the foreground. Across the dry golden grassland a huge mass of Timurid cavalry charges toward them, horses galloping, clouds of dust backlit by low sun. Scattered trees along a stream, rugged mountains, dramatic real clouds. Shot on 35mm film, natural light, real people, real horses, real dust, fine detail, photorealistic, sharp."
for g in ${2:-0.20 0.32 0.45}; do python3 ai_motor/rotus_uret.py $D/ham.mp4 $D/r_$g.mp4 "$IS" $g 1280 720 25 0 2>&1 | tail -2 | cut -c1-600; done
mkdir -p $D/s; ffmpeg -nostdin -v error -y -ss 0.5 -i $D/ham.mp4 -frames:v 1 $D/s/a.png; for g in ${2:-0.20 0.32 0.45}; do ffmpeg -nostdin -v error -y -ss 0.5 -i $D/r_$g.mp4 -frames:v 1 $D/s/b_$g.png; done
ffmpeg -nostdin -v error -y -pattern_type glob -i "$D/s/*.png" -vf 'tile=2x2' -frames:v 1 -q:v 2 $I/rotus.jpg; echo RD_BITTI
