# Kiralık makinede 2. aşama: süren üretim bitince Colab'dan devralınan klipler üretilir, sonra payına düşenler netleştirilir. bash colab/pod_ikinci.sh
cd /content/md2; export PYTHONUNBUFFERED=1; mv /content/colab_payi/{z11_1,kv03_0,kle5_0,z04_0,s05_0,kle7_0}.jpg /content/kare/ 2>/dev/null
while pgrep -f "pod_uret.py F04_0" > /dev/null; do sleep 3; done
YALNIZ_URETIM=1 python3 colab/pod_uret.py z11_1 kv03_0 kle5_0 z04_0 s05_0 kle7_0
YALNIZ_NETLE=1 python3 colab/pod_uret.py $(cat colab/pod_payi.txt)
