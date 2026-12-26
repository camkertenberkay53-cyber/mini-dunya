#!/bin/bash
# Temiz biten kliplerin SON karesinden devam çekimi: kareyi çıkarır, sırayı kurar (kesintisiz sahne; Flow gerekmez).
M=/content/drive/MyDrive/ai_video_motoru; K=$M/isler/ankara_1402/drone; I=$M/cikti/prova/izle
L="29 09 41 31 34 04 20 43 11 18 17 38 42 07 26 12 40 25 08 14"
[ -f $I/drone_nb36_0.mp4 ] && [ ! -f $I/ESKI_nb36_0.mp4 ] && mv $I/drone_nb36_0.mp4 $I/ESKI_nb36_0.mp4
for n in $L; do [ -s $K/nb${n}u_0.jpg ] || ffmpeg -nostdin -v error -y -sseof -0.12 -i $I/drone_nb${n}_0.mp4 -update 1 -q:v 1 $K/nb${n}u_0.jpg; done
ls $K/nb*u_0.jpg | wc -l
cp /content/secim.txt /content/secim_once.txt
(echo nb36_0; for n in $L; do echo nb${n}u_0; done; for s in kv02_0 kv04_0 w01_0 z10_1 d04_0 s08_0 z11_1 kv03_0 w02_0 kle5_0 z04_0 s05_0 kle7_0; do echo $s; done) > /content/secim_y.txt && mv /content/secim_y.txt /content/secim.txt
cp /content/secim.txt $K/secim_yedek.txt; echo SIRA_TAMAM $(wc -l < /content/secim.txt)
