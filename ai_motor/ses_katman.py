"""SES KATMANLARI: her klibin kendi sesinin (foley) altında bütün bölüm boyunca süren sahne yatakları. YALNIZ görüntüden üretilmiş gerçekçi sesler kullanılır.
26 Aralık dersi: kodla üretilen rüzgâr/nal/davul kulağa cızırtı geldi, kaldırıldı. Kaynak klasörü yoksa katman sessiz kalır.
Plan: duzenler/<film>_ses.json  →  {"kaynak": {"nal": ["u066", ...]}, "parcalar": {"e2": {"nal": -18}}, "vurus": [["f2", 0.4, -6]], "sessiz": [["f1", 3.2, 1.6]]}   (dB; saniyeler parça başından)
python ses_katman.py PLAN.json SURE.json CIKTI.wav [bas son]"""
import json, math, os, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, resample_poly, sosfilt
SR = 48000; KAYNAK = os.environ.get("SES_KAYNAK", "/content/drive/MyDrive/BILGI_TOPU/motor/cikti/otlukbeli_savasi")
suz = lambda x, a, b, d=2: sosfilt(butter(d, [a, b], "band", fs=SR, output="sos"), x).astype(np.float32)


def zincir(yollar, n, rng, cf=1.4):
    """Gerçekçi sahne seslerini sırayla, çapraz geçişle uç uca ekler. Her turda sıra ve sağ-sol yer değişir, aynı ses hemen tekrar etmez."""
    L = []
    for y in yollar:
        x, r = sf.read(y, dtype="float32", always_2d=True); x = x.mean(1)
        if r != SR: g = math.gcd(r, SR); x = resample_poly(x, SR // g, r // g).astype(np.float32)
        x = x[int(.25 * SR):-int(.25 * SR)]; L.append(x / (np.sqrt(np.mean(x ** 2)) + 1e-6) * 10 ** (-12 / 20))
    z = np.zeros((n + 12 * SR, 2), np.float32); t, son = 0, -1
    while t < n:
        sira = [int(i) for i in rng.permutation(len(L))]
        if len(L) > 1 and sira[0] == son: sira = sira[1:] + sira[:1]
        for i in sira:
            x = L[i]; c = int(min(cf, len(x) / SR / 3) * SR); w = np.ones(len(x), np.float32); q = np.linspace(0, np.pi / 2, c); w[:c] = np.sin(q); w[-c:] = np.cos(q); p = rng.uniform(.32, .68); m = min(len(x), len(z) - t)
            if t >= n: break
            z[t:t + m] += (x * w)[:m, None] * np.array([math.sqrt(1 - p), math.sqrt(p)], np.float32) * 1.41; t += len(x) - c; son = i
    return z[:n]


def patlama(rng):
    t = np.arange(int(3.2 * SR)) / SR; x = np.sin(2 * np.pi * np.cumsum(58 * np.exp(-t * .8) + 27) / SR) * np.exp(-t * 1.7) + .22 * np.sin(2 * np.pi * 118 * t) * np.exp(-t * 5); return (x / np.abs(x).max()).astype(np.float32)


def yataklar(plan, bas, toplam):
    """bas: {parça: saniye}. Dönüş: (n, 2) stereo iz ve sessizlik çarpanı (müzikle foley de onunla çarpılır)."""
    n = int(toplam * SR); rng = np.random.default_rng(1402); y = np.zeros((n, 2), np.float32); ids = sorted(bas, key=bas.get); son = {k: bas[ids[i + 1]] if i + 1 < len(ids) else toplam for i, k in enumerate(ids)}; tk = np.arange(0, toplam + .05, .05)
    for ad, dosya in plan.get("kaynak", {}).items():
        yol = [y for y in (f"{KAYNAK}/_foley_{d}.wav" for d in dosya) if os.path.exists(y)]
        if not yol: print("ses kaynağı yok:", ad, flush=True); continue
        e = np.zeros(len(tk))
        for k in ids:
            db = plan["parcalar"].get(k, {}).get(ad, plan.get("taban", {}).get(ad))
            if db is not None: e[(tk >= bas[k]) & (tk < son[k])] = 10 ** ((db + 12) / 20)
        if not e.any(): continue
        w = np.hanning(33); e = np.convolve(np.pad(e, 16, mode="edge"), w / w.sum(), "same")[16:-16]; y += zincir(yol, n, rng) * np.interp(np.arange(n) / SR, tk, e).astype(np.float32)[:, None]
    for k, s, db in plan.get("vurus", []): x = patlama(rng) * 10 ** (db / 20); i = int((bas[k] + s) * SR); m = min(len(x), n - i); y[i:i + m] += x[:m, None]
    sus = np.ones(len(tk))
    for k, s, sn in plan.get("sessiz", []): a = bas[k] + s; sus = np.minimum(sus, np.clip(np.maximum((a - tk) / .25, (tk - a - sn) / .5), 0, 1))
    sus = np.interp(np.arange(n) / SR, tk, sus).astype(np.float32); return y * sus[:, None], sus


if __name__ == "__main__":
    P = json.load(open(sys.argv[1], encoding="utf-8")); S = json.load(open(sys.argv[2])); b = {x["id"]: x["bas"] + 1.5 * (i > 0) for i, x in enumerate(S)}; y, _ = yataklar(P, b, S[-1]["bas"] + S[-1].get("sure", 15) + 5.5); y = y[int(float(sys.argv[4]) * SR):int(float(sys.argv[5]) * SR)] if len(sys.argv) > 5 else y; sf.write(sys.argv[3], y / max(1, np.abs(y).max()), SR)
    print("SES_KATMAN", round(len(y) / SR, 1), "sn · tepe", round(float(np.abs(y).max()), 2))
