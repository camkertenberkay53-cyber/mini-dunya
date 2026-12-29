#!/bin/bash
# KLIPLER_TAMAM bekleyip yeniden çekim listelerini önem sırasıyla işler (1: düello+toplar, 2: çarpışma, 3: diğer).
# Makine 24 saatte kapanır → 22,9. saatte durur; yarım kalan klip eski haliyle geri gelir.
export IS=${IS:-otlukbeli_savasi}; K=/content/drive/MyDrive/BILGI_TOPU/motor; L=$K/cikti/v3.log; C=$K/cikti/$IS; B=$(cd "$(dirname "$0")" && pwd)
S0=$(stat -c %s $L)
until tail -c +$S0 $L | grep -q KLIPLER_TAMAM; do sleep 20; done
for n in 1 2 3; do
  KALAN=$(( 82400 - $(cut -d. -f1 /proc/uptime) ))
  [ $KALAN -gt 1500 ] || { echo "SIRALI: süre yok, liste $n atlandı" >> $L; continue; }
  timeout $KALAN bash $B/yeniden.sh $B/duzelt_$n.json
  for f in $C/_eski/y_*.mp4; do h=$C/$(basename $f | sed 's/^y_//'); [ -s "$h" ] || cp "$f" "$h"; done
done
echo "SIRALI_BITTI $(date)" >> $L; touch /content/SIRALI_BITTI
