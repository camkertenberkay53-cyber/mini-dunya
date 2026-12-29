#!/bin/bash
# Tam sahne: 3B çizim → yapay zekâ rötuşu → bilgi kutuları. bash sahne_film_gece.sh PLAN GUC ORNEK
cd /content/bt2; exec > /content/sahne.log 2>&1; P=$1; G=${2:-0.38}; OR=${3:-28}; J=ai_motor/kutuphane/duzenler/$P.json; D=/content/s_$P; I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; [ -z "$SON" ] && rm -rf $D; mkdir -p $D
if [ -z "$SON" ]; then uv pip install -q --python /content/b3/bin/python scipy; time /content/b3/bin/python -W ignore ai_motor/ordu3b.py $J $D/k --boy ${BOY:-1600x900} --ornek $OR --gpu 2>&1 | grep -E 'GOK|Error|TAMAM|CATISMA|line '
FPS=$(python3 -c "import json;print(json.load(open('$J')).get('fps',24))"); ffmpeg -nostdin -v error -y -framerate $FPS -i $D/k/k%04d.png -c:v libx264 -crf 8 -pix_fmt yuv420p $D/ham.mp4
IS=$(python3 -c "import json;print(json.load(open('$J'))['rotus'])"); python3 ai_motor/rotus_uret.py $D/ham.mp4 $D/r.mp4 "$IS" $G 1280 720 81 0 2>&1 | tail -4 | cut -c1-900
pkill -f 'main.py --listen'; sleep 3; python3 ai_motor/seedvr_uret.py $D/r.mp4 $D/sv.mp4 2>&1 | tail -3 | cut -c1-500; [ -f $D/sv.mp4 ] || cp $D/r.mp4 $D/sv.mp4
fi
[ -f $D/iz.json ] || /content/b3/bin/python -W ignore ai_motor/ordu3b.py $J $D/k --iz > /dev/null 2>&1
[ -n "$KUTU" ] || { python3 ai_motor/rife_ara.py $D/sv.mp4 $D/r24.mp4 24 2>&1 | tail -2 || ffmpeg -nostdin -v error -y -i $D/sv.mp4 -vf fps=24 $D/r24.mp4
# film rengi: yumuşak S eğrisi, sıcak ışık/serin gölge, az doygunluk, kenar kararması, ince gren
ffmpeg -nostdin -v error -y -i $D/r24.mp4 -vf "scale=1920:1080:flags=lanczos,unsharp=5:5:0.3:5:5:0,eq=saturation=0.92:contrast=1.04:gamma=1.06,curves=all='0/0 0.22/0.17 0.5/0.49 0.8/0.84 1/0.98',colorbalance=rs=-.03:bs=.04:rm=.03:bm=-.03:rh=.05:bh=-.06,vignette=PI/5.5,noise=alls=5:allf=t" -c:v libx264 -crf 13 -pix_fmt yuv420p $D/renk.mp4; }
python3 ai_motor/bilgi_kutusu.py $J $D/renk.mp4 $I/ANKARA_${4:-3}.mp4; ffmpeg -nostdin -v error -y -i $I/ANKARA_${4:-3}.mp4 -vf 'fps=1.2,scale=960:-2,tile=2x3' -frames:v 1 -q:v 2 $I/ank_${4:-3}.jpg; ffmpeg -nostdin -v error -y -ss 3 -i $I/ANKARA_${4:-3}.mp4 -frames:v 1 -q:v 1 $I/tamkare${4:-3}.jpg; echo SAHNE_BITTI; date; sleep 5400
