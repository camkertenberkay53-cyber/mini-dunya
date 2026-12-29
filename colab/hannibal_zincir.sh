#!/bin/bash
# Kartta tek komut: kurulum → parti 1 → 2 → 3 (kare geldiyse) + haritalar + yollama; hepsi yollanınca makine kendini siler (BEKLE dosyası varsa silmez).
# bash colab/hannibal_zincir.sh KOD        kareler KOD-k ile, sonraki kareler KOD-e ile gelir; klipler KOD-0.. ile Colab'a gider
K=$1; mkdir -p /content/hkare /content/hv1; cd /content; T0=$(date +%s); export DEBIAN_FRONTEND=noninteractive PIP_BREAK_SYSTEM_PACKAGES=1 PIP_ROOT_USER_ACTION=ignore; D=ai_motor/kutuphane/duzenler
(apt-get -qq update; apt-get -qq install -y ffmpeg git aria2 curl) > apt.log 2>&1; command -v uv > /dev/null || pip -q install uv 2>&1 | tail -1
command -v runpodctl > /dev/null || { curl -sL https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-linux-amd64 -o /usr/local/bin/runpodctl; chmod +x /usr/local/bin/runpodctl; }
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
al() { mkdir -p /content/al_$1; cd /content/al_$1; while :; do for i in $(seq 0 24); do timeout 600 runpodctl receive $K-$1-$i > son.log 2>&1 < /dev/null; ls *.tar > /dev/null 2>&1 && break; done; T=$(ls *.tar 2>/dev/null | head -1); if [ -n "$T" ] && tar -tf $T > /dev/null 2>&1; then tar -C /content/hkare -xf $T; rm -f $T; echo "KARE $(ls /content/hkare | wc -l) $(date +%T)"; [ $1 = k ] && return; fi; rm -f *.tar; sleep 5; done; }
al k & AK=$!; (al e) &
bash /content/bt2/colab/pod_yolla3.sh $K-0 yollandi - "/content/hv1/*.mp4" > /content/yolla.log 2>&1 & 
sed '/^# ekran kartı sırası/,$d' /content/bt2/colab/ltx_kart.sh > kur.sh; bash kur.sh; wait $AK; echo "HAZIR $(( $(date +%s) - T0 )) sn"
bash /content/bt2/colab/pod_harita.sh hannibal /content/hv1 akdeniz italya_sefer > harita.log 2>&1 &
cd /content/bt2; for n in 1 2; do /content/ltx25/.venv/bin/python colab/ltx_surekli.py $D/hannibal_parti$n.json /content/hkare /content/hv1 2> /content/surekli.log; python3 colab/ltx_parti.py $D/hannibal_parti$n.json /content/hkare /content/hv1; echo "PARTI $n $(( $(date +%s) - T0 )) sn"; done
git pull -q; python3 colab/ltx_parti.py $D/hannibal_parti3.json /content/hkare /content/hv1; echo "PARTI 3 $(( $(date +%s) - T0 )) sn"
sleep 20; while [ -e /content/BEKLE ]; do sleep 20; done
while [ $(ls /content/hv1/*.mp4 | wc -l) -gt $(ls /content/yollandi | wc -l) ]; do sleep 10; done; echo "HEPSI GITTI, makine siliniyor"; runpodctl remove pod $RUNPOD_POD_ID
