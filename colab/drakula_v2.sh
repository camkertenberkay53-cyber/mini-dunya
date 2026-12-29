#!/bin/bash
# Drakula v2: v1 filmine ek bilgi animasyonlarını basar (Colab, ücretsiz işlemci). bash colab/drakula_v2.sh [kareler]
cd "$(dirname "$0")/.."; D=/content/drive/MyDrive/BILGI_TOPU/5_DRAKULA_1462; export FILM=drakula GECICI=/content/ku; O=/content/dv2; mkdir -p $O
python3 -c "import cairo" 2>/dev/null || { apt-get -qq install -y libcairo2-dev pkg-config >/dev/null 2>&1; pip -q install pycairo; }
[ -s $O/v1.mp4 ] || cp "$D/5_FILM/DRAKULA_1462_v1.mp4" $O/v1.mp4
python3 colab/kart_ustu.py liste | tee $O/liste.txt
rm -rf $O/k; python3 colab/kart_ustu.py kareler $O/v1.mp4 $O/k && ffmpeg -v error -y -framerate 1 -i $O/k/%02d.jpg -vf "tile=6x8" -frames:v 1 /content/s1.jpg; echo KARELER_TAMAM
[ "$1" = kareler ] && exit
python3 colab/kart_ustu.py bas $O/v1.mp4 $O/v2.mp4 && cp $O/v2.mp4 "$D/5_FILM/DRAKULA_1462_v2.mp4" && ls -l "$D/5_FILM" && ffmpeg -v error -y -i $O/v2.mp4 -vf "fps=1/12,scale=384:-1,tile=8x7" -frames:v 1 /content/s1.jpg; echo V2_BITTI
