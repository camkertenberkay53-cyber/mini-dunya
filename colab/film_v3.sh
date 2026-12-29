#!/bin/bash
# Ankara v3: düzeltmeler + yeniden çekilen sahneler hazır olunca → savaş haritaları → film → HS mührü + kapanış kartı → ölçüm → Drive. bash colab/film_v3.sh
cd /content/bt2; I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; F=/content/drive/MyDrive/BILGI_TOPU/2_ANKARA_1402/5_FILM; export MARKA=1
if [ "$1" != yeniden ]; then                          # "yeniden": yalnız değişen parçalar (önce /content/k2 içinden silinir)
until grep -q DUZELT_BITTI /content/duzelt.log; do sleep 10; done; echo "duzeltme tamam $(date +%T)"
for a in F23v nb16v F22v kle7v kle5v kv06v; do until [ -s /content/dv/${a}_1.mp4 ]; do sleep 10; done; cp /content/dv/${a}_1.mp4 $I/drone_${a}_1.mp4; rm -f $I/${a}_1.mp4; done
python3 colab/nokta_temizle.py pus F23v_1 -.1 .30 .115 .03 .6; echo "ek sahneler yerinde $(date +%T)"
bash colab/harita_uret.sh video osmanli_duzeni timur_duzeni ilk_hamle ihanet 2>&1 | tail -5
rm -f /content/k2/[0-9]*.mp4 /content/k2/kart_*.mp4 /content/k2/zemin_*.mp4 /content/k2/ESKI_*          # müzik ve anlatım kalır, görüntü baştan
until [ -e /content/KUR ]; do sleep 5; done
fi
python3 ai_motor/kurgu2.py kur /content/film_v3.mp4 > /content/kur3.log 2>&1 && tail -1 /content/kur3.log || { tail -5 /content/kur3.log; echo KURGU_OLMADI; exit 1; }
python3 -c "import sys;sys.path.insert(0,'ai_motor');import marka;marka.markala_film('/content/film_v3.mp4',24)"
cp /content/film_v3.mp4 $F/.v3 && mv $F/.v3 $F/ANKARA_1402_v3.mp4
ffmpeg -nostdin -v error -y -i /content/film_v3.mp4 -c:v h264_nvenc -preset p7 -cq 23 -b:v 11M -maxrate 16M -bufsize 24M -c:a copy -movflags +faststart /content/hafif3.mp4 && cp /content/hafif3.mp4 $F/ANKARA_1402_v3_HAFIF_1080p.mp4
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate -of csv /content/film_v3.mp4; ffmpeg -nostdin -i /content/film_v3.mp4 -af ebur128=peak=true,silencedetect=-50dB:1.2 -vf blackdetect=d=0.3,freezedetect=n=0.0008:d=1.5 -f null - 2>&1 | grep -E "I:|Peak:|silence_|black_start|freeze_start" | tail -14; echo "FILM_V3_HAZIR $(date +%T)"
