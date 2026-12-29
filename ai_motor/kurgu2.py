"""Film kurgusu (FILM=ankara varsayılan; FILM=drakula vb.): hazır anlatım + klip / harita / bilgi kartı planı → tek film. Hiçbir klip yavaşlatılmaz, hiçbir kare dondurulmaz.
Plan (parça kimliği → öğeler):  nb09_0 · nb15_0:0-4 (yalnız o saniyeler) · nb11_0+delhi (üstüne kart) · H:dolanma (harita) · K:neden:15.5:k03_0,g13_1 (tam ekran kart, arkada klipler)
python kurgu2.py say                      → eksik klip ve süre raporu (hiçbir şey üretmez)
python kurgu2.py kur CIKTI.mp4 [a1 g8]    → filmi (ya da parça aralığını) kurar; eksik klip varsa durur (TASLAK=1: yazılı kara ekran koyar)"""
import json, math, os, subprocess, sys
import numpy as np
BUR = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BUR)
DUZ = os.path.join(BUR, "kutuphane", "duzenler"); D = os.environ.get("AI_DRIVE", "/content/drive/MyDrive/BILGI_TOPU/motor")
KLIP = os.environ.get("KLIP_DIR", D + "/cikti/prova/izle"); AD = os.environ.get("FILM", "ankara"); IS = os.environ.get("IS_DIR", D + "/isler/" + dict(ankara="ankara_1402", drakula="drakula_1462", hannibal="hannibal_cannae").get(AD, AD)); G = os.environ.get("GECICI", "/content/k2")
FPS, W, H, BAS, SON = 24, 1920, 1080, 1.5, 4.0
oku = lambda y: json.load(open(y, encoding="utf-8"))


def kos(k):
    r = subprocess.run(k, capture_output=True, text=True)
    if r.returncode: raise RuntimeError(" ".join(k)[:300] + "\n" + r.stderr[-600:])
    return r.stdout


def klip(ad):
    for y in (f"{KLIP}/drone_{ad}.mp4", f"{KLIP}/{ad}.mp4", f"{KLIP}/{ad}_2.mp4", f"{KLIP}/{ad}_1.mp4"):      # _2 = yeniden çekim, _1 in önüne geçer
        if os.path.exists(y) and os.path.getsize(y) > 50000: return y


MUZIK = dict(ankara="epic cinematic orchestral documentary score, Ottoman and Central Asian colours, ney, kopuz, deep frame drums, low strings, tension and grief, instrumental",
             drakula="dark cinematic orchestral documentary score, night raid suspense, Ottoman ney and low strings, solo cello, quiet deep frame drums, Balkan colours, slow tension building to a battle, instrumental",
             hannibal="epic cinematic orchestral documentary score, ancient Mediterranean colours, deep war drums, low brass, frame drums, solo aulos-like woodwind, cold strings for the Alps, relentless rhythm building to a huge battle, then a quiet lonely ending, instrumental")
