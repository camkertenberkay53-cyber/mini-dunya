#!/bin/bash
# Gözle kontrolde kusurlu bulunan çekimleri düzeltilmiş istemle yeniden üretir (klipler bitince, modeller hazırken).
# Kullanım: IS=otlukbeli_savasi bash yeniden.sh DUZELT.json     DUZELT: {"s028": {"kare_istem": "...", "istem": "..."}, ...}
K=/content/drive/MyDrive/BILGI_TOPU/motor; C=$K/cikti/$IS; D=$1
exec >> $K/cikti/v3.log 2>&1
echo "YENIDEN_BASLA $(date)"
rm -rf /content/md_y && git clone -q --depth 1 -b kaggle-gpu-test https://github.com/camkertenberkay53-cyber/mini-dunya /content/md_y && cd /content/md_y
export USE_FLAX=0 USE_JAX=0 USE_TF=0 PYTHONUNBUFFERED=1
export LTX_PY=/content/ltx_env/bin/python WAN14_PY=/content/lx_env/bin/python TUM_MODEL=wan
AD=$(python3 - "$K/isler/$IS/is.json" ai_motor/isler/$IS.json "$D" "$C" <<'PY'
import json, os, shutil, sys
kaynak, hedef, duz, C = sys.argv[1:5]
j, d = json.load(open(kaynak)), json.load(open(duz))
E = os.path.join(C, "_eski"); os.makedirs(E, exist_ok=True)
for i, c in enumerate(j["cekimler"]):
    if c["ad"] in d:
        c.update(d[c["ad"]]); c["tohum"] = int(c.get("tohum", 7)) + 503
        for f in (f"{i:02d}_{c['ad']}.mp4", f"{i:02d}_kare.jpg", f"{i:02d}_kare.jpg.hakem.json"):
            if os.path.exists(os.path.join(C, f)):
                shutil.move(os.path.join(C, f), os.path.join(E, "y_" + f))
json.dump(j, open(hedef, "w"), ensure_ascii=False)
print(" ".join(d))
PY
)
echo "yeniden çekilecek: $AD"
RAKIP=0 KIMLIK=0 $LTX_PY ai_motor/on_kare.py ai_motor/isler/$IS.json $C 2>&1 | grep --line-buffered -vE "Warning|warn|it/s\]"
YALNIZ="$AD" IYILESTIR=0 HD=0 python ai_motor/motor.py ai_motor/isler/$IS.json /content/Wan2.2 /content/Wan2.2-TI2V-5B $C 2>&1 | grep --line-buffered -vE "Warning|warn|INFO"
# yeniden üretim olmadıysa eskisi geri gelsin
for f in $C/_eski/y_*; do b=$(basename $f); h=$C/${b#y_}; [ -e "$h" ] || cp "$f" "$h"; done
echo "YENIDEN_BITTI $(date)"
