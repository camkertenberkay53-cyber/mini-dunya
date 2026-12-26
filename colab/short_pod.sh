#!/bin/bash
# Kiralık kartta tek komutla: kurulum → kareler gelir → LTX 1080p üretim → klipler Colab'a → kart KENDİNİ SİLER. bash short_pod.sh KARE_KODU KLIP_KODU PLAN [EN_COK_DK]
# Kartta hiçbir anahtar yoktur. Süre sınırı dolunca iş yarım olsa da kart silinir.
KARE=$1; KLIP=$2; PLAN=$3; DK=${4:-60}; mkdir -p /content && cd /content; exec >> /content/pod.log 2>&1; echo "BASLA $(date +%T)"
(sleep $((DK * 60)); echo "SURE DOLDU"; while :; do runpodctl remove pod $RUNPOD_POD_ID; sleep 20; done) &
export DEBIAN_FRONTEND=noninteractive PIP_ROOT_USER_ACTION=ignore PIP_BREAK_SYSTEM_PACKAGES=1
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader; df -h / | tail -1; free -g | sed -n 2p
[ -d md2 ] || git clone -q --depth 1 -b film2 https://github.com/camkertenberkay53-cyber/mini-dunya md2
command -v runpodctl || { wget -q https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-linux-amd64 -O /usr/local/bin/runpodctl && chmod +x /usr/local/bin/runpodctl; }
(apt-get -qq update; apt-get -qq install -y ffmpeg git > /dev/null) 2>&1 | tail -1 & command -v uv || pip -q install uv 2>&1 | tail -1
(mkdir -p kare && cd kare && until ls *.jpg > /dev/null 2>&1; do timeout 300 runpodctl receive $KARE < /dev/null > ../kare.log 2>&1; ls *.tar > /dev/null 2>&1 && tar -xf *.tar; sleep 4; done; echo "KARELER $(ls *.jpg | wc -l) $(date +%T)") &
sed '/^# ekran kartı sırası/,$d' md2/colab/ltx_kart.sh > ltx_kur.sh; bash ltx_kur.sh; wait %2 2>/dev/null; until ls kare/*.jpg > /dev/null 2>&1; do sleep 3; done; sleep 3
mkdir -p short; (SIL=1 bash md2/colab/pod_yolla3.sh $KLIP yollandi - '/content/short/*.mp4' > yolla.log 2>&1 &)
HD=1 python3 md2/colab/ltx_parti.py md2/ai_motor/kutuphane/duzenler/$PLAN.json kare short
touch SILINEBILIR; echo "URETIM_BITTI $(date +%T)"
