"""ÖN ÇEKİM (motor başlamadan): tüm başlangıç karelerini ve karakter referanslarını hazırlar; motor bunları hazır bulur.
Kullanım (LTX_PY ortamında): python on_kare.py IS_JSON CIKTI_KLASORU

1) Karakter referansları: iş dosyasındaki her karakter kartı için sinematik referans portre (ref_<id>.jpg) —
   Z-Image-Turbo ile adaylar, Gemini görsel hakem en iyisini seçer. Aynı yüz/sakal/başlık bütün filme taşınır.
2) Başlangıç kareleri: model BİR kez yüklenir (motorun çekim başına yeniden yüklemesine göre çok daha hızlı),
   her çekim için NN_kare.jpg — kare_uret.py ile aynı üslup ve aday/hakem seçimi.
3) Kimlik uyarlama (KIMLIK=1, varsayılan): karakter görünen yakın/orta planlarda Qwen-Image-Edit-2511 (Apache-2.0)
   kareyi korur, karakteri referans portredeki kişiye benzetir. Gemini hem kaliteyi hem kimlik benzerliğini ölçer;
   uyarlanmış kare ancak daha iyiyse kullanılır (orijinal NN_kare.orijinal.jpg olarak saklanır).
Her adım hataya dayanıklı: bir şey çökerse motor eksik kareleri kendisi üretir, film durmaz."""
import gc, json, os, re, sys, time

import torch

IS_YOL, CIKTI = sys.argv[1], sys.argv[2]
BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BURASI)
os.makedirs(CIKTI, exist_ok=True)
j = json.load(open(IS_YOL))
EN, BOY = [int(x) for x in (os.environ.get("COZUNURLUK") or j.get("cozunurluk", "1280*704")).split("*")]
ADAY = max(1, int(os.environ.get("KARE_ADAY", "3")))
YETER = float(os.environ.get("KARE_YETER", "8.6"))
t0 = time.time()

import kare_hakem  # noqa: E402

# kare_uret.py ile aynı film dili (tek kaynaktan okunur ki iki yol ayrışmasın)
_kaynak = open(os.path.join(BURASI, "kare_uret.py"), encoding="utf-8").read()
_ns = {"os": os}
exec(re.search(r"(USLUP = \(.*?\n)(?=MODEL = )", _kaynak, re.S).group(1), _ns)
USLUP = _ns["USLUP"]


def yaz(*a):
    print(*a, flush=True)


def drive_bekle(dk=15):
    """Drive bağlantısı koparsa (22 Ara: klasör görünmez oldu, rakip/kimlik/arazi sessizce atlandı) geri gelmesini bekler."""
    for n in range(dk * 4):
        if os.path.isdir(CIKTI):
            return True
        if n == 0:
            yaz("DRIVE_KOPTU: klasör görünmüyor, bekleniyor")
        time.sleep(15)
    raise RuntimeError("Drive geri gelmedi")


def secerek_uret(pipe, yol, istem, w, h, tohum, aday=ADAY, hakem_istem=None):
    """Aday üret, Gemini hakemle en iyisini kaydet. Dönüş: puan (hakem yoksa None)."""
    en_iyi, en_puan, rapor = None, -1.0, []
    for a in range(aday):
        img = pipe(prompt=istem + USLUP, width=w // 16 * 16, height=h // 16 * 16, num_inference_steps=9, guidance_scale=0.0,
                   generator=torch.Generator("cpu").manual_seed(tohum + 1000 * a)).images[0].convert("RGB")
        if aday == 1:
            en_iyi = img; break
        gec = f"/tmp/{os.path.basename(yol)}.aday{a}.jpg"; img.save(gec, quality=95)   # aday yerelde: Drive takılması üretimi düşürmesin
        p_ = kare_hakem.puanla(gec, hakem_istem or istem)
        os.remove(gec)
        puan = p_["puan"] if p_ else (5.0 if a == 0 else -1)
        rapor.append({"aday": a, "puan": puan, "sorunlar": (p_ or {}).get("sorunlar", [])})
        if puan > en_puan:
            en_iyi, en_puan = img, puan
        if p_ is None or puan >= YETER:
            break
    en_iyi.save(yol, quality=95)
    if rapor:
        json.dump(rapor, open(yol + ".hakem.json", "w"), ensure_ascii=False, indent=1)
    return en_puan if rapor else None


