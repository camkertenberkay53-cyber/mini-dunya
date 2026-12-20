"""Kaggle çekirdeği — Malazgirt fragmanı. MOD: 'onizleme' (her çekimden 1 kare) | 'tam' (3 çekim × KARE kare → mp4)."""
import json, os, re, subprocess, time, urllib.request

MOD = "__MOD__"
CALISMA = "/kaggle/working"
os.makedirs(CALISMA, exist_ok=True)
log = {"mod": MOD}
def kos(k, **kw):
    r = subprocess.run(k, shell=True, capture_output=True, text=True, **kw)
    return r.returncode, (r.stdout or "")[-3000:], (r.stderr or "")[-3000:]
log["gpu"] = kos("nvidia-smi --query-gpu=name,memory.total --format=csv")[1]
idx = urllib.request.urlopen("https://download.blender.org/release/Blender4.2/").read().decode()
v = sorted(set(re.findall(r"blender-4\.2\.(\d+)-linux-x64\.tar\.xz", idx)), key=int)[-1]
dosya = f"blender-4.2.{v}-linux-x64.tar.xz"
kos(f"wget -q https://download.blender.org/release/Blender4.2/{dosya} -O /tmp/b.tar.xz && tar -xf /tmp/b.tar.xz -C /tmp")
B = f"/tmp/{dosya[:-7]}/blender"
kos("apt-get -qq install -y libegl1 libgl1 libxkbcommon0 libsm6 libxi6 libxrender1 >/dev/null 2>&1")
open("/tmp/sahne.py", "w").write(r'''__SAHNE__''')
os.makedirs("/tmp/ortak", exist_ok=True)
open("/tmp/ortak/varlik.py", "w").write(r'''__VARLIK__''')
open("/tmp/ortak/cevre.py", "w").write(r'''__CEVRE__''')
open("/tmp/ortak/birlik.py", "w").write(r'''__BIRLIK__''')
os.environ.update({"ORTAK": "/tmp/ortak", "BIYOM": "bozkir", "VARLIK_ONBELLEK": "/tmp/ph"})
KARE, OLCEK, ORNEK = 144, 67, 10
for c in ("A", "B", "C"):
    t = time.time()
    tek = "2,72,142" if MOD == "onizleme" else ""
    rc, out, err = kos(f"{B} -b --factory-startup -noaudio --python /tmp/sahne.py -- /tmp/kare {c} {KARE} {OLCEK} {ORNEK} {tek}",
                       timeout=4 * 3600)
    log[c] = {"rc": rc, "sn": round(time.time() - t, 1), "son": [l for l in out.splitlines() if l.startswith(("kare", "SONUC"))][-4:],
              "hata": err[-600:] if rc else ""}
    print(c, log[c], flush=True)
    if MOD == "tam":
        kos(f"ffmpeg -v error -y -framerate 24 -i /tmp/kare/{c}_%04d.jpg -vf scale=1920:1080:flags=lanczos "
            f"-c:v libx264 -crf 17 -preset medium -pix_fmt yuv420p {CALISMA}/cekim_{c}.mp4")
        kos(f"cp /tmp/kare/{c}_0072.jpg {CALISMA}/")
    else:
        kos(f"cp /tmp/kare/{c}_*.jpg {CALISMA}/")
    kos(f"cp /tmp/kare/sonuc_{c}.json {CALISMA}/")
json.dump(log, open(f"{CALISMA}/kaggle_log.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(log, ensure_ascii=False)[:3000])
