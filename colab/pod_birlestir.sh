#!/bin/bash
# Kesintisiz film: kartta zincir klipleri birleştirir (ek yerinde yinelenen ilk kare atılır), kart sonra silinir. bash pod_birlestir.sh AD KLIP1 KLIP2 …
cd /content; touch BEKLE; A=$1; shift; until grep -q PARTI_BITTI pod.log; do sleep 3; done; cd short; I=""; F=""; V="[0:v]"; S="[0:a]"; n=0
for k in "$@"; do I="$I -i ${k}_1.mp4"; [ $n -gt 0 ] && { F="$F[$n:v]trim=start_frame=1,setpts=PTS-STARTPTS[v$n];$S[$n:a]acrossfade=d=0.08[s$n];"; V="$V[v$n]"; S="[s$n]"; }; n=$((n+1)); done
ffmpeg -nostdin -v error -y $I -filter_complex "$F${V}concat=n=$n:v=1:a=0[v]" -map "[v]" -map "$S" -c:v libx264 -crf 16 -preset fast -pix_fmt yuv420p -c:a aac -b:a 256k ../bd.mp4 && mv ../bd.mp4 $A.mp4 && echo "BIRLESTI $(date +%T)"
sleep 20; rm -f /content/BEKLE
