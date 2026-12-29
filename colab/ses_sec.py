"""Otlukbeli'nin görüntüden üretilmiş sahne seslerini istem ve ölçümle listeler (hangisi sürekli nal, hangisi kalabalık)."""
import glob, json, os, re, subprocess
import numpy as np, soundfile as sf
A = "/content/drive/MyDrive/BILGI_TOPU/motor"; C = A + "/cikti/otlukbeli_savasi"; T = {}
for f in glob.glob(A + "/isler/otlukbeli_savasi/is*.json"):
    try: [T.setdefault(c["ad"], c.get("istem", "")) for c in json.load(open(f)).get("cekimler", [])]
    except Exception as e: print(type(e).__name__, os.path.basename(f))
for f in sorted(glob.glob(C + "/_foley_*.wav")):
    x, r = sf.read(f, always_2d=True); x = x.mean(1); k = r // 20; e = np.sqrt((x[:len(x) // k * k].reshape(-1, k) ** 2).mean(1)) + 1e-6; S = np.abs(np.fft.rfft(x)) ** 2; F = np.fft.rfftfreq(len(x), 1 / r); o = lambda a, b: S[(F >= a) & (F < b)].sum() / S.sum()
    duz = np.exp(np.log(S[(F > 300) & (F < 8000)] + 1e-12).mean()) / S[(F > 300) & (F < 8000)].mean(); ad = os.path.basename(f)[7:-4]
    print(f"{ad:10}{len(x) / r:5.1f}s rms{20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9):6.1f} dal{(20 * np.log10(e)).std():5.1f} orta{o(250, 2500):.2f} tiz{o(2500, 12000):.2f} gur{duz:.2f} | {T.get(ad, '')[:95]}")
