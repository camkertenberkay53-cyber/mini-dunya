#!/bin/bash
# 3B ordu denemesi: Blender (bpy) kur → kareleri ekran kartında çiz → video. Adı *film_gece.sh: hücre makineyi açık tutar.
cd /content/bt2; exec > /content/ordu3b.log 2>&1
A=${1:-ankara_karsilasma}; BOY=${2:-1280x720}; OR=${3:-64}
pip -q install uv; [ -d /content/b3 ] || { uv venv -q --python 3.13 /content/b3; uv pip install -q --python /content/b3/bin/python bpy numpy scipy; }
time /content/b3/bin/python -W ignore ai_motor/ordu3b.py ai_motor/kutuphane/duzenler/$A.json /content/o3_$A --boy $BOY --ornek $OR --gpu | grep -v '^Fra'
ffmpeg -nostdin -v error -y -framerate 24 -i /content/o3_$A/k%04d.png -c:v libx264 -crf 14 -pix_fmt yuv420p /content/o3_$A.mp4
cp /content/o3_$A.mp4 /content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle/ANKARA_${A}_HAM.mp4; echo ORDU3B_BITTI; date; [ -f /content/o3_$A.mp4 ] && sleep 5400
