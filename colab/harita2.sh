#!/bin/bash
# Film haritaları (CPU yeter). bash colab/harita2.sh FILM kare|video [ad…]   kare → /content/s1.jpg (sayfa), video → Drive/isler/<film>/harita
F=$1; kip=$2; shift 2; J=ai_motor/kutuphane/duzenler/${F}_haritalar.json; export ARAZI_N=${ARAZI_N:-6144}; K=${IS_DIR:-/content/drive/MyDrive/BILGI_TOPU/motor/isler/drakula_1462}/harita; mkdir -p /content/hr $K
python3 -c 'import cairo' 2>/dev/null || { apt-get -qq update; apt-get -qq install -y libcairo2-dev pkg-config > /dev/null 2>&1; pip -q install pycairo 2>&1 | tail -1; }
adlar=${@:-$(python3 -c "import json;print(*json.load(open('$J')))")}; l=()
for a in $adlar; do s=$(python3 -c "import json;print(json.load(open('$J'))['$a']['sure'])")
  if [ $kip = kare ]; then python3 ai_motor/sefer_harita.py $J $a /content/hr/$a $s --kare 0.45,0.90 < /dev/null 2>&1 | tail -2; l+=(/content/hr/${a}_0.45.jpg /content/hr/${a}_0.90.jpg)
  else python3 ai_motor/sefer_harita.py $J $a /content/hr/$a.mp4 $s < /dev/null 2>&1 | tail -1; cp /content/hr/$a.mp4 $K/; fi; echo "$a $(date +%T)"; done
[ $kip = kare ] && python3 - "${l[@]}" <<'P'
import sys; from PIL import Image
L=[x for x in sys.argv[1:]]; S=Image.new("RGB",(2*960,540*(len(L)//2)))
for i,x in enumerate(L): S.paste(Image.open(x).resize((960,540)),(i%2*960,i//2*540))
S.save("/content/s1.jpg",quality=90)
P
echo HARITA_BITTI
