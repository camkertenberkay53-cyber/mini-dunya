"""Ankara fragmanı: onaylı metin + filmin kendi klipleri → yatay (16:9) ve dikey (9:16) sürüm. GPU KULLANMAZ (klip üretimi durmaz).
Kullanım: python3 colab/ankara_fragman.py [ses|kur]   (ses: yalnız seslendir)   TEST=1: sahte ses ve sahte klip"""
import json, os, subprocess, sys, tempfile, time
import numpy as np, soundfile as sf
sys.path[:0] = ["ai_motor", "."]
D = "/content/drive/MyDrive/BILGI_TOPU/motor"; I = f"{D}/cikti/prova/izle"; TEST = os.environ.get("TEST"); FPS, SR = 24, 48000
if TEST: I = "/tmp/frag"; os.makedirs(I, exist_ok=True)
F = [("f1", "sakin", "Bin dört yüz iki. Çubuk Ovası."), ("f2", "destansi", "Bir yanda, Haçlı ordusunu Niğbolu'da dağıtan padişah: Yıldırım Bayezid."),
     ("f3", "destansi", "Karşısında, Delhi'den Şam'a uzanan bir hükümdar: Timur."), ("f4", "gergin", "Zırhlı filler."), ("f5", "gergin", "Ok yağmuru."),
     ("f6", "gergin", "Ve safların içinden gelen bir ihanet."), ("f7", "destansi", "O gün, bir imparatorluğun kaderi değişti."), ("f8", "destansi", "Ankara Savaşı. Çok yakında, Harp Sineması'nda.")]
# öğe: (ses, en az süre, [(klip, başlangıç, pay, dikey x)], etiket)
P = json.load(open("ai_motor/kutuphane/duzenler/ankara_fragman.json"))


def kos(*k): subprocess.run([str(x) for x in k], check=True)


def ses():
    if TEST: return {i: np.sin(np.arange(int(len(m) / 13 * SR)) / SR * 900).astype(np.float32) * .2 for i, _, m in F}
    import film_kurgu as fk; from pathlib import Path
    K = f"{D}/isler/ankara_1402/_ses"; os.makedirs(K, exist_ok=True); os.environ["GEMINI_API_KEY"] = open("/root/.gemini_anahtar").read().strip(); os.environ["MOTOR_TTS"] = "gemini"
    from motor.uretim import seslendirme; seslendirme.ONBELLEK = Path(K)
    for n in range(8):
        try: r = seslendirme.olc([dict(id=i, metin=m, ton=t, okunus=m.replace('Bayezid', 'Bâyezîd')) if 'Bayezid' in m else dict(id=i, metin=m, ton=t) for i, t, m in F], "anlatici", yedek=False); break
        except Exception as e: print("deneme", n + 1, type(e).__name__, str(e)[:120], flush=True); time.sleep(20 * (n + 1))
    else: sys.exit("SES_OLMADI")
    o = {}
    for i, _, _ in F:
        x = fk.wav_oku(r[i]["wav"]); a = np.where(np.abs(x) > .012)[0]; o[i] = x[max(0, a[0] - 1200):a[-1] + 4800]
    return o


def wav(y, bas=0, sn=None):
    k = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(bas), *(["-t", str(sn)] if sn else []), "-i", y, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(k.stdout, np.float32).copy()


