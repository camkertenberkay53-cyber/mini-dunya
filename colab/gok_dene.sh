#!/bin/bash
# Aynı kareyi birkaç gerçek gökyüzüyle çizer, yan yana koyar.
cd /content/bt2; P=${1:-ankara_karsilasma}; K=${2:-60}; I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; mkdir -p /content/gd; rm -f /content/gd/*.png
for g in ${3:-qwantani_puresky kloofendal_48d_partly_cloudy_puresky wasteland_clouds_puresky belfast_sunset_puresky}; do
python3 -c "import json;j=json.load(open('ai_motor/kutuphane/duzenler/$P.json'));j['gokyuzu']='$g';json.dump(j,open('/content/gd/p.json','w'))"
/content/b3/bin/python -W ignore ai_motor/ordu3b.py /content/gd/p.json /content/gd/$g --kare $K --boy 1280x720 --ornek 48 --gpu 2>&1 | grep -E 'GOK|Error|TAMAM'; cp /content/gd/$g/k*.png /content/gd/$g.png; done
ffmpeg -nostdin -v error -y -pattern_type glob -i '/content/gd/*.png' -vf 'scale=960:-2,tile=2x2' -frames:v 1 -q:v 3 $I/gok.jpg; echo GOK_BITTI
