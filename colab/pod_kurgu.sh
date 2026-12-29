#!/bin/bash
# Filmi klip üreten kartın BOŞ DURAN işlemcisinde kurar (48 çekirdek; Colab'da parça başına 3 dk sürüyordu). bash pod_kurgu.sh PAKET_KODU KLIP_KODU [EN_GEC_DK]
# PAKET (Colab yollar): dv/ (klipler) is/ (anlatım, süreler, haritalar) foley/ muzik.wav · KLIP_KODU: öbür karttan doğrudan gelen klipler · bitince film short/ içine konur, var olan yollayıcı Colab'a taşır, kart silinir
PK=$1; KK=$2; DK=${3:-120}; cd /content; touch BEKLE; [ "$(pgrep -fc 'bash -c sleep')" -gt 0 ] && pkill -f 'bash -c sleep'
(sleep $((DK * 60)); while :; do runpodctl remove pod $RUNPOD_POD_ID; sleep 20; done) &
export PIP_BREAK_SYSTEM_PACKAGES=1 PIP_ROOT_USER_ACTION=ignore FILM=drakula KLIP_DIR=/content/dv GECICI=/content/kd IS_DIR=/content/is SES_KAYNAK=/content/foley PARALEL=10 MARKA=1; mkdir -p dv kd is paket
rm -rf mdk; git clone -q --depth 1 -b bilgi-topu https://github.com/camkertenberkay53-cyber/mini-dunya mdk
apt-get -qq install -y libcairo2-dev pkg-config gcc python3-dev python3-venv fontconfig > /dev/null 2>&1; python3 -m venv /content/kv; /content/kv/bin/pip -q install pycairo numpy opencv-python-headless pillow scipy soundfile 2>&1 | tail -2; PY=/content/kv/bin/python; echo "kurulum $(date +%T)"
nohup bash mdk/colab/pod_al3.sh $KK kart2 > alk.log 2>&1 &
cd paket; until ls *.tar > /dev/null 2>&1 && tar -tf *.tar > /dev/null 2>&1; do for i in $(seq 0 24); do timeout 1500 runpodctl receive $PK-$i < /dev/null > ../paket.log 2>&1; ls *.tar > /dev/null 2>&1 && break; done; sleep 3; done; tar -xf *.tar; cp -n dv/* /content/dv/; cp -r is/* /content/is/; mv foley /content/foley; mv muzik.wav /content/kd/; cd ..; echo "PAKET $(ls dv | wc -l) klip $(date +%T)"
(while :; do for f in short/*_1.mp4; do b=$(basename $f); [ -e dv/$b ] || { [ $(( $(date +%s) - $(stat -c %Y $f) )) -gt 10 ] && cp $f dv/.$b.x && mv dv/.$b.x dv/$b; }; done; for f in dv/hr_*_1.mp4; do [ -e $f ] || continue; b=$(basename $f _1.mp4); b=${b#hr_}; [ -e is/harita/$b.mp4 ] || { cp $f is/harita/.$b.x && mv is/harita/.$b.x is/harita/$b.mp4; }; done; sleep 5; done) 2>/dev/null &
cd mdk; $PY colab/on_kurgu.py /content/drakula_v1.mp4 || { echo KURGU_OLMADI; exit 1; }
X=/content/drakula_v1.mp4; echo "KURGU $(date +%T)"; $PY -c "import sys;sys.path.insert(0,'ai_motor');import marka;print('marka', marka.markala_film('$X',24))"; echo "marka $(date +%T)"
ffmpeg -nostdin -i $X -af ebur128=peak=true,silencedetect=-50dB:1.2 -vf blackdetect=d=0.3,scale=480:-2,freezedetect=n=0.0008:d=1.5 -f null - 2>&1 | grep -E "Duration|I:|Peak:|silence_|black_start|freeze_start" | tail -16
cp $X /content/short/.film.x && mv /content/short/.film.x /content/short/DRAKULA_1462_v1.mp4; rm -f /content/BEKLE; echo "FILM_YOLDA $(ls -la $X | cut -d' ' -f5) $(date +%T)"
