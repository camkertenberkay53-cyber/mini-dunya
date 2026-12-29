#!/bin/bash
# Dört yolu aynı ekranda kıyaslar. bash colab/dort_yol.sh KLASOR KLIP…   KLASOR: karttan gelen ltx/ ve fvsr/
# Her sahne: 5 sn tam kare 2x2, sonra 5 sn ortadan gerçek boy (1:1) kesit 2x2
S=$1; shift; I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; C=/content/drive/MyDrive/BILGI_TOPU/3_DENEMELER/DORT_YOL; mkdir -p $C /content/dy; L=""
Y="fontsize=26:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=8:x=12:y=12"
for k in "$@"; do
  A=("$I/drone_$k.mp4" "$S/fvsr/$k.mp4" "$S/fvsr/ltx_$k.mp4" "$S/ltx/${k}_1088.mp4"); N=("1  Wan + SeedVR2 (simdiki)" "2  Wan + FlashVSR" "3  LTX + FlashVSR" "4  LTX tek basina 1080p")
  [ -n "$HD" ] && { A=("$I/drone_$k.mp4" "$S/fvsr/$k.mp4" "$S/ltx/${k}_1088.mp4" "$S/fvsr/hd_$k.mp4"); N=("1  Wan + SeedVR2 (simdiki)" "2  Wan + FlashVSR" "4  LTX tek basina 1080p" "5  LTX 1080p + FlashVSR"); }
  for m in tam kesit; do g=""; f=""
    for i in 0 1 2 3; do x="${A[$i]}"; if [ -s "$x" ]; then g="$g -i $x"; else g="$g -f lavfi -t 5 -i color=gray:s=1920x1080:r=24"; fi
      o=$([ $m = tam ] && echo "scale=960:540" || echo "scale=1920:1080,crop=960:540:480:${KY:-330}"); f="$f[$i:v]fps=24,$o,setsar=1,drawtext=text='${N[$i]}':$Y,tpad=stop_mode=clone:stop_duration=2,trim=duration=4.8,setpts=PTS-STARTPTS[v$i];"; done
    ffmpeg -nostdin -v error -y $g -filter_complex "$f[v0][v1]hstack[a];[v2][v3]hstack[b];[a][b]vstack[v]" -map "[v]" -c:v libx264 -crf 15 -preset fast -pix_fmt yuv420p /content/dy/${k}_$m.mp4 && L="$L
file /content/dy/${k}_$m.mp4"; done; done
echo "$L" | sed 1d > /content/dy/l.txt; ffmpeg -nostdin -v error -y -f concat -safe 0 -i /content/dy/l.txt -c copy $C/${HD:-DORT_YOL}_KARSILASTIRMA.mp4
rm -f /content/dy/*.png; n=10; for k in "$@"; do for m in tam kesit; do for t in 0.3 2.4 4.5; do ffmpeg -nostdin -v error -y -ss $t -i /content/dy/${k}_$m.mp4 -frames:v 1 /content/dy/$n.png; n=$((n+1)); done; done; done
for ((i=10;i<n;i++)); do ffmpeg -nostdin -v error -y -i /content/dy/$i.png -q:v 2 $C/${HD:-DY}_$i.jpg; done; ls -la $C
