"""AI Video Motoru (Colab): iş dosyasındaki çekimleri Wan 2.2 veya LTX ile üretir (çekim başına "model": "wan"|"ltx"), zincirler, birleştirir.
Kullanım: python ai_motor/motor.py IS_DOSYASI.json WAN_DIZIN MODEL_DIZIN CIKTI_DIZIN
'ONCEKI_SON_KARE' girdisi → bir önceki klibin son karesi (kesintisiz sahne)."""
import shutil, json, os, shlex, subprocess, sys, time

IS, WAN, MODEL, CIKTI = sys.argv[1:5]
DEPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(CIKTI, exist_ok=True)
j = json.load(open(IS))
rapor = {"is": j["ad"], "cekimler": []}

# Model yönlendirici (AI yönetmen kuralı): her çekimi o işte daha iyi olan modele verir.
# Başlangıç kuralları araştırmaya dayanır; testlerin kalite puanları geldikçe güncellenecek (ai_motor/model_kurallari.json).
KURAL_YOL = os.path.join(DEPO, "ai_motor", "model_kurallari.json")
KURAL = json.load(open(KURAL_YOL)) if os.path.exists(KURAL_YOL) else {}


ISTAT_YOL = os.path.join(os.path.dirname(CIKTI.rstrip("/")), "..", "model_istatistik.json")   # Drive'da kalıcı öğrenme
ISTAT_YOL = os.path.abspath(ISTAT_YOL)
ISTAT = json.load(open(ISTAT_YOL)) if os.path.exists(ISTAT_YOL) else {}
YENIDEN_SAYAC = [0]   # hakem kaynaklı yeniden çekim sayısı (film başına sınırlı)


def ogrenilmis(plan):
    """Her model bu plan türünde en az 3 kez puanlandıysa, ortalama hakem puanı yüksek olan model."""
    d = ISTAT.get(plan, {})
    if all(len(d.get(m_, [])) >= 3 for m_ in ("wan", "ltx")):
        ort = {m_: round(sum(d[m_]) / len(d[m_]), 1) for m_ in ("wan", "ltx")}
        return max(ort, key=ort.get), ort
    return None, None


def kesif(plan, kural_modeli):
    """Deneyim toplama: bir modelin bu plan türünde hiç/az puanı varsa ara sıra (her 3. çekimde) onu seç.
    Fazladan üretim yok; yalnız seçim değişir."""
    d = ISTAT.get(plan, {}); diger = "wan" if kural_modeli == "ltx" else "ltx"
    n_ = sum(len(v) for v in d.values())
    if len(d.get(diger, [])) < 3 and n_ % 3 == 2:
        return diger
    return None


def model_sec(c):
    # Ücretli kahraman çekim (Gemini Omni): yalnız OMNI=1 açıkken ve çekim 'kahraman' işaretliyse (bütçe kapısı omni_uret.py'de)
    if os.environ.get("OMNI") == "1" and (c.get("kahraman") or c.get("model") == "omni"):
        return "omni", "kahraman çekim: Gemini Omni (ücretli, haftalık tavanlı; olmazsa Wan)"
    if os.environ.get("TUM_MODEL") in ("wan", "ltx"):
        return os.environ["TUM_MODEL"], "ortam: TUM_MODEL (tüm çekimler aynı model)"
    if c.get("model") in ("wan", "ltx"):
        return c["model"], "elle seçildi"
    m_, ort = ogrenilmis(c.get("plan", "orta"))
    if m_:
        return m_, f"öğrenilmiş: bu plan türünde ortalama hakem puanı {ort}"
    plan = c.get("plan", "orta"); sure = float(c.get("sure", 5)); metin = c["istem"].lower()
    if sure > 5.5:
        return "ltx", "5 sn'den uzun tek parça çekim (LTX uzun klip üretir)"
    if c.get("ses"):
        return "ltx", "sesli üretim istendi (LTX-2 ses + görüntü)"
    for anahtar, mdl in KURAL.get("anahtar", {}).items():
        if anahtar in metin:
            return mdl, f"istemde '{anahtar}' geçiyor"
    km = KURAL.get("plan", {"genis": "ltx", "gecis": "ltx", "atmosfer": "ltx", "orta": "wan", "yakin": "wan", "detay": "wan"}).get(plan, "wan")
    k2 = kesif(plan, km)
    if k2:
        return k2, f"plan türü: {plan} — deneyim toplama turu ({k2} bu türde az puanlandı)"
    return km, f"plan türü: {plan}"