def bosalt(*nesneler):
    for n in nesneler:
        del n
    gc.collect(); torch.cuda.empty_cache()


# ---------- 1-2) Z-Image-Turbo: referans portreler + başlangıç kareleri ----------
karakterler = {k["id"]: k for k in j.get("karakterler", []) if k.get("id") and k.get("kart")}
isler = []
for i, c in enumerate(j["cekimler"]):
    if c.get("kare_istem") and c.get("girdi") != "ONCEKI_SON_KARE":
        w, h = (((1088, 1920) if j.get("dikey") else (1920, 1088)) if c.get("sadece_kare") else (EN, BOY))
        isler.append((i, c, os.path.join(CIKTI, f"{i:02d}_kare.jpg"), w, h))
eksik_kare = [x for x in isler if not os.path.exists(x[2])]
eksik_ref = [k for k in karakterler if not os.path.exists(os.path.join(CIKTI, f"ref_{k}.jpg"))]
yaz(f"ON_KARE: {len(isler)} kare ({len(eksik_kare)} eksik), {len(karakterler)} karakter ({len(eksik_ref)} referans eksik)")

if eksik_kare or eksik_ref:
    try:
        from diffusers import DiffusionPipeline
        pipe = DiffusionPipeline.from_pretrained(os.environ.get("KARE_MODEL", "Tongyi-MAI/Z-Image-Turbo"), torch_dtype=torch.bfloat16)
        pipe.enable_model_cpu_offload()
        try:
            pipe.vae.enable_tiling()
        except Exception:
            pass
        for kid in eksik_ref:
            k = karakterler[kid]
            istem = (f"Cinematic close-up portrait, three-quarter view, of {k.get('ad', kid)}: {k['kart']}. "
                     "Face clearly visible, neutral expression, soft natural daylight, plain dark tent interior background.")
            p = secerek_uret(pipe, os.path.join(CIKTI, f"ref_{kid}.jpg"), istem, 1024, 1024, 31 + len(kid), aday=max(ADAY, 4))
            yaz(f"  referans: {kid} puan={p}")
        for n, (i, c, yol, w, h) in enumerate(eksik_kare, 1):
            ts = time.time()
            for deneme in (1, 2):                 # tek karedeki hata kalan kareleri düşürmesin
                try:
                    drive_bekle()
                    p = secerek_uret(pipe, yol, c["kare_istem"], w, h, int(c.get("tohum", 7)), hakem_istem=c["kare_istem"])
                    break
                except Exception as e:
                    p = None; yaz(f"  kare hatası ({deneme}. deneme) {os.path.basename(yol)}:", type(e).__name__, str(e)[:160])
                    torch.cuda.empty_cache()
            yaz(f"  kare {n}/{len(eksik_kare)}: {os.path.basename(yol)} puan={p} ({round(time.time() - ts)} sn)")
        bosalt(pipe)
    except Exception as e:
        yaz("ON_KARE görsel aşaması yarıda kaldı (motor eksikleri kendisi üretir):", type(e).__name__, str(e)[:300])

# ---------- 2b) Rakip model: Qwen-Image-2512 (Apache-2.0, insan gerçekçiliği güçlü) ----------
# Hareketli (video) çekimlerin başlangıç karesi için ikinci bir aday; Gemini hakem Z-Image karesiyle yarıştırır, iyisi kalır.
drive_bekle()
rakipler = [(i, c, yol, w, h) for i, c, yol, w, h in isler if not c.get("sadece_kare") and os.path.exists(yol)
            and not os.path.exists(yol + ".rakip.json")]
