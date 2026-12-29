#!/bin/bash
# Kurgu bitince: HS mührü + kapanış kartı → ölçüm → Drive. bash colab/film_drakula.sh [SURUM]     (on_kurgu.py çıktısı /content/drakula_v1.mp4)
V=${1:-v1}; F=/content/drive/MyDrive/BILGI_TOPU/5_DRAKULA_1462/5_FILM; X=/content/drakula_$V.mp4; mkdir -p $F; export MARKA=1
until grep -q "KURGU_TAMAM $X" /content/kur.log; do sleep 5; done; echo "kurgu hazir $(date +%T)"
python3 -c "import sys;sys.path.insert(0,'ai_motor');import marka;print('marka', marka.markala_film('$X',24))"; echo "marka $(date +%T)"
cp $X $F/.gecici && mv $F/.gecici $F/DRAKULA_1462_$V.mp4; echo "FILM_HAZIR $(date +%T)"
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate -of csv $X
ffmpeg -nostdin -i $X -af ebur128=peak=true,silencedetect=-50dB:1.2 -vf blackdetect=d=0.3,scale=480:-2,freezedetect=n=0.0008:d=1.5 -f null - 2>&1 | grep -E "I:|Peak:|silence_|black_start|freeze_start" | tail -14; echo "OLCUM_BITTI $(date +%T)"
