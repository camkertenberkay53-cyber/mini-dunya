"""ÇARPMA SESİ: kalabalik.py'nin OLAY.json'undaki vuruş/düşüş anlarına kılıç şakırtısı ve düşme gümbürtüsü (kodla, telifsiz).
Sahne sesinin (foley) ALTINA eklenir, yerine geçmez. Uzaktaki vuruş kısık ve boğuk gelir."""
import numpy as np
from scipy.signal import butter, lfilter


def kilic(rng, SR, sn=.55):
    t = np.arange(int(sn * SR)) / SR; f0 = rng.uniform(1500, 2700); x = np.zeros(len(t))
    for k, g in ((1, 1), (1.48, .8), (2.13, .6), (2.92, .45), (3.71, .3)): x += g * np.sin(2 * np.pi * f0 * k * rng.uniform(.98, 1.02) * t + rng.uniform(0, 6)) * np.exp(-t * (9 + 7 * k) * rng.uniform(.8, 1.4))
    b, a = butter(2, [900 / (SR / 2), 7000 / (SR / 2)], "band"); d = lfilter(b, a, rng.standard_normal(len(t))) * np.exp(-t * 55) * 2.5; tok = np.sin(2 * np.pi * 170 * t) * np.exp(-t * 30) * .8
    x = x * .45 + d + tok; return x / np.abs(x).max()


def dusme(rng, SR, sn=.7):
    t = np.arange(int(sn * SR)) / SR; b, a = butter(2, 420 / (SR / 2)); g = lfilter(b, a, rng.standard_normal(len(t))) * np.exp(-t * 9) * 3
    x = np.sin(2 * np.pi * np.cumsum(75 * np.exp(-t * 3) + 32) / SR) * np.exp(-t * 8) + g; return x / np.abs(x).max()


def iz(olay, n, SR, oran=1.0, gecikme=.0):
    """n örneklik iz; oran: klip yavaşlatıldıysa zaman çarpanı."""
    y = np.zeros(n, np.float32); rng = np.random.default_rng(5); son = -1.0
    for o in sorted(olay, key=lambda o: o["an"]):
        t = o["an"] * oran + gecikme
        if o["tip"] == "vurus":
            if t - son < .07: continue                     # üst üste binen şakırtı gürültüye dönmesin
            son = t
        x = (kilic if o["tip"] == "vurus" else dusme)(rng, SR); g = min(1, 14 / max(8., o.get("uzak", 15))) ** 1.3 * rng.uniform(.6, 1) * (1 if o.get("gorunur", True) else .45)
        if o.get("uzak", 0) > 25: b, a = butter(1, 2600 / (SR / 2)); x = lfilter(b, a, x)
        k = int(t * SR)
        if 0 <= k < n: m = min(len(x), n - k); y[k:k + m] += (x[:m] * g).astype(np.float32)
    return np.tanh(y * .8)
