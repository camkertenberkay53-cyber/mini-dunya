#!/bin/bash
# Nano Banana karelerini Drive kökünden iş klasörüne koyar (dosya adındaki son 8 hane → sahne no), kontrol sayfası çıkarır.
M=/content/drive/MyDrive; K=$M/BILGI_TOPU/motor/isler/ankara_1402/drone; I=$M/BILGI_TOPU/motor/cikti/prova/izle
F="scale=1920:1088:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1088,eq=saturation=0.9:contrast=0.97"
# gece ve fil çiftlerinde önce devam çekimi, sonra ana kare indirildi: zamana göre sırala
set -- $(find $M -maxdepth 1 \( -name '*5352ff75.jpg' -o -name '*f5ba4632.jpg' \) -printf '%T@ %f\n' | sort -n | sed 's/.*_//;s/.jpg//'); G1=$1; G2=$2
set -- $(find $M -maxdepth 1 \( -name '*6e14f17f.jpg' -o -name '*6f6d144c.jpg' \) -printf '%T@ %f\n' | sort -n | sed 's/.*_//;s/.jpg//'); L1=$1; L2=$2
rm -rf /tmp/nbk; mkdir -p /tmp/nbk
for e in 17:c4990334 18:efde7c69 19:901d03e4 20:b218ead8 21:77dff496 22:$L2 23:187fd228 24:$G2 25:fb5c0cb9 26:f7740670 27:28f3dc3d 28:cef0d2cf 29:11b4e9d8 30:e61af373 31:c5f30df2 32:c4e95ed8 33:$G1 34:$L1 35:5b57b917 36:a49c46c1 37:2c6eb35e 38:59c015ee 39:11f56092 40:602cddc3 41:737076b2 42:8de03816 43:a92a4990; do
  n=${e%%:*}; h=${e##*:}; s=$(find $M -maxdepth 1 -name "*$h.jpg"); [ -f "$s" ] || { echo "YOK nb$n $h"; continue; }
  ffmpeg -nostdin -v error -y -i "$s" -vf "$F" -q:v 1 $K/nb${n}_0.jpg && ffmpeg -nostdin -v error -y -i $K/nb${n}_0.jpg -vf "scale=640:-2,drawtext=text=nb$n:fontsize=44:fontcolor=yellow:box=1:boxcolor=black:x=8:y=8" -q:v 3 /tmp/nbk/$n.jpg
done
ls /tmp/nbk | wc -l
ffmpeg -nostdin -v error -y -framerate 1 -pattern_type glob -i '/tmp/nbk/*.jpg' -vf "tile=4x4" -q:v 3 $I/NBKARE_%d.jpg; echo KARE_TAMAM
