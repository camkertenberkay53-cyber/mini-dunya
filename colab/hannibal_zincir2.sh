#!/bin/bash
# Kurulu kartta üretimi (yeniden) başlatır: hannibal_zincir.sh'in ikinci yarısı. Yollayıcı ayrıca çalışıyor olmalı.
T0=$(date +%s); D=ai_motor/kutuphane/duzenler; cd /content/md2; git pull -q
(rm -rf /content/hh /content/hr; mkdir -p /content/hh; bash colab/pod_harita.sh hannibal /content/hh akdeniz italya_sefer; for a in akdeniz italya_sefer; do rm -f /content/yollandi/hr_${a}_1; mv /content/hh/hr_${a}_1.mp4 /content/hv1/; done) > /content/harita.log 2>&1 &
for n in 1 2 3; do git pull -q; /content/ltx25/.venv/bin/python colab/ltx_surekli.py $D/hannibal_parti$n.json /content/hkare /content/hv1 2> /content/surekli.log; python3 colab/ltx_parti.py $D/hannibal_parti$n.json /content/hkare /content/hv1; echo "PARTI $n $(( $(date +%s) - T0 )) sn"; done
wait; sleep 20; while [ -e /content/BEKLE ]; do sleep 20; done
while [ $(ls /content/hv1/*.mp4 | wc -l) -gt $(ls /content/yollandi | wc -l) ]; do sleep 10; done; echo "HEPSI GITTI, makine siliniyor"; runpodctl remove pod $RUNPOD_POD_ID
