#!/bin/bash
# Ankara v3 düzeltmeleri. Kırpma ve pus bitti (z07 z10_1 nb41u F06u nb43u F23); burada simgeli sancaklar + kle6. Asıllar /content/dv_eski'de.
cd /content/bt2; E=/content/dv_eski; I=/content/drive/MyDrive/BILGI_TOPU/motor/cikti/prova/izle; pip -q install transformers 2>&1 | tail -1
for a in $E/SANCAK_*; do b=$(basename $a); cp $a $I/${b#SANCAK_}; done
python3 colab/nokta_temizle.py kirp kle6_0 .36 .42 .94 1
L="nb09u_0 nb17_0 nb29_0 nb29u_0 nb12u_0 nb17u_0 nb03_0 F07_0 F01u_0 F02u_0 g2_0 g2u_0 d04_0 F11u_0 F13_0 nb05_0 nb06_0 v44_0 kv03_0 g6_0 g6u_0 F18_0 nb23_0 nb32_0 nb32u_0 nb07_0 nb37_0 w02_0 nb09_0 g1_0 g1u_0 g5_0 g5u_0 nb36_0 nb35_0"
python3 -c "from transformers import AutoProcessor as P, AutoModelForZeroShotObjectDetection as A; P.from_pretrained('IDEA-Research/grounding-dino-base'); A.from_pretrained('IDEA-Research/grounding-dino-base')" > /dev/null 2>&1
echo $L | tr ' ' '\n' > /content/sl.txt; for k in 0 1 2; do python3 colab/sancak_duz.py $(awk "NR%3==$k" /content/sl.txt) 2>&1 | grep -vi warn & done; wait; echo DUZELT_BITTI $(date +%T)
