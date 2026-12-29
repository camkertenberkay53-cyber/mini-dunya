#!/bin/bash
# Klip motorunu iki klip arasında durdurur, kareleri çizer, motoru geri açar.  SEC="F01 g1" ADAY=3 bash colab/f_kare.sh
cd /content/bt2; M=/content/drive/MyDrive/BILGI_TOPU/motor; touch /content/DUR; trap 'rm -f /content/DUR' EXIT
sleep 4; while pgrep -f "[w]an14_uret.py|[s]eedvr_uret.py|[r]ife_ara.py|[d]6_film_gece.sh" >/dev/null; do sleep 3; done; echo "BASLA $(date +%T)"
/content/ltx_env/bin/python colab/f_kare.py ai_motor/kutuphane/duzenler/ankara_flow_istem.json $M/isler/ankara_1402/drone $M/cikti/prova/izle/F_KARELER </dev/null 2>&1 | grep -E "KARE|Error|error"; echo "BITTI $(date +%T)"
