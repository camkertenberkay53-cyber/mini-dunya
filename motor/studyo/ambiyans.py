"""Faz-75 — sahneye göre arka plan atmosfer sesi (motor/studyo/ambiyans/*.wav) + anlatıma duyarlı ducking.

* Çekim başına sahne türü (gorsel_efekt.sahne_turu) → ambiyans dosyası (atmosfer.yaml 'sahne_dosyasi'); dosyalar döngüyle
  uzatılır, çekim sınırlarında format bazlı çapraz geçiş (Shorts kısa, uzun belgesel yumuşak).
* Düzey sabit bir dB'ye kilitlenmez: anlatım (TTS) aktifken ayrıca kısılır (atak/bırakma zarflı ducking) ve konuşmanın
  netlik bandı (varsayılan 300–3400 Hz) ek olarak bastırılır → insan sesi maskelenmez; anlatım yokken ambiyans geri gelir.
* Yalnız yerel dosya; dosya yoksa/bozuksa katman yok (None) ve kurgu eski yatağıyla sürer."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parent / "ambiyans"


def _yukle(yol: Path, sr: int) -> np.ndarray:
    import soundfile as sf
    x, s = sf.read(str(yol), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if s != sr:
        from scipy.signal import resample_poly
        g = math.gcd(s, sr)
        x = resample_poly(x, sr // g, s // g).astype(np.float32)
    if len(x) < sr or not np.isfinite(x).all() or float(np.abs(x).max()) <= 0:
        raise ValueError(f"ambiyans kullanılamaz: {Path(yol).name}")
    return x


def _doldur(x: np.ndarray, n: int, sr: int) -> np.ndarray:
    """Döngüyle n örneğe uzatma (dosyanın kendisi kusursuz döngüdür; ek olarak 50 ms eşit güçlü bağlantı)."""
    if len(x) >= n:
        return x[:n].copy()
    cf = min(int(0.05 * sr), len(x) // 4)
    r = np.linspace(0, np.pi / 2, cf, dtype=np.float32)
    y = x.copy()
    while len(y) < n:
        y = np.concatenate([y[:-cf], y[-cf:] * np.cos(r) + x[:cf] * np.sin(r), x[cf:]])
    return y[:n]


def konusma_zarfi(anlatim: np.ndarray, sr: int, atak_ms: float, birakma_ms: float, esik: float = 0.02) -> np.ndarray:
    """0–1 anlatım zarfı: 10 ms bloklarda etkinlik, asimetrik tek kutuplu (hızlı atak, yavaş bırakma) yumuşatma."""
    adim = max(1, sr // 100)
    m = len(anlatim) // adim + 1
    p = np.zeros(m * adim, np.float32)
    p[:len(anlatim)] = np.abs(anlatim)
    akt = (p.reshape(m, adim).max(axis=1) > esik).astype(np.float64)
    a = 1 - math.exp(-10.0 / max(atak_ms, 1.0))
    b = 1 - math.exp(-10.0 / max(birakma_ms, 1.0))
    z = np.zeros(m)
    v = 0.0
    for i, h in enumerate(akt):
        v += (a if h > v else b) * (h - v)
        z[i] = v
    return np.interp(np.arange(len(anlatim)) / adim, np.arange(m), z).astype(np.float32)


def _bant(x: np.ndarray, sr: int, f: tuple[float, float]) -> np.ndarray:
    from scipy.signal import butter, sosfiltfilt
    return sosfiltfilt(butter(2, [f[0], f[1]], btype="bandpass", fs=sr, output="sos"), x).astype(np.float32)


def katman(plan: dict, senaryo: dict, anlatim: np.ndarray, sr: int, ayar: dict,
           klasor: Path | None = None) -> tuple[np.ndarray | None, dict]:
    """(ambiyans izi n örnek ya da None, rapor). ayar: atmosfer 'ambiyans' bölümü (format bazlı)."""
    from motor.studyo import gorsel_efekt
    klasor = Path(klasor or KOK)
    n = len(anlatim)
    dosyalar = ayar.get("sahne_dosyasi") or {}
    cekimler = plan.get("cekimler") or []
    yukl: dict[str, np.ndarray] = {}
    plan_ = []
    t = 0.0
    for c in cekimler:
        try:
            tur = gorsel_efekt.sahne_turu(c, senaryo)
        except Exception:   # noqa: BLE001
            tur = "anlatim"
        if tur == "final":
            tur = gorsel_efekt.final_turu(senaryo, c)
        ad = dosyalar.get(tur) or dosyalar.get("varsayilan")
        plan_.append((t, t + float(c.get("sure_sn") or 0), ad, tur))
        t += float(c.get("sure_sn") or 0)
    hata = []
    for _, _, ad, _ in plan_:
        if ad and ad not in yukl:
            try:
                yukl[ad] = _yukle(klasor / ad, sr)
            except Exception as e:   # noqa: BLE001
                hata.append(f"{ad}: {type(e).__name__}: {str(e)[:80]}")
    if not yukl:
        return None, {"durum": "yok", "hatalar": hata}
    # her dosya bütün süre boyunca aynı fazda döner (çekim değişince dosya içinde atlama olmaz) → ağırlıkla karıştırılır
    izler = {ad: _doldur(x / (np.sqrt(np.mean(x ** 2)) + 1e-9), n, sr) for ad, x in yukl.items()}
    gecis = max(1, int(float(ayar.get("gecis_sn", 0.6)) * sr))
    agirlik = {ad: np.zeros(n, np.float32) for ad in izler}
    for bas, son, ad, _ in plan_:
        if ad not in izler:
            ad = next(iter(izler))
        a, b = int(bas * sr), min(n, int(son * sr))
        agirlik[ad][a:b] = 1.0
    if plan_:
        agirlik[plan_[-1][2] if plan_[-1][2] in izler else next(iter(izler))][int(plan_[-1][1] * sr):] = 1.0
        agirlik[plan_[0][2] if plan_[0][2] in izler else next(iter(izler))][: int(plan_[0][0] * sr)] = 1.0
    cek = np.ones(gecis, np.float32) / gecis
    toplam = np.zeros(n, np.float32)
    for ad in izler:   # sınırda doğrusal geçiş, eşit güç için karekök
        agirlik[ad] = np.convolve(agirlik[ad], cek, "same")
        toplam += agirlik[ad]
    y = np.zeros(n, np.float32)
    for ad, iz in izler.items():
        y += iz * np.sqrt(np.clip(agirlik[ad] / np.maximum(toplam, 1e-6), 0, 1))
    y *= 10 ** (float(ayar.get("duzey_db", -27)) / 20)                       # RMS düzeyi (dBFS)
    zarf = konusma_zarfi(anlatim, sr, float(ayar.get("atak_ms", 120)), float(ayar.get("birakma_ms", 650)))
    f = ayar.get("orta_bant_hz") or [300, 3400]
    orta = _bant(y, sr, (float(f[0]), float(f[1])))
    k_orta = 1 - 10 ** (-float(ayar.get("orta_kisma_db", 5)) / 20)
    y = y - k_orta * zarf * orta                                             # konuşma bandı ek bastırma
    y *= 10 ** (-float(ayar.get("ducking_db", 8)) * zarf / 20)               # anlatım varken genel kısma
    konus, sus = zarf > 0.9, zarf < 0.05

    def rms_db(m):
        return round(20 * math.log10(float(np.sqrt(np.mean(y[m] ** 2))) + 1e-12), 1) if m.any() else None
    rap = {"durum": "eklendi", "cekimler": [{"bas": round(a, 2), "son": round(b, 2), "dosya": ad, "sahne": tur}
                                            for a, b, ad, tur in plan_],
           "anlatimda_rms_db": rms_db(konus), "sessizlikte_rms_db": rms_db(sus),
           "ducking_db": float(ayar.get("ducking_db", 8)), "orta_kisma_db": float(ayar.get("orta_kisma_db", 5)),
           **({"hatalar": hata} if hata else {})}
    return y.astype(np.float32), rap
