"""Hikâye Shorts'u: tek metin → dikey video (iki dilli yazı), Türkçe ses + aynı zaman çizgisine oturan İngilizce ses parçası ve iki altyazı.
python3 colab/short_hikaye.py METIN.json KLIP_KLASORU MUZIK.wav CIKTI_ONEK   (GPU kullanmaz)"""
import glob, json, os, re, subprocess, sys, tempfile, time
from pathlib import Path
import numpy as np, soundfile as sf
sys.path[:0] = ["ai_motor", "."]
D = json.load(open(sys.argv[1])); KL, MZ, C = sys.argv[2:5]; SR, FPS, W, H = 48000, 30, 1080, 1920; td = tempfile.mkdtemp()
SUS = bool(os.environ.get("SESSIZ"))                             # SESSIZ=1: anlatımsız izleme kopyası (süreler harf sayısından), Gemini kullanılmaz
os.environ.update(MOTOR_TTS="gemini", GEMINI_API_KEY="yok" if SUS else open("/root/.gemini_anahtar").read().strip(), GEMINI_TTS_MODELLERI="gemini-3.8-flash-tts", SES_ONBELLEK=C + "_ses")
import film_kurgu as F
from motor.uretim import seslendirme as T
T.ONBELLEK = Path(C + "_ses"); TR_TON = dict(T.TONLAR)
EN_TON = dict(gergin="High tension: slightly faster, low and pressing.", destansi="Epic: strong, broad, weighty.", huzunlu="Sorrowful: slow, soft.", sakin="Calm, clear documentary tone, flowing.", merak="Mysterious, intriguing, leave the end hanging.", zafer="Triumphant but restrained.")
kos = lambda *k: subprocess.run([str(x) for x in k], check=True)


def ses(dil):
    if SUS: return {x["id"]: np.zeros(int(len(x[dil]) / (15.5 if dil == "tr" else 17.5) * SR), np.float32) for x in D["satir"] if x.get(dil)}
    os.environ["ANLATIM_DIL"] = dil; T.TONLAR.clear(); T.TONLAR.update(EN_TON if dil == "en" else TR_TON)
    S = [dict(id=x["id"], metin=x[dil], ton=x["ton"]) for x in D["satir"] if x.get(dil)]
    for n in range(8):
        try: r = T.olc(S, "anlatici", yedek=False); break
        except Exception as e: print("deneme", type(e).__name__, str(e)[:140], flush=True); time.sleep(15 * (n + 1))
    else: sys.exit("SES_OLMADI")
    o = {}
    for x in S:
        w = F.wav_oku(r[x["id"]]["wav"]); a = np.where(np.abs(w) > .012)[0]; w = w[max(0, a[0] - 900):a[-1] + 3600]; o[x["id"]] = w / np.abs(w).max() * .9
    return o


def wav(y, bas=0, sn=None):
    k = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(bas), *(["-t", str(sn)] if sn else []), "-i", y, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(k.stdout, np.float32).copy()


hiz = float(D.get("hiz", 1.0))                                    # anlatım temposu (Shorts: hafif hızlı)
def tempo(w, h):
    if abs(h - 1) < .01: return w
    sf.write(f"{td}/a.wav", w, SR); kos("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{td}/a.wav", "-af", f"atempo={h:.3f}", f"{td}/b.wav"); return F.wav_oku(f"{td}/b.wav")
V = {d: {k: tempo(w, hiz) for k, w in ses(d).items()} for d in ("tr", "en")}
t = 0.0; Z = []; K = []; A = []
for x in D["satir"]:
    L = {d: len(V[d].get(x["id"], [])) / SR for d in V}; s = max(x.get("sure", 0), x.get("gec", .1) + max(L["tr"], L["en"] / D.get("en_hiz", 1.2)) + x.get("pay", .25)); s = round(s * FPS) / FPS
    Z.append(dict(x, t=t, s=s, L=L)); top = sum(k.get("pay", 1) for k in x["klip"]); u = t
    for i, k in enumerate(x["klip"]):
        b = t + s if i == len(x["klip"]) - 1 else u + s * k.get("pay", 1) / top; K.append(dict(k, u=u, n=round(b * FPS) - round(u * FPS))); u = b
    for e in x.get("efekt", []): A.append((t + e[1], wav(e[0], 0, e[3] if len(e) > 3 else None) * e[2]))
    t += s
