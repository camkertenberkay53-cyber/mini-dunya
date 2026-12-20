"""Faz-146: EVREN ÖLÇEK MOTORU — protondan gözlemlenebilir evrene doğrulanmış büyüklük kataloğu + nesne çizerleri.

Model sayı UYDURMAZ: Ölçek Teleskobu sahnesinde {"katalog": "dunya"} yazar; değer, birim, güven ve kaynak buradan gelir.
Her değer kaynağıyla birlikte; doğası gereği bulanık olanlar (atomun sınırı, galaksi çapı) "yaklasik".
Uzunluk her zaman nesnenin ekrandaki ana ölçüsüdür: küre/hücre/galaksi → çap, insan/kule/dağ → yükseklik,
yörünge → yörünge çapı, mesafe → iki nokta arası.

Çizerler: cizer(ctx, cx, alt_y, boy, t) — nesneyi alt ortası (cx, alt_y) olacak, ana ölçüsü 'boy' piksel olacak
şekilde çizer. Küreler numpy ile bir kez doku → önbellek yüzeyi; diğerleri vektör (her karede, canlı).
"""
from __future__ import annotations

import math
from functools import lru_cache

import cairo
import numpy as np

KATALOG = {
    # kimlik: (ad, değer, birim, çizer, güven, kaynak)
    "proton": ("Proton", 1.68, "fm", "proton", "yaklasik", "CODATA 2018 yük yarıçapı 0,841 fm × 2"),
    "hidrojen_atomu": ("Hidrojen atomu", 0.106, "nm", "atom", "yaklasik",
                       "Bohr yarıçapı 0,0529 nm × 2 (CODATA); atomun keskin sınırı yoktur"),
    "dna": ("DNA sarmalı (kalınlık)", 2, "nm", "dna", "yaklasik", "B-DNA çift sarmal çapı ≈ 2 nm"),
    "virus": ("Grip virüsü", 100, "nm", "virus", "yaklasik", "İnfluenza virionu ≈ 80-120 nm"),
    "bakteri": ("E. coli bakterisi", 2, "µm", "bakteri", "yaklasik", "E. coli boyu ≈ 1-3 µm"),
    "alyuvar": ("Alyuvar", 7.5, "µm", "hucre", "yaklasik", "İnsan alyuvarı çapı ≈ 6-8 µm"),
    "kum": ("Kum tanesi", 0.5, "mm", "kum", "yaklasik", "Wentworth ölçeği: orta-iri kum 0,25-1 mm"),
    "insan": ("İnsan", 1.7, "m", "insan", "yaklasik", "Yetişkin ortalama boyu ≈ 1,6-1,8 m"),
    "eyfel": ("Eyfel Kulesi", 330, "m", "kule", "olculmus", "Société d'Exploitation de la Tour Eiffel (antenle, 2022)"),
    "burj": ("Burj Halife", 828, "m", "kule", "olculmus", "Emaar / CTBUH resmî yükseklik"),
    "everest": ("Everest", 8848.86, "m", "dag", "olculmus", "Nepal-Çin ortak ölçümü (2020)"),
    "ay": ("Ay", 3474.8, "km", "ay", "olculmus", "NASA Ay Bilgi Sayfası (ortalama çap)"),
    "mars": ("Mars", 6779, "km", "mars", "olculmus", "NASA Mars Bilgi Sayfası (ortalama çap)"),
    "dunya": ("Dünya", 12742, "km", "dunya", "olculmus", "NASA Dünya Bilgi Sayfası (ortalama çap)"),
    "jupiter": ("Jüpiter", 139822, "km", "jupiter", "olculmus", "NASA Jüpiter Bilgi Sayfası (ortalama çap)"),
    "ay_yorungesi": ("Ay'ın yörüngesi", 768800, "km", "yorunge", "yaklasik",
                     "Ortalama Dünya-Ay uzaklığı 384.400 km × 2 (NASA)"),
    "gunes": ("Güneş", 1391400, "km", "gunes", "olculmus", "IAU 2015 nominal Güneş yarıçapı 695.700 km × 2"),
    "dunya_yorungesi": ("Dünya'nın yörüngesi", 2, "au", "yorunge", "olculmus",
                        "1 AU = 149.597.870.700 m (IAU 2012) × 2"),
    "gunes_sistemi": ("Neptün'ün yörüngesi", 60.14, "au", "yorunge", "yaklasik",
                      "NASA Neptün Bilgi Sayfası: yarı büyük eksen 30,07 AU × 2"),
    "proxima": ("En yakın yıldıza uzaklık", 4.2465, "ışık yılı", "mesafe", "olculmus",
                "Proxima Centauri paralaksı (Gaia DR3) ≈ 4,25 ışık yılı"),
    "samanyolu": ("Samanyolu", 100000, "ışık yılı", "galaksi", "yaklasik",
                  "Disk çapı ≈ 100.000 ışık yılı (tahminler 87.000-200.000)"),
    "andromeda": ("Andromeda'ya uzaklık", 2.5e6, "ışık yılı", "mesafe", "yaklasik", "≈ 2,5 milyon ışık yılı (NASA)"),
    "evren": ("Gözlemlenebilir evren", 93e9, "ışık yılı", "evren", "yaklasik", "Çap ≈ 93 milyar ışık yılı (Planck kozmolojisi)"),
}


