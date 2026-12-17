"""Faz-149/A: ASTRONOMİK MEVSİM VE AYDINLANMA SİMÜLATÖRÜ — Güneş'in konumu astronomik parametrelerden hesaplanır,
Dünya küresi bu ışıkla piksel piksel aydınlatılır (gece-gündüz sınırı, kutup gündüzü/gecesi, gece tarafında
gerçek kent ışıkları). Aynı tarih ve saatte farklı eksen eğiklikleri yan yana, aynı saatle akar.

Hesap (doğrulanmış; test_faz149):
  güneş boylamı λ = 2π·(gün − 79)/365,25        (dairesel yörünge; ılım noktası ≈ 20 Mart)
  sapma (deklinasyon) δ = asin(sin ε · sin λ)    → Güneş'in tepe noktası enlemi
  Güneş'in tepedeki boylamı = −15° · (UTC − 12) (zaman denklemi ±16 dk yok sayılır)
  aydınlanma = n · s  (yüzey normali · Güneş yönü); alacakaranlık şeridi 6° (sivil)
  kutup dairesi enlemi = 90° − ε; gün uzunluğu = 24·acos(−tanφ·tanδ)/π
Gece tarafındaki noktalar: Natural Earth yerleşim yerleri (gerçek veri, nüfusla ölçekli).

  {"tur": "astronomi", "model": "gun|yil|karsilastirma", "baslik": "EKSEN EĞİKLİĞİ DEĞİŞSEYDİ?",
   "tarih": "06-21", "egimler": [0, 23.44, 45, 90], "merkez": [30, 25]}
  gun: seçilen tarihte 24 saat akar (gece-gündüz sınırı döner)
  yil: aynı saatte bir yıl akar (mevsimler; kutup gecesi/gündüzü)
  karsilastirma: farklı eğiklikler yan yana, aynı tarih ve saat
"""
from __future__ import annotations

import math
from functools import lru_cache

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go
from motor.anlatim import sahneler

GERCEK_EGIM = 23.44
AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
AY_GUN = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def gun_no(tarih: str) -> int:
    """'06-21' → yılın günü (0 = 1 Ocak)."""
    try:
        ay, gun = (int(x) for x in str(tarih).split("-")[:2])
        return sum(AY_GUN[:ay - 1]) + gun - 1
    except (ValueError, IndexError):
        return 171


def tarih_yazi(g: float) -> str:
    g = int(g) % 365
    for i, n in enumerate(AY_GUN):
        if g < n:
            return f"{g + 1} {AYLAR[i]}"
        g -= n
    return ""


def gunes(gun: float, utc_saat: float, egim: float):
    """(sapma δ°, Güneş'in tepedeki boylamı°)."""
    lam = 2 * math.pi * (gun - 79) / 365.25
    dek = math.degrees(math.asin(math.sin(math.radians(egim)) * math.sin(lam)))
    lon = -15.0 * (utc_saat - 12.0)
    return dek, ((lon + 180) % 360) - 180


def gun_uzunlugu(enlem: float, dek: float) -> float:
    c = -math.tan(math.radians(enlem)) * math.tan(math.radians(dek))
    return 24.0 if c <= -1 else 0.0 if c >= 1 else 24 * math.acos(c) / math.pi


@lru_cache(maxsize=1)
def _kentler():
    from motor.anlatim import akis_motoru
    k = [s for s in akis_motoru.sehirler() if s[3] > 150_000][:2500]
    return np.array([[s[1], s[2], s[3]] for s in k], np.float32)


@lru_cache(maxsize=8)
def _izgara(R: int, l0: float, f0: float):
    """Ortografik küre: her piksel için (enlem, boylam) ve maske — merkez sabitken önbellekte."""
    D = 2 * R
    yy, xx = np.mgrid[0:D, 0:D].astype(np.float32)
    x, y = (xx - R + 0.5) / R, -(yy - R + 0.5) / R
    r2 = x * x + y * y
    zz = np.sqrt(np.clip(1 - r2, 0, 1))
    f0r, l0r = math.radians(f0), math.radians(l0)
    lat = np.arcsin(np.clip(y * math.cos(f0r) + zz * math.sin(f0r), -1, 1))
    lon = l0r + np.arctan2(x, zz * math.cos(f0r) - y * math.sin(f0r))
    return lat, lon, r2


