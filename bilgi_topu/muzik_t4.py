"""Colab T4: muzik_plan.json parçalarını besteler (ACE-Step 1.5), kiralık makinenin aktarım sunucusuna koyar; oradan Drive'a taşınır. globals: U"""
import json, os, subprocess, urllib.request as u
for ad, sn, ist in json.load(open("/content/bt/bilgi_topu/muzik_plan.json"))["muzik"]:
    w = f"/content/mz_{ad}.wav"; m = f"/content/muzik_{ad}_1.mp4"
    if not os.path.exists(w):
        r = subprocess.run(["python3", "/content/bt/ai_motor/muzik_uret.py", w, str(sn), ist], capture_output=True, text=True)
        if not os.path.exists(w): print("OLMADI", ad, (r.stdout + r.stderr)[-500:], flush=True); continue
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=64x64:r=24", "-i", w, "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "320k", m]); b = open(m, "rb").read()
    try: print(ad, u.urlopen(u.Request(U + f"/klip/muzik_{ad}_1.mp4", data=b, method="PUT", headers={"User-Agent": "Mozilla/5.0"}), timeout=180).status, len(b) // 1000, "KB", flush=True)
    except Exception as e: print("gonderilemedi", ad, e, flush=True)
print("MUZIK BITTI", flush=True)
