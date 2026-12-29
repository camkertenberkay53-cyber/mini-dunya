#!/bin/bash
# Film bitince: kapak, İngilizce ses + altyazılar, yayın paketi. bash colab/hannibal_son.sh
cd /content/bt3; D=/content/drive/MyDrive/BILGI_TOPU/7_HANNIBAL; rm -f /content/BITTI
python3 colab/kapak_hannibal.py /content/hkk /content/hkapak && cp /content/hkapak/*.jpg $D/6_KAPAK/ && cp /content/hkapak/hepsi.jpg $D/6_KAPAK/HANNIBAL_KAPAKLAR.jpg
python3 colab/hannibal_yayin.py $D/YAYIN_PAKETI.txt && echo PAKET_TAMAM
until grep -q "HEPSI_BITTI" /content/gece.log; do sleep 10; done; rm -f /content/BITTI
IS_DIR=/content/drive/MyDrive/BILGI_TOPU/motor/isler/hannibal_cannae python3 colab/dublaj_film.py hannibal /content/hannibal_v1.mp4 $D/7_INGILIZCE 2>&1 | tail -25; ls -la $D/7_INGILIZCE $D/8_SHORTS $D/5_FILM
cp /content/gece.log $D/gece.log; echo "SON_BITTI $(date +%T)"; sleep 5; touch /content/BITTI
