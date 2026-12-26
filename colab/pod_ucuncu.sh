# 1. kart: süren üretim bitince denetimde bozuk çıkanları yeni tarifle üretir, sonra kendi payını netleştirir.
cd /content/md2; export PYTHONUNBUFFERED=1
while pgrep -f "pod_uret.py z11_1" > /dev/null; do sleep 2; done
YALNIZ_URETIM=1 TOHUM=7 python3 colab/pod_uret.py F07u_0 F12_0 kv02_0 kv04_0
bash colab/pod_payci.sh colab/pay_kart1.txt
