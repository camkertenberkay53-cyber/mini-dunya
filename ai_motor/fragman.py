"""Dikey fragman (Shorts): film kliplerinden 15–25 sn'lik tanıtım. Yayın saati videoya YAZILMAZ (eskimesin), açıklamaya yazılır.
Kullanım: python fragman.py FRAGMAN.json KLIP_KLASORU CIKTI.mp4 [MUZIK.wav]
JSON: {"cekimler":[{"dosya":"111_d0_1","bas":0,"sure":3,"x":0.62,"ses":true,"yazi":"...","alt":"...","vurus":true,"kararma":0.2}],
       "kart":{"baslik":"OTLUKBELİ 1473","alt":"Sinematik belgesel","cagri":"Tam film Harp Sineması'nda","sure":3.2}}"""
import glob, json, os, re, subprocess, sys, tempfile, wave
import numpy as np

BUR = os.path.dirname(os.path.abspath(__file__)); W, H, FPS, SR = 1080, 1920, 30, 48000
GORUNUM = ("curves=all='0/0 0.25/0.21 0.75/0.79 1/1',split[fa][fb];[fb]lutyuv=y='if(gt(val\\,190)\\,val\\,0)':u=128:v=128,gblur=sigma=14,"
           "colorchannelmixer=rr=1:gg=0.45:bb=0.25[fh];[fa][fh]blend=all_mode=screen:all_opacity=0.18,noise=c0s=4:c0f=t+u,vignette=PI/6")


def kos(k):
    r = subprocess.run(k, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout)[-600:])
    return r.stdout


