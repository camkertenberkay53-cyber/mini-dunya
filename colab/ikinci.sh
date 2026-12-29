#!/bin/bash
# İKİNCİ makine: filmin eksik savaş kliplerini SONDAN başa üretir (birinci makine baştan gelir). Kare/konuşma/kurgu yapmaz.
K=/content/drive/MyDrive/BILGI_TOPU/motor; C=$K/cikti/$IS
exec >> $K/cikti/v3_b.log 2>&1
echo "BASLA_B $(date)"
cd /content && rm -rf /content/md && git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md
cd /content/md && git log --oneline -1
cp $K/isler/$IS/is.json ai_motor/isler/$IS.json
export USE_FLAX=0 USE_JAX=0 USE_TF=0 PYTHONUNBUFFERED=1
pip -q install 'huggingface-hub<1.0' 'diffusers<0.36' spandrel google-genai 2>&1 | tail -1
python ai_motor/wan14_kur.py /content 2>&1 | tail -8
export ATLA="${ATLA-s020}"   # s020 bilerek çıkarıldı (1473te olmayan çakmaklı tabanca)
export WAN14_PY=/content/lx_env/bin/python TUM_MODEL=wan SONDAN=1 IYILESTIR=0 HD=0
echo "URETIM_B $(date)"
python ai_motor/motor.py ai_motor/isler/$IS.json /content/Wan2.2 /content/Wan2.2-TI2V-5B $C 2>&1 | grep --line-buffered -vE "Warning|warn|INFO"
echo "BITTI_B $(date)"
