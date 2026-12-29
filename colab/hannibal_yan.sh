#!/bin/bash
# Yavaş makine: film hızlı makinede kurulurken Shorts + İngilizce ses. bash colab/hannibal_yan.sh
cd "$(dirname "$0")/.."; D=/content/drive/MyDrive/BILGI_TOPU/7_HANNIBAL; mkdir -p /content/kh /content/hs; export FILM=hannibal KLIP_DIR=/content/hdv IS_DIR=/content/his GECICI=/content/kh
mkdir -p /content/his; cp /content/drive/MyDrive/BILGI_TOPU/motor/isler/hannibal_cannae/{ANLATIM.mp3,anlatim_sure.json} /content/his/; python3 colab/muzik_film.py birlestir
unset IS_DIR; bash colab/short_hannibal_uc.sh; cp /content/hs/shorts.jpg $D/v2/; echo "SHORTS_TAMAM $(date +%T)"
until [ -s $D/5_FILM/HANNIBAL_CANNAE_v2.mp4 ]; do sleep 20; done; cp $D/5_FILM/HANNIBAL_CANNAE_v2.mp4 /content/hannibal_v2.mp4
IS_DIR=/content/drive/MyDrive/BILGI_TOPU/motor/isler/hannibal_cannae python3 colab/dublaj_film.py hannibal /content/hannibal_v2.mp4 $D/7_INGILIZCE 2>&1 | tail -25; ls -la $D/7_INGILIZCE $D/8_SHORTS $D/5_FILM; echo "SON_BITTI $(date +%T)"
