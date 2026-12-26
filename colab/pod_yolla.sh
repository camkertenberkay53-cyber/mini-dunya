# Kiralık makinede: biten klipleri Colab'a yollar (ham üretim dv/, netleşmişse sv/); iş bitip hepsi ulaşınca makineyi siler. bash colab/pod_yolla.sh KOD
# /content/BEKLE dosyası varsa silmez.
KOD=$1; Y=/content/yollanan; mkdir -p $Y; cd /content; bos=0
tam(){ [ $(( $(date +%s) - $(stat -c %Y $1) )) -gt 15 ] && [ "$(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 $1 2>/dev/null | tr -d ,)" -ge 81 ] 2>/dev/null; }
while :; do
  L=""; for f in dv/*.mp4 sv/*.mp4; do t=$(dirname $f); b=$(basename $f); [ -e $Y/${t}_$b ] || { [ $t = dv ] && [ -e $Y/sv_$b ]; } && continue; tam $f && L="$L $f"; done
  if [ -n "$L" ]; then
    n=$(date +%H%M%S); rm -f klip_*.tar; tar -cf klip_$n.tar $L
    if timeout 1200 runpodctl send --code $KOD klip_$n.tar > yolla_son.log 2>&1; then for b in $L; do touch $Y/$(dirname $b)_$(basename $b); done; echo "$(date +%T) YOLLANDI" $L; else echo "$(date +%T) yollama olmadı, tekrar"; fi
    bos=0; continue
  fi
  if pgrep -f pod_uret.py > /dev/null; then bos=0; else bos=$((bos+1)); fi
  [ $bos -ge 5 ] && [ ! -e BEKLE ] && [ $(ls $Y | wc -l) -ge 40 ] && { echo "$(date +%T) İŞ BİTTİ, makine siliniyor"; runpodctl remove pod $RUNPOD_POD_ID; sleep 600; }
  sleep 30
done