onceki = None
# Eleştirmenin bozuk bulduğu çekimler (yeniden.json): yalnız bunlar yeni tohumla bir kez daha üretilir
_YL = os.environ.get("YENIDEN_LISTE")
YENIDEN_SET = set(json.load(open(_YL))) if _YL and os.path.exists(_YL) else set()
# SONDAN=1: ikinci makine sondan başa gider, birinci makine baştan gelir; ortada buluşunca bu makine durur (kurguyu birinci yapar).
SONDAN = os.environ.get("SONDAN") == "1"


def _birincinin_isi(i):
    """Birinci makine sırayla gittiğinden en küçük numaralı eksik klip şu an onda üretiliyordur (bir sonrakini de ona bırak)."""
    eksik = [k for k, x in enumerate(j["cekimler"]) if not x.get("sadece_kare") and not x.get("konusma") and x["ad"] not in ATLA
             and not os.path.exists(os.path.join(CIKTI, f"{k:02d}_{x['ad']}.mp4"))]
    return i in eksik[:1]


ATLA = set(os.environ.get("ATLA", "").split())
SIRA = list(enumerate(j["cekimler"]))
if SONDAN:
    SIRA = [(i, c) for i, c in reversed(SIRA) if not c.get("sadece_kare") and not c.get("konusma") and c["ad"] not in ATLA
            and c.get("girdi") != "ONCEKI_SON_KARE"]
YALNIZ = set(os.environ.get("YALNIZ", "").split())     # yalnız bu çekimler (yeniden çekim listesi)
if YALNIZ:
    SIRA = [(i, c) for i, c in SIRA if c["ad"] in YALNIZ]
