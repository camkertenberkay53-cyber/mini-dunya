#!/bin/bash
# Taze makinede Ankara üretimi: kurulum → manevra kareleri → klip sırası. Başındaki kişi gerekmez.
cd /content/bt2; export HAREKET_LORA=1; touch /content/DUR
Y=/content/drive/MyDrive/BILGI_TOPU/motor/isler/ankara_1402/drone/secim_yedek.txt; [ -s $Y ] && cp $Y /content/secim.txt || : > /content/secim.txt   # sıra Drive yedeğinden sürer
pip -q install cairocffi > /dev/null 2>&1
bash colab/drone_film_gece.sh kur
/content/ltx_env/bin/pip -q install cairocffi opencv-python-headless > /dev/null 2>&1
rm -f /content/DUR; bash colab/sira4_film_gece.sh
