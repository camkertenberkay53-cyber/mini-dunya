#!/bin/bash
# Bilgisayar kapalıyken: müziği alır (film_hannibal.sh onu bekler), kapakları ve Shorts'ları üretir, hepsini Drive'a koyar. bash colab/hannibal_gece.sh KOD
cd "$(dirname "$0")/.."; K=$1; D=/content/drive/MyDrive/BILGI_TOPU/7_HANNIBAL; mkdir -p /content/ma /content/muzik /content/hkk $D/6_KAPAK
( tar xf $D/hkare.tar -C /content/hkk; tar xf $D/hk20.tar -C /content/hkk; find /content/hkk -mindepth 2 -name '*.jpg' -exec mv -t /content/hkk {} +; python3 colab/kapak_hannibal.py /content/hkk /content/hkapak && cp /content/hkapak/*.jpg $D/6_KAPAK/ && cp /content/hkapak/hepsi.jpg /content/hs/kapak.jpg; echo "KAPAK_BITTI $(date +%T)" )
cd /content/ma; while [ ! -s m5.flac ]; do for i in $(seq 0 24); do timeout 90 runpodctl receive $K-$i > /content/ma.log 2>&1; [ -s muzik.tar ] && tar xf muzik.tar 2>/dev/null; [ -s m5.flac ] && break; rm -f muzik.tar; done; sleep 5; done
for n in 1 2 3 4 5; do ffmpeg -nostdin -v error -y -i m$n.flac /content/ma/m$n.wav; done; mv m1.wav m2.wav m3.wav m4.wav /content/muzik/; mv m5.wav /content/muzik/; cp muzik.tar $D/muzik.tar; echo "MUZIK_GELDI $(date +%T)"
cd /content/bt3; until grep -q "OLCUM_BITTI" /content/film.log; do sleep 10; done
ffmpeg -nostdin -v error -y -i /content/hannibal_v1.mp4 -vf "fps=1/5,scale=480:-2,tile=8x13" -frames:v 1 /content/hs/film.jpg; cp /content/hs/film.jpg /content/film.log $D/5_FILM/
bash colab/short_hannibal_uc.sh; echo "HEPSI_BITTI $(date +%T)"; touch /content/BITTI
