# Kiralık makinede netleştirme işçisi: listesindeki klipler geldikçe dörder dörder bitirir (SeedVR2 + ara kare). bash colab/pod_payci.sh LISTE
cd /content/md2; export PYTHONUNBUFFERED=1; LI=$1
while :; do
  K=$(grep -v '^$' $LI | while read k; do [ -s /content/cikti/drone_$k.mp4 ] || echo $k; done); [ -z "$K" ] && break
  H=$(for k in $K; do f=/content/dv/$k.mp4; [ -s $f ] && [ $(( $(date +%s) - $(stat -c %Y $f) )) -gt 8 ] && echo $k; done | head -4)
  if [ -z "$H" ]; then sleep 5; else echo "$(date +%T) →" $H; python3 colab/pod_uret.py $H; fi
done; echo "$(date +%T) PAY BİTTİ"; touch /content/SILINEBILIR
