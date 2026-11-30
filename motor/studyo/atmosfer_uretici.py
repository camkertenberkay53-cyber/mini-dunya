"""Faz-75 — telifsiz atmosfer varlıkları KODLA üretilir (ağ/API yok; belirlenimci, tohumlu).

Ortamda CC0 kaynak sitelerine erişim yok (yalnız paket depoları/GitHub); bu yüzden:
  overlays/kivilcim_01.mp4    ateş kıvılcımı: yükselen, titreşen, soğuyan parçacıklar (siyah zemin, 1920x1080, 6 sn,
                              kusursuz döngü: parçacık yaşları döngü süresine göre periyodik)
  overlays/isik_sizma_01.mp4  sıcak ışık sızması (geçiş): üst kenardan süzülen yumuşak ışık, 1,6 sn; ilk/son kare tam siyah
  ambiyans/ambiyans_ruzgar_bozkir.wav, ambiyans_savas_ugultu.wav, ambiyans_derin_gerilim.wav
                              48 kHz stereo, 24 sn döngü. Basit beyaz gürültü / sabit sinüs DEĞİL: çok katmanlı filtrelenmiş
                              gürültü, yavaş genlik ve frekans modülasyonu, sağ/sol ayrışması; uçlar eşit güçlü çapraz
                              geçişle birleştirilir (döngü noktasında tık/atlama yok).
Siyah zemin: parçacık/ışık dışındaki her piksel tam 0 (yumuşak kuyruklar eşikle sıfıra çekilir) → screen blend'de gri
perde oluşmaz (gorsel_efekt.screen_taban_olc bunu FFmpeg ile doğrular)."""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

KOK = Path(__file__).resolve().parent
SR = 48000


# ------------------------------------------------------------------ video yardımcıları

