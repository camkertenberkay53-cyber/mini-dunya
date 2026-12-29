#!/bin/bash
# Colab: kareleri karta yollar, klipleri alır, Drive'a yedekler. bash colab/hannibal_al.sh KOD
K=$1; Y=/content/drive/MyDrive/BILGI_TOPU/7_HANNIBAL/klipler; mkdir -p $Y /content/hdv; command -v runpodctl > /dev/null || { curl -sL https://github.com/runpod/runpodctl/releases/latest/download/runpodctl-linux-amd64 -o /usr/local/bin/runpodctl; chmod +x /usr/local/bin/runpodctl; }
(until timeout 1500 runpodctl send --code $K-k /content/hkare.tar > /content/hyol.log 2>&1 && grep -aq '100%' /content/hyol.log; do sleep 4; done; echo "KARELER GITTI $(date +%T)") &
sed 's#/content/dv#/content/hdv#g' colab/pod_al3.sh > /content/hal.sh; bash /content/hal.sh $K-0 hannibal &      # yollayan, koda kendiliğinden -0..-24 ekler; alıcı hepsini dener
while :; do for f in /content/hdv/*.mp4; do b=$(basename $f); [ -s $Y/$b ] || { cp $f $Y/.g && mv $Y/.g $Y/$b; }; done 2>/dev/null; sleep 20; done
