#!/bin/bash
# Ankara v3 düzeltmeleri: simgeli sancaklar + kadraj dışına alınan modern nesneler. Asıllar /content/dv_eski'de.
cd /content/md2; E=/content/dv_eski; I=/content/drive/MyDrive/ai_video_motoru/cikti/prova/izle
for a in nb09u_0 nb23_0 nb32u_0 g2_0; do cp $E/SANCAK_drone_$a.mp4 $I/drone_$a.mp4; done      # ilk denemenin sonucu geri alınır
{ python3 colab/nokta_temizle.py kirp z07_0 .10 .25 .85 1; python3 colab/nokta_temizle.py kirp z10_1 .16 .16 1 1; python3 colab/nokta_temizle.py kirp nb41u_0 0 .12 .88 1; python3 colab/nokta_temizle.py kirp F06u_0 .04 .13 .91 1
  python3 colab/nokta_temizle.py pus nb43u_0 .40 1.1 .285 .022 .6; python3 colab/nokta_temizle.py pus F23_0 -.1 .30 .115 .03 .6; } 2>&1 | grep -v Warn &
echo nb09u_0 nb17_0 nb29_0 nb29u_0 nb12u_0 kle6_0 nb17u_0 nb03_0 F07_0 F01u_0 F02u_0 g2_0 g2u_0 d04_0 F11u_0 F13_0 nb05_0 nb06_0 v44_0 kv03_0 g6_0 g6u_0 F18_0 nb23_0 nb32_0 nb32u_0 nb07_0 nb37_0 w02_0 nb09_0 g1_0 g1u_0 g5_0 g5u_0 nb36_0 nb35_0 nb04_0 | tr ' ' '\n' | xargs -P 4 -n 1 python3 colab/sancak_duz.py
wait; echo DUZELT_BITTI $(date +%T)
