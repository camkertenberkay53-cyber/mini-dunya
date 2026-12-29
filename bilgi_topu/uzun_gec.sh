#!/bin/bash
# Çalışan makinede bir kez: kısa kuyruğu durdurur, yeni işçi ve sunucuyu alır (sonrası /iptal ve /guncelle ile)
cd /content/bt/is && for f in *.json; do [ -e "$f" ] && mv "$f" "$f.iptal"; done
pkill -f "ltx_surekli|ltx_parti|ltx_pipelines"
cd /content/bt2 && git fetch -q --depth 1 origin bilgi-topu && git reset -q --hard FETCH_HEAD && git log --oneline -1
sleep 2; pkill -f bilgi_topu/isci.py; pkill -f bilgi_topu/sunucu.py; sleep 5; pgrep -af "isci|sunucu"; nvidia-smi --query-gpu=memory.used --format=csv,noheader; echo GECTI
