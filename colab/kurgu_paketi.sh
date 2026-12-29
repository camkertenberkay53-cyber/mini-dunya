#!/bin/bash
# Colab: filmi kuracak karta her şeyi tek pakette yollar. bash colab/kurgu_paketi.sh KOD harita1 harita2…   (yalnız adı verilen haritalar; ötekiler öbür karttan gelir)
K=$1; shift; I=/content/drive/MyDrive/BILGI_TOPU/motor/isler/drakula_1462; O=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/otlukbeli_savasi; P=/content/kpaket; rm -rf $P; mkdir -p $P/is/harita $P/foley
cp $I/ANLATIM.mp3 $I/anlatim_sure.json $P/is/; [ -d $I/foley ] && cp -r $I/foley $P/is/; for a in $@; do cp $I/harita/$a.mp4 $P/is/harita/; done
for u in $(python3 -c "import json;print(*sum(json.load(open('ai_motor/kutuphane/duzenler/drakula_ses.json'))['kaynak'].values(),[]))"); do cp $O/_foley_$u.wav $P/foley/ || echo "YOK $u"; done
cp /content/kd/muzik.wav $P/; mkdir $P/dv; cp /content/dv/[a-z]*.mp4 $P/dv/; rm -f $P/dv/muzik_*; du -sh $P $P/*; ls $P/dv | wc -l; tar -C $P -cf /content/KURGU.tar .; echo "paket $(date +%T)"
until timeout 1500 runpodctl send --code $K /content/KURGU.tar > /content/kpaket.log 2>&1 && grep -aq '100%' /content/kpaket.log; do sleep 4; done; echo "PAKET GITTI $(date +%T)"
