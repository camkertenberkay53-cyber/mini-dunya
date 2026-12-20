"""Faz-87 — harita efekt sesleri: tamamen sentez (numpy), dış dosya/lisans yok.

harita: kısa hışırtı (sahne açılışı) · kure: dönen dünyanın uzun uğultusu · davul: savaş davulu ·
carpisma: gümbürtü + kılıç şakırtısı · top: top atışı. Seviyeler anlatımın altında kalır (karışımda ezilir)."""
from __future__ import annotations

import numpy as np

SEVIYE = {"harita": 0.10, "kure": 0.16, "davul": 0.22, "carpisma": 0.26, "top": 0.18,
          # Faz-120: Bilgi Topu / dünya sahneleri — geçiş "vuuş", öğe "pop", kart/yazı "darbe", işgal "gümbür"
          "vuus": 0.13, "pop": 0.11, "darbe": 0.20, "gumbur": 0.17}
EN_AZ_ARALIK = {"top": 0.25, "pop": 0.18, "vuus": 0.45}


def _gurultu(n, tohum):
    return np.random.default_rng(tohum).standard_normal(n).astype(np.float32)


def _alcak_gecir(x, kesim_hz, sr):
    """Tek kutuplu alçak geçiren (kesim sabit ya da dizi)."""
    k = np.broadcast_to(np.asarray(kesim_hz, np.float32), x.shape)
    a = 1.0 - np.exp(-2 * np.pi * k / sr)
    y = np.empty_like(x)
    s = 0.0
    for i in range(len(x)):   # ~1 sn = 48k adım: kısa efektler için yeterince hızlı
        s += a[i] * (x[i] - s)
        y[i] = s
    return y


def _zarf(n, atak, sr):
    t = np.arange(n) / sr
    e = np.minimum(1.0, t / max(1e-3, atak))
    return e


def hisirti(sr, sure=0.9, tohum=1, yukselen=True):
    n = int(sure * sr)
    t = np.linspace(0, 1, n, dtype=np.float32)
    kesim = 300 + 2600 * (t if yukselen else 1 - t) ** 1.5
    x = _alcak_gecir(_gurultu(n, tohum), kesim, sr)
    x = x - _alcak_gecir(x, 180, sr)
    zarf = np.clip(np.sin(np.pi * t), 0, 1) ** 1.6
    return x * zarf


def kure(sr):
    n = int(1.7 * sr)
    t = np.arange(n) / sr
    x = hisirti(sr, 1.7, 2)
    ugultu = np.sin(2 * np.pi * (48 + 10 * t / 1.7) * t) * np.clip(np.sin(np.pi * t / 1.7), 0, 1) ** 2
    return x + 0.5 * ugultu.astype(np.float32)


def davul(sr, tohum=3):
    n = int(0.9 * sr)
    t = np.arange(n) / sr
    f = 58 + 70 * np.exp(-t * 18)
    faz = 2 * np.pi * np.cumsum(f) / sr
    govde = np.sin(faz) * np.exp(-t * 5.5)
    vurus = _alcak_gecir(_gurultu(n, tohum), 1800, sr) * np.exp(-t * 60) * 0.6
    return (govde + vurus).astype(np.float32)


def carpisma(sr):
    n = int(1.6 * sr)
    t = np.arange(n) / sr
    gum = _alcak_gecir(_gurultu(n, 4), 220, sr) * np.exp(-t * 2.8) * 6
    gum += np.sin(2 * np.pi * 45 * t) * np.exp(-t * 3.5)
    sakirti = np.zeros(n, np.float32)
    rng = np.random.default_rng(9)
    for _ in range(7):   # dağınık kılıç şakırtıları
        b = int(rng.uniform(0.02, 0.9) * sr)
        m = n - b
        tt = np.arange(m) / sr
        ton = sum(np.sin(2 * np.pi * f * tt) for f in (2150 * rng.uniform(0.9, 1.1), 3420, 5230))
        sakirti[b:] += (ton * np.exp(-tt * 38) * 0.12).astype(np.float32)
    return (gum + sakirti).astype(np.float32)


