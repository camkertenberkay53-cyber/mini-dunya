#!/bin/bash
# Kart görünmüyorsa torch'u doğru sürümle yeniden kurar, işçiyi yeniler.  bash onar.sh
exec >> /content/pod.log 2>&1; cd /content/ltx25; P=.venv/bin/python
pkill -f isci.py; pkill -f ltx_surekli.py; pkill -f ltx_pipelines.distilled; pkill -f ltx_parti.py
bak() { $P -c "import torch; print('TORCH', torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')" 2>&1 | tail -1; }
bak; nvidia-smi --query-gpu=driver_version,memory.used,memory.free --format=csv,noheader
for b in cu130 cu129 cu128; do
  bak | grep -q "True" && break
  timeout 400 uv pip install -q --python $P --reinstall --torch-backend=$b torch torchvision torchaudio 2>&1 | tail -2; echo "DENENDI $b"; bak
done
(cd /content/bt2 && git fetch -q --depth 1 origin bilgi-topu && git reset -q --hard origin/bilgi-topu)
for f in /content/bt/is/*.bitti; do [ -e "$f" ] && mv "$f" "${f%.bitti}"; done
pkill -f isci.py; echo "ONARILDI $(date +%T)"
