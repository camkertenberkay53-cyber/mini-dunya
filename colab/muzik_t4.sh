#!/bin/bash
# Colab T4: film müziğini üretir, runpodctl ile montaj makinesine yollar (Drive izni gerekmez). FILM=hannibal bash colab/muzik_t4.sh KOD
cd "$(dirname "$0")/.."; export FILM=${FILM:-hannibal}
python3 colab/muzik_film.py uret 2>&1 | grep -vE "it/s|%\|" | tail -n 60; ls -la /content/muzik
command -v runpodctl > /dev/null || { curl -sL https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-linux-amd64 -o /usr/local/bin/runpodctl; chmod +x /usr/local/bin/runpodctl; }
cd /content/muzik && for f in m?.wav; do ffmpeg -nostdin -v error -y -i $f -c:a flac ${f%.wav}.flac; done; tar cf /content/muzik.tar *.flac
# GitHub'daki aktarım listesi arada 503 veriyor: gidene kadar dene
until runpodctl send --code ${1:?KOD} /content/muzik.tar 2>&1 | tee /content/y.log | grep -a '100%'; do sleep 6; done; touch /content/GITTI; echo MUZIK_GITTI
