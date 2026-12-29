#!/bin/bash
# Colab terminalinden arka planda: Wan 14B (4 adım) kurulumu + tek test klibi. Tarayıcı kopsa da sürer (oturum yaşadıkça).
# Kullanım: setsid nohup bash /tmp/g.sh > /dev/null 2>&1 < /dev/null &
D=/content/drive/MyDrive/BILGI_TOPU/motor/cikti
mkdir -p $D
L=$D/wan14_test.log
exec > >(tee -a $L) 2>&1
echo "BASLA $(date)"
rm -rf /content/md && git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md
cd /content/md && git log --oneline -1
export USE_FLAX=0 USE_JAX=0 USE_TF=0
python ai_motor/wan14_kur.py /content 2>&1 | tail -40
echo "KURULUM_BITTI $(date)"
IST="Cinematic historical documentary shot, golden hour. Byzantine heavy infantry in chainmail and lamellar armor marching in tight formation across a dry Anatolian steppe, crimson war banners swaying in the wind, dust rising from their boots, long telephoto lens, shallow depth of field, warm backlight, photorealistic, 35mm film grain, slow tracking camera."
NEG="modern clothing, cars, text, watermark, logo, cartoon, anime, blurry, deformed hands, extra limbs, morphing, low quality, static"
/content/lx_env/bin/python ai_motor/wan14_uret.py colab/wan_girdi/malazgirt_piyade.jpg $D/wan14_test.mp4 "$IST" "$NEG" 5 1280 704 2>&1 | grep -vE "Warning|warn" | tail -80
echo "BITTI $(date)"; ls -la $D/wan14_test.mp4