def top(sr, tohum=5):
    n = int(1.2 * sr)
    t = np.arange(n) / sr
    patlama = _alcak_gecir(_gurultu(n, tohum), 900 * np.exp(-t * 4) + 120, sr) * np.exp(-t * 4.5) * 4
    gum = np.sin(2 * np.pi * (70 * np.exp(-t * 3) + 30) * t) * np.exp(-t * 4)
    return (patlama + gum).astype(np.float32)


def vuus(sr, tohum=11):
    """Hızlı geçiş süpürmesi: yükselip alçalan bant geçiren gürültü (sahne/kamera değişimi)."""
    n = int(0.55 * sr)
    t = np.linspace(0, 1, n, dtype=np.float32)
    kesim = 500 + 5200 * np.sin(np.pi * t) ** 2
    x = _alcak_gecir(_gurultu(n, tohum), kesim, sr)
    x = x - _alcak_gecir(x, 350, sr)
    return (x * np.clip(np.sin(np.pi * t), 0, 1) ** 2.2).astype(np.float32)


def pop(sr, tohum=0):
    """Kısa, tatlı 'pop' (öğe belirmesi): aşağı kayan sinüs + tık. Perde tohuma göre biraz değişir (tekdüze olmasın)."""
    n = int(0.16 * sr)
    t = np.arange(n) / sr
    f0 = 620 * (1 + 0.12 * ((tohum % 5) - 2))
    f = f0 * (1.9 * np.exp(-t * 45) + 1)
    x = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 32)
    x[: int(0.004 * sr)] += 0.5
    return x.astype(np.float32)


def darbe(sr, tohum=13):
    """Sinematik vurgu darbesi (bilgi kartı / büyük yazı): derin gümleme + parlak tık + kısa kuyruk."""
    n = int(1.0 * sr)
    t = np.arange(n) / sr
    gum = np.sin(2 * np.pi * (52 + 90 * np.exp(-t * 25)) * t) * np.exp(-t * 6)
    tik = _alcak_gecir(_gurultu(n, tohum), 4000, sr) * np.exp(-t * 70) * 0.7
    kuyruk = _alcak_gecir(_gurultu(n, tohum + 1), 900, sr) * np.exp(-t * 7) * 0.5
    return (gum + tik + kuyruk).astype(np.float32)


def gumbur(sr, tohum=17):
    """İşgal/yayılma: 1,8 sn alçak gürleme (yavaş giriş, yavaş çıkış)."""
    n = int(1.8 * sr)
    t = np.linspace(0, 1, n, dtype=np.float32)
    x = _alcak_gecir(_gurultu(n, tohum), 160, sr) * 5
    x += 0.4 * np.sin(2 * np.pi * 38 * np.arange(n) / sr)
    return (x * np.clip(np.sin(np.pi * t), 0, 1) ** 1.3).astype(np.float32)


def uret(tur: str, sr: int, tohum: int = 0) -> np.ndarray:
    f = {"vuus": lambda: vuus(sr, 11 + tohum), "pop": lambda: pop(sr, tohum), "darbe": lambda: darbe(sr, 13 + tohum),
         "gumbur": lambda: gumbur(sr, 17 + tohum), "harita": lambda: hisirti(sr, 0.8, 1 + tohum), "kure": lambda: kure(sr), "davul": lambda: davul(sr, 3 + tohum),
         "carpisma": lambda: carpisma(sr), "top": lambda: top(sr, 5 + tohum)}.get(tur)
    if f is None:
        return np.zeros(0, np.float32)
    x = f()
    x = x / (np.abs(x).max() + 1e-6)
    return (x * SEVIYE.get(tur, 0.1)).astype(np.float32)


def yerlestir(n: int, sr: int, olaylar) -> np.ndarray:
    """olaylar: [(saniye, tur)] → n örneklik efekt izi. Aynı türden üst üste binenler seyreltilir."""
    iz = np.zeros(n, np.float32)
    son = {}
    for i, (t, tur) in enumerate(sorted(olaylar)):
        if t < 0 or t - son.get(tur, -9) < EN_AZ_ARALIK.get(tur, 0.6):
            continue
        son[tur] = t
        x = uret(tur, sr, i % 7)
        b = int(t * sr)
        if b >= n or not len(x):
            continue
        m = min(len(x), n - b)
        iz[b:b + m] += x[:m]
    return iz