def nesne(kimlik: str) -> dict:
    ad, deger, birim, cizer, guven, kaynak = KATALOG[kimlik]
    return {"ad": ad, "deger": deger, "birim": birim, "cizim": cizer, "guven": guven, "kaynak": f"katalog: {kaynak}",
            "katalog": kimlik}


def katalog_istemi() -> str:
    return ", ".join(f"{k} ({v[0]})" for k, v in KATALOG.items())


# ------------------------------------------------------------------ küre dokuları
def _gurultu(n, olcek, tohum):
    r = np.random.default_rng(tohum)
    k = r.random((n // olcek + 3, 2 * n // olcek + 3)).astype(np.float32)
    from PIL import Image
    im = Image.fromarray((k * 255).astype(np.uint8)).resize((2 * n, n), Image.BICUBIC)
    return np.asarray(im, np.float32) / 255


def _fbm(n, tohum, katlar=((64, 0.5), (16, 0.3), (4, 0.2))):
    return sum(_gurultu(n, o, tohum + i) * a for i, (o, a) in enumerate(katlar))


@lru_cache(maxsize=8)
def _doku(tur: str) -> np.ndarray:
    """Eşdikdörtgen doku (H, 2H, 3) float."""
    if tur == "dunya":
        from motor.anlatim import kure_sahnesi as ks
        return ks.renk_dokusu("canli")
    H = 256
    lat = np.linspace(90, -90, H)[:, None] * np.ones((1, 2 * H))
    n = _fbm(H, {"ay": 10, "mars": 20, "jupiter": 30}.get(tur, 0))
    if tur == "ay":
        c = (0.55 + 0.35 * n)[..., None] * np.array([1, 1, 1.02])
        r = np.random.default_rng(3)   # kraterler + koyu "deniz"ler
        yy, xx = np.mgrid[0:H, 0:2 * H]
        for _ in range(55):
            cy, cx, rr = r.integers(0, H), r.integers(0, 2 * H), r.integers(3, 18)
            d = np.hypot(yy - cy, xx - cx) / rr
            c *= (1 - 0.18 * np.clip(1 - d, 0, 1)[..., None]) * (1 + 0.10 * np.exp(-((d - 1) * 4) ** 2)[..., None])
        maria = np.clip((_gurultu(H, 48, 7) - 0.55) * 4, 0, 1)
        c *= (1 - 0.35 * maria)[..., None]
        return np.clip(c, 0, 1)
    if tur == "mars":
        c = np.array([0.78, 0.38, 0.20]) * (0.75 + 0.45 * n)[..., None]
        koyu = np.clip((_gurultu(H, 32, 21) - 0.5) * 3, 0, 1)
        c *= (1 - 0.35 * koyu)[..., None]
        kutup = np.clip((np.abs(lat) - 76) / 6, 0, 1)
        c = c * (1 - kutup[..., None]) + np.array([0.95, 0.93, 0.92]) * kutup[..., None]
        return np.clip(c, 0, 1)
    if tur == "jupiter":
        bozulma = (n - 0.5) * 7
        bant = np.sin(np.radians(lat * 5.2 + bozulma * 3))
        acik, koyu = np.array([0.93, 0.86, 0.74]), np.array([0.70, 0.48, 0.32])
        c = acik * (0.5 + 0.5 * bant[..., None]) + koyu * (0.5 - 0.5 * bant[..., None])
        yy, xx = np.mgrid[0:H, 0:2 * H]   # Büyük Kırmızı Leke
        d = np.hypot((yy - H * 0.62) / 9, (xx - H * 1.3) / 17)
        c = c * (1 - np.clip(1.2 - d, 0, 1)[..., None]) + np.array([0.80, 0.40, 0.28]) * np.clip(1.2 - d, 0, 1)[..., None]
        return np.clip(c * (0.9 + 0.2 * _gurultu(H, 4, 33))[..., None], 0, 1)
    raise KeyError(tur)


@lru_cache(maxsize=16)
def kure_yuzeyi(tur: str, n: int = 640, boylam: float = 20.0) -> cairo.ImageSurface:
    """Işıklandırılmış küre (sol üstten ışık, terminatör, atmosfer kenarı) — bir kez hesaplanır."""
    d_ = _doku(tur)
    TH, TW = d_.shape[:2]
    R = n / 2
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    x, y = (xx - R + 0.5) / R, -(yy - R + 0.5) / R
    r2 = x * x + y * y
    zz = np.sqrt(np.clip(1 - r2, 0, 1))
    eg = math.radians(10)
    lat = np.arcsin(np.clip(y * math.cos(eg) + zz * math.sin(eg), -1, 1))
    lon = math.radians(boylam) + np.arctan2(x, zz * math.cos(eg) - y * math.sin(eg))
    fx = ((np.degrees(lon) + 180) % 360 / 360 * TW).astype(np.int32) % TW
    fy = np.clip(((90 - np.degrees(lat)) / 180 * TH).astype(np.int32), 0, TH - 1)
    renk = d_[fy, fx]
    lam = np.clip(-0.55 * x + 0.45 * y + 0.70 * zz, 0, 1)
    isik = 0.06 + 1.05 * lam ** 0.8
    renk = renk * isik[..., None]
    if tur in ("dunya", "mars"):   # atmosfer kenar parlaması
        kenar = np.clip(1 - zz, 0, 1) ** 3 * np.clip(lam + 0.25, 0, 1)
        atm = np.array([0.45, 0.70, 1.0]) if tur == "dunya" else np.array([0.95, 0.65, 0.45])
        renk = renk + atm * kenar[..., None] * (0.9 if tur == "dunya" else 0.4)
    alfa = np.clip((1 - np.sqrt(r2)) * R * 1.2, 0, 1)
    rgba = np.dstack([np.clip(renk[..., 2], 0, 1), np.clip(renk[..., 1], 0, 1), np.clip(renk[..., 0], 0, 1),
                      np.ones_like(alfa)]) * alfa[..., None]
    buf = (rgba * 255).astype(np.uint8)
    return cairo.ImageSurface.create_for_data(bytearray(buf.tobytes()), cairo.FORMAT_ARGB32, n, n, n * 4)


# ------------------------------------------------------------------ çizerler
def _yuzey_koy(ctx, s, cx, alt_y, boy, alfa=1.0):
    n = s.get_width()
    ctx.save()
    ctx.translate(cx - boy / 2, alt_y - boy)
    ctx.scale(boy / n, boy / n)
    ctx.set_source_surface(s, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_GOOD)
    ctx.paint_with_alpha(alfa)
    ctx.restore()


def _parilti(ctx, cx, cy, r, renk, alfa=0.5, kat=2.2):
    g = cairo.RadialGradient(cx, cy, r * 0.5, cx, cy, r * kat)
    g.add_color_stop_rgba(0, *renk, alfa)
    g.add_color_stop_rgba(1, *renk, 0)
    ctx.set_source(g)
    ctx.arc(cx, cy, r * kat, 0, 2 * math.pi)
    ctx.fill()


def c_kure(tur):
    def ciz(ctx, cx, alt_y, boy, t):
        if boy < 2:
            return
        if tur == "dunya":
            _parilti(ctx, cx, alt_y - boy / 2, boy / 2, (0.35, 0.6, 1.0), 0.25, 1.15)
        _yuzey_koy(ctx, kure_yuzeyi(tur, boylam=float(round(20 + t * 4))), cx, alt_y, boy)
    return ciz


def c_gunes(ctx, cx, alt_y, boy, t):
    r = boy / 2
    cy = alt_y - r
    _parilti(ctx, cx, cy, r, (1.0, 0.65, 0.2), 0.55, 1.9)
    g = cairo.RadialGradient(cx - r * 0.15, cy - r * 0.15, 0, cx, cy, r)
    g.add_color_stop_rgb(0, 1.0, 0.98, 0.85)
    g.add_color_stop_rgb(0.7, 1.0, 0.80, 0.35)
    g.add_color_stop_rgb(1.0, 0.95, 0.45, 0.12)   # kenar kararması
    ctx.set_source(g)
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.fill()
    if r > 30:   # granülasyon benekleri
        rng = np.random.default_rng(5)
        for _ in range(140):
            a, q = rng.random() * 2 * math.pi, math.sqrt(rng.random()) * 0.92
            ctx.set_source_rgba(1, 0.55, 0.15, 0.10)
            ctx.arc(cx + q * r * math.cos(a), cy + q * r * math.sin(a), r * 0.05, 0, 2 * math.pi)
            ctx.fill()


def c_atom(ctx, cx, alt_y, boy, t):
    r = boy / 2
    cy = alt_y - r
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, r)   # olasılık bulutu: keskin sınır yok
    g.add_color_stop_rgba(0, 0.45, 0.75, 1.0, 0.55)
    g.add_color_stop_rgba(0.6, 0.35, 0.55, 1.0, 0.25)
    g.add_color_stop_rgba(1, 0.30, 0.40, 1.0, 0)
    ctx.set_source(g)
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.fill()
    rng = np.random.default_rng(int(t * 30) % 1000)
    for _ in range(26):   # elektron konum "anları"
        q = abs(rng.normal(0, 0.4))
        a = rng.random() * 2 * math.pi
        ctx.set_source_rgba(0.8, 0.95, 1.0, 0.8)
        ctx.arc(cx + q * r * math.cos(a), cy + q * r * math.sin(a), max(0.8, r * 0.012), 0, 2 * math.pi)
        ctx.fill()
    ctx.set_source_rgba(1, 0.4, 0.35, 1)   # çekirdek (gerçek oranı ~1/60.000 — burada işaret)
    ctx.arc(cx, cy, max(1.5, r * 0.02), 0, 2 * math.pi)
    ctx.fill()


def c_proton(ctx, cx, alt_y, boy, t):
    r = boy / 2
    cy = alt_y - r
    _parilti(ctx, cx, cy, r, (1, 0.5, 0.4), 0.35, 1.4)
    for i, renk in enumerate(((1, 0.3, 0.3), (0.3, 0.9, 0.4), (0.35, 0.5, 1))):   # 3 kuark (renk yükü)
        a = t * 1.5 + i * 2 * math.pi / 3
        x, y = cx + r * 0.38 * math.cos(a), cy + r * 0.38 * math.sin(a)
        _parilti(ctx, x, y, r * 0.18, renk, 0.9, 1.3)
    ctx.set_source_rgba(1, 0.8, 0.7, 0.35)
    ctx.set_line_width(max(1, r * 0.03))
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.stroke()


def c_dna(ctx, cx, alt_y, boy, t):
    # boy = sarmal kalınlığı; ekranda yukarı doğru birkaç tur
    w = boy
    yuk = boy * 3.4
    for k, renk in ((0, (0.35, 0.75, 1.0)), (math.pi, (1.0, 0.45, 0.55))):
        ctx.set_source_rgba(*renk, 0.95)
        ctx.set_line_width(max(1, w * 0.12))
        for j in range(61):
            yy = alt_y - yuk * j / 60
            xx = cx + w / 2 * math.sin(j / 60 * 2 * math.pi * 1.7 + k + t * 2)
            (ctx.move_to if j == 0 else ctx.line_to)(xx, yy)
        ctx.stroke()
    ctx.set_line_width(max(0.6, w * 0.05))
    for j in range(0, 61, 4):
        yy = alt_y - yuk * j / 60
        a = j / 60 * 2 * math.pi * 1.7 + t * 2
        ctx.set_source_rgba(0.9, 0.9, 0.7, 0.6)
        ctx.move_to(cx + w / 2 * math.sin(a), yy)
        ctx.line_to(cx + w / 2 * math.sin(a + math.pi), yy)
        ctx.stroke()


def c_virus(ctx, cx, alt_y, boy, t):
    r = boy / 2 * 0.8
    cy = alt_y - boy / 2
    ctx.set_line_width(max(1, r * 0.06))
    for k in range(18):   # yüzey proteinleri
        a = k * 2 * math.pi / 18 + t * 0.3
        ctx.set_source_rgba(0.95, 0.55, 0.35, 0.95)
        ctx.move_to(cx + r * math.cos(a), cy + r * math.sin(a))
        ctx.line_to(cx + r * 1.22 * math.cos(a), cy + r * 1.22 * math.sin(a))
        ctx.stroke()
        ctx.arc(cx + r * 1.25 * math.cos(a), cy + r * 1.25 * math.sin(a), r * 0.07, 0, 2 * math.pi)
        ctx.fill()
    g = cairo.RadialGradient(cx - r * 0.3, cy - r * 0.3, 0, cx, cy, r)
    g.add_color_stop_rgb(0, 0.75, 0.90, 0.60)
    g.add_color_stop_rgb(1, 0.25, 0.50, 0.30)
    ctx.set_source(g)
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.fill()


def c_bakteri(ctx, cx, alt_y, boy, t):
    # boy = uzunluk; yatay kapsül (çizimde uzunluk dikey değil yatay — ekran yüksekliği boy*0.45)
    L, D = boy, boy * 0.42
    y = alt_y - D / 2
    ctx.save()
    ctx.set_line_width(max(0.8, D * 0.04))
    for k in range(6):   # kamçılar
        a = math.pi * (0.75 + k * 0.1)
        ctx.set_source_rgba(0.7, 0.85, 0.6, 0.6)
        ctx.move_to(cx - L / 2 + D / 2, y)
        for j in range(1, 20):
            q = j / 19
            ctx.line_to(cx - L / 2 - q * L * 0.5, y + math.sin(q * 9 + t * 6 + k) * D * 0.15 + (k - 2.5) * D * 0.12 * q)
        ctx.stroke()
    ctx.new_sub_path()
    ctx.arc(cx - L / 2 + D / 2, y, D / 2, math.pi / 2, 3 * math.pi / 2)
    ctx.arc(cx + L / 2 - D / 2, y, D / 2, -math.pi / 2, math.pi / 2)
    ctx.close_path()
    g = cairo.LinearGradient(0, y - D / 2, 0, y + D / 2)
    g.add_color_stop_rgb(0, 0.70, 0.90, 0.45)
    g.add_color_stop_rgb(1, 0.30, 0.55, 0.25)
    ctx.set_source(g)
    ctx.fill()
    ctx.restore()


def c_hucre(ctx, cx, alt_y, boy, t):
    # alyuvar: hafif eğik çift içbükey disk
    r = boy / 2
    cy = alt_y - r * 0.55
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(1, 0.55)
    g = cairo.RadialGradient(0, 0, r * 0.1, 0, 0, r)
    g.add_color_stop_rgb(0, 0.55, 0.05, 0.08)
    g.add_color_stop_rgb(0.45, 0.70, 0.08, 0.10)
    g.add_color_stop_rgb(0.85, 0.92, 0.22, 0.20)
    g.add_color_stop_rgb(1, 0.70, 0.08, 0.10)
    ctx.set_source(g)
    ctx.arc(0, 0, r, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


def c_kum(ctx, cx, alt_y, boy, t):
    r = boy / 2
    cy = alt_y - r
    rng = np.random.default_rng(9)
    ctx.new_path()
    for k in range(14):
        a = k * 2 * math.pi / 14
        q = r * (0.82 + 0.18 * rng.random())
        (ctx.move_to if k == 0 else ctx.line_to)(cx + q * math.cos(a), cy + q * math.sin(a))
    ctx.close_path()
    g = cairo.RadialGradient(cx - r * 0.35, cy - r * 0.35, 0, cx, cy, r * 1.1)
    g.add_color_stop_rgb(0, 0.98, 0.90, 0.70)
    g.add_color_stop_rgb(1, 0.70, 0.55, 0.32)
    ctx.set_source(g)
    ctx.fill()


def c_insan(ctx, cx, alt_y, boy, t):
    h = boy
    ctx.set_source_rgba(0.92, 0.94, 1.0, 0.95)
    ctx.arc(cx, alt_y - h * 0.93, h * 0.065, 0, 2 * math.pi)   # baş
    ctx.fill()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_width(h * 0.10)
    ctx.move_to(cx, alt_y - h * 0.82)
    ctx.line_to(cx, alt_y - h * 0.48)
    ctx.stroke()
    ctx.set_line_width(h * 0.065)
    for dx in (-1, 1):
        ctx.move_to(cx, alt_y - h * 0.50)
        ctx.line_to(cx + dx * h * 0.07, alt_y)
        ctx.stroke()
        ctx.move_to(cx, alt_y - h * 0.79)
        ctx.line_to(cx + dx * h * 0.13, alt_y - h * 0.52)
        ctx.stroke()


def c_kule(ctx, cx, alt_y, boy, t):
    h, w = boy, boy * 0.30
    ctx.new_path()
    ctx.move_to(cx - w / 2, alt_y)
    ctx.curve_to(cx - w * 0.2, alt_y - h * 0.4, cx - w * 0.05, alt_y - h * 0.75, cx - w * 0.01, alt_y - h)
    ctx.line_to(cx + w * 0.01, alt_y - h)
    ctx.curve_to(cx + w * 0.05, alt_y - h * 0.75, cx + w * 0.2, alt_y - h * 0.4, cx + w / 2, alt_y)
    ctx.close_path()
    g = cairo.LinearGradient(cx - w / 2, 0, cx + w / 2, 0)
    g.add_color_stop_rgb(0, 0.75, 0.80, 0.92)
    g.add_color_stop_rgb(1, 0.40, 0.45, 0.60)
    ctx.set_source(g)
    ctx.fill()
    ctx.set_source_rgba(1, 0.4, 0.3, 0.9)
    ctx.arc(cx, alt_y - h, max(1.5, h * 0.006), 0, 2 * math.pi)
    ctx.fill()


def c_dag(ctx, cx, alt_y, boy, t):
    h, w = boy, boy * 2.6
    rng = np.random.default_rng(4)
    pts = [(cx - w / 2, alt_y)]
    for k in range(1, 12):
        q = k / 12
        tepe = 1 - abs(q - 0.5) * 2
        pts.append((cx - w / 2 + w * q, alt_y - h * tepe ** 1.15 * (0.86 + 0.14 * rng.random())))
    pts[6] = (cx, alt_y - h)
    pts.append((cx + w / 2, alt_y))
    ctx.new_path()
    for i, (x, y) in enumerate(pts):
        (ctx.move_to if i == 0 else ctx.line_to)(x, y)
    ctx.close_path()
    g = cairo.LinearGradient(0, alt_y - h, 0, alt_y)
    g.add_color_stop_rgb(0, 0.95, 0.97, 1.0)
    g.add_color_stop_rgb(0.28, 0.70, 0.72, 0.78)
    g.add_color_stop_rgb(1, 0.30, 0.32, 0.38)
    ctx.set_source(g)
    ctx.fill()


def c_yorunge(ctx, cx, alt_y, boy, t):
    r = boy / 2
    cy = alt_y - r
    ctx.set_source_rgba(0.6, 0.8, 1.0, 0.6)
    ctx.set_line_width(2)
    ctx.set_dash([8, 6])
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.stroke()
    ctx.set_dash([])
    a = t * 0.5
    ctx.set_source_rgba(0.8, 0.9, 1, 1)
    ctx.arc(cx + r * math.cos(a), cy + r * math.sin(a), 4, 0, 2 * math.pi)
    ctx.fill()
    _parilti(ctx, cx, cy, 4, (1, 0.85, 0.5), 0.9, 2.0)


def c_mesafe(ctx, cx, alt_y, boy, t):
    x0, x1, y = cx - boy / 2, cx + boy / 2, alt_y - 10
    ctx.set_source_rgba(0.8, 0.9, 1, 0.7)
    ctx.set_line_width(2)
    ctx.set_dash([10, 7])
    ctx.move_to(x0, y)
    ctx.line_to(x1, y)
    ctx.stroke()
    ctx.set_dash([])
    for x, renk in ((x0, (1, 0.85, 0.5)), (x1, (1, 0.6, 0.5))):
        _parilti(ctx, x, y, 4, renk, 0.95, 2.4)


def c_galaksi(ctx, cx, alt_y, boy, t):
    r = boy / 2
    cy = alt_y - r
    _parilti(ctx, cx, cy, r * 0.10, (1, 0.9, 0.7), 0.85, 1.8)
    rng = np.random.default_rng(11)
    n = 1600
    q = rng.random(n) ** 0.7
    kol = rng.integers(0, 2, n)
    a = q * 4.2 + kol * math.pi + rng.normal(0, 0.28, n) + t * 0.05
    xs, ys = cx + r * q * np.cos(a), cy + r * q * np.sin(a) * 0.62
    for x, y, qq in zip(xs, ys, q):
        ctx.set_source_rgba(0.75 + 0.25 * (1 - qq), 0.80, 1.0, 0.55)
        ctx.arc(x, y, max(0.5, r * 0.004), 0, 2 * math.pi)
        ctx.fill()


def c_evren(ctx, cx, alt_y, boy, t):
    r = boy / 2
    cy = alt_y - r
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, r)
    g.add_color_stop_rgba(0, 0.25, 0.15, 0.40, 0.5)
    g.add_color_stop_rgba(0.95, 0.10, 0.08, 0.25, 0.4)
    g.add_color_stop_rgba(1, 0.9, 0.5, 0.3, 0.0)
    ctx.set_source(g)
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.fill()
    rng = np.random.default_rng(13)   # kozmik ağ: düğümler + filamanlar
    dug = [(cx + r * 0.9 * math.sqrt(rng.random()) * math.cos(a), cy + r * 0.9 * math.sqrt(rng.random()) * math.sin(a))
           for a in rng.random(70) * 2 * math.pi]
    ctx.set_line_width(max(0.6, r * 0.004))
    for i, (x, y) in enumerate(dug):
        for j in range(i + 1, len(dug)):
            x2, y2 = dug[j]
            if math.hypot(x2 - x, y2 - y) < r * 0.28:
                ctx.set_source_rgba(0.75, 0.55, 1.0, 0.30)
                ctx.move_to(x, y)
                ctx.line_to(x2, y2)
                ctx.stroke()
    for x, y in dug:
        _parilti(ctx, x, y, max(1, r * 0.01), (0.9, 0.7, 1.0), 0.8, 2.0)
    ctx.set_source_rgba(1, 0.65, 0.4, 0.5)   # kozmik mikrodalga arka plan sınırı
    ctx.set_line_width(max(1, r * 0.01))
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.stroke()


CIZERLER = {"proton": c_proton, "atom": c_atom, "dna": c_dna, "virus": c_virus, "bakteri": c_bakteri,
            "hucre": c_hucre, "kum": c_kum, "insan": c_insan, "kule": c_kule, "dag": c_dag, "ay": c_kure("ay"),
            "mars": c_kure("mars"), "dunya": c_kure("dunya"), "jupiter": c_kure("jupiter"), "gunes": c_gunes,
            "yorunge": c_yorunge, "mesafe": c_mesafe, "galaksi": c_galaksi, "evren": c_evren}
DIKEY_YER = {"insan": 1.0, "kule": 1.0, "dag": 1.0, "dna": 3.4, "bakteri": 0.42, "hucre": 0.55, "mesafe": 0.05}