print("SURE", round(t, 2), [(z["id"], round(z["t"], 1), round(z["s"], 1), {k: round(v, 1) for k, v in z["L"].items()}) for z in Z], flush=True)
n = int(t * SR); P = []
for k in K:                                                       # klip yetmezse son kare donar: önceden yakala
    y = next((q for q in (f"{KL}/_iyi_film_{k['ad']}.mp4", f"{KL}/{k['ad']}.mp4") if os.path.exists(q)), None)
    if y:
        g_ = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", y], capture_output=True, text=True).stdout) - k.get("bas", 0) - k["n"] / FPS
        if g_ < 0: k["bas"] = max(0, k.get("bas", 0) + g_); print("KISA_KLIP", k["ad"], round(g_, 2), flush=True)
for i, k in enumerate(K):
    v = next((q for q in (f"{KL}/_iyi_film_{k['ad']}.mp4", f"{KL}/{k['ad']}.mp4") if os.path.exists(q)), ""); v = v if v else glob.glob(f"{KL}/[0-9]*_{k['ad']}.mp4")[0]; sn = k["n"] / FPS
    if k.get("ses"):                                              # klibin kendi sahne sesi
        ham = (glob.glob(f"{KL}/[0-9]*_{k['ad']}.mp4") + [v])[0]; w = wav(ham, k.get("bas", 0), sn)
        if len(w) and np.abs(w).max() > .01: w = w / np.abs(w).max() * k["ses"]; r = min(3000, len(w) // 4); w[:r] *= np.linspace(0, 1, r); w[-r:] *= np.linspace(1, 0, r); A.append((k["u"], w))
    p = f"{td}/{i:02d}.mp4"; P.append(p); h_ = k.get("hiz", 1.0)
    kos("ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", k.get("bas", 0), "-i", v, "-vf", f"crop=ih*9/16:ih:max(0\\,min(iw-ow\\,iw*{k.get('x', .5)}-ow/2)):0,scale={W}:{H}:flags=lanczos,unsharp=5:5:0.35,setsar=1,setpts=(PTS-STARTPTS)/{h_},fps={FPS},"
        f"tpad=stop_mode=clone:stop_duration=1,eq=contrast=1.05:saturation=1.05,noise=c0s=3:c0f=t+u,vignette=PI/8", "-frames:v", k["n"], "-an", "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", FPS, p)
E_ = np.zeros(n, np.float32)
for a, w in A: i = int(a * SR); m = min(len(w), n - i); E_[i:i + m] += w[:m]
M0 = np.resize(wav(MZ, D["muzik_bas"], t + .5), n); M0 = M0 / (np.abs(M0).max() + 1e-6)
def karis(d, cik):
    G = np.zeros(n, np.float32); S = np.zeros(n, np.float32)
    for z in Z:
        if z["id"] not in V[d]: continue
        w = V[d][z["id"]]; yer = z["s"] - z.get("gec", .1) - .08; w = tempo(w, len(w) / SR / yer) if len(w) / SR > yer else w
        i = int((z["t"] + z.get("gec", .1)) * SR); m = min(len(w), n - i); S[i:i + m] += w[:m]; G[i:i + m] = 0 if SUS else 1
    g = np.interp(np.arange(n), np.arange(len(G[::480])) * 480, np.convolve(G[::480], np.ones(25) / 25, "same")); X = S + E_ * (1 - .45 * g) + M0 * .55 * (1 - .62 * g)
    for a, s in D.get("sessiz", []):                              # patlama öncesi nefes: müzik susar
        z = next(q for q in Z if q["id"] == a); i = int((z["t"] + z["s"] - s) * SR); X[i:i + int(s * SR)] *= np.linspace(1, .08, int(s * SR))[:len(X[i:i + int(s * SR)])]
    q = int(.25 * SR); X[-q:] *= np.linspace(1, .2, q); sf.write(f"{td}/{d}.wav", np.tanh(X * .95), SR); F.loudnorm(f"{td}/{d}.wav", cik)
karis("tr", f"{td}/tr_son.wav"); karis("en", f"{td}/en_son.wav")
z_ = lambda q: f"0:{int(q // 60):02d}:{q % 60:05.2f}"; Y = {"tr": [], "en": []}
st = lambda ad, f, b, r, mv, ko: f"Style: {ad},{f},{b},{r},&H00FFFFFF,&H00101010,&H90000000,1,0,0,0,100,100,1,0,1,{ko},2,2,70,70,{mv},1"
B = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "[V4+ Styles]", "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
     st("Tr", "EB Garamond", 92, "&H00FFFFFF", 450, 5), st("En", "EB Garamond", 50, "&H00A8D4F0", 520, 4), st("Dev", "Cinzel", 150, "&H00FFFFFF", 1180, 6), "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
for z in Z:
    top = sum(len(p[0]) for p in z.get("yazi", [])); a = z["t"] + z.get("gec", .1); son = z["t"] + z["s"] - .04; boy = max(z["L"]["tr"], .6)
    for i, p in enumerate(z.get("yazi", [])):
        b = son if i == len(z["yazi"]) - 1 else a + boy * len(p[0]) / top
        en_ = re.sub(r"\\N", " ", p[1]) if len(p[1]) < 40 else p[1]; B.append(f"Dialogue: 0,{z_(a)},{z_(b)},Tr,,0,0,0,,{{\\fad(90,60)}}{p[0]}\\N{{\\fs54\\bord4\\c&H00A8D4F0&}}{en_}"); [Y[d].append((a, b, p[j].replace("\\N", " "))) for j, d in enumerate(("tr", "en"))]; a = b
    if z.get("dev"): B.append(f"Dialogue: 0,{z_(z['t'] + z['dev'][1])},{z_(z['t'] + z['s'] - .1)},Dev,,0,0,0,,{{\\fad(120,150)\\fscx88\\fscy88\\t(0,220,\\fscx100\\fscy100)}}{z['dev'][0]}")
open(f"{td}/y.ass", "w").write("\n".join(B) + "\n"); open(f"{td}/l.txt", "w").write("".join(f"file '{p}'\n" for p in P))
kos("ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{td}/l.txt", "-loop", "1", "-i", "ai_motor/marka/hs_logo.png", "-i", f"{td}/tr_son.wav", "-filter_complex",
    f"[0:v]ass={td}/y.ass:fontsdir=ai_motor/yazitipi[a];[1]scale=104:104,format=rgba,colorchannelmixer=aa=0.6[l];[a][l]overlay=40:64:shortest=1,format=yuv420p[v]", "-map", "[v]", "-map", "2:a", "-t", f"{t:.3f}", "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", C + ".mp4")
kos("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{td}/en_son.wav", "-t", f"{t:.3f}", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", C + "_EN_SES.m4a")
for d in Y: open(f"{C}_{d}.srt", "w").write("".join(f"{i + 1}\n{F.srt_zaman(a)} --> {F.srt_zaman(b)}\n{m}\n\n" for i, (a, b, m) in enumerate(Y[d])))
kos("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", C + ".mp4", "-vf", f"fps=1/{t / 24:.4f},scale=216:-1,tile=12x2", "-frames:v", "1", C + "_kontrol.jpg")
print("SHORT_TAMAM", C, round(t, 2), "sn", flush=True)
