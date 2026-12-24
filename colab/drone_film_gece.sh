#!/bin/bash
# Ankara drone planları (Otlukbeli yöntemi): gerçekçi kare → Wan 2.2 I2V. ASAMA=kur|kare|video
cd /content/md2; exec >> /content/drone.log 2>&1; I=/content/drive/MyDrive/ai_video_motoru/cikti/prova/izle; J=ai_motor/kutuphane/duzenler/ankara_drone.json; K=/content/drive/MyDrive/ai_video_motoru/isler/ankara_1402/drone; mkdir -p $K; export HF_HUB_ENABLE_HF_TRANSFER=0 MPLBACKEND=Agg PYTHONUNBUFFERED=1
echo "DRONE_BASLA $1 $(date)"
if [ "$1" = kur ]; then
  [ -x /content/ltx_env/bin/python ] || { pip -q install virtualenv; python -m virtualenv -q --system-site-packages /content/ltx_env; /content/ltx_env/bin/pip -q install -U diffusers transformers accelerate huggingface_hub google-genai 2>&1 | tail -2; }
  /content/ltx_env/bin/python -c "from huggingface_hub import snapshot_download as s; s('Tongyi-MAI/Z-Image-Turbo')" 2>&1 | tail -1
  python ai_motor/wan14_kur.py /content 2>&1 | tail -4; echo "KUR_TAMAM $(date)"
elif [ "$1" = kare ]; then
  /content/ltx_env/bin/python colab/drone_kare.py $J $K $I/ANKARA_DRONE_KARELER.jpg 2>&1 | grep -v "it/s\|Warn" | tail -15 | cut -c1-300
fi
echo "ASAMA_BITTI $1 $(date)"
