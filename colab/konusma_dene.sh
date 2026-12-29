#!/bin/bash
# Konuşan karakter motorunu gerçek portre + gerçek diyalog sesiyle dener (kare üretimi bu sırada duraklatılır, sonra sürer).
IS=${IS:-otlukbeli_savasi}; C=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/$IS
while [ ! -f /content/it_hazir ]; do pgrep -f konusma_kur.py > /dev/null || { echo "KURULUM_YOK"; tail -5 /content/kk.log; exit 1; }; sleep 5; done
OK=$(pgrep -f 'on_kare\.py' | head -1)
surdur() { [ -n "$OK" ] && kill -CONT $OK 2>/dev/null; }
trap surdur EXIT
if [ -n "$OK" ]; then echo -800 > /proc/$OK/oom_score_adj; kill -STOP $OK; fi
echo 900 > /proc/self/oom_score_adj
mkdir -p /content/kd; ffmpeg -v error -y -i ${SES:-$C/diyalog_0_0.wav} -t ${SN:-5} /content/kd/ses.wav
cp ${KARE:-$C/ref_fatih.jpg} /content/kd/kare.jpg
echo "DENE_BASLA $(date)"; nvidia-smi --query-gpu=memory.used,memory.free --format=csv,noheader
KONUSMA_PY=/content/it_env/bin/python timeout 2400 python /content/md/ai_motor/konusma_uret.py /content/kd/kare.jpg /content/kd/ses.wav \
  "An Ottoman sultan speaks calmly and firmly to the camera side, subtle head movement, natural blinking, cinematic historical drama, soft daylight" /content/kd/cikti.mp4
echo "DENE_SONUC $? $(date)"; grep -vE "it/s|s/it" /content/it_son.log | tail -8 | cut -c1-300
grep -oE "[0-9]+/[0-9]+ \[[0-9:]+<[^]]*\]" /content/it_son.log | tail -2
[ -f /content/kd/cikti.mp4 ] && ffprobe -v error -show_entries stream=width,height,r_frame_rate,duration -of csv=p=0 /content/kd/cikti.mp4 && \
  mkdir -p $C/../prova && cp /content/kd/cikti.mp4 $C/../prova/konusma_deneme.mp4
[ -f /content/it_calismiyor ] && rm /content/it_calismiyor && echo "(deneme işareti silindi)"
