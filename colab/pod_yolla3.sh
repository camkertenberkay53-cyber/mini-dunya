# Dosya yollayıcı (genel). bash colab/pod_yolla3.sh KOD ISARET_KLASORU LISTE DESEN…      LISTE: yalnız bu klip adları (boş dosya/“-” = hepsi)
# /content/SILINEBILIR varsa ve SIL=1 ise, yollanacak kalmayınca makineyi siler.
KOD=$1; Y=/content/$2; LI=$3; shift 3; mkdir -p $Y; cd /content; bos=0; t=yol_$(echo $KOD | tail -c 5)
tam(){ [ $(( $(date +%s) - $(stat -c %Y $1) )) -gt 8 ] && [ "$(ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 $1 2>/dev/null | tr -d ,)" -ge 81 ] 2>/dev/null; }
while :; do
  L=""; for f in $(ls $@ 2>/dev/null); do b=$(basename $f .mp4); b=${b#drone_}; [ -e $Y/$b ] && continue; [ "$LI" = - ] || grep -qx "$b" $LI || continue; tam $f && L="$L $f"; done
  if [ -n "$L" ]; then rm -f ${t}_*.tar; T=${t}_$(date +%H%M%S).tar; tar -cf $T $L
    if timeout 900 runpodctl send --code $KOD $T > $t.log 2>&1 && grep -aq '100%' $t.log; then sleep 12; for f in $L; do b=$(basename $f .mp4); touch $Y/${b#drone_}; done; echo "$(date +%T) YOLLANDI" $L; else echo "$(date +%T) olmadı, tekrar: $(tail -c 120 $t.log | tr "\r\n" "  ")"; sleep 8; fi; bos=0; continue; fi
  if [ "$SIL" = 1 ] && [ -e SILINEBILIR ] && [ ! -e BEKLE ]; then bos=$((bos+1)); [ $bos -ge 4 ] && { echo "$(date +%T) İŞ BİTTİ, makine siliniyor"; runpodctl remove pod $RUNPOD_POD_ID; sleep 600; }; fi
  sleep 10
done
