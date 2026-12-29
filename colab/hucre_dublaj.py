# Tek hücre: Ankara filminin İngilizce sesini ve iki altyazısını üretir (GPU kullanmaz, Demucs işlemcide ~10-20 dk)
import json, os, shutil, subprocess
from google.colab import drive, userdata
drive.mount("/content/drive")
if not os.path.exists("/root/.gemini_anahtar"):
    with open(os.open("/root/.gemini_anahtar", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: f.write(userdata.get("GEMINI_API_KEY").strip())
R = "/content/bt3"; M = "/content/drive/MyDrive/"; Y = M + "BILGI_TOPU/2_ANKARA_1402/"; C = Y + "6_INGILIZCE"; os.makedirs(C, exist_ok=True)
if not os.path.isdir(R): subprocess.run(["git", "clone", "-q", "--depth", "1", "-b", "bilgi-topu", "https://github.com/camkertenberkay53-cyber/mini-dunya", R], check=True)
subprocess.run("git fetch -q --depth 1 origin bilgi-topu && git reset -q --hard origin/bilgi-topu; pip -q install demucs soundfile 2>&1 | tail -1", shell=True, cwd=R)
S = json.load(open(M + "BILGI_TOPU/motor/isler/ankara_1402/anlatim_sure.json")); E = json.load(open(R + "/ai_motor/kutuphane/dublaj/ankara_anlatim_en.json")); T = {x["id"]: x["metin"] for x in json.load(open(R + "/ai_motor/kutuphane/duzenler/ankara_anlatim.json"))}
assert [x["id"] for x in S] == [x["id"] for x in E]; b = [x["bas"] + 1.5 for x in S] + [S[-1]["bas"] + S[-1]["sure"] + 3.5]
D = dict(film="ankara_1402", sure=667.4, dil="en", konusma=[], satir=[dict(bas=round(b[i], 2), son=round(b[i + 1], 2), ton=x["ton"], metin=x["metin"]) for i, x in enumerate(E)]); json.dump(D, open(R + "/ankara_en.json", "w"), ensure_ascii=False, indent=1); shutil.copy(R + "/ankara_en.json", C)
F = "/content/ankara_v3.mp4"; os.path.exists(F) or shutil.copy(Y + "5_FILM/ANKARA_1402_v3_HAFIF_1080p.mp4", F)
# Türkçe altyazı: her paragraf cümlelere bölünür, süre harf sayısına göre dağılır
import re
z = lambda t: "%02d:%02d:%02d,%03d" % (t // 3600, t % 3600 // 60, t % 60, round(t % 1 * 1000) % 1000); L = []
for x in S:
    P = []
    for c in re.split(r"(?<=[.!?:])\s+", T[x["id"]]):
        while len(c) > 84: k = c.rfind(" ", 0, 84); P.append(c[:k]); c = c[k + 1:]
        P.append(c)
    t = x["bas"] + 1.5; h = sum(map(len, P))
    for c in P: u = t + x["sure"] * len(c) / h; L.append((t, u, c)); t = u
open(C + "/ankara_1402_TR.srt", "w").write("".join(f"{i + 1}\n{z(a)} --> {z(u)}\n{c}\n\n" for i, (a, u, c) in enumerate(L)))
p = subprocess.Popen(["python3", "-u", "colab/dublaj.py", "ankara_en.json", F, C], cwd=R, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
for s in p.stdout:
    if "%|" not in s and s.strip(): print(s.strip()[:300], flush=True)
print("CIKIS", p.wait(), os.listdir(C))
