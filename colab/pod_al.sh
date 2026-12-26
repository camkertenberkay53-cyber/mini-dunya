# Colab'da: kiralık makineden gelen klipleri alıp izle/ klasörüne koyar. bash colab/pod_al.sh KOD
KOD=$1; I=/content/drive/MyDrive/ai_video_motoru/cikti/prova/izle; G=/content/podgelen; mkdir -p $G; cd $G
while :; do
  for i in $(cat /content/pod_sira 2>/dev/null) $(seq 0 30); do
    timeout 900 runpodctl receive $KOD-$i > /content/al_son.log 2>&1 < /dev/null; T=$(ls klip_*.tar 2>/dev/null | head -1); [ -n "$T" ] || continue
    if tar -tf $T > /dev/null 2>&1; then echo $i > /content/pod_sira; mkdir -p ac; tar -C ac -xf $T
      for f in ac/drone_*.mp4; do b=$(basename $f); if [ -s $I/$b ]; then echo "VAR $b"; else cp $f $I/.$b && mv $I/.$b $I/$b && echo "$(date +%T) GELDİ $b"; fi; mv $f $G/; done; fi
    rm -f $T; break
  done; sleep 20
done
