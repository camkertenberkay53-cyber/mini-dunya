#!/bin/bash
# "İlk hamle" haritasını yeni kareyle baştan yapar: kare Drive'a gelince klibi sıranın başına koyar, biter bitmez devam çekimini ve haritayı üretir. Arka planda çalışır.
cd /content/bt2; M=/content/drive/MyDrive; A=$M/BILGI_TOPU/motor; K=$A/isler/ankara_1402/drone; I=$A/cikti/prova/izle; R=$M/BILGI_TOPU/2_ANKARA_1402/4_GORSELLER/Flow_resimleri
one(){ grep -qx "$1" /content/secim.txt || { (head -1 /content/secim.txt; echo "$1"; tail -n +2 /content/secim.txt) > /content/sg.txt && mv /content/sg.txt /content/secim.txt && cp /content/secim.txt $K/secim_yedek.txt; echo "SIRADA $1 $(date +%T)"; }; }
if [ ! -s $K/g5_0.jpg ]; then
  while :; do f=$(ls -t $M/Armies_facing_across*empty*.* $R/Armies_facing_across*empty*.* 2>/dev/null | head -1); [ -n "$f" ] && [ $(( $(date +%s) - $(stat -c %Y "$f") )) -ge 0 ] && [ "$(stat -c %s "$f")" -gt 100000 ] && break; sleep 10; done; sleep 5
  ffmpeg -nostdin -v error -y -i "$f" -vf "scale=1920:1088:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1088,eq=saturation=0.93:contrast=0.98" -q:v 1 $K/g5_0.jpg && echo "KARE GELDI $(date +%T)"; fi
one g5_0; while [ ! -s $I/drone_g5_0.mp4 ]; do sleep 20; done; sleep 15; bash colab/devam_ekle.sh g5; while [ ! -s $I/drone_g5u_0.mp4 ]; do sleep 20; done; sleep 15; bash colab/harita_uret.sh video ilk_hamle; echo "HARITA YENILENDI $(date +%T)"
