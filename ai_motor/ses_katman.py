"""SES KATMANLARI: sahne seslerinin (foley) altında bütün film boyunca süren, sahneye göre açılıp kapanan stereo yataklar. Tamamı kodla üretilir, telifsizdir.
ruzgar · nal (uzaktan gelen atlı kalabalığı) · kos (büyük savaş davulu) · ugultu (uzak ordu) + tek vuruşlar + tam sessizlik anları.
Plan: duzenler/<film>_ses.json  →  {"parcalar": {"e2": {"nal": -14, "ruzgar": -30}}, "vurus": [["f2", 0.4, -6]], "sessiz": [["f1", 3.2, 1.6]]}   (dB; saniyeler parça başından)
python ses_katman.py PLAN.json SURE.json CIKTI.wav     → yalnız yatakları dinletir"""
import json, sys
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt
SR = 48000
suz = lambda x, a, b, d=2: sosfilt(butter(d, [a, b], "band", fs=SR, output="sos"), x).astype(np.float32)
norm = lambda x: (x / (np.sqrt(np.mean(x ** 2)) * 10 ** (12 / 20) + 1e-9)).astype(np.float32)        # -12 dBFS RMS


def yavas(rng, n, adim, alt, ust):
    k = int(n / SR / adim) + 4; return np.interp(np.arange(n) / SR / adim, np.arange(k), rng.uniform(alt, ust, k)).astype(np.float32)


def ruzgar(n, rng):
    k = []
    for _ in range(2):
        x = rng.standard_normal(n).astype(np.float32); k.append(.6 * suz(x, 110, 420) * yavas(rng, n, 2.7, .25, 1) + 1.0 * suz(x, 450, 1100) * yavas(rng, n, 1.9, .1, 1) ** 2 + .35 * suz(x, 1100, 3200, 1) * yavas(rng, n, 1.3, 0, 1) ** 3)
    return norm(np.stack(k, 1))


def _darbe(rng, f, sn, g):
    """Toprağa vuran nal: kalın gövde + duyulur 'tok' (350-900 Hz) + toprak hışırtısı."""
    t = np.arange(int(sn * SR)) / SR; return (np.sin(2 * np.pi * np.cumsum(f * (1 + .7 * np.exp(-t * 45))) / SR) * np.exp(-t * 26) * .55 + g * 1.1 * np.sin(2 * np.pi * np.cumsum(f * 5.5 * (1 + .5 * np.exp(-t * 70))) / SR) * np.exp(-t * 48) + g * 1.6 * suz(rng.standard_normal(len(t)), 400, 3000, 1) * np.exp(-t * 55)).astype(np.float32)


