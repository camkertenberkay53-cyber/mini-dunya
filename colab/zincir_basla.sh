#!/bin/bash
# Kartta çalışan partiyi durdurur, zincir planına geçer; bitince kart kendini siler. bash bt2/colab/zincir_basla.sh PLAN
cd /content; touch BEKLE; sleep 1; pkill -f ltx_parti.py; pkill -f ltx_pipelines.distilled; sleep 3; rm -f short/w05_1.mp4
for n in 04 06 07 08 09; do cp kare/w${n}_son.jpg kare/a$n.jpg; done; for n in 05 06 07 08 09 10; do cp kare/w${n}_son.jpg kare/v${n}_son.jpg; done
HD=1 python3 bt2/colab/ltx_parti.py bt2/ai_motor/kutuphane/duzenler/$1.json kare short >> pod.log 2>&1
touch SILINEBILIR; sleep 25; rm -f BEKLE
