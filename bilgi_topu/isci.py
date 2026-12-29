"""Planları sırayla çeker: ham kare → 1920x1088 jpg → LTX-2.5 (colab/ltx_surekli.py) → 5 karelik kontrol sayfası. Plan: {"cekim":[{"id","sure","deneme":1,"hareket"}]}"""
import glob, json, os, subprocess, threading, time
from PIL import Image
K = "/content/bt"; R = "/content/bt2"; KR = K + "/kare"; C = K + "/klip"; SY = K + "/sayfa"
for d in (KR, C, SY): os.makedirs(d, exist_ok=True)


def hazirla(ad):
    a = Image.open(f"{K}/ham/{ad}").convert("RGB"); W, H = 1920, 1088; o = max(W / a.width, H / a.height); a = a.resize((round(a.width * o), round(a.height * o)), Image.LANCZOS)
    x, y = (a.width - W) // 2, (a.height - H) // 2; a.crop((x, y, x + W, y + H)).save(f"{KR}/{ad}.jpg", quality=97)


def sayfala():
    while True:
        for f in glob.glob(C + "/*_1.mp4"):
            o = f"{SY}/{os.path.basename(f)[:-6]}.jpg"
            if not os.path.exists(o): subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f, "-vf", "fps=1,scale=480:-1,tile=5x1", "-frames:v", "1", o])
        time.sleep(4)


if __name__ == "__main__":
    threading.Thread(target=sayfala, daemon=True).start(); print("ISCI HAZIR", flush=True)
    while True:
        for p in sorted(glob.glob(K + "/is/*.json")):
            j = json.load(open(p))
            for x in j["cekim"]:
                for ad in (x["id"], x["id"] + "_son"):
                    if os.path.exists(f"{K}/ham/{ad}"): hazirla(ad)
                if x.get("yenile"):
                    for f in (f"{C}/{x['id']}_1.mp4", f"{SY}/{x['id']}.jpg"):
                        if os.path.exists(f): os.replace(f, f + ".eski")
            e = dict(os.environ, HD="1")
            r = subprocess.run(["/content/ltx25/.venv/bin/python", R + "/colab/ltx_surekli.py", p, KR, C], env=e)
            if r.returncode: subprocess.run(["python3", R + "/colab/ltx_parti.py", p, KR, C], env=e)
            os.replace(p, p + ".bitti"); print("PLAN BITTI", time.strftime("%T"), flush=True)
        time.sleep(3)
