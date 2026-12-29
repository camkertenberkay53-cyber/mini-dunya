# Alıcı (genel): gelen paketi açar; dv/ → HEDEF/dv, cikti/drone_X → izle/ (Colab'da). bash colab/pod_al3.sh KOD AD
KOD=$1; W=/content/al_$2; I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; mkdir -p $W /content/dv /content/cikti; cd $W
while :; do
  for i in $(cat sira 2>/dev/null) $(seq 0 24); do
    timeout 600 runpodctl receive $KOD-$i > son.log 2>&1 < /dev/null; T=$(ls *.tar 2>/dev/null | head -1); [ -n "$T" ] || continue
    if tar -tf $T > /dev/null 2>&1; then echo $i > sira; rm -rf ac; mkdir ac; tar -C ac -xf $T
      for f in $(find ac -name '*.mp4'); do b=$(basename $f); case $f in *cikti/*) if [ -d $I ]; then [ -s $I/$b ] || { cp $f $I/.$b.y && mv $I/.$b.y $I/$b; ffmpeg -nostdin -v error -y -i $f -vf 'fps=1.2,scale=960:-2,tile=2x3' -frames:v 1 -q:v 2 $I/${b%.mp4}.jpg; }; else mv $f /content/cikti/; fi;; *) mv $f /content/dv/.$b.y && mv /content/dv/.$b.y /content/dv/$b;; esac; echo "$(date +%T) GELDİ $b"; done; fi
    rm -f $T; break
  done; sleep 6
done
