#!/bin/bash
# Colab terminalinden arka planda: Malazgirt v3 (FLUX başlangıç kareleri + Wan 14B 4 adım), tarayıcıdan bağımsız.
# Kullanım: cd /content; setsid nohup bash /tmp/v3.sh > /dev/null 2>&1 < /dev/null &
K=/content/drive/MyDrive/BILGI_TOPU/motor
IS=${IS:-malazgirt_v3}
C=$K/cikti/$IS; mkdir -p $C
exec >> ${LOG:-$K/cikti/v3.log} 2>&1
echo "BASLA $(date)"
cd /content && rm -rf /content/md && git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md
cd /content/md && git log --oneline -1
# yönetmenin ürettiği iş/plan/bilgi dosyaları (depoda değil, Drive'da) geri kopyalanır
if [ -n "$ISLER_KAYNAK" ]; then cp $ISLER_KAYNAK/is.json ai_motor/isler/$IS.json; mkdir -p ai_motor/isler/film; cp $ISLER_KAYNAK/film.json ai_motor/isler/film/$IS.json; cp $ISLER_KAYNAK/bilgi/*.json ai_motor/isler/bilgi/ 2>/dev/null; fi
export USE_FLAX=0 USE_JAX=0 USE_TF=0 PYTHONUNBUFFERED=1
pip -q install 'huggingface-hub<1.0' 'diffusers<0.36' spandrel google-genai 2>&1 | tail -1
if ! /content/ltx_env/bin/python -c "import diffusers, transformers, torch" 2>/dev/null; then
  rm -rf /content/ltx_env; pip -q install virtualenv && python -m virtualenv -q --system-site-packages /content/ltx_env
  /content/ltx_env/bin/pip -q install -U diffusers transformers accelerate sentencepiece protobuf 'imageio[ffmpeg]' 2>&1 | tail -2
fi
python ai_motor/wan14_kur.py /content 2>&1 | tail -20
export LTX_PY=/content/ltx_env/bin/python WAN14_PY=/content/lx_env/bin/python TUM_MODEL=wan
# Ön çekim: tüm başlangıç kareleri + karakter referans portreleri + kimlik uyarlama (modeller bir kez yüklenir)
if [ "${ON_KARE:-1}" = "1" ]; then
  /content/ltx_env/bin/python -c "import bitsandbytes" 2>/dev/null || /content/ltx_env/bin/pip -q install -U bitsandbytes 2>&1 | tail -1
  echo "ON_KARE_BASLA $(date)"
  $LTX_PY ai_motor/on_kare.py ai_motor/isler/$IS.json $C 2>&1 | grep --line-buffered -vE "Warning|warn|it/s\]" || echo "ON_KARE çalışmadı → motor kareleri kendisi üretir"
fi
# Konuşan karakter motoru: yalnız işte diyalog çekimi varsa kurulur (InfiniteTalk, ayrı ortam); olmazsa kare + ses
if grep -q '"konusma"' ai_motor/isler/$IS.json 2>/dev/null && [ "${KONUSMA:-1}" = "1" ]; then
  echo "KONUSMA_KUR_BASLA $(date)"
  python ai_motor/konusma_kur.py /content 2>&1 | tail -15
  [ -f /content/it_hazir ] && export KONUSMA_PY=/content/it_env/bin/python
fi
echo "URETIM_BASLA $(date)"
MOTOR_ENV=""; [ -n "$FILM" ] && MOTOR_ENV="IYILESTIR=0 HD=0"   # film kurgusu netleştirmeyi zaten yapar: motor tekrar yapmasın
env $MOTOR_ENV python ai_motor/motor.py ai_motor/isler/$IS.json /content/Wan2.2 /content/Wan2.2-TI2V-5B $C 2>&1 | grep --line-buffered -vE "Warning|warn|INFO"
echo "BITTI $(date)"; ls -la $C
# FILM=plan_adı verilirse klipler bitince sesli film kurgusu otomatik başlar
if [ -n "$FILM" ]; then IS=$IS PLAN=$FILM ISLER_KAYNAK=$ISLER_KAYNAK bash /content/md/colab/film_gece.sh; fi
