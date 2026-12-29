#!/bin/bash
# Kiralık kartta tek komutla: kurulum → kareler gelir → LTX 1080p üretim → klipler Colab'a → kart KENDİNİ SİLER. bash short_pod.sh KARE_KODU KLIP_KODU PLAN [EN_COK_DK]
# KARE_KODU ile KLIP_KODU'nun ilk 4 harfi FARKLI olmalı (aynıysa aktarım odaları çakışıyor). Kartta hiçbir anahtar yoktur. Süre sınırı dolunca iş yarım olsa da kart silinir.
KARE=$1; KLIP=$2; PLAN=$3; DK=${4:-60}; mkdir -p /content && cd /content; exec >> /content/pod.log 2>&1; echo "BASLA $(date +%T)"
(sleep $((DK * 60)); echo "SURE DOLDU"; while :; do runpodctl remove pod $RUNPOD_POD_ID; sleep 20; done) &
export DEBIAN_FRONTEND=noninteractive PIP_ROOT_USER_ACTION=ignore PIP_BREAK_SYSTEM_PACKAGES=1
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader; df -h / | tail -1; free -g | sed -n 2p
# İnternet testi (27 Aralık: ucuz kart 20 MB/sn verdi, model indirmesi 2 saat sürecekti): 65 GB için en az 100 MB/sn yoksa kart hemen silinir
command -v aria2c || (apt-get -qq update; apt-get -qq install -y aria2 > /dev/null) 2>&1 | tail -1
timeout 25 aria2c -q -x16 -s16 -k8M --file-allocation=none --allow-overwrite=true -d /tmp -o hiz.bin https://huggingface.co/comfyicu/LTX-2.5/resolve/main/text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors; HIZ=$(( $(du -sm /tmp/hiz.bin | cut -f1) / 25 )); rm -f /tmp/hiz.bin*; echo "HIZ $HIZ MB/sn"
[ "${HIZ:-0}" -ge 100 ] || { echo "YAVAŞ İNTERNET, kart siliniyor"; while :; do runpodctl remove pod $RUNPOD_POD_ID; sleep 20; done; }
[ -d bt2 ] || git clone -q --depth 1 -b bilgi-topu https://github.com/camkertenberkay53-cyber/mini-dunya bt2
command -v runpodctl || { wget -q https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-linux-amd64 -O /usr/local/bin/runpodctl && chmod +x /usr/local/bin/runpodctl; }
(apt-get -qq update; apt-get -qq install -y ffmpeg git > /dev/null) 2>&1 | tail -1 & command -v uv || pip -q install uv 2>&1 | tail -1
(mkdir -p kare && cd kare && until ls *.jpg > /dev/null 2>&1; do timeout 300 runpodctl receive $KARE < /dev/null > ../kare.log 2>&1; ls *.tar > /dev/null 2>&1 && tar -xf *.tar; sleep 4; done; echo "KARELER $(ls *.jpg | wc -l) $(date +%T)") &
sed '/^# ekran kartı sırası/,$d' bt2/colab/ltx_kart.sh > ltx_kur.sh; bash ltx_kur.sh; wait %2 2>/dev/null; until ls kare/*.jpg > /dev/null 2>&1; do sleep 3; done; sleep 3
[ -f kare/boyut.txt ] && (ltx25/.venv/bin/python bt2/colab/buyut.py /content/kare /content/kare/boyut.txt 2>&1 | tail -3 || true)      # 1K kareler netleşir
mkdir -p short; (SIL=1 bash bt2/colab/pod_yolla3.sh $KLIP yollandi - '/content/short/*.mp4' > yolla.log 2>&1 &)
[ -n "$MUZIK" ] && FILM=$MUZIK python3 bt2/colab/muzik_film.py uret /content/short 2>&1 | grep -a "MÜZİK\|HATA\|rror" | tail -6      # MUZIK=drakula: film müziği de bu kartta
HD=1 python3 bt2/colab/ltx_parti.py bt2/ai_motor/kutuphane/duzenler/$PLAN.json kare short
touch SILINEBILIR; echo "URETIM_BITTI $(date +%T)"
