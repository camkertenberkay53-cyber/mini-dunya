"""AI Video Motoru (Colab): iş dosyasındaki çekimleri Wan 2.2 veya LTX ile üretir (çekim başına "model": "wan"|"ltx"), zincirler, birleştirir.
Kullanım: python ai_motor/motor.py IS_DOSYASI.json WAN_DIZIN MODEL_DIZIN CIKTI_DIZIN
'ONCEKI_SON_KARE' girdisi → bir önceki klibin son karesi (kesintisiz sahne)."""
import json, os, shlex, subprocess, sys, time

IS, WAN, MODEL, CIKTI = sys.argv[1:5]
DEPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(CIKTI, exist_ok=True)
j = json.load(open(IS))
rapor = {"is": j["ad"], "cekimler": []}

# Model yönlendirici (AI yönetmen kuralı): her çekimi o işte daha iyi olan modele verir.
# Başlangıç kuralları araştırmaya dayanır; testlerin kalite puanları geldikçe güncellenecek (ai_motor/model_kurallari.json).
KURAL_YOL = os.path.join(DEPO, "ai_motor", "model_kurallari.json")
KURAL = json.load(open(KURAL_YOL)) if os.path.exists(KURAL_YOL) else {}


def model_sec(c):
    if c.get("model") in ("wan", "ltx"):
        return c["model"], "elle seçildi"
    plan = c.get("plan", "orta"); sure = float(c.get("sure", 5)); metin = c["istem"].lower()
    if sure > 5.5:
        return "ltx", "5 sn'den uzun tek parça çekim (LTX uzun klip üretir)"
    if c.get("ses"):
        return "ltx", "sesli üretim istendi (LTX-2 ses + görüntü)"
    for anahtar, mdl in KURAL.get("anahtar", {}).items():
        if anahtar in metin:
            return mdl, f"istemde '{anahtar}' geçiyor"
    return KURAL.get("plan", {"genis": "ltx", "gecis": "ltx", "atmosfer": "ltx", "orta": "wan", "yakin": "wan", "detay": "wan"}).get(plan, "wan"), f"plan türü: {plan}"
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
    model, neden = model_sec(c)
    print(f"→ {c['ad']}: {model} ({neden})", flush=True)
    if model == "ltx":
        en, boy = [int(x) for x in j.get("cozunurluk", "1280*704").split("*")]
        k = (f"{sys.executable} {shlex.quote(os.path.join(DEPO, 'ai_motor', 'ltx_uret.py'))} {shlex.quote(girdi)} {shlex.quote(cikti)} "
             f"{shlex.quote(c['istem'])} {shlex.quote(j.get('negatif', ''))} {c.get('sure', 5)} {en} {boy}")
    else:
        k = (f"cd {shlex.quote(WAN)} && {sys.executable} generate.py --task ti2v-5B --size {j.get('cozunurluk', '1280*704')} "
             f"--ckpt_dir {shlex.quote(MODEL)} --offload_model True --convert_model_dtype --t5_cpu "
             f"--image {shlex.quote(girdi)} --prompt {shlex.quote(istem)} --save_file {shlex.quote(cikti)}")
    t = time.time(); r = subprocess.run(k, shell=True, capture_output=True, text=True); sn = round(time.time() - t)
    ok = r.returncode == 0 and os.path.exists(cikti)
    if not ok and not c.get("model"):
        diger = "wan" if model == "ltx" else "ltx"
        print(f"   {model} başarısız → {diger} ile yeniden deneniyor", flush=True)
        c2 = dict(c, model=diger); model = diger
        if diger == "ltx":
            en, boy = [int(x) for x in j.get("cozunurluk", "1280*704").split("*")]
            k = (f"{sys.executable} {shlex.quote(os.path.join(DEPO, 'ai_motor', 'ltx_uret.py'))} {shlex.quote(girdi)} {shlex.quote(cikti)} "
                 f"{shlex.quote(c['istem'])} {shlex.quote(j.get('negatif', ''))} {c.get('sure', 5)} {en} {boy}")
        else:
            k = (f"cd {shlex.quote(WAN)} && {sys.executable} generate.py --task ti2v-5B --size {j.get('cozunurluk', '1280*704')} "
                 f"--ckpt_dir {shlex.quote(MODEL)} --offload_model True --convert_model_dtype --t5_cpu "
                 f"--image {shlex.quote(girdi)} --prompt {shlex.quote(istem)} --save_file {shlex.quote(cikti)}")
        r = subprocess.run(k, shell=True, capture_output=True, text=True); sn = round(time.time() - t)
        ok = r.returncode == 0 and os.path.exists(cikti)
    print(f"[{i + 1}/{len(j['cekimler'])}] {c['ad']} ({model}): {'tamam' if ok else 'HATA'} ({sn // 60} dk {sn % 60} sn)", flush=True)
    if model == "ltx": print("\n".join(l for l in r.stdout.splitlines() if "LTX" in l))
    if not ok:
        print(r.stderr[-2500:]); rapor["cekimler"].append({"ad": c["ad"], "hata": r.stderr[-800:]}); break
    rapor["cekimler"].append({"ad": c["ad"], "model": model, "sn": sn, "dosya": cikti}); onceki = cikti
# birleştir (zincir klipler kesintisiz akar: sert kesme yok)
ok_klipler = [x["dosya"] for x in rapor["cekimler"] if "dosya" in x]
if ok_klipler:
    liste = os.path.join(CIKTI, "liste.txt"); open(liste, "w").write("".join(f"file '{p}'\n" for p in ok_klipler))
    son = os.path.join(CIKTI, f"{j['ad']}.mp4")
    esit = []
    for n_, p_ in enumerate(ok_klipler):
        q_ = os.path.join(CIKTI, f"_esit_{n_:02d}.mp4")
        subprocess.run(f"ffmpeg -v error -y -i {shlex.quote(p_)} -vf scale=1280:704:flags=lanczos,fps=24,format=yuv420p -an -c:v libx264 -crf 16 {q_}", shell=True)
        esit.append(q_)
    open(liste, "w").write("".join(f"file '{p}'\n" for p in esit))
    subprocess.run(f"ffmpeg -v error -y -f concat -safe 0 -i {liste} -c copy {son}", shell=True)
    rapor["sonuc"] = son
json.dump(rapor, open(os.path.join(CIKTI, "rapor.json"), "w"), ensure_ascii=False, indent=1)
print("SONUC", rapor.get("sonuc"))
