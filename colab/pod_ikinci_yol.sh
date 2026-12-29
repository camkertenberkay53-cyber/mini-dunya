#!/bin/bash
# Bu kartın kliplerini İKİNCİ bir yere de (filmi kuran karta) yollar; hepsi gitmeden kart silinmez. bash pod_ikinci_yol.sh KOD
cd /content; touch BEKLE; export SIL=0; nohup bash bt2/colab/pod_yolla3.sh $1 yollandi3 - '/content/short/*_1.mp4' > yolla3.log 2>&1 &
until [ -e SILINEBILIR ] && ! pgrep -f sefer_harita.py > /dev/null && [ "$(ls short/*_1.mp4 | wc -l)" -le "$(ls yollandi3 2>/dev/null | wc -l)" ]; do sleep 8; done; rm -f BEKLE; echo "HEPSI GITTI $(date +%T)"