if os.environ.get("RAKIP", "1") == "1" and rakipler:
    try:
        from diffusers import DiffusionPipeline
        kw = {}
        try:
            from diffusers.quantizers import PipelineQuantizationConfig
            kw["quantization_config"] = PipelineQuantizationConfig(
                quant_backend="bitsandbytes_4bit", quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4",
                                                                 "bnb_4bit_compute_dtype": torch.bfloat16},
                components_to_quantize=["transformer", "text_encoder"])
        except Exception as e:
            yaz("  4-bit nicemleme yok, tam ağırlık:", type(e).__name__)
        pipe = DiffusionPipeline.from_pretrained(os.environ.get("RAKIP_MODEL", "Qwen/Qwen-Image-2512"), torch_dtype=torch.bfloat16, **kw)
        pipe.enable_model_cpu_offload()
        yaz(f"RAKIP: {len(rakipler)} kare için Qwen-Image-2512 adayı")
        for n, (i, c, yol, w, h) in enumerate(rakipler, 1):
            ts = time.time()
            try:
                img = pipe(prompt=c["kare_istem"] + USLUP, negative_prompt=" ", width=w // 16 * 16, height=h // 16 * 16,
                           num_inference_steps=int(os.environ.get("RAKIP_ADIM", "30")), true_cfg_scale=4.0,
                           generator=torch.Generator("cpu").manual_seed(int(c.get("tohum", 7)) + 77)).images[0].convert("RGB")
                aday = yol + ".rakip_aday.jpg"; img.save(aday, quality=95)
                p_es, p_yeni = kare_hakem.puanla(yol, c["kare_istem"]), kare_hakem.puanla(aday, c["kare_istem"])
                kabul = bool(p_es and p_yeni and p_yeni["puan"] > p_es["puan"] + 0.2)
                if kabul:
                    os.replace(yol, yol.replace("_kare.jpg", "_kare.zimage.jpg")); os.replace(aday, yol)
                elif os.path.exists(aday):
                    os.remove(aday)
                kayit = {"kabul": kabul, "zimage": (p_es or {}).get("puan"), "qwen": (p_yeni or {}).get("puan")}
            except Exception as e:
                kayit = {"kabul": False, "hata": f"{type(e).__name__}: {str(e)[:160]}"}
            json.dump(kayit, open(yol + ".rakip.json", "w"), ensure_ascii=False)
            yaz(f"  rakip {n}/{len(rakipler)}: {os.path.basename(yol)} {'QWEN seçildi' if kayit['kabul'] else 'Z-Image kaldı'} "
                f"{kayit.get('zimage')}→{kayit.get('qwen')} ({round(time.time() - ts)} sn)")
        bosalt(pipe)
    except Exception as e:
        yaz("RAKIP aşaması çalışmadı (Z-Image kareleri kalır):", type(e).__name__, str(e)[:300])

# ---------- 3) Kimlik uyarlama: Qwen-Image-Edit-2511 ----------
drive_bekle()
hedefler = []
if os.environ.get("KIMLIK", "1") == "1":
    for i, c, yol, w, h in isler:
        ids = [x for x in c.get("karakterler", []) if os.path.exists(os.path.join(CIKTI, f"ref_{x}.jpg"))]
        if ids and c.get("plan") in ("yakin", "orta", "detay") and os.path.exists(yol) and not os.path.exists(yol + ".kimlik.json"):
            hedefler.append((i, c, yol, ids[:2]))
