#!/bin/bash
# Colab T4: film müziğini üretir, runpodctl ile montaj makinesine yollar (Drive izni gerekmez). FILM=hannibal bash colab/muzik_t4.sh
cd "$(dirname "$0")/.."; export FILM=${FILM:-hannibal}
python3 colab/muzik_film.py uret 2>&1 | grep -vE "it/s|%\|" | tail -n 60; ls -la /content/muzik
which runpodctl || { wget -qO- https://cli.runpod.net | sudo bash; }
cd /content/muzik && for f in m?.wav; do ffmpeg -nostdin -v error -y -i $f -c:a flac ${f%.wav}.flac; done; tar cf /content/muzik.tar *.flac
runpodctl send /content/muzik.tar
