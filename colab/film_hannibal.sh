#!/bin/bash
# Hannibal montajı (Colab işlemcisi): bash colab/film_hannibal.sh [SURUM]   müzik: /content/muzik/m1..m5.wav gelince birleşir
cd "$(dirname "$0")/.."; V=${1:-v1}; export FILM=hannibal KLIP_DIR=/content/hdv GECICI=/content/kh PARALEL=2 MARKA=1; X=/content/hannibal_$V.mp4; F=/content/drive/MyDrive/FILMLER/7_HANNIBAL/5_FILM
I=/content/his; S=/content/drive/MyDrive/ai_video_motoru/isler/hannibal_cannae; mkdir -p $I/harita $GECICI $F; cp -n $S/ANLATIM.mp3 $S/anlatim_sure.json $I/; export IS_DIR=$I
for h in akdeniz italya_sefer; do cp -n $KLIP_DIR/hr_${h}_1.mp4 $I/harita/$h.mp4; done
python3 -c "import cairo" 2>/dev/null || { apt-get -qq install -y libcairo2-dev pkg-config >/dev/null 2>&1; pip -q install pycairo; }
( until [ -s /content/muzik/m5.wav ]; do sleep 5; done; sleep 3; rm -f $GECICI/muzik.wav; python3 colab/muzik_film.py birlestir ) & 
python3 colab/on_kurgu.py $X || exit 1
python3 -c "import sys;sys.path.insert(0,'ai_motor');import marka;print('marka', marka.markala_film('$X',24))"; echo "marka $(date +%T)"
cp $X $F/.gecici && mv $F/.gecici $F/HANNIBAL_CANNAE_$V.mp4; echo "FILM_HAZIR $(date +%T)"
ffprobe -v error -show_entries format=duration,size:stream=codec_name,width,height,r_frame_rate -of csv $X
ffmpeg -nostdin -i $X -af ebur128=peak=true,silencedetect=-50dB:1.2 -vf blackdetect=d=0.3,scale=480:-2,freezedetect=n=0.0008:d=1.5 -f null - 2>&1 | grep -E "I:|Peak:|silence_|black_start|freeze_start" | tail -14; echo "OLCUM_BITTI $(date +%T)"