for i, c in SIRA:
    if SONDAN and not os.path.exists(os.path.join(CIKTI, f"{i:02d}_{c['ad']}.mp4")) and _birincinin_isi(i):
        print("SONDAN_TAMAM: iki makine buluştu, kalan birincide", flush=True); break
    _hazir = os.path.join(CIKTI, f"{i:02d}_{c['ad']}.mp4")
    if c["ad"] in YENIDEN_SET:
        for _f in (_hazir, os.path.join(CIKTI, f"{i:02d}_kare.jpg"), os.path.join(CIKTI, f"_iyi_film_{c['ad']}.mp4")):
            if os.path.exists(_f):
                os.remove(_f)
        c["tohum"] = int(c.get("tohum", 7)) + 101
        print(f"   eleştirmen: {c['ad']} yeniden üretilecek (yeni tohum {c['tohum']})", flush=True)
    if os.path.exists(_hazir) and os.path.getsize(_hazir) > 10000 and not os.environ.get("YENIDEN"):   # devam: biten çekimi atla
        print(f"[{i + 1}/{len(j['cekimler'])}] {c['ad']}: zaten var, atlandı", flush=True)
        rapor["cekimler"].append({"ad": c["ad"], "dosya": _hazir, "atlandi": True}); onceki = _hazir
        continue
    girdi = c.get("girdi", "")
    if c.get("arazi"):                            # arazi dron çekimi: ön çekimin gerçekçileştirdiği kare (yoksa ham 3B iskelet)
        girdi = os.path.join(CIKTI, f"{i:02d}_kare.jpg")
        if not os.path.exists(girdi):
            sp = girdi + ".spec.json"; json.dump(c["arazi"], open(sp, "w"), ensure_ascii=False)
            subprocess.run([sys.executable, os.path.join(DEPO, "ai_motor", "arazi_3b.py"), "--kare", sp, girdi],
                           env=dict(os.environ, ARAZI_W="1920", ARAZI_H="1056"))
        if not os.path.exists(girdi):
            print(f"[{i + 1}/{len(j['cekimler'])}] {c['ad']}: arazi karesi yok, atlandı", flush=True)
            rapor["cekimler"].append({"ad": c["ad"], "hata": ["arazi karesi yok"]}); continue
    if c.get("kare_istem") and girdi != "ONCEKI_SON_KARE":   # başlangıç karesini açık görsel modelle üret (FLUX.1-schnell)
        en, boy = [int(x) for x in (os.environ.get("COZUNURLUK") or j.get("cozunurluk", "1280*704")).split("*")]
        if c.get("sadece_kare"):
            en, boy = (1088, 1920) if j.get("dikey") else (1920, 1088)   # canlı fotoğraf: tam 1080p kare (dikeyde 9:16)
        kare = os.path.join(CIKTI, f"{i:02d}_kare.jpg")
    if c.get("kare_istem") and girdi != "ONCEKI_SON_KARE" and os.path.exists(kare) and not os.environ.get("YENIDEN"):
        print(f"   başlangıç karesi hazır: {kare}", flush=True); girdi = kare
    elif c.get("kare_istem") and girdi != "ONCEKI_SON_KARE":
        kp = os.environ.get("LTX_PY", sys.executable)
        rk = subprocess.run(f"{kp} {shlex.quote(os.path.join(DEPO, 'ai_motor', 'kare_uret.py'))} {shlex.quote(kare)} "
                            f"{shlex.quote(c['kare_istem'])} {en} {boy} {c.get('tohum', 7)}", shell=True, capture_output=True, text=True)
        if rk.returncode == 0 and os.path.exists(kare):
            print(f"   başlangıç karesi üretildi: {kare}", flush=True); girdi = kare
        else:
            print("   başlangıç karesi üretilemedi →", ((rk.stderr or rk.stdout or "")[-600:]), flush=True)
    if c.get("sadece_kare"):                      # ucuz 'canlı fotoğraf' çekimi: video üretilmez, kurgu 2.5D hareket verir
        ok_ = girdi.endswith("_kare.jpg") and os.path.exists(girdi)
        print(f"[{i + 1}/{len(j['cekimler'])}] {c['ad']} (canlı kare): {'tamam' if ok_ else 'HATA'}", flush=True)
        rapor["cekimler"].append({"ad": c["ad"], "kare": girdi} if ok_ else {"ad": c["ad"], "hata": ["kare üretilemedi"]})
        continue
    if c.get("konusma"):                          # diyalog: konuşan karakter (InfiniteTalk); olmazsa kurgu kare + ses kullanır
        ok_ = girdi.endswith("_kare.jpg") and os.path.exists(girdi) and os.path.exists(c["konusma"])
        hedef_k = os.path.join(CIKTI, f"{i:02d}_{c['ad']}.mp4")
        if ok_ and os.environ.get("KONUSMA_PY"):
            t0 = time.time()
            rk = subprocess.run([sys.executable, os.path.join(DEPO, "ai_motor", "konusma_uret.py"), girdi, c["konusma"],
                                 c.get("istem", ""), hedef_k], capture_output=True, text=True)
            ok_ = rk.returncode == 0 and os.path.exists(hedef_k)
            print(f"[{i + 1}/{len(j['cekimler'])}] {c['ad']} (konuşan karakter): {'tamam' if ok_ else 'HATA'} "
                  f"({round(time.time() - t0)} sn) {(rk.stdout or '')[-300:] if ok_ else (rk.stdout + rk.stderr)[-900:]}", flush=True)
        else:
            ok_ = False
            print(f"[{i + 1}/{len(j['cekimler'])}] {c['ad']}: konuşma motoru yok → kurgu kare + ses kullanacak", flush=True)
        rapor["cekimler"].append({"ad": c["ad"], "dosya": hedef_k, "model": "konusma"} if ok_ else {"ad": c["ad"], "kare": girdi})
        continue
    if girdi == "ONCEKI_SON_KARE":
        if not onceki or not os.path.exists(onceki):     # önceki çekim yoksa devam edilemez → atla (film durmaz)
            print(f"[{i + 1}/{len(j['cekimler'])}] {c['ad']}: önceki klip yok, atlandı", flush=True)
            rapor["cekimler"].append({"ad": c["ad"], "hata": ["önceki klip yok"]}); continue
        girdi = os.path.join(CIKTI, f"{i - 1:02d}_son.jpg")
        subprocess.run(f"ffmpeg -v error -y -sseof -0.1 -i {shlex.quote(onceki)} -frames:v 1 -q:v 2 {shlex.quote(girdi)}", shell=True)
    elif not girdi.startswith("/"):
        girdi = os.path.join(DEPO, girdi)
    cikti = os.path.join(CIKTI, f"{i:02d}_{c['ad']}.mp4")
    istem = c["istem"] + (" Avoid: " + j["negatif"] if j.get("negatif") else "")
    model, neden = model_sec(c)
    print(f"→ {c['ad']}: {model} ({neden})", flush=True)

    def uret(mdl, hedef):
        if mdl == "omni":
            os.environ.setdefault("FILM_AD", j.get("ad", ""))
            en, boy = [int(x) for x in (os.environ.get("COZUNURLUK") or j.get("cozunurluk", "1280*704")).split("*")]
            k = (f"{sys.executable} {shlex.quote(os.path.join(DEPO, 'ai_motor', 'omni_uret.py'))} {shlex.quote(girdi)} {shlex.quote(hedef)} "
                 f"{shlex.quote(c['istem'])} {shlex.quote(j.get('negatif', ''))} {c.get('sure', 5)} {en} {boy}")
        elif mdl == "ltx":
            en, boy = [int(x) for x in (os.environ.get("COZUNURLUK") or j.get("cozunurluk", "1280*704")).split("*")]
            ltx_py = os.environ.get("LTX_PY", sys.executable)   # LTX ayrı sanal ortamda (Wan ile paket çakışması olmasın)
            k = (f"{ltx_py} {shlex.quote(os.path.join(DEPO, 'ai_motor', 'ltx_uret.py'))} {shlex.quote(girdi)} {shlex.quote(hedef)} "
                 f"{shlex.quote(c['istem'])} {shlex.quote(j.get('negatif', ''))} {c.get('sure', 5)} {en} {boy}")
        elif os.environ.get("WAN14_PY"):              # Wan 2.2 A14B 4 adımlı (LightX2V, ayrı ortam) — kurulduysa tercih edilir
            en, boy = [int(x) for x in (os.environ.get("COZUNURLUK") or j.get("cozunurluk", "1280*704")).split("*")]
            k = (f"TOHUM={int(c.get('tohum', 42))} {os.environ['WAN14_PY']} {shlex.quote(os.path.join(DEPO, 'ai_motor', 'wan14_uret.py'))} {shlex.quote(girdi)} {shlex.quote(hedef)} "
                 f"{shlex.quote(c['istem'])} {shlex.quote(j.get('negatif', ''))} {c.get('sure', 5)} {en} {boy}")
        else:
            k = (f"cd {shlex.quote(WAN)} && {sys.executable} generate.py --task ti2v-5B --size {j.get('cozunurluk', '1280*704')} "
                 f"--ckpt_dir {shlex.quote(MODEL)} --offload_model True --convert_model_dtype --t5_cpu "
                 f"--image {shlex.quote(girdi)} --prompt {shlex.quote(istem)} --save_file {shlex.quote(hedef)}")
        t0 = time.time(); r_ = subprocess.run(k, shell=True, capture_output=True, text=True)
        tamam = r_.returncode == 0 and os.path.exists(hedef)
        puan = None
        if tamam:
            h = subprocess.run(f"{sys.executable} {shlex.quote(os.path.join(DEPO, 'ai_motor', 'hakem.py'))} {shlex.quote(hedef)} {shlex.quote(c['istem'])}",
                               shell=True, capture_output=True, text=True)
            sat = [l for l in h.stdout.splitlines() if l.startswith("HAKEM ")]
            puan = json.loads(sat[-1][6:]) if sat else None
            if puan is None:
                print("   hakem çıktısı yok:", (h.stderr or "")[-400:], flush=True)
        print(f"   {mdl}: {'tamam' if tamam else 'HATA'} ({round(time.time() - t0)} sn) hakem={puan}", flush=True)
        if not tamam:
            print((r_.stdout or "")[-1200:]); print((r_.stderr or "")[-1500:])
            hatalar.append(f"{mdl}: " + ((r_.stderr or r_.stdout or "")[-600:]))
        return tamam, puan, round(time.time() - t0)

    t = time.time(); adaylar = {}; hatalar = []
    for mdl in (model,):                             # her çekim için TEK üretim
        hedef = cikti.replace(".mp4", f"_{mdl}.mp4")
        tamam, puan, sure_ = uret(mdl, hedef)
        if tamam: adaylar[mdl] = (puan["puan"] if puan else 0, hedef, puan, sure_)
    # Kalite güvencesi: video hakemi (Gemini) gözle görülür bozulma ya da düşük puan verdiyse aynı model yeni tohumla
    # bir kez daha çeker, iyisi kalır. Film başına en fazla YENIDEN_EN_COK (vars. 12) kez → süreyi sınırlı tutar.
    if model == "wan" and adaylar and model in adaylar and adaylar[model][2] and adaylar[model][2].get("kaynak", "").startswith("gemini") \
            and adaylar[model][0] < float(os.environ.get("YENIDEN_ESIK_KAHRAMAN", "62") if c.get("kahraman") else os.environ.get("YENIDEN_ESIK", "55")) \
            and YENIDEN_SAYAC[0] < int(os.environ.get("YENIDEN_EN_COK", "12")):
        YENIDEN_SAYAC[0] += 1
        eski = adaylar[model]
        print(f"   hakem puanı düşük ({eski[0]}; {', '.join((eski[2].get('sorunlar') or [])[:3])}) → yeni tohumla bir kez daha", flush=True)
        c["tohum"] = int(c.get("tohum", 42)) + 1009
        hedef2 = cikti.replace(".mp4", f"_{model}_2.mp4")
        tamam2, puan2, _ = uret(model, hedef2)
        os.makedirs(os.path.join(CIKTI, "_cekimler"), exist_ok=True)   # iki çekim de saklanır: sağlam saniyeleri kesip birleştirmek için
        for no_, y_ in ((1, eski[1]), (2, hedef2)):
            if os.path.exists(y_):
                shutil.copy2(y_, os.path.join(CIKTI, "_cekimler", f"{c['ad']}_t{c['tohum']}_c{no_}.mp4"))
        if tamam2 and puan2 and puan2.get("puan", 0) > eski[0]:
            adaylar[model] = (puan2["puan"], hedef2, puan2, eski[3])
            print(f"   ikinci çekim daha iyi: {puan2['puan']}", flush=True)
        elif os.path.exists(hedef2):
            os.remove(hedef2)
    if not adaylar:                                 # yalnız HATA durumunda (üretim çöktüyse) diğer model denenir
        diger = "ltx" if model == "wan" else "wan"; hedef = cikti.replace(".mp4", f"_{diger}.mp4")
        tamam, puan, sure_ = uret(diger, hedef)
        if tamam: adaylar[diger] = (puan["puan"] if puan else 0, hedef, puan, sure_)
    sn = round(time.time() - t); ok = bool(adaylar)
    if ok:
        model = max(adaylar, key=lambda m_: adaylar[m_][0])
        os.replace(adaylar[model][1], cikti)
        plan = c.get("plan", "orta")                 # hakem puanını öğren (model × plan türü)
        ISTAT.setdefault(plan, {}).setdefault(model, []).append(adaylar[model][0])
        if not SONDAN:
            json.dump(ISTAT, open(ISTAT_YOL, "w"), ensure_ascii=False, indent=1)
    print(f"[{i + 1}/{len(j['cekimler'])}] {c['ad']} ({model}): {'tamam' if ok else 'HATA'} ({sn // 60} dk {sn % 60} sn)", flush=True)
    if not ok:                                       # bir çekim çökerse film durmaz: kaydedilir, sıradakine geçilir
        rapor["cekimler"].append({"ad": c["ad"], "hata": hatalar}); onceki = onceki; continue
    rapor["cekimler"].append({"ad": c["ad"], "model": model, "sn": sn, "dosya": cikti,
                              "adaylar": {m_: v[2] for m_, v in adaylar.items()}}); onceki = cikti
    try:                                             # üretim kayıt defteri (bilgi-topu): ayarlar + puan; üretimi asla durdurmaz
        sys.path.insert(0, os.path.join(DEPO, "ai_motor")); import manifesto
        manifesto.kaydet(CIKTI, c["ad"], olay="video çekildi", yeni_cekim=True, video_durum="hazir", model=model, tohum=c.get("tohum", 42),
                         istem=c["istem"], cozunurluk=j.get("cozunurluk"), adim=os.environ.get("WAN14_ADIM", "4"), model_surum=os.environ.get("WAN14_SURUM", "720p_260412"),
                         sure_sn=sn, puan=(adaylar[model][2] or {}).get("puan"), sorunlar=(adaylar[model][2] or {}).get("sorunlar"),
                         kaynak_kare=manifesto.ozet(girdi) if os.path.exists(girdi) else None, onay="bekliyor")
    except Exception as e_:
        print("manifesto atlandı:", e_, flush=True)