def _kodla(kareler, yol: Path, W: int, H: int, fps: int, crf: int = 20) -> Path:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".yapim.mp4")
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
                          "-pix_fmt", "yuv420p", "-color_range", "tv", "-movflags", "+faststart", "-an", str(gecici)],
                         stdin=subprocess.PIPE)
    for k in kareler:
        p.stdin.write(np.ascontiguousarray(k).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        gecici.unlink(missing_ok=True)
        raise RuntimeError(f"kodlama başarısız: {yol.name}")
    gecici.replace(yol)
    return yol


def _taban_sifirla(img: np.ndarray, esik: float = 3.0) -> np.ndarray:
    """Yumuşak kuyrukları eşiğin altında tam siyaha çeker (0–255 kayan nokta)."""
    return np.clip((img - esik) * (255.0 / (255.0 - esik)), 0, 255)


def kivilcim_kareleri(W: int = 1920, H: int = 1080, fps: int = 30, sure: float = 6.0, adet: int = 420, tohum: int = 75):
    import cv2
    g = np.random.default_rng(tohum)
    T = sure
    dogum = g.uniform(0, T, adet)
    omur = g.uniform(1.2, 3.0, adet)
    x0 = g.uniform(-0.05, 1.05, adet) * W
    y0 = g.uniform(0.80, 1.10, adet) * H
    vy = -g.uniform(110, 360, adet) * H / 1080
    vx = g.uniform(-45, 45, adet) * W / 1920
    tf, tg, tfaz = g.uniform(0.3, 1.1, adet), g.uniform(10, 45, adet) * W / 1920, g.uniform(0, 2 * np.pi, adet)
    yaricap = g.uniform(1.8, 4.2, adet) * H / 1080
    titf, titfaz = g.uniform(4, 11, adet), g.uniform(0, 2 * np.pi, adet)
    n = int(round(T * fps))
    kucuk = (W // 4, H // 4)

    def konum(j, yas):
        return (x0[j] + vx[j] * yas + tg[j] * np.sin(2 * np.pi * tf[j] * yas + tfaz[j]), y0[j] + vy[j] * yas)

    for i in range(n):
        t = i / fps
        tuval = np.zeros((H, W, 3), np.float32)
        yas = np.mod(t - dogum, T)
        canli = yas < omur
        for j in np.flatnonzero(canli):
            a = yas[j]
            u = a / omur[j]
            zarf = min(1.0, a / 0.15) * (1.0 if u < 0.6 else max(0.0, (1 - u) / 0.4))
            parlak = zarf * (0.6 + 0.4 * np.sin(2 * np.pi * titf[j] * a + titfaz[j]))
            if parlak <= 0.02:
                continue
            sicak = 1.0 - 0.6 * u   # yaşlandıkça soğur: sarı-beyaz → turuncu → koyu kırmızı
            renk = np.array([255, 92 + 104 * sicak, 18 + 92 * sicak ** 3], np.float32) * parlak
            (x, y), (xp, yp) = konum(j, a), konum(j, max(0.0, a - 2.5 / fps))   # hareket bulanıklığı izi
            cv2.line(tuval, (int(xp), int(yp)), (int(x), int(y)), tuple(float(c) * 0.55 for c in renk),
                     max(1, int(yaricap[j])), cv2.LINE_AA)
            cv2.circle(tuval, (int(x), int(y)), max(1, int(yaricap[j])), tuple(float(c) for c in renk), -1, cv2.LINE_AA)
        hale = cv2.resize(cv2.GaussianBlur(cv2.resize(tuval, kucuk, interpolation=cv2.INTER_AREA), (0, 0), 2.2),
                          (W, H), interpolation=cv2.INTER_LINEAR)
        yield _taban_sifirla(np.minimum(tuval * 1.15 + 2.4 * hale, 255)).astype(np.uint8)


def isik_sizma_kareleri(W: int = 1920, H: int = 1080, fps: int = 30, sure: float = 1.6, tohum: int = 76):
    g = np.random.default_rng(tohum)
    n = int(round(sure * fps))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sx, sy = W * 0.12, H * 0.15
    renk_ic = np.array([255, 214, 150], np.float32)
    renk_dis = np.array([255, 132, 48], np.float32)
    egim = g.uniform(-0.15, 0.15)
    for i in range(n):
        u = i / max(1, n - 1)
        zarf = np.sin(np.pi * u) ** 2                       # ilk ve son kare tam 0
        cx = W * (0.30 + 0.40 * u)                          # üst kenar boyunca soldan sağa süzülür (dikey kırpımda da görünür)
        cy = H * (0.06 + egim * (u - 0.5))
        d2 = ((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2
        gk = np.exp(-d2)                                    # çekirdek
        ge = np.exp(-d2 / 2.2)                              # hale (sıcak turuncu)
        img = (gk[..., None] * renk_ic + 0.5 * ge[..., None] * renk_dis) * zarf
        yield _taban_sifirla(np.minimum(img, 255), 10.0).astype(np.uint8)


def kivilcim_uret(yol: Path | None = None, **k) -> Path:
    W, H, fps = k.get("W", 1920), k.get("H", 1080), k.get("fps", 30)
    return _kodla(kivilcim_kareleri(**k), yol or KOK / "overlays" / "kivilcim_01.mp4", W, H, fps)


def isik_sizma_uret(yol: Path | None = None, **k) -> Path:
    W, H, fps = k.get("W", 1920), k.get("H", 1080), k.get("fps", 30)
    return _kodla(isik_sizma_kareleri(**k), yol or KOK / "overlays" / "isik_sizma_01.mp4", W, H, fps)


# ------------------------------------------------------------------ ambiyans sentezi

def _filtre(x: np.ndarray, tur: str, f, sr: int = SR, derece: int = 4) -> np.ndarray:
    from scipy.signal import butter, sosfiltfilt
    return sosfiltfilt(butter(derece, f, btype=tur, fs=sr, output="sos"), x, axis=0)


def _yavas(g, n: int, sr: int, hiz_hz: tuple[float, float], derin: float) -> np.ndarray:
    """Yavaş, düzgün rastgele modülasyon eğrisi (1 ± derin), birkaç sinüsün toplamı (periyodik değil)."""
    t = np.arange(n) / sr
    m = np.zeros(n)
    for _ in range(4):
        m += np.sin(2 * np.pi * g.uniform(*hiz_hz) * t + g.uniform(0, 2 * np.pi))
    return 1 + derin * m / 4


def _gezen_bant(g, x: np.ndarray, sr: int, merkez: tuple[float, float], hiz: float, genislik: float = 0.35) -> np.ndarray:
    """Merkez frekansı yavaşça gezinen bant geçiren (frekans modülasyonu): 6 sabit bandın ağırlıkları zamanla kayar."""
    n = len(x)
    fs = np.geomspace(merkez[0], merkez[1], 6)
    konum = (np.sin(2 * np.pi * hiz * np.arange(n) / sr + g.uniform(0, 6.28)) + 1) / 2 * (len(fs) - 1)
    out = np.zeros_like(x)
    for i, f in enumerate(fs):
        w = np.clip(1 - np.abs(konum - i), 0, 1)
        out += _filtre(x, "bandpass", [f * (1 - genislik), f * (1 + genislik)], sr, 2) * w[:, None]
    return out


def _dongu(x: np.ndarray, sr: int, uzunluk_sn: float, gecis_sn: float) -> np.ndarray:
    """x (uzunluk + geçiş) → uzunluk; sonu başına eşit güçlü çapraz geçişle bağlanır: y[N-1] → y[0] kesintisiz."""
    N, X = int(uzunluk_sn * sr), int(gecis_sn * sr)
    y = x[:N].copy()
    r = np.linspace(0, np.pi / 2, X)[:, None]
    y[:X] = x[:X] * np.sin(r) + x[N:N + X] * np.cos(r)
    return y


def ambiyans_sentez(tur: str, sure: float = 24.0, sr: int = SR, tohum: int = 750) -> np.ndarray:
    g = np.random.default_rng(tohum + {"ruzgar_bozkir": 1, "savas_ugultu": 2, "derin_gerilim": 3}[tur])
    X = 3.0
    n = int((sure + X) * sr)
    t = (np.arange(n) / sr)[:, None]

    def gurultu(kanal=2):
        return g.standard_normal((n, kanal))
    if tur == "ruzgar_bozkir":       # alçak uğultu + gezen ıslık bandı + seyrek hışırtı, rüzgâr esintileri
        esinti = _yavas(g, n, sr, (0.04, 0.16), 0.75)[:, None]
        govde = _filtre(gurultu(), "bandpass", [70, 420], sr) * 1.0
        islik = _gezen_bant(g, gurultu(), sr, (550, 1500), 0.05, 0.12) * 0.45
        hisirti = _filtre(gurultu(), "bandpass", [2500, 7000], sr) * 0.05 * _yavas(g, n, sr, (0.1, 0.4), 0.9)[:, None]
        y = govde * esinti + islik * np.clip(esinti - 0.6, 0, None) * 1.6 + hisirti
    elif tur == "savas_ugultu":      # uzak savaş: derin gürleme + kalabalık mırıltısı bandı + seyrek uzak darbeler
        gurleme = _filtre(gurultu(), "lowpass", 140, sr) * _yavas(g, n, sr, (0.03, 0.12), 0.5)[:, None] * 1.6
        mirilti = _gezen_bant(g, gurultu(), sr, (220, 900), 0.07, 0.25) * 0.35 * _yavas(g, n, sr, (0.15, 0.6), 0.6)[:, None]
        darbe = np.zeros((n, 2))
        for z in g.uniform(0.5, sure + X - 1, int((sure + X) * 0.7)):
            b = int(z * sr)
            L = int(sr * g.uniform(0.35, 0.8))
            e = np.exp(-np.arange(L) / (sr * g.uniform(0.08, 0.2)))[:, None]
            darbe[b:b + L] += g.standard_normal((L, 2)) * e * g.uniform(0.3, 0.9)
        darbe = _filtre(darbe, "lowpass", 220, sr)
        y = gurleme + mirilti + darbe * 1.4
    elif tur == "derin_gerilim":     # derin drone: yavaş frekans modülasyonlu, birbirinden ayrık akort sinüs kümesi + gürültü kabarması
        y = np.zeros((n, 2))
        for f0, a in ((41.2, 1.0), (61.7, 0.55), (82.4, 0.35), (98.0, 0.18)):
            for k_, ayri in enumerate((-0.35, 0.4)):
                sapma = 1.2 * np.sin(2 * np.pi * g.uniform(0.02, 0.06) * t[:, 0] + g.uniform(0, 6.28))   # ±1,2 Hz FM
                faz = 2 * np.pi * np.cumsum(f0 + ayri + sapma) / sr
                y[:, k_] += a * np.sin(faz)
        y *= _yavas(g, n, sr, (0.02, 0.08), 0.35)[:, None]
        kabar = _filtre(gurultu(), "bandpass", [38, 240], sr) * 1.0 * _yavas(g, n, sr, (0.03, 0.09), 0.85)[:, None]
        y = y * 0.22 + kabar
    else:
        raise ValueError(tur)
    y = _dongu(y, sr, sure, X)
    y = y - y.mean(axis=0)
    return (y / (np.abs(y).max() + 1e-9) * 10 ** (-6 / 20)).astype(np.float32)   # tepe −6 dBFS


AMBIYANSLAR = ("ruzgar_bozkir", "savas_ugultu", "derin_gerilim")


def ambiyans_uret(klasor: Path | None = None, sure: float = 24.0) -> list[Path]:
    import soundfile as sf
    klasor = Path(klasor or KOK / "ambiyans")
    klasor.mkdir(parents=True, exist_ok=True)
    out = []
    for tur in AMBIYANSLAR:
        p = klasor / f"ambiyans_{tur}.wav"
        sf.write(p, ambiyans_sentez(tur, sure), SR, subtype="PCM_16")
        out.append(p)
    return out


if __name__ == "__main__":
    print(kivilcim_uret(), isik_sizma_uret(), *ambiyans_uret(), sep="\n")
