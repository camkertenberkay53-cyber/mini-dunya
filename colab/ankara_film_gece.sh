#!/bin/bash
# Taze makinede Ankara üretimi: kurulum → manevra kareleri → klip sırası. Başındaki kişi gerekmez.
cd /content/md2; export HAREKET_LORA=1; touch /content/DUR
printf '%s\n' h1a_1 h3a_1 h2a_1 q01_1 r04_1 q14_0 t12_1 t13_1 t10_1 t11_0 t15_1 > /content/secim.txt
pip -q install cairocffi > /dev/null 2>&1
bash colab/drone_film_gece.sh kur
/content/ltx_env/bin/pip -q install cairocffi opencv-python-headless > /dev/null 2>&1
bash colab/ana_film_gece.sh ai_motor/kutuphane/duzenler/ankara_ana_d.json ANKARA_MANEVRA
rm -f /content/DUR; bash colab/sira4_film_gece.sh
