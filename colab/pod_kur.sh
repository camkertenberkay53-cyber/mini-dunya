#!/bin/bash
# Kiralık kartta (RunPod, RTX 5090) motoru kurar: bash pod_kur.sh   → günlük /content/kur.log, bitince KUR_TAMAM
mkdir -p /content && cd /content && exec > >(tee -a /content/kur.log) 2>&1; T0=$(date +%s); export HF_HUB_DISABLE_PROGRESS_BARS=1 HAREKET_LORA=1 DEBIAN_FRONTEND=noninteractive PIP_ROOT_USER_ACTION=ignore PIP_BREAK_SYSTEM_PACKAGES=1
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader; python3 -c "import torch;print('torch',torch.__version__,torch.cuda.is_available(),torch.zeros(1).cuda().device)"; df -h / | tail -1; free -g | sed -n 2p
(apt-get -qq update; apt-get -qq install -y ffmpeg git tmux wget >/dev/null) 2>&1 | tail -2
[ -d bt2 ] || git clone -q --depth 1 -b bilgi-topu https://github.com/camkertenberkay53-cyber/mini-dunya bt2; cd bt2; pip -q install -U huggingface_hub virtualenv 2>&1 | tail -1
ln -sf "$(command -v python3)" /usr/local/bin/python 2>/dev/null
[ "$SADECE_NETLE" = 1 ] && { echo "yalnız netleştirme" > /content/kur_wan.log; sleep 0 & W=$!; } || { python3 ai_motor/wan14_kur.py /content > /content/kur_wan.log 2>&1 & W=$!; }
# netleştirme ve ara kare, küçük bir deneme klibiyle önceden kurulur
( ffmpeg -nostdin -v error -y -f lavfi -i testsrc2=size=320x180:rate=16:duration=1.4 -pix_fmt yuv420p /content/t.mp4; python3 ai_motor/seedvr_uret.py /content/t.mp4 /content/t_sv.mp4 2>&1 | tail -1 | cut -c1-300; pip -q install opencv-python-headless 2>&1 | tail -1; python3 ai_motor/rife_ara.py /content/t_sv.mp4 /content/t_24.mp4 24 2>&1 | tail -2; ls -la /content/t_24.mp4 ) & S=$!
wait $W; tail -2 /content/kur_wan.log; wait $S; command -v runpodctl || { wget -q https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-linux-amd64 -O /usr/local/bin/runpodctl && chmod +x /usr/local/bin/runpodctl; }
echo "KUR_TAMAM $(( $(date +%s) - T0 )) sn"
