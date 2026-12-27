#!/bin/bash
# Kartta kurulan film Colab'a gelince: Drive'a kopya + ölçüm + kontrol sayfaları + İngilizce ses. bash film_teslim.sh FILM.mp4 DRIVE_KLASORU KONU
F=$1; D=$2; K=$3; until [ -s $F ] && ffprobe -v error $F 2>/dev/null; do sleep 5; done; sleep 5
mkdir -p $D/5_FILM $D/6_INGILIZCE; cp $F $D/5_FILM/ && cmp $F $D/5_FILM/$(basename $F) && echo "DRIVE $(ls -la $F | awk '{print $5}')"
ffmpeg -nostdin -v error -y -skip_frame nokey -i $F -vf "fps=1/3,scale=300:-2,tile=5x7" -q:v 3 /content/f%d.jpg; ls /content/f?.jpg | tr '\n' ' '; echo SAYFALAR
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,bit_rate,duration -of csv=p=0 $F
ffmpeg -nostdin -i $F -af ebur128=peak=true -vf scale=480:-2,blackdetect=d=0.3,freezedetect=n=0.0008:d=1.5 -f null - 2>&1 | grep -E "I:|Peak:|black_start|freeze_start" | tail -9
cd /content/md3 && python3 colab/dublaj_film.py $K $F $D/6_INGILIZCE 2>&1 | tail -5; ls -la $D/6_INGILIZCE; echo TESLIM_TAMAM
