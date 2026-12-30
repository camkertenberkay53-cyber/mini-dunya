#!/bin/bash
# Bilgi Topu kiralık makinesi. BT_TOK=... DK=45 bash pod.sh   Süre dolunca iş yarım olsa da makine KENDİNİ SİLER. Süre /sure ile uzatılır.
mkdir -p /content/bt && cd /content; exec >> /content/pod.log 2>&1; echo "BASLA $(date +%T)"
sil() { while :; do runpodctl remove pod $RUNPOD_POD_ID; sleep 20; done; }
[ -s bt/bitis ] || echo $(( $(date +%s) + ${DK:-45} * 60 )) > bt/bitis
(while [ $(date +%s) -lt $(cat bt/bitis) ]; do sleep 10; done; echo "SURE DOLDU, siliniyor"; sil) &
export DEBIAN_FRONTEND=noninteractive PIP_ROOT_USER_ACTION=ignore PIP_BREAK_SYSTEM_PACKAGES=1
command -v runpodctl || { wget -q https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-linux-amd64 -O /usr/local/bin/runpodctl && chmod +x /usr/local/bin/runpodctl; }
[ -d bt2 ] || git clone -q --depth 1 -b bilgi-topu https://github.com/camkertenberkay53-cyber/mini-dunya bt2
[ -d ortak ] || git clone -q --depth 1 -b ortak-motor https://github.com/camkertenberkay53-cyber/mini-dunya ortak
(while :; do python3 bt2/bilgi_topu/sunucu.py; sleep 2; done) &
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; free -g | sed -n 2p
# Kart sınavı (29 Aralık: Community A100 SXM, CUDA hata 802, kart hiç açılmadı): açılmazsa indirme yapmadan silinir
python3 -c "import torch; x=torch.ones(1000,1000,device='cuda'); print('KART TAMAM', torch.cuda.get_device_name(0), float((x@x).sum()))" 2>&1 | tail -1 | tee /tmp/kart; grep -q TAMAM /tmp/kart || { echo "KART BOZUK, siliniyor"; sleep 20; sil; }
(apt-get -qq update; apt-get -qq install -y aria2 ffmpeg git > /dev/null) 2>&1 | tail -1; command -v uv || pip -q install uv 2>&1 | tail -1; pip -q install pillow 2>&1 | tail -1
timeout 25 aria2c -q -x16 -s16 -k8M --file-allocation=none --allow-overwrite=true -d /tmp -o hiz.bin https://huggingface.co/comfyicu/LTX-2.5/resolve/main/text_encoders/gemma4-12b-with-proj-ltx-2.5-bf16.safetensors; HIZ=$(( $(du -sm /tmp/hiz.bin | cut -f1) / 25 )); rm -f /tmp/hiz.bin*; echo "HIZ $HIZ MB/sn"
[ "${HIZ:-0}" -ge 100 ] || { echo "YAVAS INTERNET, siliniyor"; sleep 30; sil; }
sed '/^# ekran kartı sırası/,$d' bt2/colab/ltx_kart.sh > ltx_kur.sh; bash ltx_kur.sh; bash bt2/bilgi_topu/onar.sh; echo "KURULDU $(date +%T)"
while :; do python3 bt2/bilgi_topu/isci.py; sleep 3; done
