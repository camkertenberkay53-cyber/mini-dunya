#!/bin/bash
# Kiralık kartta Hannibal klipleri. bash colab/hannibal_kart.sh KOD PARTI   (24 GB kartta: EK="--offload cpu"). Kareler Colab'dan runpodctl ile gelir; kimlik bilgisi kullanılmaz.
KOD=$1; N=${2:-1}; mkdir -p /content/hkare /content/hcikti; cd /content; T0=$(date +%s); export DEBIAN_FRONTEND=noninteractive
(apt-get -qq update; apt-get -qq install -y ffmpeg git tmux aria2 curl) > /content/apt.log 2>&1; pip -q install --break-system-packages uv 2>&1 | tail -1
command -v runpodctl > /dev/null || { curl -sL https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-linux-amd64 -o /usr/local/bin/runpodctl; chmod +x /usr/local/bin/runpodctl; }
( until [ -e /content/hkare/hannibal_yuz.jpg ]; do timeout 600 runpodctl receive $KOD > /content/al.log 2>&1 < /dev/null; [ -s hkare.tar ] && tar -xf hkare.tar -C /content/hkare; sleep 5; done; echo "KARELER $(ls /content/hkare | wc -l) $(date +%T)" ) &
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader; free -g | sed -n 2p
sed '/^# ekran kartı sırası/,$d' /content/md2/colab/ltx_kart.sh > /content/kur.sh; bash /content/kur.sh; wait; echo "HAZIR $(( $(date +%s) - T0 )) sn"
cd /content/md2; python3 colab/ltx_parti.py ai_motor/kutuphane/duzenler/hannibal_parti$N.json /content/hkare /content/hcikti; echo "SURE $(( $(date +%s) - T0 )) sn"