V = ses(); print({i: round(len(x) / SR, 2) for i, x in V.items()}, flush=True)
if sys.argv[1:] == ["ses"]:
    sf.write("/content/fs.wav", np.concatenate([np.pad(x, (0, SR // 2)) for x in V.values()]), SR); kos("ffmpeg", "-v", "error", "-y", "-i", "/content/fs.wav", "-b:a", "192k", f"{I}/FRAGMAN_SES.mp3"); sys.exit(print("SES_TAMAM"))
# --- zaman çizelgesi
t = 0.0; C, Y, A, E = [], [], [], []
for o in P["akis"]:
    s = max(o.get("sure", 0), (len(V[o["ses"]]) / SR + o.get("pay", .45)) if o.get("ses") else 0); s = round(s * FPS) / FPS
    if o.get("ses"): A.append((t + o.get("gec", .15), V[o["ses"]]))
    if o.get("etiket"): Y.append((t + o.get('etiket_gec', .3), t + s - .15, o["etiket"]))
    if o.get("ses") and o["ses"] != "f8": E.append((t + .1, t + s - .05, next(m for i, _, m in F if i == o["ses"])))
    for e in o.get("efekt", []): A.append((t + e[1], wav(e[0], 0, e[3] if len(e) > 3 else None) * e[2]))
    top = sum(k.get("pay", 1) for k in o["klip"]) if o["klip"] else 1; u = t
    for n, k in enumerate(o["klip"]):
        b = (t + s) if n == len(o["klip"]) - 1 else u + s * k.get("pay", 1) / top; C.append(dict(k, u=u, s=(round(b * FPS) - round(u * FPS)))); u = b
    if not o["klip"]: C.append(dict(ad=None, kart=o.get("kart"), s=round(s * FPS), u=t))
    t += s
n = int(t * SR) + SR; S = np.zeros(n, np.float32); G = np.zeros(n, np.float32)
for a, x in A:
    i = int(a * SR); m = min(len(x), n - i); S[i:i + m] += x[:m]
son = {id(v) for v in V.values()}
for a, x in A:
    if id(x) in son: i = int(a * SR); G[i:i + len(x)] = 1
mz = f"{D}/cikti/otlukbeli_savasi/_kurgu_otlukbeli_savasi/muzik.wav"; M = np.zeros(n, np.float32) if TEST else np.resize(wav(mz, P["muzik_bas"], t + 1), n)
M /= np.abs(M).max() + 1e-6; g = np.convolve(G[::480], np.ones(35) / 35, "same"); g = np.interp(np.arange(n), np.arange(len(g)) * 480, g); M *= .55 * (1 - .6 * g)
for a, b in P.get("sessiz", []):                                       # ihanetten sonraki kısa sessizlik
    i = next(c["u"] for c in C if c.get("isaret") == a); z = np.ones(n); q = np.arange(n) / SR; z = np.where((q > i - .05) & (q < i + b), .0, 1); M *= np.convolve(z[::48], np.ones(60) / 60, "same").repeat(48)[:n]
M[int((t - 1.2) * SR):] *= np.linspace(1, 0, n - int((t - 1.2) * SR)) ** 1.5; X = np.tanh((S + M) * .95); sf.write("/tmp/frag.wav", X[:int(t * SR)], SR)
GOR = "curves=all='0/0 0.25/0.24 0.75/0.765 1/1',noise=c0s=3:c0f=t+u,vignette=PI/8"
z = lambda q: f"0:{int(q // 60):02d}:{q % 60:05.2f}"; UST = lambda q: q.replace("i", "İ").replace("ı", "I").upper()
for dik in ((1,) if "dikey" in sys.argv else (0, 1)):   # "kur dikey": yalnız Short
    W, H = (1080, 1920) if dik else (1920, 1080); td = tempfile.mkdtemp(); L = []
    for j, c in enumerate(C):
        p = f"{td}/{j:02d}.mp4"; L.append(p); enc = ["-frames:v", c["s"], "-an", "-r", FPS, "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p", p]
        if not c["ad"]: kos("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x080706:s={W}x{H}:r={FPS}", *enc); continue
        yd = dik and c.get('dikey'); y = f"{I}/drone_{yd or c['ad']}.mp4"; kr = c.get("kirp", "iw:ih:0:0")   # dikey: yerli 9:16 klip (kırpma/büyütme yok → keskin)
        cr = "scale=1080:1920:flags=lanczos," if yd else f"crop={kr},scale=1920:1080:flags=lanczos," + (f"crop=608:1080:{int(max(0, min(1312, 1920 * c.get('x', .5) - 304)))}:0,scale=1080:1920:flags=lanczos," if dik else "")
        kos("ffmpeg", "-v", "error", "-y", "-ss", c.get("bas", 0), "-i", y, "-vf", f"{cr}setsar=1,setpts=(PTS-STARTPTS)/{c.get('hiz', 1)},fps={FPS},tpad=stop_mode=clone:stop_duration=1,{c.get('renk', 'null')},{GOR}" + (",fade=t=in:st=0:d=0.8" if j == 0 else ""), *enc)
    k = next(c for c in C if c.get("kart")); ks, ke = k["u"], k["u"] + k["s"] / FPS
    st = lambda ad, f, b, r, al, mv, bold=1, ko=3: f"Style: {ad},{f},{b},{r},&H00FFFFFF,&H00101010,&H90000000,{bold},0,0,0,100,100,2,0,1,{ko},2,{al},90,90,{mv},1"
    B = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "[V4+ Styles]", "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
         st("Ad", "Cinzel", 74 if dik else 64, "&H00D6EBF5", 8 if dik else 1, 300 if dik else 110), st("Alt", "EB Garamond", 76, "&H00FFFFFF", 2, 480, 1, 4), st("B", "Cinzel", 122 if dik else 150, "&H00D6EBF5", 5, 0), st("K", "EB Garamond", 62 if dik else 66, "&H006BB5DB", 5, 0),
         "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    d = lambda a, b, s, m, e="": B.append(f"Dialogue: 0,{z(a)},{z(b)},{s},,0,0,0,,{{\\fad(250,250){e}}}{m}")
    for a, b, m in Y: d(a, b, "Ad", UST(m[0]) + "\\N{\\fnEB Garamond\\fs" + str(50 if dik else 42) + "}" + m[1])
    if dik:
        for a, b, m in E: d(a, b, "Alt", m)
    cy = H // 2; d(ks + .15, ke, "B", UST(P["kart"][0]).replace(" ", "\\N") if dik else UST(P["kart"][0]), f"\\pos({W // 2},{cy - (120 if dik else 60)})\\fscx96\\fscy96\\t(0,{int((ke - ks) * 1000)},\\fscx104\\fscy104)")
    d(ks + .9, ke, "K", P["kart"][1], f"\\pos({W // 2},{cy + (150 if dik else 70)})"); open(f"{td}/y.ass", "w").write("\n".join(B) + "\n"); open(f"{td}/l.txt", "w").write("".join(f"file '{x}'\n" for x in L))
    c_ = f"{I}/ANKARA_FRAGMAN_{'DIKEY' if dik else 'YATAY'}.mp4"
    kos("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{td}/l.txt", "-loop", "1", "-i", "ai_motor/marka/hs_logo.png", "-i", "/tmp/frag.wav", "-filter_complex",
        f"[0:v]ass={td}/y.ass:fontsdir=ai_motor/yazitipi[a];[1]scale=104:104,format=rgba,colorchannelmixer=aa=0.6[l];[a][l]overlay={'40:64' if dik else 'W-w-44:40'}:shortest=1:enable='lt(t,{ks:.3f})',format=yuv420p[v]", "-map", "[v]", "-map", "2:a",
        "-af", "loudnorm=I=-14:TP=-1.2:LRA=9,aresample=48000", "-t", f"{t:.3f}", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", c_); print("FRAGMAN_TAMAM", c_, round(t, 1), "sn", flush=True)
