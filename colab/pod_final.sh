# 1. kart: netleştirme sırası boşalınca final devam klibini üretir; netleştirmeyi pod_payci sürdürür.
cd /content/md2; export PYTHONUNBUFFERED=1
while [ ! -s /content/cikti/drone_kv04_0.mp4 ] || pgrep -f "pod_uret.py" > /dev/null; do sleep 2; done
YALNIZ_URETIM=1 python3 colab/pod_uret.py F23uu_0
