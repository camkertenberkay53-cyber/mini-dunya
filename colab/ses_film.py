"""Bir filmin anlatımı: her cümle öbeği kendi duygusuyla okunur (Gemini TTS, Otlukbeli'nin anlatıcısı). Yedek sese DÜŞMEZ.
Kullanım (Colab, bilgi-topu klonu): python3 colab/ses_film.py drakula drakula_1462 → Drive/isler/<IS>/_ses + anlatim_sure.json + dinleme mp3"""
import json, os, subprocess, sys
sys.path[:0] = ["ai_motor", "."]; AD, ISI = sys.argv[1:3]
D = "/content/drive/MyDrive/BILGI_TOPU/motor"; K = f"{D}/isler/{ISI}"; os.makedirs(f"{K}/_ses", exist_ok=True); os.environ["SES_ONBELLEK"] = f"{K}/_ses"
os.environ["GEMINI_API_KEY"] = open("/root/.gemini_anahtar").read().strip(); os.environ["MOTOR_TTS"] = "gemini"
import film_kurgu as fk, numpy as np, soundfile as sf
from motor.uretim import seslendirme
from pathlib import Path
seslendirme.ONBELLEK = Path(os.environ["SES_ONBELLEK"]); A = json.load(open(f"ai_motor/kutuphane/duzenler/{AD}_anlatim.json"))
import time
for n in range(10):
    try: r = seslendirme.olc([dict(id=a["id"], metin=a["metin"], ton=a["ton"]) for a in A], "anlatici", yedek=False); break
    except Exception as e: print("deneme", n + 1, type(e).__name__, str(e)[:160], flush=True); time.sleep(min(30 * (n + 1), 180))
else: sys.exit("SES_OLMADI")
HIZ, ARA = float(os.environ.get("HIZ", "1").replace("oto", "1")), float(os.environ.get("ARA", 1)); P, z, S = [], 0.0, []; bolum = None      # HIZ: ses perdesi değişmeden tempo · ARA: duraklama çarpanı (akıcı film: HIZ=1.06 ARA=0.6)
OTO, HEDEF = os.environ.get("HIZ") == "oto", float(os.environ.get("HEDEF", 12.8))      # HIZ=oto: her paragraf aynı konuşma hızına çekilir (harf/sn), hızlı okunan yavaşlar
def tempo(x, met=""):
    k = np.abs(x) > .012 * np.abs(x).max(); i = np.flatnonzero(k); x = x[max(0, i[0] - int(.04 * fk.SR)):i[-1] + int(.22 * fk.SR)].copy(); h = HIZ; n = int(.05 * fk.SR)
    if OTO: c = len(met) / (len(x) / fk.SR); h = float(np.clip(HEDEF / c, .88, 1.0)); print(f"{met[:28]:30s} {c:5.1f} harf/sn  tempo {h:.2f}  son {np.abs(x[-n:]).max() / np.abs(x).max():.2f}", flush=True)
    x[-n:] *= np.linspace(1, 0, n)
    if abs(h - 1) < .01: return x
    sf.write("/tmp/t0.wav", x, fk.SR); subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", "/tmp/t0.wav", "-af", f"atempo={h:.4f}", "/tmp/t1.wav"], check=True); return fk.wav_oku("/tmp/t1.wav")
def kesik(y):                                   # cümle ortasında biten ses: son 60 ms hâlâ yüksekse yeniden okut
    x = fk.wav_oku(y); return np.abs(x[-int(.06 * fk.SR):]).max() / np.abs(x).max()
if OTO:
    for a in A:
        for n in range(3):
            k = kesik(r[a["id"]]["wav"])
            if k < .30: break
            print("KESİK SON", a["id"], round(float(k), 2), "yeniden okunuyor", flush=True); y = r[a["id"]]["wav"]; [os.remove(z) for z in {y, os.path.splitext(y)[0] + ".json"} if os.path.exists(z)]
            try: r.update(seslendirme.olc([dict(id=a["id"], metin=a["metin"], ton=a["ton"])], "anlatici", yedek=False))
            except Exception as e: print("olmadı", str(e)[:100]); break
for a in A:
    x = tempo(fk.wav_oku(r[a["id"]]["wav"]), a["metin"]); ara = 0 if bolum is None else (1.8 if a["id"][0] != bolum else .7) * ARA; P.append(np.zeros(int(ara * fk.SR), np.float32)); z += ara; S.append(dict(id=a["id"], bas=round(z, 2), sure=round(len(x) / fk.SR, 2))); P.append(x); z += len(x) / fk.SR; bolum = a["id"][0]
json.dump(S, open(f"{K}/anlatim_sure.json", "w"), indent=1); sf.write("/content/anlatim.wav", np.concatenate(P), fk.SR)
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", "/content/anlatim.wav", "-af", "loudnorm=I=-16:TP=-1.5", "-b:a", "192k", f"{K}/ANLATIM.mp3"]); print("SES_TAMAM", len(A), "parca", round(z / 60, 2), "dk", {v["motor"] for v in r.values()})