def nal(n, rng, hiz=2.1, at=46):
    """Dörtnal: her at üç vuruş + boşluk; atlar farklı uzaklık ve yönde. 40 sn'lik parça çapraz geçişle döner."""
    m = int(40 * SR); y = np.zeros((m, 2), np.float32); D = [_darbe(rng, f, .16, g) for f, g in ((58, .5), (74, .8), (92, 1.1), (66, .3))]
    for d in D:
        iz = np.zeros((m, 2), np.float32)
        for _ in range(at // len(D)):
            t, p, u, h = rng.uniform(0, .6), rng.uniform(.12, .88), rng.uniform(.25, 1), hiz * rng.uniform(.93, 1.07)
            while t < 39.5:
                for o, g in ((0, .8), (.13, .7), (.25, 1)):
                    k = int((t + o / h * 2 + rng.normal(0, .006)) * SR)
                    if 0 <= k < m: a = u * g * rng.uniform(.6, 1); iz[k] += (a * np.sqrt(1 - p), a * np.sqrt(p))
                t += 1 / h * rng.uniform(.97, 1.03)
        for c in (0, 1): y[:, c] += fftconvolve(iz[:, c], d)[:m]
    y += .10 * np.abs(y).mean() / .02 * np.stack([suz(rng.standard_normal(m), 35, 95) for _ in (0, 1)], 1)
    return norm(dongu(y, n))


def dongu(y, n, cf=2 * SR):
    r = np.linspace(0, 1, cf, dtype=np.float32)[:, None]; adim = len(y) - cf; z = np.zeros((n + len(y), 2), np.float32); w = y.copy(); w[:cf] *= np.sqrt(r); w[-cf:] *= np.sqrt(1 - r)
    for k in range(0, n, adim): z[k:k + len(w)] += w
    return z[:n]


def ugultu(n, rng):
    k = []
    for _ in range(2):
        x = sum(suz(rng.standard_normal(n).astype(np.float32), f * .8, f * 1.25) * yavas(rng, n, .45, .1, 1) * g for f, g in ((210, .8), (460, 1), (820, .6), (1500, .2)))
        k.append(x)
    return norm(np.stack(k, 1))


def kos_vur(rng, g=1.0):
    t = np.arange(int(2.0 * SR)) / SR; x = np.sin(2 * np.pi * np.cumsum(46 * (1 + .9 * np.exp(-t * 28))) / SR) * np.exp(-t * 3.4) + .55 * np.sin(2 * np.pi * 108 * t) * np.exp(-t * 8) + .5 * np.sin(2 * np.pi * 214 * t) * np.exp(-t * 11) + .32 * np.sin(2 * np.pi * 331 * t) * np.exp(-t * 15) + 1.5 * suz(rng.standard_normal(len(t)), 300, 2600, 1) * np.exp(-t * 42)
    oda = np.zeros(len(t)); [oda.__iadd__(np.r_[np.zeros(int(d * SR)), x[:len(t) - int(d * SR)]] * a) for d, a in ((.043, .22), (.097, .16), (.181, .1))]; return ((x + oda) * g).astype(np.float32)


def kos(n, rng, vurus=(0, .38, 1.5, 3.0, 3.38, 3.76), olcu=4.5):
    y = np.zeros((n + 3 * SR, 2), np.float32); t = 0.
    while t * SR < n:
        for j, v in enumerate(vurus): x = kos_vur(rng, 1 if v in (0, 3.0) else .55); k = int((t + v + rng.normal(0, .008)) * SR); p = .5 + .16 * (-1) ** j; k = max(k, 0); y[k:k + len(x)] += x[:len(y) - k, None] * np.array([np.sqrt(1 - p), np.sqrt(p)], np.float32) if k < n else 0
        t += olcu
    return norm(y[:n])


def patlama(rng):
    t = np.arange(int(3.2 * SR)) / SR; x = np.sin(2 * np.pi * np.cumsum(58 * np.exp(-t * .8) + 27) / SR) * np.exp(-t * 1.7) + 1.4 * suz(rng.standard_normal(len(t)), 150, 1600, 1) * np.exp(-t * 6); return (x / np.abs(x).max()).astype(np.float32)


def yataklar(plan, bas, toplam):
    """bas: {parça: saniye}. Dönüş: (n, 2) stereo iz ve sessizlik çarpanı (müzikle foley de onunla çarpılır)."""
    n = int(toplam * SR); rng = np.random.default_rng(1402); y = np.zeros((n, 2), np.float32); ids = sorted(bas, key=bas.get); son = {k: bas[ids[i + 1]] if i + 1 < len(ids) else toplam for i, k in enumerate(ids)}; tk = np.arange(0, toplam + .05, .05)
    for ad, uret in (("ruzgar", ruzgar), ("nal", nal), ("ugultu", ugultu), ("kos", kos)):
        e = np.zeros(len(tk))
        for k in ids:
            db = plan["parcalar"].get(k, {}).get(ad, plan.get("taban", {}).get(ad))
            if db is not None: e[(tk >= bas[k]) & (tk < son[k])] = 10 ** ((db + 12) / 20)
        if not e.any(): continue
        w = np.hanning(33 if ad != "kos" else 9); e = np.convolve(np.pad(e, 16, mode="edge"), w / w.sum(), "same")[16:-16]; y += uret(n, rng) * np.interp(np.arange(n) / SR, tk, e).astype(np.float32)[:, None]
    for k, s, db in plan.get("vurus", []): x = patlama(rng) * 10 ** (db / 20); i = int((bas[k] + s) * SR); m = min(len(x), n - i); y[i:i + m] += x[:m, None]
    sus = np.ones(len(tk))
    for k, s, sn in plan.get("sessiz", []): a = bas[k] + s; sus = np.minimum(sus, np.clip(np.maximum((a - tk) / .25, (tk - a - sn) / .5), 0, 1))
    sus = np.interp(np.arange(n) / SR, tk, sus).astype(np.float32); return y * sus[:, None], sus


if __name__ == "__main__":
    import soundfile as sf
    P = json.load(open(sys.argv[1], encoding="utf-8")); S = json.load(open(sys.argv[2])); b = {x["id"]: x["bas"] + 1.5 * (i > 0) for i, x in enumerate(S)}; y, _ = yataklar(P, b, S[-1]["bas"] + S[-1].get("sure", 15) + 5.5); sf.write(sys.argv[3], y / max(1, np.abs(y).max()), SR)
    print("SES_KATMAN", round(len(y) / SR, 1), "sn · tepe", round(float(np.abs(y).max()), 2))
