#!/bin/bash
# Araya girer: süren videoyu bekler, ana kareleri çizer, sonra gece sırası sürer. $1 LISTE $2 SAYFA_ADI
cd /content/bt2; I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; K=/content/drive/MyDrive/BILGI_TOPU/motor/isler/ankara_1402/drone
touch /content/DUR; sleep 5; while pgrep -f "[d]6_film_gece.sh|[w]an14_uret.py|[s]eedvr_uret.py|[r]ife_ara.py|[d]rone_kare.py" > /dev/null; do sleep 3; done
/content/ltx_env/bin/python colab/ana_kare.py $1 $K $I/$2.jpg 2>&1 | grep -v "it/s\|Warn" | tail -8 | cut -c1-300 >> /content/drone.log; rm -f /content/DUR
