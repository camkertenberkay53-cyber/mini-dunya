#!/bin/bash
# MEVCUT bir filme (ör. yarıda kalan Otlukbeli) belgesel katmanlarını ekler; üretilmiş klip/kareler korunur
# (yeni çekimler iş dosyasının sonuna eklenir). Sonra uzun üretim her zamanki gibi devam ettirilir.
# Kullanım (Colab, /root/.gemini_anahtar hazırken):
#   AD=otlukbeli_savasi bash /tmp/zengin_ekle.sh
K=/content/drive/MyDrive/BILGI_TOPU/motor
AD=${AD:?AD gerekli}; D=$K/isler/$AD
exec >> $K/cikti/zengin.log 2>&1
echo "ZENGIN_EKLE_BASLA $(date) $AD"
cd /content && rm -rf /content/md_z && git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md_z
cd /content/md_z && pip -q install pyyaml soundfile 2>&1 | tail -1
MD=$D/$AD.md; [ -f "$MD" ] || MD=""
ZENGIN_YENIDEN=${ZENGIN_YENIDEN:-0} python ai_motor/zenginlestir.py $D/is.json $D/film.json "$MD" $K/cikti/$AD && echo "ZENGIN_EKLE_TAMAM $(date)"
