#!/bin/bash
# v2 filminden sonra: kontrol sayfaları, yayın paketi, Shorts, İngilizce ses. bash colab/hannibal_v2_son.sh
cd "$(dirname "$0")/.."; D=/content/drive/MyDrive/BILGI_TOPU/7_HANNIBAL; until grep -q OLCUM_BITTI /content/film.log; do sleep 10; done; cp /content/film.log $D/v2/
rm -rf /content/on; mkdir /content/on; for f in $(ls /content/kh/[0-9]*.mp4 | grep -v '\.g\.'); do ffmpeg -nostdin -v error -y -sseof -1.4 -i $f -frames:v 1 -vf scale=560:-2 /content/on/$(basename $f .mp4).jpg; done; cd /content/on; ls *.jpg | sort | awk '{printf "file %s\n", $1}' > l.txt; ffmpeg -nostdin -v error -y -f concat -safe 0 -i l.txt -vf tile=5x5 -q:v 3 $D/v2/son%d.jpg; cd /content/bt3
python3 colab/hannibal_yayin.py $D/YAYIN_PAKETI.txt; echo "SAYFALAR $(date +%T)"; [ -n "$YALNIZ_FILM" ] && exit; bash colab/short_hannibal_uc.sh; cp /content/hs/shorts.jpg $D/v2/
IS_DIR=/content/drive/MyDrive/BILGI_TOPU/motor/isler/hannibal_cannae python3 colab/dublaj_film.py hannibal /content/hannibal_v2.mp4 $D/7_INGILIZCE 2>&1 | tail -25; ls -la $D/7_INGILIZCE $D/8_SHORTS $D/5_FILM; echo "SON_BITTI $(date +%T)"
