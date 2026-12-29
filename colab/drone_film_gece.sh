#!/bin/bash
# Ankara drone planları (Otlukbeli yöntemi): gerçekçi kare → Wan 2.2 I2V. ASAMA=kur|kare|video
cd /content/bt2; exec >> /content/drone.log 2>&1; I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; J=${PLAN:-ai_motor/kutuphane/duzenler/ankara_film.json}; K=/content/drive/MyDrive/BILGI_TOPU/motor/isler/ankara_1402/drone; mkdir -p $K; export HF_HUB_ENABLE_HF_TRANSFER=0 MPLBACKEND=Agg PYTHONUNBUFFERED=1
echo "DRONE_BASLA $1 $(date)"
if [ "$1" = kur ]; then
  [ -x /content/ltx_env/bin/python ] || { pip -q install virtualenv; python -m virtualenv -q --system-site-packages /content/ltx_env; /content/ltx_env/bin/pip -q install -U diffusers transformers accelerate huggingface_hub google-genai 2>&1 | tail -2; }
  /content/ltx_env/bin/python -c "from huggingface_hub import snapshot_download as s; s('Tongyi-MAI/Z-Image-Turbo')" 2>&1 | tail -1
  python ai_motor/wan14_kur.py /content 2>&1 | tail -4; echo "KUR_TAMAM $(date)"
elif [ "$1" = kare ]; then
  while ! grep -q "ASAMA_BITTI kur" /content/drone.log || pgrep -f "[r]otus_uret.py|[s]eedvr_uret.py|[r]ife_ara.py" > /dev/null; do sleep 5; done
  /content/ltx_env/bin/python colab/drone_kare.py $J $K $I/ANKARA_FILM_KARELER.jpg 2>&1 | grep -v "it/s\|Warn" | tail -15 | cut -c1-300
elif [ "$1" = video ]; then                          # $2: "a01_1 a03_0 ..." seçilen kareler
  mkdir -p /content/dv; NEG="cowboy hat, brimmed hat, fedora, western film, cowboys, static, frozen, slow motion, cartoon, video game, CGI, 3D render, plastic skin, floating movement, clones moving in sync, blurry, warped horses, extra legs, melting, text, crescent symbol, modern objects"
  for s in $2; do id=${s%_*}; W=1280; Y=720; O=1920:1080; export DIKEY=0; [ "${s##*_}" = D ] && { W=720; Y=1280; O=1080:1920; export DIKEY=1; }   # <id>_D: yerli dikey (Short)
    [ -f $I/drone_$s.mp4 ] && continue
    H=$(python3 -c "import json;print(next(x['h'] for x in json.load(open('$J')) if x['id']=='$id'))")
    B=$(python3 -c "import json;print(next((x.get('bitis','') for x in json.load(open('$J')) if x['id']=='$id'),''))"); export HAREKET_LORA=${HAREKET_LORA:-1} HAREKET_GUC=${HAREKET_GUC:-0.35} SON_KARE=""; [ -n "$B" ] && export SON_KARE=$K/$B.jpg
    [ -s /content/dv/$s.mp4 ] || /content/lx_env/bin/python ai_motor/wan14_uret.py $K/$s.jpg /content/dv/$s.mp4 "$H, real footage, natural speed, realistic motion, steady smooth aerial shot, live-action fifteenth-century Ottoman and Timurid historical epic film" "$NEG" 5 $W $Y 2>&1 | grep -v DEBUG | grep -iE "error|tamam|lora açık|ayar" | tail -5 | cut -c1-240
    mkdir -p $I/ham; cp /content/dv/$s.mp4 $I/ham/
    python3 ai_motor/seedvr_uret.py /content/dv/$s.mp4 /content/dv/${s}_sv.mp4 2>&1 | tail -1 | cut -c1-200; [ -s /content/dv/${s}_sv.mp4 ] || cp /content/dv/$s.mp4 /content/dv/${s}_sv.mp4
    python3 ai_motor/rife_ara.py /content/dv/${s}_sv.mp4 /content/dv/${s}_24.mp4 24 2>&1 | tail -1
    ffmpeg -nostdin -v error -y -i /content/dv/${s}_24.mp4 -vf "scale=$O:flags=lanczos,eq=saturation=0.96:contrast=1.03" -c:v libx264 -crf 14 -pix_fmt yuv420p $I/drone_$s.mp4; ffmpeg -nostdin -v error -y -i $I/drone_$s.mp4 -vf 'fps=1.2,scale=960:-2,tile=2x3' -frames:v 1 -q:v 2 $I/drone_$s.jpg; echo "VIDEO $s $(date)"
  done
fi
echo "ASAMA_BITTI $1 $(date)"; [ "$1" = kur ] || sleep 5400
