#!/bin/bash
# Sıralı yeniden çekim bitince yedek kurguyu durdurur (kurgu taze makinede yapılacak) ve son listeyi (duzelt_5) çeker.
export IS=otlukbeli_savasi; B=$(cd "$(dirname "$0")" && pwd); L=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/v3.log
while pgrep -f yeniden_sirali.sh >/dev/null; do sleep 1; done
pkill -f film_gece_asil.sh; echo "SON_TUR $(date)" >> $L
KALAN=$(( 85800 - $(cut -d. -f1 /proc/uptime) ))
timeout $KALAN bash $B/yeniden.sh $B/duzelt_5.json
f=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/$IS/_eski/80_s085_cekim1.mp4; for _ in 1; do h=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/$IS/80_s085.mp4; [ -s "$h" ] || cp "$f" "$h"; done
echo "SON_TUR_BITTI $(date)" >> $L
