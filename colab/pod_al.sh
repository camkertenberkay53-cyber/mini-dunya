# Colab'da: kiralık makineden gelen klipleri /content/podgelen/{dv,sv} içine alır; netleştirmeyi pod_netle.sh yapar. bash colab/pod_al.sh KOD
KOD=$1; G=/content/podgelen; Y=/content/drive/MyDrive/ai_video_motoru/isler/ankara_1402/drone/pod_ham; mkdir -p $G/dv $G/sv $Y; cd $G
while :; do
  for i in $(cat /content/pod_sira 2>/dev/null) $(seq 0 30); do
    timeout 900 runpodctl receive $KOD-$i > /content/al_son.log 2>&1 < /dev/null; T=$(ls klip_*.tar 2>/dev/null | head -1); [ -n "$T" ] || continue
    if tar -tf $T > /dev/null 2>&1; then echo $i > /content/pod_sira; mkdir -p ac; tar -C ac -xf $T; for f in ac/[ds]v/*.mp4; do t=$(basename $(dirname $f)); cp $f $Y/${t}_$(basename $f); mv $f $G/$t/ && echo "$(date +%T) GELDİ $t/$(basename $f)"; done; fi
    rm -f $T; break
  done; sleep 15
done