_s = {}
def sure(y):
    if y not in _s: _s[y] = float(kos(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", y]).strip())
    return _s[y]


def oge(m, HR):
    if m[:2] == "H:": s = HR[m[2:]]["sure"]; return dict(tur="harita", ad=m[2:], a=0., en=s, az=s - .6)
    if m[:2] == "K:": _, ad, s, z = m.split(":"); return dict(tur="kart", ad=ad, a=0., en=float(s), az=float(s) - 1.5, zemin=z.split(","))
    kart = None
    if "+" in m: m, kart = m.split("+")
    ad, _, ar = m.partition(":"); a, b = map(float, ar.split("-")) if ar else (0., 0.); y = klip(ad); d = sure(y) - .06 if y else (5. if AD == "ankara" else 121 / 24 - .06)      # LTX 121 kare: klip gelmeden de süre aynı, önceden kurulan parça boşa gitmez
    return dict(tur="klip", ad=ad, a=a, en=(min(b, d) if b else d) - a, az=min(3.1 if AD == "hannibal" else 3.6, (min(b, d) if b else d) - a) if kart else 1.8, kart=kart, yol=y)


def zamanla():
    P, S, HR = oku(DUZ + "/" + AD + "_kurgu2.json"), oku(IS + "/anlatim_sure.json"), oku(DUZ + "/" + AD + "_haritalar.json"); ids = [x["id"] for x in S]; assert list(P) == ids, "plan sırası anlatımla aynı değil"
    t = [x["bas"] + BAS for x in S] + [S[-1]["bas"] + S[-1]["sure"] + BAS + SON]; t[0] = 0.; out, z, uyari = [], 0., []
    for i, k in enumerate(ids):
        L = [oge(m, HR) for m in P[k].split()]; ih = t[i + 1] - z; en = sum(o["en"] for o in L); az = sum(min(o["az"], o["en"]) for o in L)
        if ih >= en: q = [o["en"] for o in L]
        elif ih <= az: q = [min(o["az"], o["en"]) for o in L]
        else: f = (ih - az) / (en - az); q = [min(o["az"], o["en"]) + f * (o["en"] - min(o["az"], o["en"])) for o in L]
        for o, s in zip(L, q): n = round((z + s) * FPS) - round(z * FPS); out.append(dict(o, parca=k, bas=z, sn=n / FPS, kare=n)); z += s
        if abs(z - t[i + 1]) > 1.6: uyari.append(f"{k}: görüntü anlatımdan {z - t[i + 1]:+.1f} sn kayık")
    for o in out:                                               # aynı kart art arda kliplerde: tek parça sürer
        if o.get("kart"): g = [p for p in out if p["parca"] == o["parca"] and p.get("kart") == o["kart"]]; o["ekle"] = dict(ofs=round(o["bas"] - g[0]["bas"], 4), top=round(sum(p["sn"] for p in g), 4))
    y = DUZ + "/" + AD + "_serit.json"
    if os.path.exists(y):                                       # savaş boyunca üstte akış şeridi
        E = oku(y); g = [o for o in out if o["parca"] in E["paragraf"] and o.get("kart")]; b0, b1 = g[0]["bas"], g[-1]["bas"] + g[-1]["sn"]
        for o in g:
            n = E["paragraf"][o["parca"]]; ilk = next(p for p in g if E["paragraf"][p["parca"]] == n); u = o["bas"] - ilk["bas"]
            o["ekle"]["serit"] = dict(evre=E["evre"], simdi=n, once=(n - 1 if n and u < 2 else None), ofs=round(o["bas"] - b0, 4), an=round(ilk["bas"] - b0, 4), top=round(b1 - b0, 4))
    return out, t[-1], uyari, S


VENC = ["-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", str(FPS), "-video_track_timescale", "24000", "-an"]
GOR = "eq=contrast=1.02:saturation=0.96,noise=c0s=3:c0f=t+u"


def parca(i, o, ilk, son):
    c = f"{G}/{i:03d}_{o['ad']}_{o['kare']}{'_' + o['kart'] if o.get('kart') else ''}.mp4"
    if os.path.exists(c): return c
    ek = (["fade=t=in:st=0:d=0.8"] if ilk else []) + ([f"fade=t=out:st={o['sn'] - 1.6:.3f}:d=1.6"] if son else []); g = c[:-4] + ".g.mp4"; bas = o["a"]
    if o["tur"] == "harita": src = f"{IS}/harita/{o['ad']}.mp4"
    elif o["tur"] == "kart":
        yz = [klip(z) for z in o["zemin"]]; assert all(yz), o; arka = f"{G}/zemin_{o['ad']}.mp4"; n = len(yz)
        kos(["ffmpeg", "-v", "error", "-y", *sum([["-i", y] for y in yz], []), "-filter_complex", "".join(f"[{j}:v]scale={W}:{H},fps={FPS},setsar=1[v{j}];" for j in range(n)) + "".join(f"[v{j}]" for j in range(n)) + f"concat=n={n}:v=1[o]", "-map", "[o]", *VENC, arka])
        src = f"{G}/kart_{o['ad']}.mp4"; kos([sys.executable, BUR + "/bilgi_kart.py", DUZ + "/" + AD + "_kartlar.json", o["ad"], arka, src, f"{o['sn']:.4f}"]); bas = 0
    elif not o["yol"]:
        src = None
    else:
        src = o["yol"]
        if o.get("kart"): src = f"{G}/kart_{o['ad']}.mp4"; kos([sys.executable, BUR + "/bilgi_kart.py", DUZ + "/" + AD + "_kartlar.json", o["kart"], o["yol"], src, f"{o['sn']:.4f}", "--bas", str(o["a"]), "--ekle", json.dumps(o.get("ekle", {}))]); bas = 0
    if src: gir = ["-ss", f"{bas:.3f}", "-i", src]; vf = [f"scale={W}:{H}:flags=lanczos,fps={FPS},setsar=1", "tpad=stop_mode=clone:stop_duration=0.2"] + ([GOR] if o["tur"] != "harita" else [])
    else: gir = ["-f", "lavfi", "-i", f"color=c=0x20180f:s={W}x{H}:r={FPS}"]; vf = [f"drawtext=text='{o['ad']}':fontsize=70:fontcolor=white:x=(w-tw)/2:y=(h-th)/2"]
    zn = ",".join(vf + ek)
    if os.environ.get("LOGO_ICTE"): import marka; zn += f"[pv];movie={marka.LOGO},scale=91:91:flags=lanczos,format=rgba,colorchannelmixer=aa={marka.SAYDAM}[pl];[pv][pl]overlay=37:37:format=auto,format=yuv420p"      # mühür burada basılır: film sonunda ikinci kodlama (bir saat) gerekmez
    kos(["ffmpeg", "-v", "error", "-y", *gir, "-vf", zn, "-frames:v", str(o["kare"]), *VENC, g]); os.replace(g, c); return c


def ses(toplam, L, S, cikti):
    """Anlatım + sahne sesi (varsa) + müzik + ortam; anlatım konuşurken müzik ve efekt kısılır."""
    import film_kurgu as F, soundfile as sf
    n = int(toplam * F.SR); anl = np.zeros(n, np.float32); w = f"{G}/anlatim.wav"; kos(["ffmpeg", "-v", "error", "-y", "-i", (IS + "/ANLATIM.mp3" if os.path.exists(IS + "/ANLATIM.mp3") else KLIP + "/ANKARA_SES2.mp3"), "-ac", "1", "-ar", str(F.SR), w]); x = F.wav_oku(w); x = x / np.abs(x).max() * .89; k = int(BAS * F.SR); m = min(len(x), n - k); anl[k:k + m] = x[:m]
    efk = np.zeros(n, np.float32)
    for o in L:
        y = f"{IS}/foley/{o['ad']}.wav"
        if o["tur"] == "klip" and not os.path.exists(y) and o.get("yol") and kos(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", o["yol"]]).strip():   # LTX klibi kendi sahne sesiyle gelir
            y = f"{G}/s_{o['ad']}.wav"; os.path.exists(y) or kos(["ffmpeg", "-v", "error", "-y", "-i", o["yol"], "-ac", "1", "-ar", str(F.SR), y])
        if o["tur"] != "klip" or not os.path.exists(y): continue
        x = F.wav_oku(y); a = int(o["a"] * F.SR); x = x[a:a + int((o["sn"] + .3) * F.SR)].astype(np.float32); f = min(len(x) // 3, int(.3 * F.SR)); x = x / (np.abs(x).max() + 1e-6)
        x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f); k = max(0, int((o["bas"] - .15) * F.SR)); m = min(len(x), n - k); efk[k:k + m] += x[:m]
    muz, kay = F.muzik_al(G, toplam, MUZIK.get(AD, MUZIK["ankara"]), [dict(bas=o["bas"], son=o["bas"] + o["sn"], tip=o["tur"], anlatim="", ad=o["ad"]) for o in L]); z = F.zarf(anl)
    kaz = 10 ** ((-13 - 10 * z) / 20); s = int(1.5 * F.SR); kaz[:s] *= np.linspace(0, 1, s); kaz[-2 * s:] *= np.linspace(1, 0, 2 * s); mz = muz[:n, None]; my = f"{G}/muzik.wav"
    if os.path.exists(my):                                     # müzik stereo üretildiyse stereo kalsın
        q, r = sf.read(my, dtype="float32", always_2d=True)
        if r == F.SR and q.shape[1] == 2 and len(q) >= n: mz = q[:n] / (np.abs(q[:n]).max() + 1e-6)
    pl = DUZ + "/" + AD + "_ses.json"; yat, sus = np.zeros((n, 2), np.float32), np.ones(n, np.float32)
    if os.path.exists(pl):
        import ses_katman; b = {}; [b.setdefault(o["parca"], o["bas"]) for o in L]; yat, sus = ses_katman.yataklar(oku(pl), b, toplam); yat, sus = yat[:n], sus[:n]
    kar = anl[:, None] + (mz * (kaz * (.12 + .88 * sus))[:, None]) + (efk * sus * 10 ** ((-13 - 8 * z) / 20))[:, None] + yat * (10 ** (-5 * z / 20))[:, None]; h = f"{G}/karisim.wav"; sf.write(h, kar / max(1., float(np.abs(kar).max())), F.SR); print("ses", F.loudnorm(h, cikti), kay, flush=True)


def main():
    L, top, uy, S = zamanla(); eks = [o["ad"] for o in L if o["tur"] == "klip" and not o["yol"]] + ["H:" + o["ad"] for o in L if o["tur"] == "harita" and not os.path.exists(f"{IS}/harita/{o['ad']}.mp4")]
    t = lambda x: sum(o["sn"] for o in L if o["tur"] == x); print(f"toplam {top / 60:.2f} dk · klip {t('klip'):.0f} sn · harita {t('harita'):.0f} · tam ekran kart {t('kart'):.0f} · {len(L)} çekim"); print("\n".join(uy)); print("EKSİK", len(eks), " ".join(eks), flush=True)
    a = [o["ad"] for o in L if o["tur"] == "klip"]; print("TEKRAR", sorted({x for x in a if a.count(x) > 1}))
    if sys.argv[1] == "say": return
    os.makedirs(G, exist_ok=True); cikti = sys.argv[2]
    if len(sys.argv) > 4:
        ids = [x["id"] for x in S]; ar = ids[ids.index(sys.argv[3]):ids.index(sys.argv[4]) + 1]; SEC = [o for o in L if o["parca"] in ar]
    else: SEC = L
    if eks and not os.environ.get("TASLAK"): sys.exit("EKSİK KLİP VAR")
    fs = []
    for i, o in enumerate(L):
        if o in SEC: fs.append(parca(i, o, i == 0, i == len(L) - 1)); print(f"[{i + 1}/{len(L)}] {o['parca']} {o['ad']} {o['sn']:.2f}", flush=True)
    ks = 0.
    if os.environ.get("LOGO_ICTE") and SEC is L:                  # kapanış kartı
        import marka; ks = marka.SON_KART_SN; kf = G + "/son_kart.mp4"; kos(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", marka.KART, "-vf", f"scale={W}:{H}:flags=lanczos,setsar=1,fade=t=in:st=0:d=0.8,fade=t=out:st={ks - 1}:d=1", "-frames:v", str(round(ks * FPS)), *VENC, kf]); fs.append(kf)
    open(G + "/liste.txt", "w").write("".join(f"file '{f}'\n" for f in fs)); v = G + "/goruntu.mp4"; kos(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", G + "/liste.txt", "-c", "copy", v])
    s = G + "/son_ses.wav"; ses(top, L, S, s); bas = SEC[0]["bas"]; sn = sum(o["sn"] for o in SEC)
    kos(["ffmpeg", "-v", "error", "-y", "-i", v, "-ss", f"{bas:.3f}", "-t", f"{sn + ks:.3f}", "-i", s, "-map", "0:v", "-map", "1:a", "-af", f"apad=pad_dur={ks}", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", cikti]); print("KURGU_TAMAM", cikti, round(sure(cikti), 2))


if __name__ == "__main__": main()
