"""Faz-68 — senkron savaş ve ortam ses efektleri (Foley/SFX), kodla sentezlenir (telifsiz, dosya gerektirmez).

Her cümlenin metnindeki anahtar kelimelere göre (süvari/at, kılıç/çarpışma, top/kuşatma, deniz/gemi) ve harita
geçişlerinde (whoosh) efekt, cümlenin görüntü aralığına yerleştirilir. Düzey: efekt tepe değeri -24 dBFS; kurgunun
konuşma sırasında kısma (ducking) zarfı efektleri de kapsar, anlatım bastırılmaz. Tohumludur: aynı plan → aynı ses."""
from __future__ import annotations

import re

import numpy as np

DUZEY_DB = -24.0
TUR_ANAHTARLARI = {
    "suvari": ("süvari", "suvari", "atlı", "atli", "at ", "atlar", "sipahi", "akıncı", "akinci", "savaş araba", "arabalar",
               "arabaları", "hücum", "hucum", "dörtnala", "cavalry", "horse", "chariot", "charge"),
    "kilic": ("kılıç", "kilic", "çarpış", "carpis", "göğüs göğüse", "mızrak", "mizrak", "kalkan", "boğuş", "sword", "clash",
              "melee", "spear", "shield"),
    "top": ("top ", "toplar", "topçu", "topcu", "kuşatma", "kusatma", "surlar", "gülle", "gulle", "bombard", "cannon",
            "siege", "artillery"),
    "deniz": ("deniz", "gemi", "donanma", "kadırga", "kadirga", "liman", "dalga", "kıyı", "kiyi", "naval", "fleet", "ship",
              "galley", "sea"),
}
SURE_SN = {"suvari": 2.4, "kilic": 1.6, "top": 2.2, "deniz": 4.0, "harita": 0.7}


def turler(metin: str) -> list[str]:
    """Cümle metninden efekt türleri (anahtar kelime; tekrar yok, sabit sıra)."""
    m = " " + re.sub(r"\s+", " ", metin.lower()) + " "
    return [t for t, ks in TUR_ANAHTARLARI.items() if any(k in m for k in ks)]


def _zarf(n: int, sr: int, atak: float, sonum: float) -> np.ndarray:
    t = np.arange(n) / sr
    return np.minimum(t / max(atak, 1e-4), 1.0) * np.exp(-t / max(sonum, 1e-4))


def _alcak(x: np.ndarray, k: int) -> np.ndarray:
    return np.convolve(x, np.ones(k) / k, "same")


def sentez(tur: str, sure: float, sr: int, tohum: int = 0) -> np.ndarray:
    """Tepe değeri 1'e normalize edilmiş mono efekt."""
    rng = np.random.default_rng(tohum)
    n = max(1, int(sure * sr))
    y = np.zeros(n, np.float32)
    if tur == "suvari":   # dörtnala nal vuruşları: 3'lü ritim, alçak frekans darbe + toprak gürültüsü
        t = 0.05
        while t < sure - 0.1:
            for d in (0.0, 0.09, 0.17):
                b = int((t + d) * sr)
                m = min(int(0.12 * sr), n - b)
                if m <= 0:
                    continue
                tt = np.arange(m) / sr
                darbe = (np.sin(2 * np.pi * rng.uniform(70, 110) * tt) + 0.5 * _alcak(rng.standard_normal(m), 9))
                y[b:b + m] += (darbe * _zarf(m, sr, 0.003, 0.035) * rng.uniform(0.6, 1.0)).astype(np.float32)
            t += rng.uniform(0.36, 0.44)
    elif tur == "kilic":   # metal çarpışması: uyumsuz yüksek kısmi sesler, hızlı sönüm
        t = 0.1
        while t < sure - 0.2:
            b = int(t * sr)
            m = min(int(0.6 * sr), n - b)
            tt = np.arange(m) / sr
            ton = sum(np.sin(2 * np.pi * f * rng.uniform(0.97, 1.03) * tt) / (i + 1)
                      for i, f in enumerate((2130, 3410, 5270, 6890)))
            y[b:b + m] += ((ton + 0.6 * rng.standard_normal(m) * _zarf(m, sr, 0.001, 0.01)) * _zarf(m, sr, 0.001, 0.12)
                           ).astype(np.float32)
            t += rng.uniform(0.45, 0.8)
    elif tur == "top":   # top atışı: alçak geçirgen gürültü patlaması + 40 Hz gümbürtü
        b = int(0.05 * sr)
        m = n - b
        tt = np.arange(m) / sr
        y[b:] += ((_alcak(rng.standard_normal(m), 40) * 3 + np.sin(2 * np.pi * 42 * tt)) * _zarf(m, sr, 0.004, 0.45)
                  ).astype(np.float32)
    elif tur == "deniz":   # dalga: kahverengi gürültü + yavaş genlik dalgalanması
        g = np.cumsum(rng.standard_normal(n)).astype(np.float32)
        g -= _alcak(g, int(0.05 * sr) or 1)
        y += g * (0.55 + 0.45 * np.sin(2 * np.pi * 0.18 * np.arange(n) / sr + rng.uniform(0, 6))).astype(np.float32)
    elif tur == "harita":   # whoosh: frekansı yükselen bant gürültüsü, kısa
        g = rng.standard_normal(n).astype(np.float32)
        k = np.linspace(60, 6, n).astype(int)
        y += np.array([g[max(0, i - k[i]):i + 1].mean() for i in range(n)], np.float32) * np.hanning(n).astype(np.float32)
    else:
        raise ValueError(f"bilinmeyen efekt türü: {tur}")
    y -= y.mean()
    return y / (np.abs(y).max() + 1e-9)


