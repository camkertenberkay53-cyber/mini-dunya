# Kiralık makinede: biten klipleri Colab'a yollar; iş bitip hepsi ulaşınca makineyi siler (para yazmasın). bash colab/pod_yolla.sh KOD
# /content/BEKLE dosyası varsa silmez.
KOD=$1; C=/content/cikti; Y=/content/yollanan; mkdir -p $Y; cd /content; bos=0
while :; do
  L=$(for f in $C/drone_*.mp4; do b=$(basename $f); [ -s $f ] && [ ! -e $Y/$b ] && echo $b; done)
  if [ -n "$L" ]; then
    n=$(date +%H%M%S); rm -f /content/klip_*.tar; tar -C $C -cf /content/klip_$n.tar $L
    if timeout 1200 runpodctl send --code $KOD /content/klip_$n.tar > /content/yolla_son.log 2>&1; then for b in $L; do touch $Y/$b; done; echo "$(date +%T) YOLLANDI $(echo $L | wc -w)"; else echo "$(date +%T) yollama olmadı, tekrar"; fi
    bos=0; continue
  fi
  if pgrep -f pod_uret.py > /dev/null; then bos=0; else bos=$((bos+1)); fi
  [ $bos -ge 10 ] && [ ! -e /content/BEKLE ] && [ $(ls $Y | wc -l) -ge 2 ] && { echo "$(date +%T) İŞ BİTTİ, makine siliniyor"; runpodctl remove pod $RUNPOD_POD_ID; sleep 600; }
  sleep 60
done
