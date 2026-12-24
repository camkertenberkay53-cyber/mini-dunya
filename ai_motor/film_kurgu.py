"""Film kurgusu: motorun ürettiği klipler + bilgi ekranları + anlatım + müzik → sesli, kurgulanmış belgesel videosu.

Akış (her bölüm sırayla):
  1. Anlatım: kanalın mevcut seslendirme hattı (motor.uretim.seslendirme; Gemini anahtarı varsa Gemini, yoksa Edge
     tr-TR-AhmetNeural, o da olmazsa Piper). Bölüm süresi = max(görüntü süresi, anlatım + nefes payı).
  2. Görüntü: klip anlatımdan kısaysa en çok %30 ağır çekime alınır, yine yetmezse son kare tutulur.
     Bilgi ekranları (bilgi_ekrani.py) anlatım süresine göre çizilir; zemin olarak filmin kendi karesi kullanılabilir.
  3. Müzik: ACE-Step 1.5 (muzik_uret.py, GPU); olmazsa kodla üretilen telifsiz müzik yatağı.
     Anlatım konuşurken müzik otomatik kısılır (ducking).
  4. Ses seviyesi: iki geçişli EBU R128, YouTube hedefi -14 LUFS, tepe -1.5 dBTP.
  5. Çıktı: FILM.mp4 (1920x1080, 30 fps, AAC 256k) + FILM.srt (altyazı).
Kullanım: python ai_motor/film_kurgu.py PLAN.json KLIP_KLASORU CIKTI.mp4
Test (ağ/GPU yok): ANLATIM_SAHTE=1 MUZIK=yedek ile sahte anlatım + yedek müzik."""
import time
import json, math, os, re, subprocess, sys

import numpy as np
import soundfile as sf

BURASI = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(BURASI)
sys.path.insert(0, REPO); sys.path.append(BURASI)   # depo önce: "motor" paketi (kanal) ai_motor/motor.py ile karışmasın
SR, FPS, W, H = 48000, 30, 1920, 1080
DIKEY = os.environ.get("DIKEY") == "1"     # Shorts: 9:16 dikey (1080x1920)
if DIKEY:
    W, H = 1080, 1920
HUD_SPEC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "colab", "hud.json")
ORDU_SPEC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "colab", "ordu_sahneleri.json")
PAY_BAS, PAY_SON = 0.35, 0.7          # anlatım öncesi/sonrası nefes payı (sn)


def kos(k, **kw):
    r = subprocess.run(k, shell=isinstance(k, str), capture_output=True, text=True, **kw)
    if r.returncode:
        raise RuntimeError(f"komut hatası: {str(k)[:200]}\n{r.stderr[-800:]}")
    return r.stdout


def sure_olc(yol):
    return float(kos(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", yol]).strip())


# ------------------------------------------------------------------ anlatım
def anlatim_uret(metinler, dizin, tonlar=None, alintilar=()):
    """{id: wav yolu} — boş metinli bölümlerin anlatımı yoktur. tonlar: {id: gergin|destansi|...} (anlatıcı duygusu).
    alintilar: kronik alıntısı okunan bölüm kimlikleri (kanal ayarında alıntı sesi varsa o sesle okunur)."""
    cs = [{"id": i, "metin": m, **({"ton": (tonlar or {}).get(i)} if (tonlar or {}).get(i) else {}),
           **({"alinti": True} if i in alintilar else {})} for i, m in metinler.items() if m]
    if not cs:
        return {}
    if os.environ.get("ANLATIM_SAHTE"):
        out = {}
        for c in cs:
            n = int(len(c["metin"]) / 14.0 * SR); t = np.arange(n) / SR
            x = 0.3 * np.sin(2 * np.pi * 140 * t) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 3 * t)))
            p = os.path.join(dizin, f"sahte_{c['id']}.wav"); sf.write(p, x.astype(np.float32), SR); out[c["id"]] = p
        return out
    ak = "/root/.gemini_anahtar"   # Colab hücresi Gizli Anahtarlar'dan yazar (yalnız bu sanal makinede, Drive'a değil)
    if not os.environ.get("GEMINI_API_KEY") and os.path.exists(ak):
        os.environ["GEMINI_API_KEY"] = open(ak).read().strip()
    if not os.environ.get("MOTOR_TTS"):
        os.environ["MOTOR_TTS"] = "gemini" if os.environ.get("GEMINI_API_KEY") else "edge"
    from motor.uretim import seslendirme
    # Sesler filmin Drive klasöründe saklanır: provada/akşamdan üretilen anlatım kurguda aynen kullanılır
    from pathlib import Path
    ob = os.environ.get("SES_ONBELLEK") or os.path.join(os.path.dirname(dizin), "_ses")
    seslendirme.ONBELLEK = Path(ob)
    r = None
    if os.environ["MOTOR_TTS"] == "gemini":            # yoğunlukta (503) hemen başka sese DÜŞME: bekle, yeniden dene
        import time
        for n in range(int(os.environ.get("SES_DENEME", "8"))):
            try:
                r = seslendirme.olc(cs, "anlatici", yedek=False); break
            except Exception as e:
                print(f"anlatım denemesi {n + 1}: {type(e).__name__} {str(e)[:160]}", flush=True); time.sleep(min(60 * (n + 1), 300))
    if r is None:
        r = seslendirme.olc(cs, "anlatici")
    motorlar = {v["motor"] for v in r.values()}
    print("anlatım motoru:", motorlar, flush=True)
    return {i: v["wav"] for i, v in r.items()}