yaz(f"KIMLIK: {len(hedefler)} karede karakter tutarlılığı uygulanacak")
if hedefler:
    try:
        from PIL import Image
        from diffusers import QwenImageEditPlusPipeline
        pipe = None
        for m in [x for x in os.environ.get("KIMLIK_MODEL", "ovedrive/Qwen-Image-Edit-2511-4bit,ovedrive/Qwen-Image-Edit-2509-4bit").split(",") if x]:
            try:
                pipe = QwenImageEditPlusPipeline.from_pretrained(m, torch_dtype=torch.bfloat16); yaz("  kimlik modeli:", m); break
            except Exception as e:
                yaz("  model yüklenemedi:", m, type(e).__name__, str(e)[:160])
        if pipe is None:
            raise RuntimeError("kimlik modeli yok")
        pipe.enable_model_cpu_offload()
        adim = int(os.environ.get("KIMLIK_ADIM", "30"))
        for n, (i, c, yol, ids) in enumerate(hedefler, 1):
            ts = time.time()
            ana = karakterler[ids[0]]
            orijinal = Image.open(yol).convert("RGB")
            refler = [Image.open(os.path.join(CIKTI, f"ref_{x}.jpg")).convert("RGB") for x in ids]
            kisiler = " and ".join(f"{karakterler[x].get('ad', x)} (the person in image {k + 2})" for k, x in enumerate(ids))
            istem = (f"Keep image 1 exactly as it is — same composition, camera angle, scene, lighting, armour colours and background. "
                     f"Only make {kisiler} look like the same person as in the reference portrait: same face, beard, age and headwear. "
                     "Photorealistic live-action historical film still, natural skin texture, no pasted look, no text.")
            try:
                cik = pipe(image=[orijinal] + refler, prompt=istem, negative_prompt=" ", true_cfg_scale=4.0, guidance_scale=1.0,
                           num_inference_steps=adim, height=orijinal.height // 16 * 16, width=orijinal.width // 16 * 16,
                           generator=torch.Generator("cpu").manual_seed(int(c.get("tohum", 7)))).images[0].convert("RGB")
                if cik.size != orijinal.size:
                    cik = cik.resize(orijinal.size, Image.LANCZOS)
                aday = yol + ".kimlik_aday.jpg"; cik.save(aday, quality=95)
                ref0 = os.path.join(CIKTI, f"ref_{ids[0]}.jpg")
                k_es, k_yeni = kare_hakem.kimlik(yol, ref0, ana.get("ad", ids[0])), kare_hakem.kimlik(aday, ref0, ana.get("ad", ids[0]))
                q_es, q_yeni = kare_hakem.puanla(yol, c["kare_istem"]), kare_hakem.puanla(aday, c["kare_istem"])
                kabul = bool(k_es and k_yeni and q_es and q_yeni and k_yeni["benzerlik"] >= k_es["benzerlik"] + 1
                             and k_yeni["temiz"] >= 6 and q_yeni["puan"] >= q_es["puan"] - 0.4)
                if kabul:
                    os.replace(yol, yol.replace("_kare.jpg", "_kare.orijinal.jpg")); os.replace(aday, yol)
                elif os.path.exists(aday):
                    os.remove(aday)
                kayit = {"karakterler": ids, "kabul": kabul, "kimlik_once": k_es, "kimlik_sonra": k_yeni,
                         "kalite_once": (q_es or {}).get("puan"), "kalite_sonra": (q_yeni or {}).get("puan")}
            except Exception as e:
                kayit = {"karakterler": ids, "kabul": False, "hata": f"{type(e).__name__}: {str(e)[:200]}"}
            json.dump(kayit, open(yol + ".kimlik.json", "w"), ensure_ascii=False, indent=1)
            yaz(f"  kimlik {n}/{len(hedefler)}: {os.path.basename(yol)} {'UYGULANDI' if kayit['kabul'] else 'orijinal kaldı'} "
                f"({round(time.time() - ts)} sn)")
        bosalt(pipe)
    except Exception as e:
        yaz("KIMLIK aşaması çalışmadı (kareler orijinal kalır):", type(e).__name__, str(e)[:300])