def boy(yol):
    a = json.loads(kos(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height,avg_frame_rate", "-of", "json", yol]))["streams"][0]
    p, q = a["avg_frame_rate"].split("/")
    return int(a["width"]), int(a["height"]), float(p) / float(q)


def buyuk(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


def ass(yol, satirlar):
    z = lambda t: f"0:{int(t // 60):02d}:{t % 60:05.2f}"
    bas = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
           "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           "Style: Buyuk,Cinzel,86,&H00D6EBF5,&H00FFFFFF,&H00101010,&H90000000,1,0,0,0,100,100,3,0,1,3,3,5,80,80,0,1",
           "Style: Alt,EB Garamond,78,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,4,2,2,90,90,500,1", "",
           "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    open(yol, "w", encoding="utf-8").write("\n".join(bas + [f"Dialogue: 0,{z(a)},{z(b)},{st},,0,0,0,,{{\\fad(180,180)}}{t}" for a, b, st, t in satirlar]) + "\n")


def oku(yol, bas=0.0, sure=None):
    k = ["ffmpeg", "-v", "error", "-ss", f"{bas}", *(["-t", f"{sure}"] if sure else []), "-i", yol, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    r = subprocess.run(k, capture_output=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy() if r.returncode == 0 and r.stdout else np.zeros((0, 2), np.float32)


def vurus(sn=1.9):
    t = np.arange(int(sn * SR)) / SR; f = 60 * np.exp(-t * 1.1) + 30
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.4) + 0.25 * np.random.default_rng(1).standard_normal(len(t)) * np.exp(-t * 22)
    return np.repeat((x / np.abs(x).max())[:, None], 2, 1).astype(np.float32)


PY, PH = 300, 1300            # kuş bakışı düzeni: üstte bilgi kutuları, altında geniş kadraj (kaynağın ~%47'si), çevresi bulanık


def kusbakisi(v, c, s, cikti, td):
    """Geniş hava çekimini dikey ekrana yerleştirir; birlik etiketleri üst şeritte, çizgisi birliğe iner."""
    import hud
    gor = W / (PH * 16 / 9); x0, x1 = c.get("x", [0.5, 0.5]) if isinstance(c.get("x"), list) else (c.get("x", 0.5),) * 2; x0, x1 = [min(max(x, gor / 2), 1 - gor / 2) for x in (x0, x1)]
    bas = float(c.get("bas", 0)); ham = cikti + ".ham.mp4"; tam = bool(c.get("hazir"))      # hazir: zaten W×PH çizilmiş arazi animasyonu
    on = "" if tam else f"scale=-2:{PH}:flags=lanczos,crop={W}:{PH}:'(iw*{x0:.4f}-ow/2)+iw*{x1 - x0:.4f}*t/{s:.3f}':0,"
    fc = (f"[0:v]setpts=PTS-STARTPTS,fps={FPS},split[a][b];[b]scale=480:-2,crop=ih*9/16:ih,scale=270:480,gblur=sigma=14,scale={W}:{H},eq=brightness=-0.16:saturation=0.8[z];"
          f"[a]{on}setsar=1,{GORUNUM},format=yuva420p,geq=lum='p(X,Y)':cb='p(X,Y)':cr='p(X,Y)':a='255*min(1,min(Y,H-1-Y)/34)'[k];[z][k]overlay=0:{PY},format=yuv420p[v]")
    kos(["ffmpeg", "-v", "error", "-y", "-ss", f"{bas}", "-i", v, "-filter_complex", fc, "-map", "[v]", "-frames:v", str(int(round(s * FPS))), "-an", "-c:v", "libx264", "-crf", "13", "-preset", "medium", "-r", str(FPS), ham])
    T = None if tam else hud.tanim(c["hud"])
    if not T: os.replace(ham, cikti); return
    d = float(kos(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v])); E = [T["etiketler"][i] for i in c.get("etiket", range(min(2, len(T["etiketler"]))))]
    hud.W, hud.H = 1920, 1080; gen = PH * 16 / 9; Y = []
    for i, e in enumerate(E):
        yol = []
        for k in range(13):
            q = k / 12; px, py = hud.yer(e["yol"], (bas + q * s) / d); cx = x0 + (x1 - x0) * q
            yol.append([q, ((px / 1920 - cx) * gen + W / 2) / W, (PY + py / 1080 * PH) / H])
        Y.append(dict(e, yol=yol, halka=[v_ * gen / W for v_ in e.get("halka", [0.05, 0.02])], u=[0.04 + 0.09 * i, 1.6]))
    Y.sort(key=lambda e: e["yol"][6][1])
    for i, e in enumerate(Y): e["kutu"] = [0.5 if len(Y) == 1 else (0.265, 0.735)[i], 0.098]
    j = cikti + ".hud.json"; json.dump({"t": {"etiketler": Y}}, open(j, "w")); hud.SPEC = j; hud.W, hud.H = W, H; hud.uygula("t", ham, cikti, s, FPS); hud.SPEC = os.path.join(os.path.dirname(BUR), "colab", "hud.json")


def kart_ciz(k, yol):
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    im = Image.new("RGB", (W, H), (10, 9, 8)); g = Image.new("L", (W, H), 0); d = ImageDraw.Draw(g)
    d.ellipse([-300, H - 520, W + 300, H + 620], fill=120); g = g.filter(ImageFilter.GaussianBlur(170))
    im = Image.composite(Image.new("RGB", (W, H), (120, 46, 18)), im, g)
    lg = Image.open(os.path.join(BUR, "marka", "hs_logo.png")).convert("RGBA").resize((300, 300), Image.LANCZOS); im.paste(lg, ((W - 300) // 2, 480), lg)
    d = ImageDraw.Draw(im); yt = next(p for p in (os.path.expanduser("~/.fonts"), os.path.join(BUR, "yazitipi"), BUR) if os.path.exists(os.path.join(p, "Cinzel.ttf")))

    def yaz(s, y, b, ad, renk, kalin=None):
        while True:
            f = ImageFont.truetype(os.path.join(yt, ad), b)
            if kalin:
                try:
                    f.set_variation_by_axes([kalin])
                except Exception:
                    pass
            if d.textlength(s, font=f) <= W - 140 or b < 24:
                break
            b -= 2
        d.text((W / 2, y), s, font=f, fill=renk, anchor="mm")
    yaz(buyuk(k["baslik"]), 940, 118, "Cinzel.ttf", (245, 235, 214), 700)
    d.line([(W / 2 - 220, 1030), (W / 2 + 220, 1030)], fill=(219, 181, 107), width=3)
    yaz(k.get("alt", ""), 1100, 58, "EBGaramond.ttf", (219, 181, 107), 500)
    yaz(k.get("cagri", ""), 1240, 54, "EBGaramond.ttf", (245, 235, 214), 500)
    im.save(yol)


def main():
    S = json.load(open(sys.argv[1])); K, cikti = sys.argv[2:4]; muz = sys.argv[4] if len(sys.argv) > 4 else None
    td = tempfile.mkdtemp(); parca, satir, t = [], [], 0.0; ses = np.zeros((SR * 90, 2), np.float32); konusma = np.zeros(SR * 90, np.float32)

    def ekle(x, bas, kaz=1.0):
        i = int(bas * SR); n = min(len(x), len(ses) - i); ses[i:i + n] += x[:n] * kaz
    for n, c in enumerate(S["cekimler"]):
        if c.get("ordu"):                                    # gerçek arazi üzerinde ordu animasyonu (dikey düzen için çizilir)
            v = f"{td}/o{n}.mp4"; subprocess.run(
                [sys.executable, os.path.join(BUR, "arazi_ordu.py"), os.path.join(os.path.dirname(BUR), "colab", "ordu_sahneleri.json"), c["ordu"], v, f"{float(c['sure']) + 0.1:.2f}"], env=dict(os.environ, ORDU_BOY=f"{W}x{PH}"), check=True, capture_output=True)
            p = f"{td}/p{n:02d}.mp4"; s = float(c["sure"]); kusbakisi(v, dict(c, bas=0, hazir=True), s, p, td); parca.append(p)
            if c.get("vurus"): ekle(vurus(), t, 0.7)
            if c.get("alt"): satir.append((t + 0.15, t + s, "Alt", c["alt"]))
            t += s; continue
        ad_ = re.sub(r"^\d+_", "", c["dosya"]); ham = glob.glob(os.path.join(K, f"[0-9]*_{ad_}.mp4"))[0]; iyi = os.path.join(K, f"_iyi_film_{ad_}.mp4")
        v = iyi if os.path.exists(iyi) else ham
        w, h, fps = boy(v); s = float(c["sure"]); hiz = float(c.get("hiz", 1.0))          # hiz<1: ağır çekim
        if fps < 29 and os.environ.get("RIFE", "1") == "1":
            ara = f"{td}/r{n}.mp4"
            r = subprocess.run([sys.executable, os.path.join(BUR, "rife_ara.py"), v, ara, f"{FPS / min(1, hiz):.3f}"], capture_output=True)
            v = ara if r.returncode == 0 and os.path.exists(ara) else v
        cw = f"ih*{W}/{H}"; x = 0.5 if isinstance(c.get("x"), list) else float(c.get("x", 0.5))
        vf = (f"crop={cw}:ih:max(0\\,min(iw-ow\\,iw*{x}-ow/2)):0,scale={W}:{H}:flags=lanczos,setsar=1,setpts=(PTS-STARTPTS)/{hiz},fps={FPS},{GORUNUM}"
              + (f",fade=t=in:st=0:d={c['kararma']}" if c.get("kararma") else "") + ",format=yuv420p")
        p = f"{td}/p{n:02d}.mp4"
        if c.get("hud"): kusbakisi(v, c, s, p, td)
        else: kos(["ffmpeg", "-v", "error", "-y", "-ss", f"{c.get('bas', 0)}", "-i", v, "-vf", vf, "-frames:v", str(int(round(s * FPS))), "-an",
             "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-r", str(FPS), p])
        parca.append(p)
        if c.get("ses"):
            a = oku(ham, c.get("bas", 0), float(c.get("ses_sure", s))); ekle(a, t, 1.15); i = int(t * SR); konusma[i:i + len(a)] = 1
        if c.get("efekt"):                                                                # klibin kendi sahne sesi (müzik kısılmaz)
            a = oku(ham, c.get("bas", 0), s)
            if len(a): a = a / (np.abs(a).max() + 1e-6); r = min(len(a) // 4, 2400); a[-r:] *= np.linspace(1, 0, r)[:, None]; ekle(a, t, float(c["efekt"]))
        if c.get("vurus"):
            ekle(vurus(), t, 0.7)
        if c.get("yazi"):
            satir.append((t + 0.1, t + s - 0.05, "Buyuk", buyuk(c["yazi"])))
        if c.get("alt"):
            satir.append((t + 0.05, t + float(c.get("alt_sure", s)), "Alt", c["alt"]))
        t += s
    k = S["kart"]; ks = float(k.get("sure", 3.2)); kart_ciz(k, f"{td}/k.png"); p = f"{td}/kart.mp4"
    kos(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", f"{td}/k.png", "-vf", f"zoompan=z='1+0.035*on/{int(ks * FPS)}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={W}x{H}:fps={FPS},"
         f"fade=t=in:st=0:d=0.35,format=yuv420p", "-frames:v", str(int(round(ks * FPS))), "-c:v", "libx264", "-crf", "14", "-r", str(FPS), p])
    parca.append(p); ekle(vurus(2.6), t, 0.95); top = t + ks
    n_ = int(top * SR); ses = ses[:n_]
    if muz:
        m = oku(muz, float(S.get("muzik_bas", 0)), top)
        if len(m):
            m = np.vstack([m, np.zeros((max(0, n_ - len(m)), 2), np.float32)])[:n_]; g = konusma[:n_]
            q = int(0.12 * SR); zarf = np.convolve(g[::48], np.ones(q // 48) / (q // 48), "same").repeat(48)[:n_]      # konuşurken müzik kısılır
            zarf = np.pad(zarf, (0, max(0, n_ - len(zarf))), "edge")
            m *= (0.55 * (1 - 0.68 * zarf))[:, None]; son = int(0.9 * SR); m[-son:] *= np.linspace(1, 0, son)[:, None]; ses = ses + m
    ses = np.tanh(ses * 0.9)
    with wave.open(f"{td}/s.wav", "wb") as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes((np.clip(ses, -1, 1) * 32767).astype(np.int16).tobytes())
    ass(f"{td}/y.ass", satir); open(f"{td}/l.txt", "w").write("".join(f"file '{x}'\n" for x in parca))
    logo = os.path.join(BUR, "marka", "hs_logo.png")
    kos(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{td}/l.txt", "-loop", "1", "-i", logo, "-i", f"{td}/s.wav", "-filter_complex",
         f"[0:v]ass={td}/y.ass:fontsdir={os.path.expanduser('~/.fonts')}[a];[1]scale=111:111,format=rgba,colorchannelmixer=aa=0.62[l];"
         f"[a][l]overlay=40:64:shortest=1:enable='lt(t,{t:.3f})',format=yuv420p[v]", "-map", "[v]", "-map", "2:a", "-af", "loudnorm=I=-14:TP=-1.2:LRA=9,aresample=48000",
         "-t", f"{top:.3f}", "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", cikti])
    print(f"FRAGMAN_TAMAM {cikti} {top:.1f} sn")


if __name__ == "__main__":
    main()
