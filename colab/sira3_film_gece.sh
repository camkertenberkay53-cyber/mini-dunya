#!/bin/bash
# Sıra: a03 videosu biter → kalan bütün sahnelerin kareleri → bekleyen videolar. python hakem yok; kareyi patron seçer.
I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; cd /content/bt2
until [ -f $I/ANKARA_YENI_KARELER.jpg ]; do sleep 5; done
pkill -f d4_film_gece.sh; pkill -f "/content/ikinci_film_gece.sh"; pkill -f "[w]an14_uret.py"; sleep 6
sed 's/; \[ "\$1" = kur \] || sleep 5400//; s/ANKARA_FILM_KARELER/ANKARA_UCUNCU_KARELER/' colab/drone_film_gece.sh > /content/d5_film_gece.sh
PLAN=ai_motor/kutuphane/duzenler/ankara_film3.json bash /content/d5_film_gece.sh kare
# seçim dosyası: patron kareleri görüp /content/secim.txt yazar (satır başına kare adı); gelene dek bekler, geldikçe üretir
for n in $(seq 1 2000); do
  s=$(for k in $(cat /content/secim.txt 2>/dev/null); do [ -f $I/drone_$k.mp4 ] || { echo $k; break; }; done)
  if [ -n "$s" ]; then bash /content/d5_film_gece.sh video "$s"; [ -f $I/drone_$s.mp4 ] || sed -i "/^$s$/d" /content/secim.txt; else [ -f /content/secim_son ] && break; sleep 20; fi
done
echo SIRA_BITTI >> /content/drone.log; sleep 5400
