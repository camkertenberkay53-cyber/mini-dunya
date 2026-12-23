#!/bin/bash
# KLIPLER_TAMAM bekleyip önce 1. (düello, çarpışma), süre kalırsa 2. yeniden çekim listesini işler. Yedek kurgu 120. dakikada başlar → 110. dakikada durur.
export IS=${IS:-otlukbeli_savasi}; L=/content/drive/MyDrive/ai_video_motoru/cikti/v3.log; B=$(cd "$(dirname "$0")" && pwd)
S0=$(stat -c %s $L)
until tail -c +$S0 $L | grep -q KLIPLER_TAMAM; do sleep 20; done
T=$(date +%s)
timeout 6600 bash $B/yeniden.sh $B/duzelt_1.json
KALAN=$(( 6600 - $(date +%s) + T ))
[ $KALAN -gt 2100 ] && timeout $KALAN bash $B/yeniden.sh $B/duzelt_2.json
echo "SIRALI_BITTI $(date)" >> $L