FADE_SN = 0.25


def ekle(alt: np.ndarray, plan: dict, senaryo: dict, sr: int, duzey_db: float = DUZEY_DB, atla=()) -> list[dict]:
    """alt katmana (yerinde) efektleri ekler; dönen liste rapor içindir. Cümle başına en çok 2 tür, harita niyetli
    cümlenin başında kısa whoosh.
    Faz-70: cümlede ses yönetmenliği ('ses') varsa düzey sahneye göre: aksiyon (savaş/hücum, gerilim) -18 dB + yumuşak
    fade-in/out; sakin bilgi/harita -26 dB; kırılma cümlesinde SFX yok (dramatik sessizlik). Yoksa sabit duzey_db."""
    from motor.uretim import ses_yonetmeni
    olcek0 = 10 ** (duzey_db / 20)
    cz = {z["cumle"]: z for z in plan["ses"]["cizelge"]}
    rapor = []
    for i, c in enumerate(senaryo["cumleler"]):
        z = cz.get(c["id"])
        if not z or c["id"] in atla:   # Faz-72: katalog sesiyle karşılanan cümlede yerleşik efekt yok
            continue
        bas, son = float(z["goruntu_bas_sn"]), float(z["goruntu_son_sn"])
        tip = ses_yonetmeni.sahne_tipi(c) if isinstance(c.get("ses"), dict) else None
        if tip == "kirilma":
            continue
        db = ses_yonetmeni.SFX_DUZEYI_DB[tip] if tip else duzey_db
        olcek = 10 ** (db / 20) if tip else olcek0
        isler = [(t, bas + 0.1) for t in turler(c.get("metin", ""))[:2]]
        if (c.get("niyet") or {}).get("tur") == "harita":
            isler.insert(0, ("harita", max(0.0, bas - 0.15)))
        for j, (t, a) in enumerate(isler):
            sure = min(SURE_SN[t], max(0.3, son - a))
            y = sentez(t, sure, sr, tohum=int(plan.get("tohum", 1)) * 101 + i * 7 + j)
            if tip == "aksiyon":   # yumuşak giriş/çıkış
                f = min(int(FADE_SN * sr), len(y) // 2)
                if f:
                    y = y.copy()
                    y[:f] *= np.linspace(0, 1, f)
                    y[-f:] *= np.linspace(1, 0, f)
            b = int(a * sr)
            m = max(0, min(len(y), len(alt) - b))
            if m:
                alt[b:b + m] += y[:m] * olcek
                rapor.append({"cumle": c["id"], "tur": t, "bas_sn": round(a, 2), "sure_sn": round(m / sr, 2),
                              "duzey_db": db, **({"sahne": tip} if tip else {})})
    return rapor