def wav_oku(p):
    x, sr = sf.read(p, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if sr != SR:
        from scipy.signal import resample_poly
        g = math.gcd(sr, SR); x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x


# ------------------------------------------------------------------ görüntü
# Ortak film görünümü (tüm çekimlerde aynı): hafif S-eğrisi, ince film greni, çok hafif vinyet → çekimler tek film gibi
# Film dokusu: hafif S eğrisi + HALASYON (parlak kenarlarda kırmızımsı ışık taşması — gerçek film negatifinin imzası,
# "temiz CGI" görünümünü kırar) + tahıl + vinyet
HALASYON = ("split[fa][fb];[fb]lutyuv=y='if(gt(val\\,190)\\,val\\,0)':u=128:v=128,gblur=sigma=14,"
            "colorchannelmixer=rr=1:gg=0.45:bb=0.25[fh];[fa][fh]blend=all_mode=screen:all_opacity=0.20")
FILM_GORUNUM = os.environ.get("FILM_GORUNUM", "curves=all='0/0 0.25/0.22 0.75/0.79 1/1'," + HALASYON + ",noise=c0s=5:c0f=t+u,vignette=PI/7.5")
RENK = "colorbalance=rm=-0.04:gm=-0.01:bm=0.05:rh=-0.03:bh=0.04,eq=contrast=1.06:saturation=1.04"
ARA = "minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"


def _sure_daraldi():
    """Colab oturumu 24 saatte kapanır: makine KURGU_SINIR_SAAT (vars. 20) saattir açıksa ağır 1080p büyütme atlanır,
    film hızlı ölçekleme + keskinleştirme ile mutlaka biter."""
    try:
        acik = float(open("/proc/uptime").read().split()[0]) / 3600
    except Exception:
        return False
    if acik > float(os.environ.get("KURGU_SINIR_SAAT", "20")):
        if not getattr(_sure_daraldi, "_dendi", False):
            print(f"Süre daraldı ({acik:.1f} sa): kalan kliplerde hızlı büyütme", flush=True); _sure_daraldi._dendi = True
        return True
    return False


def _toplu_calisiyor():
    try:
        return "iyi_toplu" in open(f"/proc/{int(open('/tmp/iyi_toplu.pid').read())}/cmdline").read()
    except Exception:
        return False


def klip_bul(klasor, ad):
    """Dönüş (yol, kip). IYILESTIR=1 (varsayılan) ve GPU varsa ham klip Real-ESRGAN ile 1080p'ye çıkarılır (kip 'iyi');
    yoksa motorun HD kopyası (_esit_NN, kip 'hd'); o da yoksa ham klip (kip 'ham')."""
    ham = sorted(f for f in os.listdir(klasor) if re.fullmatch(rf"\d+_{re.escape(ad)}\.mp4", f))
    if ham and os.environ.get("IYILESTIR", "1") == "1" and not _sure_daraldi():
        iyi = os.path.join(klasor, f"_iyi_film_{ad}.mp4")
        kaynak = os.path.join(klasor, ham[0])
        eski_mi = lambda: not os.path.exists(iyi) or os.path.getmtime(iyi) < os.path.getmtime(kaynak)
        while eski_mi() and _toplu_calisiyor():        # iyi_toplu.py önden netleştiriyor: sırası gelen klibi bekle
            time.sleep(2)
        if not os.path.exists(iyi) or os.path.getmtime(iyi) < os.path.getmtime(kaynak):
            r = None
            if os.environ.get("BUYUTME", "esrgan") == "seedvr" and not getattr(klip_bul, "_seedvr_yok", False):
                r = subprocess.run([sys.executable, os.path.join(BURASI, "seedvr_uret.py"), kaynak, iyi])   # zamansal tutarlı
                if r.returncode:
                    klip_bul._seedvr_yok = True                   # bir kez çökerse film boyunca Real-ESRGAN
                    print("SeedVR2 kullanılamadı → Real-ESRGAN", flush=True)
            if r is None or r.returncode:
                r = subprocess.run([sys.executable, os.path.join(BURASI, "iyilestir.py"), kaynak, iyi])
            if r.returncode:
                print(f"iyileştirme başarısız ({ad}) → HD kopya", flush=True)
        if os.path.exists(iyi):
            return iyi, "iyi"
    rp = os.path.join(klasor, "rapor.json")
    if os.path.exists(rp):
        ok = [c for c in json.load(open(rp)).get("cekimler", []) if c.get("dosya")]
        for n, c in enumerate(ok):
            e = os.path.join(klasor, f"_esit_{n:02d}.mp4")
            if c["ad"] == ad and os.path.exists(e):
                return e, "hd"
    if ham:
        return os.path.join(klasor, ham[0]), "ham"
    raise FileNotFoundError(f"klip yok: {ad} ({klasor})")


# ------------------------------------------------------------------ çekimler arası renk eşleme
RENK_HEDEF = {}
RENK_SURUM = os.environ.get("RENK_SURUM", "2")


def _lab_ist(yol, kare=False):
    """Kliptan 3 kare (ya da tek görsel) → LAB ortalama/sapma."""
    import cv2
    imgs = []
    if kare:
        im = cv2.imread(yol)
        if im is not None:
            imgs.append(im)
    else:
        d = sure_olc(yol)
        for t in (0.2, 0.5, 0.8):
            ham = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{d * t:.2f}", "-i", yol, "-frames:v", "1", "-vf", "scale=320:-2",
                                  "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
            im = cv2.imdecode(np.frombuffer(ham, np.uint8), cv2.IMREAD_COLOR) if ham else None
            if im is not None:
                imgs.append(im)
    if not imgs:
        return None
    lab = np.concatenate([cv2.cvtColor(i.astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB).reshape(-1, 3) for i in imgs])
    return lab.mean(0), lab.std(0) + 1e-3


def renk_lut(yol, cikti_cube, kare=False):
    """Klibin renk istatistiğini filmin hedef görünümüne (ilk çekim) %70 yaklaştıran 3B LUT (.cube). Dönüş: yol | None.
    Ayrı ayrı üretilen klipler tek bir filmden çıkmış gibi aynı ışık/renk dünyasında durur."""
    if os.environ.get("RENK_ESLE", "1") != "1":
        return None
    try:
        import cv2
        ist = _lab_ist(yol, kare)
        if ist is None:
            return None
        hk = os.environ.get("RENK_HEDEF_KLIP")                      # sabit hedef: her turda aynı ışık (ilk çekim ters ışıklıysa bütün film kararıyordu)
        if "m" not in RENK_HEDEF and hk and os.path.exists(hk):
            RENK_HEDEF["m"], RENK_HEDEF["s"] = _lab_ist(hk)
        if "m" not in RENK_HEDEF:
            RENK_HEDEF["m"], RENK_HEDEF["s"] = ist; return None       # ilk çekim hedeftir (kendisi değişmez)
        (ms, ss), mt, st = ist, RENK_HEDEF["m"], RENK_HEDEF["s"]
        g = float(os.environ.get("RENK_GUC", "0.7"))
        N = 33; r = np.linspace(0, 1, N, dtype=np.float32)
        b_, g_, r_ = np.meshgrid(r, r, r, indexing="ij")                 # .cube sırası: R en hızlı değişir
        rgb = np.stack([r_, g_, b_], -1).reshape(-1, 1, 3)
        lab = cv2.cvtColor(rgb[:, :, ::-1].copy(), cv2.COLOR_BGR2LAB).reshape(-1, 3)
        oran = np.clip(st / ss, 0.7, 1.4)                                # aşırı düzeltme yok
        yeni = (lab - ms) * oran + mt
        lab2 = lab + g * (yeni - lab)
        lab2[:, 0] = np.clip(lab2[:, 0], 0, 100)
        out = cv2.cvtColor(lab2.reshape(-1, 1, 3).astype(np.float32), cv2.COLOR_LAB2BGR).reshape(-1, 3)[:, ::-1]
        out = np.clip(out, 0, 1)
        with open(cikti_cube, "w") as f:
            f.write(f"LUT_3D_SIZE {N}\n" + "".join(f"{a:.5f} {b:.5f} {c:.5f}\n" for a, b, c in out))
        return cikti_cube
    except Exception as e:
        print("renk eşleme atlandı:", type(e).__name__, str(e)[:120], flush=True)
        return None


AGIR_SINIR = float(os.environ.get("AGIR_SINIR", "3.3"))   # RIFE gerçek ara kare üretir: ağır çekim, donmuş kareden iyidir (eski sınır 1.3 → 20+ yerde görüntü donuyordu)


def _hazir(p, hedef):
    """DEVAM=1: önceki turda çizilmiş, süresi tutan bölüm yeniden çizilmez (yalnız değişenler + ses)."""
    try:
        return os.environ.get("DEVAM") == "1" and os.path.exists(p) and abs(sure_olc(p) - hedef) < 0.07
    except Exception:
        return False


def hud_iz(b):
    """Bölümde kullanılan kuş bakışı kliplerin etiket tanımı (değişirse bölüm yeniden çizilir)."""
    try: D = json.load(open(HUD_SPEC))
    except OSError: return ""
    t = [D.get(x) for x in (b.get("dosya"), b.get("ek")) if isinstance(x, str) and D.get(x)]
    return json.dumps(t, sort_keys=True) if t else ""


def bolum_klip(girdi, kip, hedef_sn, cikti, ilk, son, yavas=True):
    kay_g = os.path.basename(girdi)
    d = sure_olc(girdi)
    hiz = min(max(hedef_sn / d, 1.0), AGIR_SINIR) if yavas else 1.0   # konuşan karakter: hız sabit (dudak senkronu)
    vf = []
    ara = ARA
    if kip in ("iyi", "ham") and os.environ.get("ARA_KARE", "rife") == "rife" and not getattr(bolum_klip, "_rife_yok", False):
        # RIFE 4.25: hedef hız (FPS × yavaşlatma) kadar gerçek ara kare → yavaşlatma sonrası da tam akıcı FPS
        ara_yol = cikti + ".rife.mp4"
        r = subprocess.run([sys.executable, os.path.join(BURASI, "rife_ara.py"), girdi, ara_yol, f"{FPS * hiz:.4f}"])
        if r.returncode == 0 and os.path.exists(ara_yol):
            girdi, ara = ara_yol, "null"
            d = sure_olc(girdi)
        else:
            bolum_klip._rife_yok = True                 # bir kez çökerse film boyunca eski yöntem
            print("RIFE kullanılamadı → minterpolate", flush=True)
    lut = renk_lut(girdi, cikti + ".cube")
    if lut:
        vf.append(f"lut3d=file='{lut}'")
    if kip == "iyi":
        vf.append(f"{ara},{RENK},cas=0.25")
    elif kip == "ham":
        vf.append(f"{ara},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},{RENK},cas=0.45")
    vf.append(f"setpts={hiz:.4f}*PTS,fps={FPS},scale={W}:{H}")
    if FILM_GORUNUM:
        vf.append(FILM_GORUNUM)
    ek = hedef_sn - d * hiz
    if ek > 0.02:
        vf.append(f"tpad=stop_mode=clone:stop_duration={ek:.3f}")
    if ilk:
        vf.append("fade=t=in:st=0:d=0.6")
    if son:
        vf.append(f"fade=t=out:st={hedef_sn - 1.2:.3f}:d=1.2")
    vf.append("format=yuv420p")
    kos(["ffmpeg", "-v", "error", "-y", "-i", girdi, "-vf", ",".join(vf), "-t", f"{hedef_sn:.3f}", "-an",
         "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(FPS), cikti])
    m = re.search(r"(?:_iyi_film_|^\d+_)(\w+)\.mp4$", kay_g)
    if m and not DIKEY and os.path.exists(HUD_SPEC) and m[1] in json.load(open(HUD_SPEC)):      # kuş bakışı: birlik etiketleri
        try:
            out = kos([sys.executable, os.path.join(BURASI, "hud.py"), m[1], cikti, cikti + ".hud.mp4", f"{d * hiz:.3f}", HUD_SPEC, str(FPS)])
            if "HUD_TAMAM" in out: os.replace(cikti + ".hud.mp4", cikti)
        except Exception as e:
            print("etiket katmanı atlandı:", m[1], str(e)[:160], flush=True)


def ek_boy(d1, d2, hedef):
    """İki planlı bölümde süreler: ilk plan en çok 1,1 kat yavaşlar, kalanı ikinci plan doldurur (en az 2,8 sn). d2=None: animasyon (her süreye çizilir)."""
    t2 = max(hedef - d1 * 1.1, 2.8) if d2 is None else min(d2 * max(1.0, hedef / (d1 + d2)), max(hedef - d1 * 1.1, 2.8))
    t2 = round(t2 * FPS) / FPS
    return hedef - t2, t2


def bolum_ekli(b, girdi, kip, hedef_sn, cikti, klasor, ilk, son):
    """Anlatım klipten uzunsa ağır çekim yerine ikinci plana kesilir. ek: klip adı ya da {"ordu": sahne}; ek_once: ikinci plan önce gelir."""
    e = b["ek"]; p1, p2 = cikti + ".a.mp4", cikti + ".b.mp4"
    if isinstance(e, dict):
        t1, t2 = ek_boy(sure_olc(girdi), None, hedef_sn)
        out = kos([sys.executable, os.path.join(BURASI, "arazi_ordu.py"), ORDU_SPEC, e["ordu"], p2, f"{t2:.3f}"])
        if "ORDU_TAMAM" not in out: raise RuntimeError("ek animasyon çizilemedi: " + out[-300:])
    else:
        g2, k2 = klip_bul(klasor, e); t1, t2 = ek_boy(sure_olc(girdi), sure_olc(g2), hedef_sn)
        bolum_klip(g2, k2, t2, p2, False, False)
    bolum_klip(girdi, kip, t1, p1, ilk, son)
    sira = [p2, p1] if b.get("ek_once") else [p1, p2]
    kos(["ffmpeg", "-v", "error", "-y", "-i", sira[0], "-i", sira[1], "-filter_complex",
         f"[0:v]fps={FPS},scale={W}:{H},setsar=1,format=yuv420p[a];[1:v]fps={FPS},scale={W}:{H},setsar=1,format=yuv420p[b];[a][b]concat=n=2:v=1:a=0[v]",
         "-map", "[v]", "-t", f"{hedef_sn:.3f}", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(FPS), cikti])
    for x in (p1, p2): os.remove(x)
    json.dump({"ek": e, "once": bool(b.get("ek_once")), "t1": t1, "t2": t2}, open(cikti + ".ek.json", "w"))


def ek_hazir(b, p, klasor):
    try:
        j = json.load(open(p + ".ek.json"))
        if j["ek"] != b["ek"] or j["once"] != bool(b.get("ek_once")): return False
        if isinstance(b["ek"], dict): return True
        return all(os.path.getmtime(os.path.join(klasor, f)) <= os.path.getmtime(p) for f in os.listdir(klasor) if re.fullmatch(rf"\d+_{re.escape(b['ek'])}\.mp4", f))
    except Exception:
        return False


def ek_ses(b, p, klasor, src, cik):
    """İki planlı bölümün sahne sesi: her plan kendi efektini kendi süresinde çalar."""
    j = json.load(open(p + ".ek.json")); fe = "" if isinstance(j["ek"], dict) else os.path.join(klasor, f"_foley_{j['ek']}.wav")
    ps = [(src, j["t1"], 1.0), (fe if os.path.exists(fe) else None, j["t2"], 1.0)]
    if ps[1][0] is None: ps[1] = (src, j["t2"], 0.5)      # ikinci planın sesi yoksa ilk planınki alçaktan sürer
    if j["once"]: ps.reverse()
    par = []
    for k, (f, t, g) in enumerate(ps):
        h = min(max(t / max(sure_olc(f), 0.1), 1.0), 1.6); w = f"{cik}.{k}.wav"; m = int(t * SR)
        kos(["ffmpeg", "-v", "error", "-y", "-i", f, "-vn", "-af", f"atempo={1 / h:.4f}", "-ac", "1", "-ar", str(SR), w])
        x = wav_oku(w).astype(np.float32)[:m]; os.remove(w); x = x / (np.abs(x).max() + 1e-6) * g; x = np.pad(x, (0, m - len(x)))
        r = min(m // 4, int(0.12 * SR)); x[:r] *= np.linspace(0, 1, r, dtype=np.float32); x[-r:] *= np.linspace(1, 0, r, dtype=np.float32); par.append(x)
    sf.write(cik, np.concatenate(par), SR)
    return cik


def bolum_kare(jpg, hedef_sn, cikti, hareket="ic"):
    """Canlı fotoğraf (2.5D hissi): 4K'ya büyütülmüş kareye yavaş, pürüzsüz yakınlaşma/kayma + film görünümü."""
    n = int(round(hedef_sn * FPS))
    z = {"ic": "1.0+0.10*on/{n}", "dis": "1.10-0.10*on/{n}"}.get(hareket, "1.0+0.10*on/{n}").format(n=n)
    x = {"sol": "(iw-iw/zoom)*(1-on/{n})", "sag": "(iw-iw/zoom)*on/{n}"}.get(hareket, "iw/2-(iw/zoom/2)").format(n=n)
    lut = renk_lut(jpg, cikti + ".cube", kare=True)
    vf = ((f"lut3d=file='{lut}'," if lut else "") + f"scale={2*W}:{2*H}:force_original_aspect_ratio=increase,crop={2*W}:{2*H},"
          f"zoompan=z='{z}':x='{x}':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS}"
          + (f",{FILM_GORUNUM}" if FILM_GORUNUM else "") + ",format=yuv420p")
    kos(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", jpg, "-vf", vf, "-frames:v", str(n), "-an",
         "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(FPS), cikti])


def bolum_harita(konu_yol, evreler, hedef_sn, cikti, baslik=None, zemin=None):
    """Sinematik taktik harita (harita_sinema): yapay zekâ kuşbakışı arazi zemini + sancaklı birlikler + ışıltılı oklar."""
    import harita_sinema
    veri = json.load(open(konu_yol if os.path.isabs(konu_yol) else os.path.join(REPO, konu_yol)))
    veri = veri.get("harita", veri)
    ham = cikti + ".ham.mp4"
    if not harita_sinema.render(veri, evreler, hedef_sn, ham, zemin_jpg=zemin, baslik=baslik):
        raise RuntimeError("harita çizilemedi")
    kos(["ffmpeg", "-v", "error", "-y", "-i", ham, "-vf", f"fps={FPS},scale={W}:{H},format=yuv420p",
         "-t", f"{hedef_sn:.3f}", "-an", "-c:v", "libx264", "-crf", "15", "-preset", "medium", cikti])


def bolum_bilgi(spec_yol, zemin, hedef_sn, cikti):
    S = json.load(open(os.path.join(REPO, spec_yol) if not os.path.isabs(spec_yol) else spec_yol))
    S["sure"] = round(hedef_sn, 3)
    if zemin:
        S["zemin"] = zemin
    elif S.get("zemin") and not os.path.isabs(S["zemin"]):
        S["zemin"] = os.path.join(REPO, S["zemin"])
    gecici = cikti + ".spec.json"; json.dump(S, open(gecici, "w"), ensure_ascii=False)
    out = kos([sys.executable, os.path.join(BURASI, "bilgi_ekrani.py"), gecici, cikti + ".ham.mp4"])
    if "BILGI_TAMAM" not in out:
        raise RuntimeError("bilgi ekranı üretilemedi: " + out[-300:])
    kos(["ffmpeg", "-v", "error", "-y", "-i", cikti + ".ham.mp4", "-vf", f"fps={FPS},scale={W}:{H},format=yuv420p",
         "-t", f"{hedef_sn:.3f}", "-an", "-c:v", "libx264", "-crf", "15", "-preset", "medium", cikti])


def bolum_sablon(S, hedef_sn, cikti):
    """bilgi_ekrani şablonuyla tam ekran bölüm (bölüm kartı, kronik alıntısı, arşiv belgesi)."""
    S = dict(S, sure=round(hedef_sn, 3))
    gecici = cikti + ".spec.json"; json.dump(S, open(gecici, "w"), ensure_ascii=False)
    out = kos([sys.executable, os.path.join(BURASI, "bilgi_ekrani.py"), gecici, cikti + ".ham.mp4"])
    if "BILGI_TAMAM" not in out:
        raise RuntimeError("şablon çizilemedi: " + out[-300:])
    vf = f"fps={FPS},scale={W}:{H}" + (f",{FILM_GORUNUM}" if FILM_GORUNUM and S.get("sablon") == "arsiv" else "") + ",format=yuv420p"
    kos(["ffmpeg", "-v", "error", "-y", "-i", cikti + ".ham.mp4", "-vf", vf, "-t", f"{hedef_sn:.3f}", "-an",
         "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(FPS), cikti])


def bolum_canli_yazi(S, klip, hedef_sn, cikti, klasor):
    """Alıntı/kart yazısı duran resim yerine karartılmış HAREKETLİ sahnenin üstünde görünür."""
    siyah, y_, v_ = cikti + ".siyah.png", cikti + ".yazi.mp4", cikti + ".arka.mp4"
    kos(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={W}x{H}", "-frames:v", "1", siyah])
    bolum_sablon(dict(S, zemin=siyah, bulanik=0, karart=0.0), hedef_sn, y_)
    g, k = klip_bul(klasor, klip); bolum_klip(g, k, hedef_sn, v_, False, False)
    kos(["ffmpeg", "-v", "error", "-y", "-i", v_, "-i", y_, "-filter_complex",
         "[0:v]gblur=sigma=5,format=gbrp,colorlevels=romax=0.42:gomax=0.42:bomax=0.42[a];[1:v]format=gbrp[b];[a][b]blend=all_mode=screen,format=yuv420p[v]",
         "-map", "[v]", "-t", f"{hedef_sn:.3f}", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(FPS), cikti])
    for x in (siyah, y_, v_): os.remove(x)
    open(cikti + ".canli", "w").write(klip)


def bolum_arazi(b, hedef_sn, cikti, klasor=None):
    """Arazi: (1) yapay zekâ dron çekimi (gerçek coğrafyadan gerçekçileştirilmiş kare → Wan) + optik akışla izlenen etiketler;
    (2) yoksa gerçek yükseklik verisiyle 3B arazi uçuşu (arazi_3b.py)."""
    ham = sorted(f for f in os.listdir(klasor) if re.fullmatch(rf"\d+_{re.escape(b.get('dosya', 'arazi'))}\.mp4", f)) if klasor else []
    if ham:
        try:
            et = os.path.join(klasor, ham[0].split("_")[0] + "_kare.jpg.etiket.json")
            g_, k_ = klip_bul(klasor, b.get("dosya", "arazi")); bolum_klip(g_, k_, hedef_sn, cikti, False, False)
            if os.path.exists(et):
                out = kos([sys.executable, os.path.join(BURASI, "arazi_3b.py"), "--etiket", cikti, et, cikti + ".et.mp4"])
                if "ARAZI_TAMAM" in out:
                    os.replace(cikti + ".et.mp4", cikti)
            return
        except Exception as e:
            print("arazi dron çekimi kullanılamadı → 3B uçuş:", type(e).__name__, str(e)[:160], flush=True)
    oz = os.path.join(klasor or "", "arazi_ozel.json")
    if os.path.exists(oz):
        b = {**b, **json.load(open(oz))}
    S = {"konum": b["konum"], "isaretler": b.get("isaretler", []), "baslik": b.get("baslik") or b["konum"].get("ad", "")}
    sp = cikti + ".arazi.json"; json.dump(S, open(sp, "w"), ensure_ascii=False)
    out = kos([sys.executable, os.path.join(BURASI, "arazi_3b.py"), sp, cikti + ".ham.mp4", f"{hedef_sn:.3f}"])
    if "ARAZI_TAMAM" not in out:
        raise RuntimeError("arazi çizilemedi: " + out[-300:])
    kos(["ffmpeg", "-v", "error", "-y", "-i", cikti + ".ham.mp4", "-vf", f"fps={FPS},scale={W}:{H},noise=c0s=4:c0f=t+u,format=yuv420p",
         "-t", f"{hedef_sn:.3f}", "-an", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(FPS), cikti])


def ust_katman(p, hedef, S):
    """Klibin üstüne saydam bilgi_ekrani katmanı (isim şeridi, CANLANDIRMA etiketi + diyalog altyazısı)."""
    S = {"sure": round(hedef, 3), "arka": p, **S}
    sp = p + ".ust.json"; json.dump(S, open(sp, "w"), ensure_ascii=False)
    out = kos([sys.executable, os.path.join(BURASI, "bilgi_ekrani.py"), sp, p + ".ust.mp4"])
    if "BILGI_TAMAM" in out:
        kos(["ffmpeg", "-v", "error", "-y", "-i", p + ".ust.mp4", "-t", f"{hedef:.3f}", "-c:v", "libx264", "-crf", "15",
             "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS), p + ".tmp.mp4"])
        os.replace(p + ".tmp.mp4", p)


def donan_kare(p, hedef, sn=0.7):
    """Karakterin ilk görünüşü: klip ilk karesinde kısa bir an donar (isim şeridi bu anda belirir), sonra akar."""
    kos(["ffmpeg", "-v", "error", "-y", "-i", p, "-vf", f"tpad=start_mode=clone:start_duration={sn},trim=duration={hedef:.3f},"
         "setpts=PTS-STARTPTS,format=yuv420p", "-an", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(FPS),
         p + ".don.mp4"])
    os.replace(p + ".don.mp4", p)


def konusma_onayli(klasor, ad):
    """Kullanıcı kararı (22 Ara): dudak uyumunu izleyip onaylamadan konuşma videosu filme girmez.
    Onay: <film klasörü>/konusma_onay.txt içinde 'hepsi' ya da çekim adları (d0_0 d0_1 ...)."""
    try:
        o = open(os.path.join(klasor, "konusma_onay.txt"), encoding="utf-8").read().split()
    except OSError:
        return False
    return "hepsi" in o or ad in o


def diyalog_ac(B):
    """'diyalog' bölümü → kuruluş karesi + satır başına 'konusma' bölümü (karşılıklı çekim)."""
    out = []
    for b in B:
        if b.get("tip") != "diyalog":
            out.append(b); continue
        if b.get("acilis"):
            out.append({"tip": "kare", "kare": b["acilis"], "sure": 2.6, "hareket": "ic", "anlatim": "", "etiket": "CANLANDIRMA"})
        sat = b.get("satirlar", [])
        for k, s in enumerate(sat):                    # karsi: dinleyen karakterin karesi (uzun replikte kesilecek plan)
            dig = [x["kare"] for x in sat[k + 1:] + sat[:k][::-1] if x.get("kare") and x.get("karakter") != s.get("karakter")]
            out.append({"tip": "konusma", **s, "anlatim": "", "karsi": dig[0] if dig else b.get("acilis")})
    return out


def vurus_sesi(sn=2.2):
    """Doruk anı için derin vuruş: alçalan alt frekans + kısa gürültü darbesi (kodla üretilir, telifsiz)."""
    t = np.arange(int(sn * SR)) / SR
    f = 62 * np.exp(-t * 0.9) + 30
    alt = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
    g = np.random.default_rng(1).standard_normal(len(t)) * np.exp(-t * 18)
    from scipy.signal import butter, lfilter
    b_, a_ = butter(2, 900 / (SR / 2)); g = lfilter(b_, a_, g)
    x = alt * 0.9 + g * 0.35
    return (x / (np.abs(x).max() + 1e-6)).astype(np.float32)


def ortam_yatagi(n):
    """Sürekli, çok alçak rüzgâr/ortam yatağı: sessiz geçişlerde 'ölü' an olmaz (kodla, telifsiz)."""
    from scipy.signal import butter, lfilter
    rng = np.random.default_rng(9); x = rng.standard_normal(n).astype(np.float32)
    b_, a_ = butter(2, [120 / (SR / 2), 700 / (SR / 2)], "band"); x = lfilter(b_, a_, x).astype(np.float32)
    lfo = 0.6 + 0.4 * np.sin(2 * np.pi * np.arange(n) / SR / 7.3) * np.sin(2 * np.pi * np.arange(n) / SR / 3.1)
    x = x * lfo
    return x / (np.abs(x).max() + 1e-6)


# ------------------------------------------------------------------ ses
def foley_hazirla(P, B, klasor, dizin):
    """Görüntüye senkron ses efekti (HunyuanVideo-Foley) — klip başına _foley_<ad>.wav. İsteğe bağlı; hata kurguyu durdurmaz."""
    if os.environ.get("FOLEY", "1") != "1":
        return
    is_yol = os.path.join(BURASI, "isler", P["ad"] + ".json")
    istemler = {c["ad"]: c.get("istem", "") for c in (json.load(open(is_yol)).get("cekimler", []) if os.path.exists(is_yol) else [])}
    isler = []
    for b in B:
        if b["tip"] != "klip":
            continue
        cik = os.path.join(klasor, f"_foley_{b['dosya']}.wav")
        ham = sorted(f for f in os.listdir(klasor) if re.fullmatch(rf"\d+_{re.escape(b['dosya'])}\.mp4", f))
        if os.path.exists(cik) or not ham:
            continue
        gorsel = (istemler.get(b["dosya"]) or "")[:300]
        isler.append({"video": os.path.join(klasor, ham[0]), "cikti": cik,
                      "istem": f"Realistic battle foley for this scene: {gorsel} Swords, armor, horses, footsteps, wind, distant shouts; no music, no speech."})
    if not isler:
        return
    lst = os.path.join(dizin, "foley_isler.json"); json.dump(isler, open(lst, "w"), ensure_ascii=False)
    r = subprocess.run([sys.executable, os.path.join(BURASI, "foley_uret.py"), lst])
    print("foley:", "tamam" if r.returncode == 0 else "kullanılamadı (klip sesleri / sessiz)", flush=True)



def muzik_al(dizin, toplam, istem, sinirlar):
    hedef = os.path.join(dizin, "muzik.wav")
    if os.environ.get("MUZIK", "ace") == "ace" and not os.path.exists(hedef):
        r = subprocess.run([sys.executable, os.path.join(BURASI, "muzik_uret.py"), hedef, str(toplam + 2), istem])
        if r.returncode:
            print("ACE-Step müziği üretilemedi → yedek müzik yatağı", flush=True)
    if os.path.exists(hedef):
        x = wav_oku(hedef); kaynak = "ace-step-1.5"
    else:
        from motor.uretim import uzun_kurgu
        x = uzun_kurgu.muzik_yatagi(sinirlar, toplam); kaynak = "kod-yatak"
        if uzun_kurgu.SR != SR:
            from scipy.signal import resample_poly
            g = math.gcd(uzun_kurgu.SR, SR); x = resample_poly(x, SR // g, uzun_kurgu.SR // g).astype(np.float32)
    n = int(math.ceil(toplam * SR))
    if len(x) < n:                      # döngüyle uzat (1 sn çapraz geçiş)
        cf = min(SR, len(x) // 4); r_ = np.linspace(0, 1, cf, dtype=np.float32); y = x.copy()
        while len(y) < n:
            y = np.concatenate([y[:-cf], y[-cf:] * (1 - r_) + x[:cf] * r_, x[cf:]])
        x = y
    x = np.pad(x, (0, max(0, n - len(x))))[:n]          # tam n örnek (yuvarlama farkı 1 örnek bile olsa)
    x = x / (np.abs(x).max() + 1e-6)
    return x, kaynak


def zarf(a):
    adim = SR // 100; m = len(a) // adim + 1
    p = np.zeros(m * adim, np.float32); p[:len(a)] = np.abs(a)
    akt = (p.reshape(m, adim).max(axis=1) > 0.02).astype(np.float32)
    cek = np.convolve(akt, np.ones(30), "same") > 0
    yum = np.convolve(cek.astype(np.float32), np.hanning(60) / np.hanning(60).sum(), "same")
    return np.interp(np.arange(len(a)) / adim, np.arange(m), np.clip(yum, 0, 1)).astype(np.float32)


def loudnorm(girdi, cikti, I=-14, TP=-1.5, LRA=11):
    f = f"loudnorm=I={I}:TP={TP}:LRA={LRA}"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", girdi, "-af", f + ":print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    o = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr).group(0))
    f2 = (f"{f}:measured_I={o['input_i']}:measured_TP={o['input_tp']}:measured_LRA={o['input_lra']}:"
          f"measured_thresh={o['input_thresh']}:offset={o['target_offset']}:linear=true")
    kos(["ffmpeg", "-v", "error", "-y", "-i", girdi, "-af", f2, "-ar", str(SR), "-c:a", "pcm_s16le", cikti])
    return float(o["input_i"])


def srt_zaman(t):
    ms = int(round(t * 1000)); return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


# ------------------------------------------------------------------ ana akış
def main():
    plan_yol, klasor, cikti = sys.argv[1:4]
    P = json.load(open(plan_yol))
    dizin = os.path.join(os.path.dirname(os.path.abspath(cikti)), "_kurgu_" + P["ad"]); os.makedirs(dizin, exist_ok=True)
    B = diyalog_ac(P["bolumler"])
    for b in B:                                       # atla: süre için çıkarılan bölüm (sıra numaraları ve hazır bölümler kaymaz)
        if b.get("atla"): b.update(tip="atla", anlatim="")
    # Klibi üretilemeyen çekim: anlatımıyla birlikte atılmaz, aynı çekimin sinematik başlangıç karesine düşer (hareketli kare)
    try:
        sira_ = {c["ad"]: n for n, c in enumerate(json.load(open(os.path.join(BURASI, "isler", P["ad"] + ".json")))["cekimler"])}
        dosyalar_ = set(os.listdir(klasor))
        for b in B:
            if b.get("tip") == "klip" and b.get("dosya") in sira_:
                n_ = f"{sira_[b['dosya']]:02d}"
                if f"{n_}_{b['dosya']}.mp4" not in dosyalar_ and f"{n_}_kare.jpg" in dosyalar_:
                    print(f"klip yok → kare: {b['dosya']}", flush=True)
                    b.update(tip="kare", kare=f"{n_}_kare.jpg", sure=b.get("sure", 5))
    except Exception as e:
        print("klip→kare eşlemesi atlandı:", type(e).__name__, str(e)[:120], flush=True)
    wavlar = anlatim_uret({f"b{i:02d}": b.get("anlatim", "") for i, b in enumerate(B)}, dizin,
                          {f"b{i:02d}": b.get("ton", "") for i, b in enumerate(B)},
                          {f"b{i:02d}" for i, b in enumerate(B) if b.get("alinti")})
    foley_hazirla(P, B, klasor, dizin)
    if os.environ.get("IYILESTIR", "1") == "1" and os.environ.get("BUYUTME", "esrgan") != "seedvr" and not _sure_daraldi():
        subprocess.Popen([sys.executable, os.path.join(BURASI, "iyi_toplu.py"), os.path.abspath(plan_yol), os.path.abspath(klasor)])
        for _ in range(20):
            time.sleep(1)
            if _toplu_calisiyor(): break
    sesler = {i: wav_oku(p) for i, p in wavlar.items()}

    # üretilemeyen klip/kare bölümleri atlanır (film çökmez); anlatımları da atlanır
    def _var(b):
        if b["tip"] == "atla":
            return False
        try:
            if b["tip"] == "klip":
                return bool(sorted(f for f in os.listdir(klasor) if re.fullmatch(rf"\d+_{re.escape(b['dosya'])}\.mp4", f)))
            if b["tip"] == "kare":
                return bool(b.get("kare")) and os.path.exists(os.path.join(klasor, b["kare"]))
            if b["tip"] == "konusma":
                return os.path.exists(b["ses"]) and (bool(sorted(f for f in os.listdir(klasor) if re.fullmatch(
                    rf"\d+_{re.escape(b['dosya'])}\.mp4", f))) or os.path.exists(os.path.join(klasor, b["kare"])))
            if b["tip"] == "arsiv":
                return os.path.exists(os.path.join(klasor, b["gorsel"]))
        except Exception:
            return False
        return True
    eksik = [i for i, b in enumerate(B) if not _var(b)]
    if eksik:
        print(f"eksik {len(eksik)} bölüm atlanıyor: {eksik[:20]}", flush=True)
    parcalar, zaman, alt, sinirlar = [], 0.0, [], []
    konusmalar, vuruslar, son_kare = [], [], None
    for i, b in enumerate(B):
        if i in eksik:
            continue
        bid = f"b{i:02d}"
        a_sn = len(sesler[bid]) / SR if bid in sesler else 0.0
        if b["tip"] in ("konusma", "arsiv", "alinti", "bolum", "arazi"):      # belgesel katmanları (hata → bölüm atlanır)
            p = os.path.join(dizin, f"bol_{i:02d}.mp4")
            try:
                if b["tip"] == "konusma":
                    ses_ = wav_oku(b["ses"]); s_sn = len(ses_) / SR
                    hedef = round((s_sn + 0.55) * FPS) / FPS
                    ham_ = sorted(f for f in os.listdir(klasor) if re.fullmatch(rf"\d+_{re.escape(b['dosya'])}\.mp4", f))
                    if ham_ and not konusma_onayli(klasor, b["dosya"]):
                        print(f"  {b['dosya']}: konuşma videosu onay bekliyor → kare + ses", flush=True); ham_ = []
                    hazir_ = _hazir(p, hedef)
                    if hazir_:
                        pass
                    elif ham_:
                        g_, k_ = klip_bul(klasor, b["dosya"]); v_sn = int(sure_olc(g_) * FPS - 1) / FPS
                        kars = os.path.join(klasor, b.get("karsi") or "")
                        if hedef - v_sn > 0.9 and os.path.isfile(kars):      # konuşan → dinleyen kesmesi (ses kesintisiz)
                            bolum_klip(g_, k_, v_sn, p + ".1.mp4", False, False, yavas=False)
                            bolum_kare(kars, hedef - v_sn, p + ".2.mp4", "ic")
                            kos(["ffmpeg", "-v", "error", "-y", "-i", p + ".1.mp4", "-i", p + ".2.mp4", "-filter_complex",
                                 "[0:v]setsar=1[a];[1:v]setsar=1[b];[a][b]concat=n=2:v=1:a=0,format=yuv420p[v]", "-map", "[v]",
                                 "-t", f"{hedef:.3f}", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(FPS), p])
                        else:
                            bolum_klip(g_, k_, hedef, p, False, False, yavas=False)
                    else:
                        bolum_kare(os.path.join(klasor, b["kare"]), hedef, p, "ic")
                    if not DIKEY and not hazir_:
                        ust_katman(p, hedef, {"sablon": "etiket", "etiket": "CANLANDIRMA" if b.get("canlandirma") else "",
                                              "altyazi": b["metin"], "konusan": b.get("karakter", "")})
                    konusmalar.append((zaman, ses_)); alt.append((zaman, zaman + s_sn, f"{b.get('karakter', '')}: {b['metin']}"))
                else:
                    taban = float(b.get("sure", 5))
                    hedef = round(max(taban, (a_sn + PAY_BAS + PAY_SON) if a_sn else 0) * FPS) / FPS
                    if _hazir(p, hedef) and (not b.get("zemin_klip") or os.path.exists(p + ".canli") and open(p + ".canli").read() == b["zemin_klip"]):
                        pass
                    elif b["tip"] == "arazi":
                        bolum_arazi(b, hedef, p, klasor)
                    else:
                        S = {k: v for k, v in b.items() if k not in ("tip", "anlatim", "sure", "alinti", "zemin_klip")}
                        S["sablon"] = b["tip"]
                        if b["tip"] == "arsiv":
                            S.update(gorsel=os.path.join(klasor, b["gorsel"]), zemin=os.path.join(klasor, b["gorsel"]),
                                     bulanik=22, karart=0.72)
                        elif son_kare:
                            S.update(zemin=son_kare, bulanik=12, karart=0.7)
                        if b.get("zemin_klip"): bolum_canli_yazi(S, b["zemin_klip"], hedef, p, klasor)
                        else: bolum_sablon(S, hedef, p)
                    if bid in sesler:
                        alt.append((zaman + PAY_BAS, zaman + PAY_BAS + a_sn, b["anlatim"]))
            except Exception as e:
                print(f"[{i + 1}/{len(B)}] {b['tip']} atlandı: {type(e).__name__} {str(e)[:200]}", flush=True)
                sesler.pop(bid, None); continue
            print(f"[{i + 1}/{len(B)}] {b['tip']}: {hedef:.2f} sn", flush=True)
            sinirlar.append({"bas": zaman, "son": zaman + hedef, "tip": b["tip"], "anlatim": b.get("anlatim", ""),
                             "ad": b.get("dosya") or b["tip"]})
            parcalar.append((p, zaman, bid)); zaman += hedef
            continue
        if b["tip"] == "klip":
            girdi, kip = klip_bul(klasor, b["dosya"]); taban = sure_olc(girdi)
        elif b["tip"] == "kare":
            kp_ = os.path.join(klasor, b["kare"]) if b.get("kare") else None
            taban = float(b.get("sure", 5))
        else:
            taban = float(b.get("sure", 5))
        hedef = max(taban, (a_sn + PAY_BAS + PAY_SON) if a_sn else 0, float(b.get("en_az", 0)))
        hedef = round(hedef * FPS) / FPS
        p = os.path.join(dizin, f"bol_{i:02d}.mp4")
        print(f"[{i + 1}/{len(B)}] {b['tip']} {b.get('dosya') or b.get('spec')}: {hedef:.2f} sn (anlatım {a_sn:.2f})", flush=True)
        koru_ = os.environ.get("KORU", "").strip()
        hazir_ = _hazir(p, hedef) and not (b["tip"] == "klip" and koru_ != "hepsi" and hedef / taban > 1.32 and str(i) not in koru_.split(","))
        kay_ = girdi if b["tip"] == "klip" else kp_ if b["tip"] == "kare" else None
        if hazir_ and kay_ and os.path.exists(kay_) and os.path.getmtime(kay_) > os.path.getmtime(p): hazir_ = False     # kaynağı yenilenen bölüm yeniden çizilir
        ekli_ = b["tip"] == "klip" and bool(b.get("ek")) and hedef / taban > 1.15
        if ekli_: hazir_ = _hazir(p, hedef) and ek_hazir(b, p, klasor) and os.path.getmtime(girdi) <= os.path.getmtime(p)
        elif os.path.exists(p + ".ek.json"): os.remove(p + ".ek.json"); hazir_ = False
        iz_ = hud_iz(b) if b["tip"] == "klip" else "ordu:" + json.dumps(json.load(open(ORDU_SPEC))[b["ordu"]], sort_keys=True) if b["tip"] == "ordu" else ""; izy_ = p + ".hud.json"
        if iz_ != (open(izy_).read() if os.path.exists(izy_) else ""): hazir_ = False
        if b["tip"] == "klip" and (open(p + ".akar").read() if os.path.exists(p + ".akar") else "") != RENK_SURUM: hazir_ = False      # renk/görünüm sürümü değişince bir kez yenilenir
        if not hazir_: print("    çiziliyor", flush=True)
        try:
            if hazir_:
                pass
            elif ekli_:
                bolum_ekli(b, girdi, kip, hedef, p, klasor, i == 0, i == len(B) - 1)
            elif b["tip"] == "klip":
                bolum_klip(girdi, kip, hedef, p, i == 0, i == len(B) - 1)
            elif b["tip"] == "kare":
                bolum_kare(kp_, hedef, p, b.get("hareket", "ic"))
            elif b["tip"] == "ordu":                   # gerçek arazi üzerinde ordu animasyonu (arazi_ordu.py)
                out = kos([sys.executable, os.path.join(BURASI, "arazi_ordu.py"), ORDU_SPEC, b["ordu"], p, f"{hedef:.3f}"])
                if "ORDU_TAMAM" not in out: raise RuntimeError("ordu animasyonu çizilemedi: " + out[-300:])
            elif b["tip"] == "harita":
                zh = os.path.join(klasor, b["zemin"]) if b.get("zemin") else None
                bolum_harita(b["konu"], b["evreler"], hedef, p, b.get("baslik"), zh if zh and os.path.exists(zh) else None)
            else:
                z = b.get("zemin"); z = os.path.join(klasor, z) if z and not os.path.isabs(z) else z
                bolum_bilgi(b["spec"], z if z and os.path.exists(z) else None, hedef, p)
        except Exception as e:                         # tek bölüm filmi düşürmesin: son sinematik kare + anlatım sürer
            print(f"[{i + 1}/{len(B)}] {b['tip']} çizilemedi → yedek kare: {type(e).__name__} {str(e)[:220]}", flush=True)
            yed = kp_ if b["tip"] == "kare" else son_kare
            try:
                if yed and yed.endswith(".mp4"):
                    y_ = p + ".yedek.jpg"; kos(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", yed, "-frames:v", "1", y_]); yed = y_
                bolum_kare(yed, hedef, p, "ic")
            except Exception as e2:
                print(f"    yedek de olmadı, bölüm atlandı: {type(e2).__name__}", flush=True); sesler.pop(bid, None); continue
        if not hazir_ and b["tip"] == "ordu": open(izy_, "w").write(iz_)      # eski duran kare çizimi "hazır" sanılmasın
        if not hazir_ and b["tip"] == "klip":
            open(izy_, "w").write(iz_); open(p + ".akar", "w").write(RENK_SURUM)
        if b.get("etiket") and not DIKEY and not hazir_:
            try:
                ust_katman(p, hedef, {"sablon": "etiket", "etiket": b["etiket"]})
            except Exception as e:
                print("etiket atlandı:", str(e)[:160], flush=True)
        if b.get("vurus"):
            vuruslar.append(zaman)
        if b["tip"] == "kare" and kp_:
            son_kare = kp_
        elif b["tip"] == "klip":
            son_kare = girdi
        if b.get("alt_yazi") and not DIKEY and not hazir_ and b["tip"] == "klip" and os.environ.get("DONMA", "0") == "1":
            try:
                donan_kare(p, hedef)
            except Exception as e:
                print("donan kare atlandı:", e, flush=True)
        if b.get("alt_yazi") and not DIKEY and not hazir_:   # komutan adı / tarih-yer kartı (saydam, klibin üstüne)
            try:
                S = {"sablon": "alt_yazi", "sure": round(hedef, 3), "arka": p, **b["alt_yazi"]}
                sp = p + ".alt.json"; json.dump(S, open(sp, "w"), ensure_ascii=False)
                out = kos([sys.executable, os.path.join(BURASI, "bilgi_ekrani.py"), sp, p + ".alt.mp4"])
                if "BILGI_TAMAM" in out:
                    kos(["ffmpeg", "-v", "error", "-y", "-i", p + ".alt.mp4", "-t", f"{hedef:.3f}", "-c:v", "libx264", "-crf", "15",
                         "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS), p + ".tmp.mp4"])
                    os.replace(p + ".tmp.mp4", p)
            except Exception as e:
                print("isim şeridi atlandı:", str(e)[:160], flush=True)
        if bid in sesler:
            alt.append((zaman + PAY_BAS, zaman + PAY_BAS + a_sn, b["anlatim"]))
        sinirlar.append({"bas": zaman, "son": zaman + hedef, "tip": b["tip"], "anlatim": b.get("anlatim", ""),
                         "ad": b.get("dosya") or b.get("spec")})
        parcalar.append((p, zaman, bid)); zaman += hedef

    toplam = zaman; n = int(math.ceil(toplam * SR))   # tüm ses izleri tam n örnek
    sahne = np.zeros(n, np.float32)
    for (p, bas, bid) in parcalar:
        b = B[int(bid[1:])]
        if b["tip"] == "ordu" and b.get("ses"):        # animasyonun altına aynı savaşın sahne sesi (alçak, döngülü)
            try:
                fol = os.path.join(klasor, f"_foley_{b['ses']}.wav"); w_ = os.path.join(dizin, f"sahne_{bid}.wav"); sn_ = sure_olc(p)
                kos(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", fol, "-t", f"{sn_:.3f}", "-af", f"afade=t=in:d=0.5,afade=t=out:st={max(0, sn_ - 0.6):.2f}:d=0.6", "-ac", "1", "-ar", str(SR), w_])
                x = wav_oku(w_).astype(np.float32); x = x / (np.abs(x).max() + 1e-6) * 0.55; k = int(bas * SR); m = min(len(x), n - k); sahne[k:k + m] += x[:m]
            except Exception as e:
                print("animasyon sesi atlandı:", b.get("ses"), str(e)[:120], flush=True)
        if b["tip"] != "klip":
            continue
        try:
            fol = os.path.join(klasor, f"_foley_{b['dosya']}.wav")
            ham_ = sorted(f for f in os.listdir(klasor) if re.fullmatch(rf"\d+_{re.escape(b['dosya'])}\.mp4", f))
            src = fol if os.path.exists(fol) else (os.path.join(klasor, ham_[0]) if ham_ else None)
            if not src or "audio" not in kos(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", src]):
                continue
            w_ = os.path.join(dizin, f"sahne_{bid}.wav")
            if os.path.exists(p + ".ek.json"): src = ek_ses(b, p, klasor, src, os.path.join(dizin, f"ekses_{bid}.wav"))
            hz_ = min(max(sure_olc(p) / sure_olc(src), 1.0), AGIR_SINIR)      # görüntü ağırlaştıysa sesi de aynı oranda uzat (nal/kılıç senkronu)
            at_ = [] if hz_ < 1.05 else ["-af", f"atempo={1 / hz_:.4f}" if hz_ <= 2 else f"atempo=0.5,atempo={2 / hz_:.4f}"]
            kos(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", *at_, "-ac", "1", "-ar", str(SR), w_])
            x = wav_oku(w_); x = x / (np.abs(x).max() + 1e-6)
            # J-kesme: sahnenin sesi görüntüden JKES sn önce, yumuşak girişle başlar (izleyiciyi sonraki plana çeker);
            # sonunda kısa yumuşak çıkış — kesmelerde tık/ani kopma olmaz
            j_ = int(float(os.environ.get("JKES", "0.45")) * SR) if bas > 0 else 0
            f_ = min(len(x) // 3, int(0.25 * SR))
            x = x.astype(np.float32)
            if j_:
                giris = np.linspace(0, 1, min(j_, len(x)), dtype=np.float32); x[:len(giris)] *= giris
            if f_:
                x[-f_:] *= np.linspace(1, 0, f_, dtype=np.float32)
            k = max(0, int(bas * SR) - j_); m = min(len(x), n - k); sahne[k:k + m] += x[:m]
        except Exception as e:   # sahne sesi isteğe bağlı; kurguyu bozmaz
            print("sahne sesi atlandı:", b.get("dosya"), e, flush=True)
    anl = np.zeros(n, np.float32)
    for p, bas, bid in parcalar:
        if bid in sesler:
            x = sesler[bid]; x = x / (np.abs(x).max() + 1e-6) * 0.89
            k = int((bas + PAY_BAS) * SR); anl[k:k + len(x)] += x[:max(0, n - k)]
    for bas, x in konusmalar:                         # diyalog sesleri (müzik altlarında kısılır)
        x = x / (np.abs(x).max() + 1e-6) * 0.85; k = int(bas * SR); anl[k:k + len(x)] += x[:max(0, n - k)]
    muz, kaynak = muzik_al(dizin, toplam, P.get("muzik_istemi", "epic cinematic orchestral score, instrumental"), sinirlar)
    taban_db, duck_db = float(P.get("muzik_db", -14)), float(P.get("duck_db", -10))
    kazanc = 10 ** ((taban_db + duck_db * zarf(anl)) / 20)
    sb = int(1.5 * SR); kazanc[:sb] *= np.linspace(0, 1, sb); kazanc[-2 * sb:] *= np.linspace(1, 0, 2 * sb)   # müzik giriş/çıkış
    sahne_kaz = 10 ** ((float(P.get("sahne_db", -16)) - 8 * zarf(anl)) / 20)   # anlatım varken efektler biraz kısılır
    vur = np.zeros(n, np.float32); vs = vurus_sesi()
    for t_ in vuruslar:                               # doruk: 1.2 sn önce müzik çekilir (nefes), vuruşla geri gelir
        k0, k1, k2 = int(max(0, t_ - 1.3) * SR), int(max(0, t_ - 0.15) * SR), min(n, int((t_ + 0.25) * SR))
        if k1 > k0:
            kazanc[k0:k1] *= np.linspace(1, 0.12, k1 - k0)
        kazanc[k1:min(n, int(t_ * SR))] *= 0.12
        if k2 > int(t_ * SR):
            kazanc[int(t_ * SR):k2] *= np.linspace(0.12, 1, k2 - int(t_ * SR))
        k = int(t_ * SR); vur[k:k + len(vs)] += vs[:max(0, n - k)]
    ortam = ortam_yatagi(n) * 10 ** (float(os.environ.get("ORTAM_DB", "-34")) / 20)
    karisim = anl + muz[:n] * kazanc + sahne * sahne_kaz + vur * 10 ** (float(os.environ.get("VURUS_DB", "-7")) / 20) + ortam
    ham = os.path.join(dizin, "karisim.wav"); sf.write(ham, karisim / max(1.0, float(np.abs(karisim).max())), SR)
    son_ses = os.path.join(dizin, "karisim_lufs.wav"); olculen = loudnorm(ham, son_ses)

    liste = os.path.join(dizin, "liste.txt"); open(liste, "w").write("".join(f"file '{p}'\n" for p, _, _ in parcalar))
    goruntu = os.path.join(dizin, "goruntu.mp4")
    kos(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", liste, "-c", "copy", goruntu])
    kos(["ffmpeg", "-v", "error", "-y", "-i", goruntu, "-i", son_ses, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", cikti + ".tmp.mp4"])
    os.replace(cikti + ".tmp.mp4", cikti)
    if not DIKEY:   # Harp Sineması imzası: sol üst mühür + sonda logo kartı (dikey filmi shorts_kes markalar)
        try:
            import marka
            marka.markala_film(cikti, FPS)
        except Exception as e:
            print("MARKA_ATLANDI", e, flush=True)
    srt = os.path.splitext(cikti)[0] + ".srt"
    open(srt, "w").write("".join(f"{k + 1}\n{srt_zaman(a)} --> {srt_zaman(b_)}\n{t}\n\n" for k, (a, b_, t) in enumerate(alt)))
    # YouTube bölümleri (açıklamaya): 00:00 + her perde kartının başlangıcı (YouTube en az 3 bölüm, ilki 00:00 ister)
    perdeler = [(x["bas"], B[int(bid[1:])]) for x, (_, _, bid) in zip(sinirlar, parcalar) if B[int(bid[1:])].get("tip") == "bolum"]
    if len(perdeler) >= 2:
        sat = ["00:00 Giriş"] + [f"{int(t) // 60:02d}:{int(t) % 60:02d} {b_['no']} · {b_['baslik']}" for t, b_ in perdeler]
        open(os.path.splitext(cikti)[0] + "_bolumler.txt", "w").write("\n".join(sat) + "\n")
    rapor = {"cikti": cikti, "sure_sn": round(toplam, 2), "bolumler": [{k: (round(v, 3) if isinstance(v, float) else v)
                                                                       for k, v in x.items()} for x in sinirlar], "muzik": kaynak, "olculen_LUFS_once": olculen, "bolum": len(B), "srt": srt}
    json.dump(rapor, open(os.path.join(dizin, "rapor.json"), "w"), ensure_ascii=False, indent=1)
    print("FILM_TAMAM", json.dumps(rapor, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
