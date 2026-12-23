#!/bin/bash
# Klipler bitince: tam kalite kurgu TAZE makinede yapılacak (23 Ara kararı). 50 dk devralınmazsa yedek olarak burada kurgulanır.
L=/content/drive/MyDrive/ai_video_motoru/cikti/v3.log
echo "KLIPLER_TAMAM kurgu taze makineye devredilecek (50 dk bekleniyor) $(date)" >> $L
for _ in $(seq 100); do
  [ -f /content/kurguyu_baslat ] && break
  sleep 30
done
echo "DEVRALINMADI → kurgu bu makinede $(date)" >> $L
exec bash /content/md/colab/film_gece_asil.sh
