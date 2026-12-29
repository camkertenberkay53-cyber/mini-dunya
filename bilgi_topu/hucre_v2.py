"""Colab: eksik klip kalmayınca (ya da makine 10 dk yanıt vermeyince) kiralık makineyi sildirir, filmi kurar, Drive'a koyar. globals: U, H (Drive klip öneki), SD (sesler)"""
import json, os, shutil, subprocess, sys, time, glob
import urllib.request as u
D = os.path.dirname(os.path.dirname(H)); KL = "/content/kl"; son = time.time(); t0 = time.time(); once = -1
if not os.path.exists("/content/dinlendi"):
    r = subprocess.run([sys.executable, "/content/bt/bilgi_topu/ses_v2.py", SD], capture_output=True, text=True); print(*[s for s in r.stdout.split("\n") if s.startswith(("BAK", "DINLEME", "SURELER", "dinleme"))], sep="\n", flush=True); open("/content/dinlendi", "w").write("1")
while True:
    subprocess.run("cd /content/bt && git fetch -q --depth 1 origin bilgi-topu && git reset -q --hard FETCH_HEAD", shell=True); g = json.load(open("/content/bt/bilgi_topu/gerekli.json")); eksik = [x for x in g if not os.path.exists(f"{H}{x}_1.mp4")]
    try: u.urlopen(u.Request(U + "/durum", headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read(); son = time.time()
    except Exception: pass
    if len(eksik) != once: once = len(eksik); print(time.strftime("%T"), "kalan", once, eksik[:4], flush=True)
    if not eksik or time.time() - son > 600 or time.time() > 1798588800: break      # en geç 03:00
    time.sleep(30)
if [x for x in eksik if not x.startswith("BEKLE")] == [] or time.time() > 1798588800:
    try: print("makine sil", u.urlopen(u.Request(U + "/sil", data=b"", method="POST", headers={"User-Agent": "Mozilla/5.0"}), timeout=60).status, flush=True)
    except Exception as e: print("sil", e, flush=True)
for f in glob.glob(H + "*.mp4"):
    y = KL + "/" + os.path.basename(f)
    if not os.path.exists(y) or os.path.getsize(y) != os.path.getsize(f): shutil.copy(f, y)
n = 2 + len(glob.glob(D + "/BT_GUNES_FILM_v2*_1080p.mp4")); ad = "BT_GUNES_FILM_v2" + ("" if n == 2 else f"_{n - 1}"); shutil.rmtree("/tmp/kurgu", ignore_errors=True); os.makedirs("/tmp/kurgu")
p = subprocess.Popen([sys.executable, "/content/bt/bilgi_topu/kurgu_v2.py", KL, "/content/film2.mp4", SD, KL], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(os.environ, ONAYAR="veryfast", DEPO="/content/depo", PARALEL=str(max(2, os.cpu_count() // 2))))
for s in p.stdout: print(s.rstrip()[:900], flush=True)
p.wait(); shutil.copy("/content/film2.mp4", f"{D}/{ad}_1080p.mp4"); shutil.copy("/content/film2_harita.txt", f"{D}/{ad}_harita.txt"); print("DRIVE 1080", time.strftime("%T"), flush=True)
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", "/content/film2.mp4", "-vf", "scale=1280:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-c:a", "copy", "-movflags", "+faststart", "/content/f720.mp4"]); shutil.copy("/content/f720.mp4", f"{D}/{ad}_720p.mp4"); shutil.copy("/content/film2_harita.txt", "/content/film_harita.txt"); print("HEPSI TAMAM", ad, round((time.time() - t0) / 60), "dk", flush=True)
