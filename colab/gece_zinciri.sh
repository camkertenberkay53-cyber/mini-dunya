#!/bin/bash
# GECE ZİNCİRİ (gözetimsiz): Malazgirt filmi bitene kadar bekler → 480p hız testi → Otlukbeli tam filmi (otonom).
# Her adım bir öncekinin bitmesini bekler (GPU çakışması olmaz). Durum: $K/cikti/gece.log
K=/content/drive/MyDrive/BILGI_TOPU/motor
exec >> $K/cikti/gece.log 2>&1
mesgul() { pgrep -f "v4.sh|v3_gece|film_gece|motor.py|film_kurgu|wan14_uret|kare_uret|muzik_uret|iyilestir|otonom.sh" >/dev/null; }
echo "ZINCIR_BASLA $(date)"
while mesgul; do sleep 60; done
echo "MALAZGIRT_BITTI $(date)"
curl -sL https://raw.githubusercontent.com/camkertenberkay53-cyber/mini-dunya/kaggle-gpu-test/colab/v3_gece.sh -o /tmp/hiz.sh
IS=hiz_testi bash /tmp/hiz.sh
echo "HIZ_TESTI_BITTI $(date)"; grep -E "hiz_testi|\[1/1\]" $K/cikti/v3.log | tail -3
[ -f /tmp/OTLUKBELI_DUR ] && { echo "OTLUKBELI elle durduruldu"; exit 0; }
curl -sL https://raw.githubusercontent.com/camkertenberkay53-cyber/mini-dunya/kaggle-gpu-test/colab/otonom_film.sh -o /tmp/otonom.sh
KONU="Otlukbeli Savaşı" COZUNURLUK=${COZUNURLUK:-832*480} HEDEF_DK=12 bash /tmp/otonom.sh
echo "ZINCIR_BITTI $(date)"
