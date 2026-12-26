"""Plan değişince /content/k2'deki hazır parçaları yeni sıra numarasına taşır (boşuna yeniden çizilmesin). python3 colab/k2_tasi.py   (KURMA açıkken)"""
import os, re, sys
sys.path.insert(0, "/content/md2/ai_motor"); os.chdir("/content/md2"); import kurgu2 as K
L = K.zamanla()[0]; E = {}
for f in sorted(os.listdir(K.G)):
    m = re.match(r"(\d{3})_(.+\.mp4)$", f)
    if m and not f.endswith(".g.mp4"): os.rename(f"{K.G}/{f}", f"{K.G}/ESKI__{f}"); E.setdefault(m[2], []).append(f"{K.G}/ESKI__{f}")
n = 0
for i, o in enumerate(L):
    k = f"{o['ad']}_{o['kare']}{'_' + o['kart'] if o.get('kart') else ''}.mp4"
    if E.get(k): os.rename(E[k].pop(0), f"{K.G}/{i:03d}_{k}"); n += 1
[os.remove(y) for v in E.values() for y in v]; print(f"taşındı {n}/{len(L)}", [o["ad"] for o in L if False], K.zamanla()[2])
