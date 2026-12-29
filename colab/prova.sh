#!/bin/bash
# KURGU PROVASI: klipler daha üretilirken gerçek kareler + gerçek anlatım + yer tutucu kliplerle filmin tamamını kurar.
# Amaç: kurgu hatası sabaha kalmasın; anlatım sesleri şimdiden Drive'da (_ses) hazır olsun. GPU kullanmaz, düşük öncelik.
# Kullanım: IS=otlukbeli_savasi setsid nohup bash colab/prova.sh > /content/prova.log 2>&1 < /dev/null &
IS=${IS:-otlukbeli_savasi}; K=/content/drive/MyDrive/BILGI_TOPU/motor; C=$K/cikti/$IS; P=/content/prova/$IS
echo "PROVA_BASLA $(date)"
rm -rf /content/md_prova $P; mkdir -p $P
git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md_prova && cd /content/md_prova || exit 1
git log --oneline -1
cp $K/isler/$IS/is.json ai_motor/isler/$IS.json; mkdir -p ai_motor/isler/film ai_motor/isler/bilgi
cp $K/isler/$IS/film.json ai_motor/isler/film/$IS.json; cp $K/isler/$IS/bilgi/*.json ai_motor/isler/bilgi/ 2>/dev/null
find $C -maxdepth 1 -type f ! -name "*.mp4" -exec cp {} $P/ \;
find $C -maxdepth 1 -mindepth 1 -type d ! -name "_eski" ! -name "_kurgu*" ! -name "_ses" ! -name "shorts" ! -name "kapak" -exec cp -r {} $P/ \;
pip -q install spandrel edge-tts pycairo soundfile pyyaml google-genai 2>&1 | tail -1
apt-get -qq install -y libcairo2-dev > /dev/null 2>&1
export PYTHONUNBUFFERED=1 MPLBACKEND=Agg IYILESTIR=0 FOLEY=0 MUZIK=yok SES_ONBELLEK=$C/_ses
python - <<'PY'
import sys; sys.path.insert(0, "ai_motor"); import bilgi_ekrani; bilgi_ekrani.yazitiplerini_kur()
PY
python - "$IS" "$P" <<'PY'
import json, os, subprocess, sys
ad, p = sys.argv[1:3]
n = 0
for i, c in enumerate(json.load(open(f"ai_motor/isler/{ad}.json"))["cekimler"]):
    k = f"{p}/{i:02d}_kare.jpg"
    if c.get("sadece_kare") or not os.path.exists(k) or i % 13 == 5:      # birkaçı bilerek eksik: yedek yol da sınansın
        continue
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", k, "-t", "5", "-r", "16", "-vf", "scale=1280:704,format=yuv420p",
                    "-c:v", "libx264", "-preset", "veryfast", f"{p}/{i:02d}_{c['ad']}.mp4"], check=True); n += 1
print("yer tutucu klip:", n)
PY
nice -n 15 python ai_motor/film_kurgu.py ai_motor/isler/film/$IS.json $P $P/$IS.mp4
nice -n 15 python ai_motor/shorts_kes.py $P/$IS.mp4 $P/_kurgu_$IS $P/shorts 2 "PROVA"
mkdir -p $K/cikti/prova && nice -n 15 ffmpeg -v error -y -i $P/$IS.mp4 -vf scale=1280:-2 -c:v libx264 -crf 26 -preset veryfast -c:a aac -b:a 128k $K/cikti/prova/${IS}_prova.mp4
cp $P/${IS}_bolumler.txt $P/$IS.srt $K/cikti/prova/ 2>/dev/null
ls -la $P/$IS.mp4 $P/shorts $K/cikti/prova $C/_ses | head -20; echo "PROVA_BITTI $(date)"
