#!/bin/bash
# Bilgisayar uyurken: kurgu bitince tam filmi Drive'a alır, denetler, tanıtım 2'yi yapar; kurgu çökerse iki kez yeniden dener.
# Dosya adı "film_gece.sh" ile bitiyor: hücre bunu görüp açık kalır (makine kapanmaz).
K=/content/drive/MyDrive/ai_video_motoru; F=$K/cikti; AD=otlukbeli_savasi; O=$F/$AD; I=$F/prova/izle; L=/content/film_$AD; T=$L/$AD.mp4
exec >> $F/sonra.log 2>&1
echo "SONRA_BASLA $(date)"; BAS=$(date +%s)
bekle() { while pgrep -f "_ilk/colab/film_gece.sh" > /dev/null; do sleep 20; done; }
tamam() { [ -f $T ] && [ $(stat -c %Y $T) -gt $BAS ] && [ "$(ffprobe -v error -show_entries format=duration -of csv=p=0 $T | cut -d. -f1)" -gt 600 ]; }
bekle
for d in 1 2; do
  tamam && break
  echo "KURGU_COKTU, yeniden deneniyor ($d) $(date)"; rm -f /tmp/iyi_toplu.pid; pkill -f iyi_toplu.py
  IS=$AD PLAN=$AD ISLER_KAYNAK=$K/isler/$AD bash /content/_ilk/colab/film_gece.sh < /dev/null > /dev/null 2>&1
done
if tamam; then
  # Son ses ayarı: -14 LUFS, gerçek tepe ≤ -1.5 dBTP (görüntü aynen kopyalanır)
  OL=$(ffmpeg -nostdin -hide_banner -i $T -vn -af ebur128 -f null - 2>&1 | grep 'I:' | tail -n 1 | awk '{print $2}'); KZ=$(python3 -c "print(round(-14-($OL),2))"); echo "SES olculen $OL kazanc $KZ"
  ffmpeg -nostdin -v error -y -i $T -c:v copy -af "volume=${KZ}dB,aresample=192000,alimiter=limit=0.80:attack=4:release=90:level=false,aresample=48000" -c:a aac -b:a 320k -movflags +faststart $L/_ses.mp4 && mv $L/_ses.mp4 $T
  ffmpeg -nostdin -v error -y -hwaccel cuda -i $T -vf scale=1280:-2 -c:v h264_nvenc -preset p4 -b:v 4000k -c:a aac -b:a 256k -movflags +faststart $L/izle.mp4 && cp $L/izle.mp4 $I/OTLUKBELI_IZLE_$(date -d '+3 hours' +%H%M).mp4 && echo "IZLEME_KOPYASI $(date)"
  cp $T $F/${AD}_TAM_$(date +%H%M).mp4 && echo "TAM_FILM_DRIVEDA $(date)"
  { echo "süre $(ffprobe -v error -show_entries format=duration -of csv=p=0 $T)"
    ffmpeg -nostdin -hide_banner -i $T -vf scale=640:-2,freezedetect=n=0.0008:d=1.5 -an -f null - 2>&1 | grep freeze_
    ffmpeg -nostdin -hide_banner -i $T -vn -af ebur128=peak=true -f null - 2>&1 | tail -n 14; } > $I/denetim.txt
  rm -f $I/denet_*.jpg; ffmpeg -nostdin -v error -y -i $T -vf "fps=0.5,scale=384:-2,drawtext=text='%{pts\:hms}':x=6:y=6:fontsize=20:fontcolor=yellow:borderw=2,tile=6x7" -q:v 3 $I/denet_%02d.jpg
  echo "DENETIM_TAMAM $(date)"
fi
[ -n "$TANITIM" ] && cd /content/md_t && timeout 2400 python ai_motor/fragman.py colab/fragman2.json $O $I/fragman2.mp4 $O/fragman_muzik.wav && echo "TANITIM2_TAMAM $(date)"
cp -ru $L/_kurgu_$AD $O/ && echo "ARA_DOSYALAR_DRIVEDA $(date)"
echo "SONRA_BITTI $(date)"; sleep 7200      # düzeltme gerekirse makine 2 saat daha hazır bekler
