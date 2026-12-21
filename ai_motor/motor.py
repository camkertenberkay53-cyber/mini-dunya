"""AI Video Motoru (Colab): iş dosyasındaki çekimleri Wan 2.2 TI2V-5B ile üretir, zincirler, birleştirir.
Kullanım: python ai_motor/motor.py IS_DOSYASI.json WAN_DIZIN MODEL_DIZIN CIKTI_DIZIN
'ONCEKI_SON_KARE' girdisi → bir önceki klibin son karesi (kesintisiz sahne)."""
import json, os, shlex, subprocess, sys, time

IS, WAN, MODEL, CIKTI = sys.argv[1:5]
DEPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(CIKTI, exist_ok=True)
j = json.load(open(IS))
rapor = {"is": j["ad"], "cekimler": []}
onceki = None
for i, c in enumerate(j["cekimler"]):
    girdi = c["girdi"]
    if girdi == "ONCEKI_SON_KARE":
        girdi = os.path.join(CIKTI, f"{i - 1:02d}_son.jpg")
        subprocess.run(f"ffmpeg -v error -y -sseof -0.1 -i {shlex.quote(onceki)} -frames:v 1 -q:v 2 {shlex.quote(girdi)}", shell=True, check=True)
    elif not girdi.startswith("/"):
        girdi = os.path.join(DEPO, girdi)
    cikti = os.path.join(CIKTI, f"{i:02d}_{c['ad']}.mp4")
    istem = c["istem"] + (" Avoid: " + j["negatif"] if j.get("negatif") else "")
    k = (f"cd {shlex.quote(WAN)} && {sys.executable} generate.py --task ti2v-5B --size {j.get('cozunurluk', '1280*704')} "
         f"--ckpt_dir {shlex.quote(MODEL)} --offload_model True --convert_model_dtype --t5_cpu "
         f"--image {shlex.quote(girdi)} --prompt {shlex.quote(istem)} --save_file {shlex.quote(cikti)}")
    t = time.time(); r = subprocess.run(k, shell=True, capture_output=True, text=True); sn = round(time.time() - t)
    ok = r.returncode == 0 and os.path.exists(cikti)
    print(f"[{i + 1}/{len(j['cekimler'])}] {c['ad']}: {'tamam' if ok else 'HATA'} ({sn // 60} dk {sn % 60} sn)", flush=True)
    if not ok:
        print(r.stderr[-2500:]); rapor["cekimler"].append({"ad": c["ad"], "hata": r.stderr[-800:]}); break
    rapor["cekimler"].append({"ad": c["ad"], "sn": sn, "dosya": cikti}); onceki = cikti
# birleştir (zincir klipler kesintisiz akar: sert kesme yok)
ok_klipler = [x["dosya"] for x in rapor["cekimler"] if "dosya" in x]
if ok_klipler:
    liste = os.path.join(CIKTI, "liste.txt"); open(liste, "w").write("".join(f"file '{p}'\n" for p in ok_klipler))
    son = os.path.join(CIKTI, f"{j['ad']}.mp4")
    subprocess.run(f"ffmpeg -v error -y -f concat -safe 0 -i {liste} -c:v libx264 -crf 17 -pix_fmt yuv420p {son}", shell=True)
    rapor["sonuc"] = son
json.dump(rapor, open(os.path.join(CIKTI, "rapor.json"), "w"), ensure_ascii=False, indent=1)
print("SONUC", rapor.get("sonuc"))
