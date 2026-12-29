# Colab'da: kiralık karttan gelen ham klipleri netleştirir (SeedVR2 → ara kare → renk) ve izle/ klasörüne koyar. Klip varken Colab'ın kendi sırası bekler (/content/DUR).
I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; G=/content/podgelen; cd /content/bt2; D=/content/dv; mkdir -p $D
while :; do
  s=""; for f in $(ls -tr $G/sv/*.mp4 $G/dv/*.mp4 2>/dev/null); do b=$(basename $f .mp4); [ -s $I/drone_$b.mp4 ] || [ -e $G/hata_$b ] || { [ ! -s $G/sv/$b.mp4 ] && grep -qx "$b" /content/pod_payi 2>/dev/null; } || { s=$b; break; }; done
  if [ -z "$s" ]; then rm -f /content/DUR; sleep 20; continue; fi
  touch /content/DUR; while pgrep -f "[d]6_film_gece.sh|[w]an14_uret.py|[s]eedvr_uret.py|[r]ife_ara.py" > /dev/null; do sleep 4; done
  t0=$(date +%s); x=$D/pod_$s; if [ -s $G/sv/$s.mp4 ]; then ffmpeg -nostdin -v error -y -i $G/sv/$s.mp4 -vf "scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,format=yuv420p" -an -c:v libx264 -crf 14 -preset medium ${x}_sv.mp4
  else python3 ai_motor/seedvr_uret.py $G/dv/$s.mp4 ${x}_sv.mp4 2>&1 | tail -1 | cut -c1-200; fi
  python3 ai_motor/rife_ara.py ${x}_sv.mp4 ${x}_24.mp4 24 2>&1 | tail -1
  if [ -s ${x}_24.mp4 ] && ffmpeg -nostdin -v error -y -i ${x}_24.mp4 -vf "scale=1920:1080:flags=lanczos,eq=saturation=0.96:contrast=1.03" -c:v libx264 -crf 14 -pix_fmt yuv420p ${x}_son.mp4; then cp ${x}_son.mp4 $I/drone_$s.mp4; ffmpeg -nostdin -v error -y -i ${x}_son.mp4 -vf 'fps=1.2,scale=960:-2,tile=2x3' -frames:v 1 -q:v 2 $I/drone_$s.jpg; echo "$(date +%T) HAZIR $s $(( $(date +%s) - t0 )) sn"
  else touch $G/hata_$s; echo "HATA $s"; fi; rm -f ${x}_*.mp4
done
