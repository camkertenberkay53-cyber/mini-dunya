"""ltx_parti'nin aynısı, ama model bellekte kalır: her klipte 65 GB yeniden okunmaz (kart boş beklemez). Sonuç aynı tohumla aynıdır.
/content/ltx25/.venv/bin/python colab/ltx_surekli.py PLAN.json KARELER CIKTI    hata olursa kalan klipleri ltx_parti.py tamamlar"""
import json, os, sys, time, traceback
B = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, B); PL, KR, C = map(os.path.abspath, sys.argv[1:4]); sys.argv = [sys.argv[0], PL, KR, C]
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True"); import ltx_parti as LP
os.chdir(LP.D); import torch, ltx_pipelines.distilled as D
from ltx_core.loader.registry import ModelRegistry
R = ModelRegistry();      # ağırlık bellekte TUTULMAZ: 117 GB sınırlı kartta işlemcide fp8 çevirisi 2,5 dk takıldı (28 Aralık); yalnız açılış ve iskelet tekrarı kalkar
ASIL = D.DistilledPipeline; H = {}


def boru(**k):
    if "p" not in H: H["p"] = ASIL(registry=R, **k)
    return H["p"]


D.DistilledPipeline = boru; hata = 0
for x in LP.P["cekim"]:
    o = f"{C}/{x['id']}_1.mp4"
    if os.path.exists(o): continue
    if x.get("onceki") and os.path.exists(f"{C}/{x['onceki']}_1.mp4"):      # kesintisiz sahne: önceki klibin son karesinden sürer
        import subprocess; subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-sseof", "-0.3", "-i", f"{C}/{x['onceki']}_1.mp4", "-update", "1", "-q:v", "1", f"{KR}/{x['id']}.jpg"])
    if not os.path.exists(f"{KR}/{x['id']}.jpg"): print("KARE YOK", x["id"], flush=True); continue
    k = LP.komut(x, 1); g = k.index("ltx_pipelines.distilled"); a = k[g + 1:]; q = a.index("--output-path"); t = time.time(); gec = f"{C}/.{x['id']}.mp4"; a[q + 1] = gec; sys.argv = ["distilled"] + a
    try: D.main(); os.replace(gec, o); print("TAMAM", x["id"], 1, round(time.time() - t), "sn", flush=True)
    except Exception: hata += 1; print("OLMADI", x["id"], traceback.format_exc()[-500:], flush=True); torch.cuda.empty_cache()
    if hata >= 2: sys.exit(1)
print("PARTI_BITTI", flush=True)