def kure(R: int, l0: float, f0: float, dek: float, gunes_lon: float, kent=True) -> cairo.ImageSurface:
    from motor.anlatim import kure_sahnesi as ks
    d_ = ks.renk_dokusu("canli")
    TH, TW = d_.shape[:2]
    lat, lon, r2 = _izgara(R, round(l0, 1), round(f0, 1))
    fx = ((np.degrees(lon) + 180) % 360 / 360 * TW).astype(np.int32) % TW
    fy = np.clip(((90 - np.degrees(lat)) / 180 * TH).astype(np.int32), 0, TH - 1)
    renk = d_[fy, fx]
    # Güneş yönü ile yüzey normali → aydınlanma (güneş yüksekliğinin sinüsü)
    sd, sl = math.radians(dek), math.radians(gunes_lon)
    yuk = np.sin(lat) * math.sin(sd) + np.cos(lat) * math.cos(sd) * np.cos(lon - sl)
    gunduz = np.clip((yuk + 0.105) / 0.21, 0, 1)   # sin(±6°) ≈ ±0,105: sivil alacakaranlık şeridi
    isik = 0.05 + 0.95 * gunduz * (0.55 + 0.45 * np.clip(yuk, 0, 1))
    renk = renk * isik[..., None]
    # gece mavisi
    renk = renk + np.array([0.02, 0.03, 0.08]) * (1 - gunduz)[..., None]
    alfa = np.clip((1 - np.sqrt(r2)) * R * 1.2, 0, 1)
    if kent:   # gece tarafında gerçek kent ışıkları
        k = _kentler()
        kl, kf = np.radians(k[:, 0]), np.radians(k[:, 1])
        f0r, l0r = math.radians(f0), math.radians(l0)
        gor = np.sin(kf) * math.sin(f0r) + np.cos(kf) * math.cos(f0r) * np.cos(kl - l0r)
        kyuk = np.sin(kf) * math.sin(sd) + np.cos(kf) * math.cos(sd) * np.cos(kl - sl)
        sec = (gor > 0.05) & (kyuk < -0.02)
        px = R + R * np.cos(kf[sec]) * np.sin(kl[sec] - l0r)
        py = R - R * (np.sin(kf[sec]) * math.cos(f0r) - np.cos(kf[sec]) * math.sin(f0r) * np.cos(kl[sec] - l0r))
        g_ = np.clip(np.sqrt(k[sec, 2]) / 2500, 0.25, 1.0)
        ix, iy = px.astype(int), py.astype(int)
        ok = (ix >= 1) & (iy >= 1) & (ix < 2 * R - 1) & (iy < 2 * R - 1)
        for dx, dy, w in ((0, 0, 1.0), (1, 0, 0.45), (-1, 0, 0.45), (0, 1, 0.45), (0, -1, 0.45)):
            renk[iy[ok] + dy, ix[ok] + dx] += np.array([0.25, 0.55, 1.0])[None, :] * (g_[ok] * w)[:, None] * 0.9
    rgba = np.dstack([np.clip(renk[..., 2], 0, 1), np.clip(renk[..., 1], 0, 1), np.clip(renk[..., 0], 0, 1),
                      np.ones_like(alfa)]) * alfa[..., None]
    buf = (rgba * 255).astype(np.uint8)
    return cairo.ImageSurface.create_for_data(bytearray(buf.tobytes()), cairo.FORMAT_ARGB32, 2 * R, 2 * R, 8 * R)


