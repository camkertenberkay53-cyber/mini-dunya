#!/bin/bash
# Flow'dan inen Veo kliplerini (Drive kökü) film adlarıyla izle klasörüne koyar; asıllar yerinde kalır. Zırhlı süvarinin son karesinden devam çekimi kuyruğa girer.
M=/content/drive/MyDrive; I=$M/BILGI_TOPU/motor/cikti/prova/izle; K=$M/BILGI_TOPU/motor/isler/ankara_1402/drone
koy(){ f=$(ls -t $M/$2*1080p*.mp4 $M/BILGI_TOPU/2_ANKARA_1402/4_GORSELLER/Flow_videolari/$2*1080p*.mp4 2>/dev/null | head -1); [ -z "$f" ] && { echo "YOK $1"; return; }; [ -s $I/drone_$1.mp4 ] && { echo "VAR $1"; return; }
  ffmpeg -nostdin -v error -y -i "$f" -an -vf "scale=1920:1080:flags=lanczos,fps=24,setsar=1" -c:v libx264 -crf 14 -preset medium -pix_fmt yuv420p $I/g_$1.mp4 && mv $I/g_$1.mp4 $I/drone_$1.mp4
  ffmpeg -nostdin -v error -y -i $I/drone_$1.mp4 -vf "fps=1.2,scale=640:-1,tile=3x3" -frames:v 1 -q:v 3 $I/drone_$1.jpg; echo "TAMAM $1"; }
koy v28_0 Cavalry_bodies_meet; koy v13_0 Mounted_archers_shooting; koy v05_0 Ottoman_horsemen_chasing; koy v15_0 Steppe_warriors_climbing; koy v44_0 Armoured_horsemen_gallop
if [ -s $I/drone_v44_0.mp4 ] && [ ! -s $I/drone_v44u_0.mp4 ]; then
  [ -s $K/v44u_0.jpg ] || ffmpeg -nostdin -v error -y -sseof -0.12 -i $I/drone_v44_0.mp4 -update 1 -q:v 1 $K/v44u_0.jpg
  grep -q '^v44u_0$' /content/secim.txt || { echo v44u_0 >> /content/secim.txt; cp /content/secim.txt $K/secim_yedek.txt; echo "SIRADA v44u_0"; }
fi
