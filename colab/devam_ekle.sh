#!/bin/bash
# Biten sahnelerin son karesinden devam çekimini sıraya ekler: bash colab/devam_ekle.sh g1 g2 F01 …
M=/content/drive/MyDrive/BILGI_TOPU/motor; K=$M/isler/ankara_1402/drone; I=$M/cikti/prova/izle; y=""
for n in "$@"; do [ -s $I/drone_${n}_0.mp4 ] || { echo "HENÜZ YOK $n"; continue; }; [ -s $I/drone_${n}u_0.mp4 ] && continue; grep -q "^${n}u_0$" /content/secim.txt && continue
  ffmpeg -nostdin -v error -y -sseof -0.12 -i $I/drone_${n}_0.mp4 -update 1 -q:v 1 $K/${n}u_0.jpg && y="$y ${n}u_0"; done
[ -n "$y" ] && { (head -1 /content/secim.txt; printf '%s\n' $y; tail -n +2 /content/secim.txt) > /content/sy.txt && mv /content/sy.txt /content/secim.txt; cp /content/secim.txt $K/secim_yedek.txt; }; echo "EKLENDİ:$y · sıra $(wc -l < /content/secim.txt)"