class Astronomi(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.model = spec.get("model") if spec.get("model") in ("gun", "yil", "karsilastirma") else "karsilastirma"
        self.gun0 = gun_no(spec.get("tarih") or "06-21")
        eg = [float(e) for e in (spec.get("egimler") or [GERCEK_EGIM]) if 0 <= float(e) <= 90][:4]
        if self.model != "karsilastirma":
            eg = eg[:1] or [GERCEK_EGIM]
        self.egimler = eg or [0, GERCEK_EGIM, 45, 90]
        m = spec.get("merkez") or [30, 25]
        self.l0, self.f0 = float(m[0]), float(m[1])
        self.sesler = [(0.0, "vuus")]

    def _zaman(self, t):
        """(yılın günü, UTC saati) — modele göre akar."""
        p = min(1.0, max(0.0, (t - 0.4) / max(0.5, self.sure - 0.9)))
        if self.model == "yil":
            return self.gun0 + 365 * p, 12.0
        if self.model == "gun":
            return float(self.gun0), (6.0 + 24 * p) % 24
        return float(self.gun0), (4.0 + 16 * p) % 24

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h, (0.02, 0.02, 0.05), (0.0, 0.0, 0.01))
        go.baslik(ctx, self, t, self.s.get("baslik"))
        gun, saat = self._zaman(t)
        n = len(self.egimler)
        sut = 2 if n > 1 and self.dikey else n
        sat = math.ceil(n / sut)
        alan_w, alan_h = w * 0.94, h * ((0.48 if self.dikey else 0.70))
        hucre = min(alan_w / sut, alan_h / sat)
        R = int(hucre * (0.40 if n > 1 else 0.36))
        y0 = h * (0.17 if self.dikey else 0.16)
        l0 = self.l0 if self.model != "gun" else self.l0   # kamera sabit: gece-gündüz sınırı döner
        for i, e in enumerate(self.egimler):
            r_, c_ = divmod(i, sut)
            cx = w / 2 + (c_ - (sut - 1) / 2) * hucre
            cy = y0 + hucre * (r_ + 0.5)
            dek, slon = gunes(gun, saat, e)
            srf = kure(R, l0, self.f0, dek, slon)
            ctx.set_source_surface(srf, cx - R, cy - R)
            ctx.paint()
            # kutup daireleri (90 − ε) ve dönence (ε) — eğiklikten hesaplanır
            for enlem, renk in ((90 - e, (0.6, 0.85, 1.0)), (-(90 - e), (0.6, 0.85, 1.0)), (e, (1.0, 0.8, 0.4)),
                                (-e, (1.0, 0.8, 0.4))):
                if abs(enlem) >= 89.9 or (e == 0 and abs(enlem) < 0.1):
                    continue
                self._enlem(ctx, cx, cy, R, enlem, renk)
            # Güneş'in tepedeki noktası
            sx, sy, gor = self._iz(cx, cy, R, slon, dek)
            if gor:
                g = cairo.RadialGradient(sx, sy, 0, sx, sy, 16 * u)
                g.add_color_stop_rgba(0, 1, 0.95, 0.6, 0.95)
                g.add_color_stop_rgba(1, 1, 0.8, 0.3, 0)
                ctx.set_source(g)
                ctx.arc(sx, sy, 16 * u, 0, 2 * math.pi)
                ctx.fill()
            etiket = f"Eğiklik {e:g}°".replace(".", ",") + (" (bugün)" if abs(e - GERCEK_EGIM) < 0.01 else "")
            ys = z.yazi(etiket, int(22 * u), "kalin", (1, 1, 1) if abs(e - GERCEK_EGIM) > 0.01 else (0.5, 1, 0.6),
                        golge=int(3 * u))
            z.yuzey_ciz(ctx, ys, cx, cy - R - 18 * u, 1)
            kut = gun_uzunlugu(70.0, dek)
            ist = gun_uzunlugu(41.0, dek)
            ys = z.yazi(f"İstanbul gündüzü {ist:.1f} sa · 70°K {kut:.0f} sa".replace(".", ","), int(15 * u), "orta",
                        (0.9, 0.9, 0.95), en_genis=int(hucre * 0.95))
            z.yuzey_ciz(ctx, ys, cx, cy + R + 16 * u, 1)
        # saat ve tarih
        ys = z.yazi(f"{tarih_yazi(gun)} · {int(saat):02d}:{int(saat % 1 * 60):02d} UTC", int(34 * u), "kalin",
                    (1, 0.9, 0.6))
        z.yuzey_ciz(ctx, ys, w / 2, h * (0.135 if self.dikey else 0.13), 1)
        go.cipler(ctx, self, [("ASTRONOMİK HESAP", go.MODEL), ("KENT IŞIKLARI: GERÇEK VERİ", go.BELGE),
                              ("DAİRESEL YÖRÜNGE", go.TEMSILI)], y=h * (0.165 if self.dikey else 0.16) + hucre * sat + 30 * u)
        go.satirlar(ctx, self, ["δ = asin(sin ε · sin λ) · Güneş tepede: δ enleminde · kutup dairesi 90° − ε · "
                                "gündüz = 24·acos(−tanφ·tanδ)/π",
                                "açık mavi: kutup daireleri · sarı: dönenceler · parlak nokta: Güneş'in tam tepede "
                                "olduğu yer · zaman denklemi (±16 dk) yok sayıldı"],
                    h * (0.17 if self.dikey else 0.16) + hucre * sat + 80 * u, boy=15)

    def _iz(self, cx, cy, R, lon, lat):
        f0r, l0r = math.radians(self.f0), math.radians(self.l0)
        la, lo = math.radians(lat), math.radians(lon)
        gor = math.sin(la) * math.sin(f0r) + math.cos(la) * math.cos(f0r) * math.cos(lo - l0r)
        x = cx + R * math.cos(la) * math.sin(lo - l0r)
        y = cy - R * (math.sin(la) * math.cos(f0r) - math.cos(la) * math.sin(f0r) * math.cos(lo - l0r))
        return x, y, gor > 0

    def _enlem(self, ctx, cx, cy, R, enlem, renk):
        ctx.set_source_rgba(*renk, 0.75)
        ctx.set_line_width(1.6 * self.u)
        ctx.set_dash([5 * self.u, 4 * self.u])
        ilk = True
        for k in range(0, 361, 4):
            x, y, gor = self._iz(cx, cy, R, self.l0 - 180 + k, enlem)
            if gor:
                (ctx.move_to if ilk else ctx.line_to)(x, y)
                ilk = False
            else:
                ilk = True
        ctx.stroke()
        ctx.set_dash([])


def kaydet():
    sahneler.TURLER.setdefault("astronomi", Astronomi)


kaydet()
