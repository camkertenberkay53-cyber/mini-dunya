#!/bin/bash
# HIZLI UZUN FİLM (aynı gün yayın): mevcut planı (yönetmen + zenginleştirme) hızlı ayarlarla üretir.
# Video klip sayısı KLIP (vars. 30), hakem yeniden çekimi en çok 3, konuşan karakter motoru yok (diyalog kare + ses),
# büyütme Real-ESRGAN. Kurgu + Shorts + kapak + eleştirmen her zamanki gibi.
# Kullanım (Colab): AD=otlukbeli_savasi setsid nohup bash /tmp/hizli.sh > /dev/null 2>&1 < /dev/null &
K=/content/drive/MyDrive/BILGI_TOPU/motor
AD=${AD:?AD gerekli}; D=$K/isler/$AD; C=$K/cikti/$AD
exec >> $K/cikti/hizli.log 2>&1
echo "HIZLI_BASLA $(date) $AD klip=${KLIP:-30}"
# zenginleştirme hâlâ çalışıyorsa bitmesini bekle (en çok 20 dk)
for n in $(seq 1 40); do pgrep -f zenginlestir.py > /dev/null || break; sleep 30; done
cd /content && rm -rf /content/md_h && git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md_h
python /content/md_h/ai_motor/hizlandir.py $D/is.json $D/film.json $C ${KLIP:-30} || echo "HIZLANDIR_HATA (plan olduğu gibi)"
export YENIDEN_EN_COK=${YENIDEN_EN_COK:-3} KONUSMA=${KONUSMA:-0} BUYUTME=${BUYUTME:-esrgan} KARE_ADAY=${KARE_ADAY:-2}
IS=$AD FILM=$AD ISLER_KAYNAK=$D LOG=$K/cikti/hizli.log bash /content/md_h/colab/v3_gece.sh
echo "HIZLI_BITTI $(date)"
