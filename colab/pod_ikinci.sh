# 1. kart: süren üretim bitince Colab'dan devralınan klipleri üretir, sonra kendi payını netleştirir.
cd /content/md2; export PYTHONUNBUFFERED=1; mv /content/colab_payi/*.jpg /content/kare/ 2>/dev/null
while pgrep -f "pod_uret.py F04_0" > /dev/null; do sleep 3; done
export YALNIZ_URETIM=1
python3 colab/pod_uret.py F04_0 F03_0 F13_0 F07_0 F11_0 F22_0 w01_0 z10_1 d04_0 $(grep -h u_0 colab/pay_kart2.txt colab/pay_kart1.txt)
python3 colab/pod_uret.py z11_1 kv03_0 kle5_0 z04_0 s05_0 kle7_0 s08_0
TOHUM=7 python3 colab/pod_uret.py F12_0 kv02_0 kv04_0      # denetimde bozuk çıkanlar, yeni tarifle
unset YALNIZ_URETIM; bash colab/pod_payci.sh colab/pay_kart1.txt
