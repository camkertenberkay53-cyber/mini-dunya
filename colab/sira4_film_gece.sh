#!/bin/bash
# Gece sırası (son hâl): /content/secim.txt satır satır; /content/DUR varken bekler. PLAN'lar tek listede birleşir.
I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; cd /content/bt2
sed 's/; \[ "\$1" = kur \] || sleep 5400//' colab/drone_film_gece.sh > /content/d6_film_gece.sh
for n in $(seq 1 4000); do
  while [ -f /content/DUR ]; do sleep 3; done
  s=$(for k in $(cat /content/secim.txt 2>/dev/null); do [ -f $I/drone_$k.mp4 ] || { echo $k; break; }; done)
  if [ -n "$s" ]; then
    python3 -c "import json,glob;L=[];[L.extend(json.load(open(f))) for f in sorted(glob.glob('ai_motor/kutuphane/duzenler/ankara_film.json')+glob.glob('ai_motor/kutuphane/duzenler/ankara_ana*.json'))];json.dump(L,open('/content/plan.json','w'))"
    PLAN=/content/plan.json bash /content/d6_film_gece.sh video "$s"; [ -f $I/drone_$s.mp4 ] || { sed -i "/^$s$/d" /content/secim.txt; echo "OLMADI $s" >> /content/drone.log; }
  else [ -f /content/secim_son ] && break; sleep 15; fi
done
sleep 5400
