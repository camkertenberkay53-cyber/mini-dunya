#!/bin/bash
# Colab terminalinden arka planda: Malazgirt v3 (FLUX başlangıç kareleri + Wan 14B 4 adım), tarayıcıdan bağımsız.
# Kullanım: cd /content; setsid nohup bash /tmp/v3.sh > /dev/null 2>&1 < /dev/null &
K=/content/drive/MyDrive/ai_video_motoru
C=$K/cikti/malazgirt_v3; mkdir -p $C
exec >> $K/cikti/v3.log 2>&1
echo "BASLA $(date)"
cd /content && rm -rf /content/md && git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md
cd /content/md && git log --oneline -1
export USE_FLAX=0 USE_JAX=0 USE_TF=0 PYTHONUNBUFFERED=1
pip -q install 'huggingface-hub<1.0' 'diffusers<0.36' 2>&1 | tail -1
if [ ! -x /content/ltx_env/bin/python ]; then
  pip -q install virtualenv && python -m virtualenv -q --system-site-packages /content/ltx_env
  /content/ltx_env/bin/pip -q install -U diffusers transformers accelerate sentencepiece protobuf 'imageio[ffmpeg]' 2>&1 | tail -2
fi
[ -x /content/lx_env/bin/python ] || python ai_motor/wan14_kur.py /content 2>&1 | tail -20
export LTX_PY=/content/ltx_env/bin/python WAN14_PY=/content/lx_env/bin/python TUM_MODEL=wan
echo "URETIM_BASLA $(date)"
python ai_motor/motor.py ai_motor/isler/malazgirt_v3.json /content/Wan2.2 /content/Wan2.2-TI2V-5B $C 2>&1 | grep --line-buffered -vE "Warning|warn|INFO"
echo "BITTI $(date)"; ls -la $C
