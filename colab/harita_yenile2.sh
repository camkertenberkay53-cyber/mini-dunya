#!/bin/bash
# Bir savaş haritasını yeni Flow karesiyle yeniler: bash colab/harita_yenile2.sh KLIP HARITA "Kare_adi_basi"  (kare Drive köküne gelince başlar)
G=$1; H=$2; Y=$3; cd /content/bt2; M=/content/drive/MyDrive; A=$M/BILGI_TOPU/motor; K=$A/isler/ankara_1402/drone; I=$A/cikti/prova/izle; R=$M/BILGI_TOPU/2_ANKARA_1402/4_GORSELLER/Flow_resimleri
one(){ grep -qx "$1" /content/secim.txt || { (head -1 /content/secim.txt; echo "$1"; tail -n +2 /content/secim.txt) > /content/sg_$G.txt && mv /content/sg_$G.txt /content/secim.txt && cp /content/secim.txt $K/secim_yedek.txt; echo "SIRADA $1 $(date +%T)"; }; }
if [ ! -s $K/${G}_0.jpg ]; then
  while :; do f=$(ls -t $M/${Y}*.* $R/${Y}*.* 2>/dev/null | head -1); [ -n "$f" ] && [ $(( $(date +%s) - $(stat -c %Y "$f") )) -ge 0 ] && [ "$(stat -c %s "$f")" -gt 100000 ] && break; sleep 10; done; sleep 5
  ffmpeg -nostdin -v error -y -i "$f" -vf "scale=1920:1088:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1088,eq=saturation=0.93:contrast=0.98" -q:v 1 $K/${G}_0.jpg && echo "KARE GELDI $(date +%T)"; fi
one ${G}_0; while [ ! -s $I/drone_${G}_0.mp4 ]; do sleep 20; done; sleep 15; bash colab/devam_ekle.sh $G; while [ ! -s $I/drone_${G}u_0.mp4 ]; do sleep 20; done; sleep 15; bash colab/harita_uret.sh video $H; echo "HARITA YENILENDI $(date +%T)"
