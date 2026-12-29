"""Ankara kurgusundaki her klip için görüntüye uyan sahne sesi (HunyuanVideo-Foley) → isler/ankara_1402/foley/<klip>.wav. Ekran kartı ister: klipler BİTİNCE çalıştır.
python3 colab/foley_ankara.py [say]"""
import glob, json, os, re, subprocess, sys
A = "/content/drive/MyDrive/BILGI_TOPU/motor"; I = A + "/cikti/prova/izle"; C = A + "/isler/ankara_1402/foley"; D = os.path.dirname(os.path.abspath(__file__)) + "/../ai_motor"; Z = D + "/kutuphane/duzenler/"
oku = lambda y: json.load(open(y, encoding="utf-8")); T = {}
for f in sorted(glob.glob(Z + "ankara_film*.json") + glob.glob(Z + "ankara_ana*.json") + [Z + "ankara_drone.json"]):
    for x in oku(f): T[x["id"]] = (x.get("k", "") + ". " + x.get("h", "")).replace("devam: ", "")
ids = list(dict.fromkeys(re.split(r"[+:]", m)[0] for v in oku(Z + "ankara_kurgu2.json").values() for m in v.split() if m[:2] not in ("H:", "K:")))
SES = [("elephant", "heavy elephant footsteps and trumpeting"), (r"charg|gallop|chas|racing|speed(?! )|ride hard", "many horses galloping on dry soil, harness and stirrup jingle"), ("stand|wait|still|shift", "horses snorting and shifting their hooves, harness jingle, quiet waiting army"), ("arch|arrow", "bow strings and arrows whistling"), ("melee|clash|fight", "swords, shields and armour clashing, distant shouts"),
       ("snow|winter", "cold wind, footsteps in snow"), (r"\bnight|torch|campfire|bonfire", "crackling fire, quiet camp at night"), ("stream|river|water", "shallow stream, men and horses drinking"), ("march|column|infantry|soldiers", "thousands of marching boots, cloth and metal rattle"), ("wind|plain|valley", "open wind over dry grass")]
os.makedirs(C, exist_ok=True); L, yok = [], []
for k in ids:
    y = f"{I}/drone_{k}.mp4"
    if not os.path.exists(y): yok.append(k); continue
    if os.path.exists(f"{C}/{k}.wav"): continue
    b = k.rsplit("_", 1)[0]; t = T.get(b) or T.get(b.rstrip("u"), ""); s = [a for r, a in SES if re.search(r, re.split(r"natural real-time speed", t.lower())[0])][:3] or ["open wind over a dry plain, distant army"]
    L.append(dict(video=y, cikti=f"{C}/{k}.wav", istem="Realistic film sound effects: " + ", ".join(s) + ". Natural outdoor recording, no music, no speech."))
print("SES YAPILACAK", len(L), "· klibi eksik", len(yok))
if "say" in sys.argv: [print(os.path.basename(x["cikti"]), "|", x["istem"][30:120]) for x in L[:12]]; sys.exit()
json.dump(L, open("/content/foley_ankara.json", "w")); sys.exit(subprocess.run([sys.executable, D + "/foley_uret.py", "/content/foley_ankara.json"]).returncode if L else 0)
