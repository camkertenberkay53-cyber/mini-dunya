#!/bin/bash
# Ankara haritaları. Kare denemesi: bash colab/harita_uret.sh kare [ad…]   Tam üretim: bash colab/harita_uret.sh video [ad…]
cd /content/bt2; J=ai_motor/kutuphane/duzenler/ankara_haritalar.json; PY=/content/ltx_env/bin/python; export ARAZI_N=6144
I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; K=/content/drive/MyDrive/BILGI_TOPU/motor/isler/ankara_1402/harita; mkdir -p /content/hr $K
$PY -c 'import cairo' 2>/dev/null || { apt-get -qq install -y libcairo2-dev pkg-config >/dev/null 2>&1; $PY -m pip -q install pycairo 2>&1 | tail -1; }
kip=$1; shift; adlar=${@:-$(python3 -c "import json;print(*json.load(open('$J')))")}
for a in $adlar; do
  s=$(python3 -c "import json;print(json.load(open('$J'))['$a']['sure'])")
  if [ $kip = kare ]; then nice -n 5 $PY ai_motor/sefer_harita.py $J $a /content/hr/$a $s --kare 0.40,0.80 </dev/null 2>&1 | grep -v HARITA_TAMAM
  else nice -n 5 $PY ai_motor/sefer_harita.py $J $a /content/hr/$a.mp4 $s </dev/null 2>&1 | tail -1; cp /content/hr/$a.mp4 $K/; fi
  echo "$a $(date +%T)"
done
if [ $kip = kare ]; then
  l=(); for a in $adlar; do l+=(/content/hr/${a}_0.40.jpg /content/hr/${a}_0.80.jpg); done
  for ((i=0;i<${#l[@]};i+=4)); do p=("${l[@]:i:4}"); g=(); for x in "${p[@]}"; do g+=(-i $x); done
    [ ${#p[@]} = 4 ] && y="xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0" || y="hstack=inputs=${#p[@]}"
    ffmpeg -v error -y "${g[@]}" -filter_complex "$y" -q:v 3 $I/HARITALAR_$((i/4+1)).jpg; done
fi; echo HARITA_BITTI
