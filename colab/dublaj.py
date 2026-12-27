"""Otomatik İngilizce dublaj: bitmiş filmin sesinden Türkçe anlatım ayrılır (Demucs), müzik ve efekt kalır; İngilizce anlatım (Gemini, aynı anlatıcı) kendi yerine konur.
Karakter konuşmaları özgün Türkçe sesiyle kalır, İngilizce altyazısı vardır. Görüntüye dokunulmaz.
python3 colab/dublaj.py ai_motor/kutuphane/dublaj/otlukbeli_en.json FILM.mp4 CIKTI_KLASORU  → <film>_EN.m4a (YouTube ses parçası) · <film>_EN.srt · <film>_EN_dinle.mp4"""
import json, os, subprocess, sys, time
from pathlib import Path
sys.path[:0] = ["ai_motor", "."]
D = json.load(open(sys.argv[1])); FILM, CIK = sys.argv[2], sys.argv[3]; ad = D["film"]; G = f"/content/dublaj_{ad}"; os.makedirs(G, exist_ok=True); os.makedirs(CIK, exist_ok=True)
os.environ.update(ANLATIM_DIL="en", MOTOR_TTS="gemini", GEMINI_API_KEY=open("/root/.gemini_anahtar").read().strip(), GEMINI_TTS_MODELLERI="gemini-3.8-flash-tts", SES_ONBELLEK=f"{CIK}/_ses_en")
import numpy as np, soundfile as sf
import film_kurgu as F
from motor.uretim import seslendirme as T
T.ONBELLEK = Path(os.environ["SES_ONBELLEK"]); SR = F.SR
T.TONLAR.clear(); T.TONLAR.update(gergin="High tension: slightly faster, low and pressing.", destansi="Epic: strong, broad, weighty, short pauses before key words.", huzunlu="Sorrowful: slow, soft and respectful.", sakin="Calm and informative documentary tone, clear and flowing.",
    merak="Mysterious, close to a whisper, leave the end hanging.", zafer="Triumphant but restrained, rising energy.", alinti="Reading an old royal chronicle: solemn, deep and measured.")
kos = lambda k: subprocess.run(k, check=True)
import re
B_ = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(); O_ = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()
iki = lambda n: B_[n] if n < 20 else O_[n // 10] + ("-" + B_[n % 10] if n % 10 else "")
yil = lambda n: iki(n // 100) + " " + ("hundred" if n % 100 == 0 else ("oh " if n % 100 < 10 else "") + iki(n % 100))   # 1402 → fourteen oh two (rakam kalırsa Türkçe okunur)
oku = lambda m: re.sub(r"\b1\d{3}\b", lambda g: yil(int(g[0])), m)
assert not [x for x in D["satir"] if re.search(r"\d", oku(x["metin"]))], "metinde yıl dışında rakam var: yazıyla yaz"
S = [dict(id=f"e{i:03d}", metin=x["metin"], okunus=oku(x["metin"]), ton=x["ton"]) for i, x in enumerate(D["satir"])]
for n in range(10):
    try: r = T.olc(S, "anlatici", yedek=False); break
    except Exception as e: print("deneme", n + 1, type(e).__name__, str(e)[:160], flush=True); time.sleep(min(30 * (n + 1), 180))
else: sys.exit("SES_OLMADI")
print("SES", len(r), round(sum(v["sure_sn"] for v in r.values()) / 60, 2), "dk", flush=True)
if os.environ.get("YALNIZ_SES"): sys.exit("YALNIZ_SES_TAMAM")
ses = f"{G}/film.wav"; os.path.exists(ses) or kos(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", FILM, "-vn", "-ac", "2", "-ar", "44100", ses])
ark = f"{G}/htdemucs/film/no_vocals.wav"
if not os.path.exists(ark): kos([sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-d", os.environ.get("DEMUCS_CIHAZ", "cpu"), "-j", "4", "-o", G, ses])
def st(y):
    o = f"{G}/{os.path.basename(y)}_48.wav"; kos(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", y, "-ac", "2", "-ar", str(SR), o]); return sf.read(o, dtype="float32")[0]
A, OZ = st(ark), st(ses); n = min(len(A), len(OZ)); A, OZ = A[:n], OZ[:n]
m = np.zeros(n, np.float32)                                    # 1: özgün ses (konuşma sahneleri ve anlatımsız yerler), 0: anlatımı alınmış ses
m[:] = 1
for x in D["satir"]: m[int(x["bas"] * SR):int(x["son"] * SR)] = 0
g = int(.12 * SR); t_ = np.cumsum(np.pad(m, (g, 0), "edge").astype(np.float64)); m = np.roll((t_[g:] - t_[:-g]) / g, -g // 2).clip(0, 1).astype(np.float32)[:, None]   # yumuşak geçiş (kayan ortalama, hızlı)
B = OZ * m + A * (1 - m); V = np.zeros(n, np.float32); uz = []; alt = []
for i, x in enumerate(D["satir"]):
    w = F.wav_oku(r[S[i]["id"]]["wav"]); yer = x["son"] - x["bas"] - .45; h = len(w) / SR / yer
    if h > 1:                                                  # sığmıyorsa perde bozulmadan hızlandırılır (en çok %15)
        o = f"{G}/h{i}.wav"; sf.write(f"{G}/t.wav", w, SR); kos(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{G}/t.wav", "-af", f"atempo={min(h, 1.15):.4f}", o]); w = F.wav_oku(o); uz.append((round(h, 2), i, x["metin"][:40]))
    w = w / (np.abs(w).max() + 1e-6) * .89; b = int((x["bas"] + .3) * SR); e = min(n, b + len(w)); V[b:e] += w[:e - b]; alt.append((x["bas"] + .3, min(x["bas"] + .3 + len(w) / SR, x["son"]), x["metin"]))
anl = np.abs(OZ - A).max(1); rms = lambda q: float(np.sqrt((q[np.abs(q) > .01] ** 2).mean()))
V *= rms((OZ - A).mean(1)[m[:, 0] < .5]) / rms(V)              # İngilizce anlatım, Türkçe anlatımla aynı yükseklikte
kar = B + V[:, None]; sf.write(f"{G}/kar.wav", kar / max(1., float(np.abs(kar).max())), SR); F.loudnorm(f"{G}/kar.wav", f"{G}/son.wav")
c = f"{CIK}/{ad}_EN"; kos(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{G}/son.wav", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", c + ".m4a"])
alt += [(x["bas"] + .2, x["son"] - .2, f"{x['kisi']}: {x['metin']}") for x in D["konusma"]]; alt.sort()
open(c + ".srt", "w").write("".join(f"{j + 1}\n{F.srt_zaman(a)} --> {F.srt_zaman(b)}\n{t}\n\n" for j, (a, b, t) in enumerate(alt)))
if os.environ.get("DINLE", "1") == "1": kos(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", FILM, "-i", c + ".m4a", "-map", "0:v", "-map", "1:a", "-vf", "scale=854:-2", "-c:v", "libx264", "-crf", "28", "-preset", "veryfast", "-c:a", "copy", "-shortest", c + "_dinle.mp4"])
print("HIZLANAN", len(uz), "SIGMAYAN", [u for u in uz if u[0] > 1.15]); print("DUBLAJ_TAMAM", F.sure_olc(FILM), F.sure_olc(c + ".m4a"))
