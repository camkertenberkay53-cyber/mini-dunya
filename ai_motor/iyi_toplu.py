"""Bütün klipleri tek model yüklemesiyle önden netleştirir; film_kurgu bu sırada CPU işlerini yapar ve sırası gelen klibi bekler.
Kullanım: python iyi_toplu.py PLAN.json KLASOR &   (çalıştığını /tmp/iyi_toplu.pid gösterir)"""
import json, os, re, sys, time
open("/tmp/iyi_toplu.pid", "w").write(str(os.getpid()))
import film_kurgu, iyilestir
P, K = json.load(open(sys.argv[1])), sys.argv[2]; model = iyilestir.model_yukle(); sira = []
for b in film_kurgu.diyalog_ac(P["bolumler"]):
    ad = None if b.get("atla") else b.get("dosya") or ("arazi" if b.get("tip") == "arazi" else None)
    if ad and ad not in sira and b.get("tip") in ("klip", "konusma", "arazi"): sira.append(ad)
    if ad and isinstance(b.get("ek"), str) and b["ek"] not in sira: sira.append(b["ek"])
for n, ad in enumerate(sira):
    ham = sorted(f for f in os.listdir(K) if re.fullmatch(rf"\d+_{re.escape(ad)}\.mp4", f)); iyi = os.path.join(K, f"_iyi_film_{ad}.mp4")
    if not ham or os.path.exists(iyi) and os.path.getmtime(iyi) >= os.path.getmtime(os.path.join(K, ham[0])): continue
    try: iyilestir.main(os.path.join(K, ham[0]), iyi, model); print(f"IYI_TOPLU {n + 1}/{len(sira)} {ad}", flush=True)
    except Exception as e: print("iyi_toplu atladı:", ad, type(e).__name__, str(e)[:160], flush=True)
os.remove("/tmp/iyi_toplu.pid"); print("IYI_TOPLU_TAMAM", flush=True)