# ---------- 4) Arazi: gerçek coğrafya iskeleti → fotoğraf gerçekliğinde havadan çekim karesi ----------
# 3B çizim (gerçek uydu + yükseklik) yalnız kompozisyonu verir; Qwen-Image-Edit aynı dağ/vadi/nehir düzenini koruyarak
# sinematik bir helikopter fotoğrafına çevirir; motor bu kareden Wan ile dron çekimi üretir (oyun görüntüsü değil).
drive_bekle()
arazi_isler = [(i, c) for i, c in enumerate(j["cekimler"]) if c.get("arazi")]
for i, c in arazi_isler:
    yol = os.path.join(CIKTI, f"{i:02d}_kare.jpg"); ham = yol.replace("_kare.jpg", "_kare.ham.jpg")
    if os.path.exists(yol):
        continue
    try:
        import subprocess
        sp = yol + ".spec.json"; json.dump(c["arazi"], open(sp, "w"), ensure_ascii=False)
        r = subprocess.run([sys.executable, os.path.join(BURASI, "arazi_3b.py"), "--kare", sp, ham],
                           env=dict(os.environ, ARAZI_W="1920", ARAZI_H="1056"), capture_output=True, text=True)
        if not os.path.exists(ham):
            yaz("  arazi iskeleti çizilemedi:", (r.stdout + r.stderr)[-300:]); continue
        from PIL import Image
        import numpy as np, cv2
        orijinal = Image.open(ham).convert("RGB")

        def yapi(a, b):
            """İki görüntünün kenar (dağ sırtı/vadi çizgisi) haritası benzerliği: 1 = aynı coğrafya."""
            def kenar(im):
                g = cv2.cvtColor(np.asarray(im.resize((480, 264))), cv2.COLOR_RGB2GRAY)
                e = cv2.GaussianBlur(cv2.Canny(cv2.GaussianBlur(g, (5, 5), 0), 40, 120).astype(np.float32), (0, 0), 4)
                return (e - e.mean()) / (e.std() + 1e-6)
            return float((kenar(a) * kenar(b)).mean())
        istem = ("Real aerial photograph taken from a helicopter high above a mountain valley in eastern Anatolia, late summer: "
                 "dry golden grass, rocky slopes and scree, scattered oak trees and bushes along the river, a winding river "
                 "glinting in soft late-afternoon sunlight with long shadows, atmospheric depth haze, clear blue sky. "
                 "Shot on 35mm motion-picture film, cinematic color grading, high-end historical documentary.")
        neg = "CGI, 3d render, video game, low poly, text, labels, modern buildings, roads, cars"
        adaylar = []                                  # (yol, puan, yapı)
        # (1) img2img: iskeletin üstüne kontrollü dozda gerçeklik — coğrafya (sırtlar, vadi, nehir) yerinde kalır
        try:
            from diffusers import QwenImageImg2ImgPipeline
            kw = {}
            try:
                from diffusers.quantizers import PipelineQuantizationConfig
                kw["quantization_config"] = PipelineQuantizationConfig(
                    quant_backend="bitsandbytes_4bit", quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4",
                                                                     "bnb_4bit_compute_dtype": torch.bfloat16},
                    components_to_quantize=["transformer", "text_encoder"])
            except Exception:
                pass
            pipe = QwenImageImg2ImgPipeline.from_pretrained(os.environ.get("RAKIP_MODEL", "Qwen/Qwen-Image-2512"), torch_dtype=torch.bfloat16, **kw)
            pipe.enable_model_cpu_offload()
            for a, guc in enumerate([float(x) for x in os.environ.get("ARAZI_GUC", "0.5,0.62,0.74").split(",")]):
                cik = pipe(image=orijinal, prompt=istem, negative_prompt=neg, strength=guc, true_cfg_scale=4.0,
                           num_inference_steps=int(os.environ.get("RAKIP_ADIM", "30")),
                           height=orijinal.height // 16 * 16, width=orijinal.width // 16 * 16,
                           generator=torch.Generator("cpu").manual_seed(41 + a)).images[0].convert("RGB").resize(orijinal.size, Image.LANCZOS)
                aday = yol + f".i2i{a}.jpg"; cik.save(aday, quality=95)
                p_ = kare_hakem.puanla(aday, "photorealistic cinematic aerial helicopter photograph of a real mountain valley, no CGI look")
                adaylar.append((aday, p_["puan"] if p_ else 5.0, yapi(orijinal, cik)))
                yaz(f"  arazi img2img güç {guc}: hakem {adaylar[-1][1]}, coğrafya benzerliği {adaylar[-1][2]:.2f}")
            bosalt(pipe)
        except Exception as e:
            yaz("  arazi img2img çalışmadı:", type(e).__name__, str(e)[:200])
        ESIK = float(os.environ.get("ARAZI_YAPI_ESIK", "0.30"))
        uygun = [x for x in adaylar if x[2] >= ESIK and x[1] >= 6.5]
        import shutil
        if uygun:                                     # coğrafya korunmuş en iyi aday → etiketler doğru yere oturur
            sec = max(uygun, key=lambda x: x[1])
            os.replace(sec[0], yol); shutil.copy(ham + ".etiket.json", yol + ".etiket.json"); en_puan = sec[1]
            yaz(f"  arazi: coğrafya korunarak gerçekçileştirildi (yapı {sec[2]:.2f})")
        else:
            # (2) yedek: serbest düzenleme — çok sinematik ama coğrafya değişebilir → ETİKETSİZ açılış planı
            from diffusers import QwenImageEditPlusPipeline
            pipe = None
            for m in [x for x in os.environ.get("KIMLIK_MODEL", "ovedrive/Qwen-Image-Edit-2511-4bit,ovedrive/Qwen-Image-Edit-2509-4bit").split(",") if x]:
                try:
                    pipe = QwenImageEditPlusPipeline.from_pretrained(m, torch_dtype=torch.bfloat16); break
                except Exception as e:
                    yaz("  model yüklenemedi:", m, type(e).__name__)
            if pipe is None:
                raise RuntimeError("düzenleme modeli yok")
            pipe.enable_model_cpu_offload()
            cik = pipe(image=[orijinal], prompt="Turn this terrain render into a real aerial helicopter photograph. Keep the same "
                       "mountains, valley and camera angle. " + istem, negative_prompt=neg,
                       true_cfg_scale=4.0, guidance_scale=1.0, num_inference_steps=int(os.environ.get("KIMLIK_ADIM", "30")),
                       height=orijinal.height // 16 * 16, width=orijinal.width // 16 * 16,
                       generator=torch.Generator("cpu").manual_seed(31)).images[0].convert("RGB").resize(orijinal.size, Image.LANCZOS)
            cik.save(yol, quality=95); bosalt(pipe)
            y_ = yapi(orijinal, cik); en_puan = None
            # esneklik (kullanıcı kararı): dönemin vadisi bugünküyle birebir aynı değil → coğrafya tam örtüşmese de
            # ordular/etiketler yaklaşık konumlarına konur, ekranda "temsilî canlandırma · konumlar yaklaşık" yazar
            et = json.load(open(ham + ".etiket.json"))
            if y_ < ESIK:
                if os.environ.get("ARAZI_ESNEK", "1") == "1":
                    et["temsili"] = True
                else:
                    et = None
            if et:
                json.dump(et, open(yol + ".etiket.json", "w"), ensure_ascii=False)
            yaz(f"  arazi: serbest düzenleme (yapı {y_:.2f}) → {'etiketli' if et and not et.get('temsili') else ('yaklaşık etiketli' if et else 'etiketsiz')}")
        for x in adaylar:
            if os.path.exists(x[0]):
                os.remove(x[0])
        yaz(f"  arazi karesi gerçekçileştirildi: {os.path.basename(yol)} (hakem {en_puan})")
    except Exception as e:
        yaz("ARAZI aşaması çalışmadı (kurgu 3B çizimi kullanır):", type(e).__name__, str(e)[:300])
yaz(f"ON_KARE_TAMAM {round((time.time() - t0) / 60, 1)} dk")
