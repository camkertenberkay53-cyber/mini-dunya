"""Kaggle çekirdeği: Blender 4.2 LTS indir, GPU bilgisini kaydet, sahne.py'yi çalıştır, çıktıları /kaggle/working'e yaz."""
import json, os, re, subprocess, time, urllib.request

CALISMA = "/kaggle/working"
os.makedirs(CALISMA, exist_ok=True)
log = {}
def kos(k, **kw):
    r = subprocess.run(k, shell=True, capture_output=True, text=True, **kw)
    return r.returncode, (r.stdout or "")[-4000:], (r.stderr or "")[-4000:]

log["nvidia_smi"] = kos("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv")[1]
t0 = time.time()
idx = urllib.request.urlopen("https://download.blender.org/release/Blender4.2/").read().decode()
surumler = sorted(set(re.findall(r"blender-4\.2\.(\d+)-linux-x64\.tar\.xz", idx)), key=int)
dosya = f"blender-4.2.{surumler[-1]}-linux-x64.tar.xz"
kos(f"wget -q https://download.blender.org/release/Blender4.2/{dosya} -O /tmp/b.tar.xz && tar -xf /tmp/b.tar.xz -C /tmp")
blender = f"/tmp/{dosya[:-7]}/blender"
log["indirme_sn"] = round(time.time() - t0, 1); log["blender"] = dosya
kos("apt-get -qq install -y libegl1 libgl1 libxkbcommon0 libsm6 libxi6 libxrender1 >/dev/null 2>&1")
sahne = os.path.join(os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else ".", "sahne.py")
SAHNE_KODU = r'''__SAHNE__'''
open("/tmp/sahne.py", "w").write(SAHNE_KODU)
t1 = time.time()
rc, out, err = kos(f"{blender} -b --factory-startup -noaudio --python /tmp/sahne.py -- {CALISMA}", timeout=3000)
log["blender_rc"] = rc; log["toplam_sn"] = round(time.time() - t1, 1)
log["stdout_son"] = out[-2500:]; log["stderr_son"] = err[-2500:]
json.dump(log, open(os.path.join(CALISMA, "kaggle_log.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(log, ensure_ascii=False)[:3000])