if SONDAN or YALNIZ:
    print("SONDAN_BITTI" if SONDAN else "YALNIZ_BITTI", flush=True); sys.exit(0)
# birleştir (zincir klipler kesintisiz akar: sert kesme yok)
ok_klipler = [x["dosya"] for x in rapor["cekimler"] if "dosya" in x]
if ok_klipler:
    liste = os.path.join(CIKTI, "liste.txt"); open(liste, "w").write("".join(f"file '{p}'\n" for p in ok_klipler))
    son = os.path.join(CIKTI, f"{j['ad']}.mp4")
    esit = []
    for n_, p_ in enumerate(ok_klipler):
        q_ = os.path.join(CIKTI, f"_esit_{n_:02d}.mp4")
        RENK = "colorbalance=rm=-0.04:gm=-0.01:bm=0.05:rh=-0.03:bh=0.04,eq=contrast=1.06:saturation=1.04"
        ARA = "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
        iyi_ = os.path.join(CIKTI, f"_iyi_{n_:02d}.mp4")
        if os.environ.get("IYILESTIR", "1") == "1" and ((os.path.exists(iyi_) and os.path.getmtime(iyi_) > os.path.getmtime(p_)) or subprocess.run(
                [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "iyilestir.py"), p_, iyi_]).returncode == 0):
            p_ = iyi_   # Real-ESRGAN ile 1080p (gerçek detay) → yalnız ara kare + renk
            vf = f"{ARA},{RENK},cas=0.25,format=yuv420p"
        elif os.environ.get("HD", "1") == "1":   # 16→30 fps hareket ara karesi, 1080p, hafif soğutma (sarı ton), kontrast, keskinlik
            vf = f"{ARA},scale=1964:1080:flags=lanczos,crop=1920:1080,{RENK},cas=0.45,format=yuv420p"
        else:
            vf = "scale=1280:704:flags=lanczos,fps=24,format=yuv420p"
        subprocess.run(f"ffmpeg -v error -y -i {shlex.quote(p_)} -vf {vf} -an -c:v libx264 -crf 16 -preset slow {q_}", shell=True)
        esit.append(q_)
    open(liste, "w").write("".join(f"file '{p}'\n" for p in esit))
    subprocess.run(f"ffmpeg -v error -y -f concat -safe 0 -i {liste} -c copy {son}", shell=True)
    rapor["sonuc"] = son
json.dump(rapor, open(os.path.join(CIKTI, "rapor.json"), "w"), ensure_ascii=False, indent=1)
print("SONUC", rapor.get("sonuc"))
