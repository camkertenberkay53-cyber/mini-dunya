#!/bin/bash
# Taze makinede Ankara üretimi: kurulum → manevra kareleri → klip sırası. Başındaki kişi gerekmez.
cd /content/md2; export HAREKET_LORA=1; touch /content/DUR
: > /content/secim.txt
pip -q install cairocffi > /dev/null 2>&1
bash colab/drone_film_gece.sh kur
/content/ltx_env/bin/pip -q install cairocffi opencv-python-headless > /dev/null 2>&1
I=/content/drive/MyDrive/ai_video_motoru/cikti/prova/izle; /content/ltx_env/bin/python colab/kalite_kare.py ai_motor/kutuphane/duzenler/ankara_kalite.json /content/drive/MyDrive/ai_video_motoru/isler/ankara_1402/drone $I/ANKARA_KALITE.jpg 2>&1 | grep -v 'it/s' | tail -12 >> /content/drone.log
rm -f /content/DUR; bash colab/sira4_film_gece.sh
