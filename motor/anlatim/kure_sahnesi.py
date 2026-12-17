"""Faz-140: 'kure' sahnesi — illüstrasyon tarzı, dönen 3B dünya (Bilgi Topu). Tamamen kodla (ücretsiz):

  - Kara, enlem ve iklime göre renk geçişli (tropik yeşil → çöl sarı-turuncu → ılıman yeşil → kutup beyazı) +
    yumuşak gürültü; kıyı koyu çizgili. Okyanus camgöbeği→lacivert, enlem/boylam ızgarası, atmosfer halesi,
    gece-gündüz yumuşak gölgesi. Kamera merkezden merkez_son'a yumuşakça döner.
  - "ulkeler": vurgulanan ülkeler renkle dolar, kenarı parlar, adı etiketlenir.
  - "akis": "ruzgar" | "akinti" — küre yüzeyinde akan renkli çizgiler (girdaplı akış alanı).
  - "panel": cam panellerde 1-2 değer (ör. {"baslik": "ORT. SICAKLIK", "deger": "+1,2 °C"}).

  {"tur": "kure", "merkez": [35, 39], "merkez_son": [10, 20], "ulkeler": [{"iso": "TR", "renk": "#e74c3c"}],
   "akis": "ruzgar", "baslik": "DÜNYANIN RÜZGÂRLARI", "panel": [{"baslik": "EN HIZLI", "deger": "408 km/sa"}]}

Kare başına ters ortografik izdüşüm numpy ile (yarı çözünürlükte, sonra büyütülür).
"""
from __future__ import annotations

import math
from functools import lru_cache

import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from motor.anlatim import cizim as z
from motor.anlatim import sahneler

TW, TH = 2048, 1024   # eşdikdörtgen doku


def _xy(lon, lat):
    return (np.asarray(lon) + 180) / 360 * TW, (90 - np.asarray(lat)) / 180 * TH


def _poligonlar(geo):
    gs = getattr(geo, "geoms", [geo])
    for g in gs:
        if g.geom_type == "Polygon":
            yield g


@lru_cache(maxsize=1)
def kara_orani() -> np.ndarray:
    """(TH, TW) float 0..1 — kenarları yumuşatılmış kara oranı (2x çizilip küçültülür)."""
    from shapely.geometry import shape
    from motor.anlatim import cografya as cg
    im = Image.new("L", (TW * 2, TH * 2), 0)
    d = ImageDraw.Draw(im)
    for f in cg.ne("ne_50m_land")["features"]:
        for p in _poligonlar(shape(f["geometry"])):
            x, y = _xy(*np.array(p.exterior.coords).T)
            d.polygon(list(zip(x * 2, y * 2)), fill=255)
            for ic in p.interiors:
                x, y = _xy(*np.array(ic.coords).T)
                d.polygon(list(zip(x * 2, y * 2)), fill=0)
    return np.asarray(im.resize((TW, TH), Image.BOX), np.float32) / 255


def kara_maskesi() -> np.ndarray:
    return kara_orani() > 0.5


def _gurultu(tohum, olcek):
    r = np.random.default_rng(tohum)
    k = r.random((TH // olcek + 2, TW // olcek + 2)).astype(np.float32)
    im = Image.fromarray((k * 255).astype(np.uint8)).resize((TW, TH), Image.BICUBIC)
    return np.asarray(im, np.float32) / 255


@lru_cache(maxsize=4)
def renk_dokusu(stil: str = "canli") -> np.ndarray:
    """(TH, TW, 3) float — kara: iklim kuşağı renkleri; deniz: derinlik tonları. Kıyı çizgisi koyu."""
    kara = kara_maskesi()
    lat = np.linspace(90, -90, TH)[:, None] * np.ones((1, TW))
    a = np.abs(lat)
    n = 0.6 * _gurultu(1, 64) + 0.4 * _gurultu(2, 16)
    # iklim kuşakları (enlem + gürültü): tropik yeşil, kurak sarı-turuncu, ılıman yeşil, tundra, kutup
    kuru = np.clip(1 - np.abs(a - 24 + (n - 0.5) * 16) / 11, 0, 1)
    kutup = np.clip((a - 62 + (n - 0.5) * 10) / 10, 0, 1)
    tropik = np.clip(1 - a / 16, 0, 1)
    yesil = np.array([0.36, 0.72, 0.30]) if stil != "altin" else np.array([0.55, 0.68, 0.28])
    koyu_yesil = np.array([0.16, 0.55, 0.30])
    sari = np.array([0.98, 0.82, 0.30])
    turuncu = np.array([0.97, 0.55, 0.20])
    beyaz = np.array([0.94, 0.97, 1.0])
    c = yesil * (1 - tropik[..., None]) + koyu_yesil * tropik[..., None]
    col_kuru = sari * (1 - n[..., None]) + turuncu * n[..., None]
    c = c * (1 - kuru[..., None]) + col_kuru * kuru[..., None]
    c = c * (1 - kutup[..., None]) + beyaz * kutup[..., None]
    c *= (0.88 + 0.24 * _gurultu(3, 8))[..., None]
    # deniz: kıyıya yakın açık camgöbeği, açıkta lacivert
    uzak = np.asarray(Image.fromarray((kara * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(14)),
                      np.float32) / 255
    sig = np.array([0.30, 0.80, 0.85]) if stil != "gece" else np.array([0.20, 0.50, 0.75])
    derin = np.array([0.04, 0.26, 0.52]) if stil != "gece" else np.array([0.02, 0.10, 0.28])
    deniz = derin * (1 - uzak[..., None]) + sig * uzak[..., None]
    ko = kara_orani()[..., None]
    out = c * ko + deniz * (1 - ko)
    # kıyı çizgisi
    kenar = np.clip(1 - np.abs(kara_orani() - 0.5) * 2, 0, 1) ** 2   # yumuşak kıyı çizgisi
    out = out * (1 - 0.45 * kenar[..., None])
    return np.clip(out, 0, 1).astype(np.float32)


def ulke_maskesi(iso: str) -> np.ndarray | None:
    from motor.anlatim import yaolsaydi as yo
    try:
        geo = yo.ulke(iso)["geo"]
    except Exception:   # noqa: BLE001
        return None
    im = Image.new("L", (TW, TH), 0)
    d = ImageDraw.Draw(im)
    for p in _poligonlar(geo):
        x, y = _xy(*np.array(p.exterior.coords).T)
        d.polygon(list(zip(x, y)), fill=255)
    return np.array(im) > 127


def _akis_hizi(lon, lat, tur, t):
    """Akış alanı (derece/sn): zonal rüzgâr kuşakları + girdaplar."""
    r = np.radians(lat)
    if tur == "akinti":
        u = 8 * np.sin(2 * r) * np.cos(np.radians(lon * 2 + t * 3))
        v = 5 * np.sin(np.radians(lon * 3)) * np.cos(r)
    else:   # ruzgar: alize/batı rüzgârları + girdap
        u = -10 * np.cos(3 * r) + 4 * np.sin(np.radians(lon * 2) + t * 0.2)
        v = 4 * np.sin(np.radians(lon * 3 + lat * 2)) * np.cos(r)
    return u, v


class Kure(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.stil = spec.get("_stil") or "canli"
        self.doku = renk_dokusu(self.stil if self.stil in ("canli", "gece", "altin") else "canli")
        self.R = (0.43 * w) if self.dikey else (0.40 * h)
        self.cx, self.cy = w / 2, (h * 0.41 if self.dikey else h * 0.52)
        m0 = spec.get("merkez") or [30, 25]
        m1 = spec.get("merkez_son") or [m0[0] - 40, m0[1]]
        self.m0, self.m1 = (float(m0[0]), float(m0[1])), (float(m1[0]), float(m1[1]))
        # vurgulanan ülkeler
        self.ulkeler = []
        for u in spec.get("ulkeler") or []:
            m = ulke_maskesi(str(u.get("iso") or ""))
            if m is not None and m.any():
                renk = z.hex_renk(u["renk"]) if u.get("renk") else (0.96, 0.30, 0.25)
                ys, xs = np.nonzero(m)
                merkez = (xs.mean() / TW * 360 - 180, 90 - ys.mean() / TH * 180)
                self.ulkeler.append({"maske": m, "renk": renk, "etiket": u.get("etiket") or "", "merkez": merkez})
        self.akis = spec.get("akis") if spec.get("akis") in ("ruzgar", "akinti") else None
        if self.akis:
            self._akis_sim()
        self.sesler = [(0.0, "vuus")] + [(0.6 + 0.4 * i, "pop") for i in range(len(self.ulkeler))]
        # ızgara + yıldız zemini bir kez
        self.zemin_y = self._zemin()

    def _zemin(self):
        w, h, u = self.w, self.h, self.u
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        c = cairo.Context(s)
        g = cairo.LinearGradient(0, 0, 0, h)
        g.add_color_stop_rgb(0, 0.02, 0.10, 0.20)
        g.add_color_stop_rgb(1, 0.01, 0.04, 0.10)
        c.set_source(g)
        c.paint()
        r = np.random.default_rng(5)
        for _ in range(140):
            c.set_source_rgba(1, 1, 1, float(r.uniform(0.1, 0.5)))
            c.arc(float(r.uniform(0, w)), float(r.uniform(0, h)), float(r.uniform(0.6, 1.8)) * u, 0, 2 * math.pi)
            c.fill()
        # perspektif cam ızgara (ufuk çizgisi altında)
        c.set_source_rgba(0.45, 0.85, 1.0, 0.10)
        c.set_line_width(1.2 * u)
        ufuk = self.cy + self.R * 0.95
        for i in range(-12, 13):
            c.move_to(w / 2 + i * 26 * u, ufuk)
            c.line_to(w / 2 + i * 160 * u, h)
        for k in range(1, 9):
            y = ufuk + (h - ufuk) * (k / 9) ** 1.6
            c.move_to(0, y)
            c.line_to(w, y)
        c.stroke()
        return s

    def _akis_sim(self):
        r = np.random.default_rng(11)
        n = 260
        lon = r.uniform(-180, 180, n)
        lat = np.degrees(np.arcsin(r.uniform(-0.9, 0.9, n)))
        hiz_k = 2.2   # akış daha belirgin (çizgiler uzun)
        adim = 1 / 30
        kare = int(self.sure / adim) + 2
        self.iz = np.zeros((kare, n, 2), np.float32)
        for k in range(kare):
            u, v = _akis_hizi(lon, lat, self.akis, k * adim)
            u, v = u * hiz_k, v * hiz_k
            lon = (lon + u * adim / np.maximum(0.2, np.cos(np.radians(lat))) + 180) % 360 - 180
            lat = np.clip(lat + v * adim, -80, 80)
            self.iz[k, :, 0], self.iz[k, :, 1] = lon, lat
        self.iz_hiz = np.hypot(*_akis_hizi(self.iz[0, :, 0], self.iz[0, :, 1], self.akis, 0))
        # okyanus akıntısı karanın üstünden geçmez (çizilmez); rüzgâr her yerde
        ko = kara_orani()
        px = ((self.iz[..., 0] + 180) / 360 * TW).astype(np.int32) % TW
        py = np.clip(((90 - self.iz[..., 1]) / 180 * TH).astype(np.int32), 0, TH - 1)
        self.iz_kara = (ko[py, px] > 0.5) if self.akis == "akinti" else np.zeros(self.iz.shape[:2], bool)

    # -------------------------------------------------------------------------------- izdüşüm
    def _merkez(self, t):
        p = z.yumusak(z.kis(t / max(0.1, self.sure)))
        dl = ((self.m1[0] - self.m0[0] + 540) % 360) - 180
        return self.m0[0] + dl * p + t * 1.5, self.m0[1] + (self.m1[1] - self.m0[1]) * p

    def _ileri(self, lon, lat, l0, f0):
        lon, lat = np.radians(lon), np.radians(lat)
        l0, f0 = math.radians(l0), math.radians(f0)
        cosc = math.sin(f0) * np.sin(lat) + math.cos(f0) * np.cos(lat) * np.cos(lon - l0)
        x = np.cos(lat) * np.sin(lon - l0)
        y = math.cos(f0) * np.sin(lat) - math.sin(f0) * np.cos(lat) * np.cos(lon - l0)
        return self.cx + x * self.R, self.cy - y * self.R, cosc

    def _kure_goruntusu(self, l0, f0, a):
        olc = 0.72   # düşük çözünürlük (hız), sonra büyütülür
        R = max(8, int(self.R * olc))
        D = 2 * R
        yy, xx = np.mgrid[0:D, 0:D].astype(np.float32)
        x = (xx - R + 0.5) / R
        y = -(yy - R + 0.5) / R
        r2 = x * x + y * y
        ic = r2 <= 1
        zz = np.sqrt(np.clip(1 - r2, 0, 1))
        f0r, l0r = math.radians(f0), math.radians(l0)
        lat = np.arcsin(np.clip(y * math.cos(f0r) + zz * math.sin(f0r), -1, 1))
        lon = l0r + np.arctan2(x, zz * math.cos(f0r) - y * math.sin(f0r))
        fx = (np.degrees(lon) + 180) % 360 / 360 * TW - 0.5
        fy = np.clip((90 - np.degrees(lat)) / 180 * TH - 0.5, 0, TH - 1.001)
        x0 = np.floor(fx).astype(np.int32)
        y0 = np.floor(fy).astype(np.int32)
        ax, ay = (fx - x0)[..., None], (fy - y0)[..., None]
        x0 %= TW
        x1, y1 = (x0 + 1) % TW, np.minimum(y0 + 1, TH - 1)
        d_ = self.doku   # çift doğrusal örnekleme (kıyılar merdivenli görünmesin)
        renk = (d_[y0, x0] * (1 - ax) + d_[y0, x1] * ax) * (1 - ay) + (d_[y1, x0] * (1 - ax) + d_[y1, x1] * ax) * ay
        px, py = x0, y0
        for i, u_ in enumerate(self.ulkeler):   # vurgulanan ülkeler
            ai = z.cikis(z.aralik(a, 0.6 + 0.4 * i, 0.6))
            if ai > 0:
                m = u_["maske"][py, px]
                renk = np.where(m[..., None], renk * (1 - 0.85 * ai) + np.array(u_["renk"]) * 0.85 * ai, renk)
        # ışık: sol üstten yumuşak Lambert + kenar kararması
        isik = np.clip(0.55 + 0.55 * (-0.45 * x + 0.35 * y + 0.82 * zz), 0.35, 1.08)
        renk = np.clip(renk * isik[..., None], 0, 1)
        alfa = np.clip((1 - np.sqrt(r2)) * R * 1.5, 0, 1) * ic
        rgba = np.dstack([renk[..., 2], renk[..., 1], renk[..., 0], np.ones_like(alfa)]) * alfa[..., None]
        buf = (rgba * 255).astype(np.uint8)
        s = cairo.ImageSurface.create_for_data(bytearray(buf.tobytes()), cairo.FORMAT_ARGB32, D, D, D * 4)
        return s, olc

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        ctx.set_source_surface(self.zemin_y, 0, 0)
        ctx.paint()
        l0, f0 = self._merkez(t)
        a_gir = z.cikis(z.aralik(t, 0.0, 0.8))
        sc = 0.85 + 0.15 * a_gir
        # atmosfer halesi
        g = cairo.RadialGradient(self.cx, self.cy, self.R * 0.95, self.cx, self.cy, self.R * 1.18)
        g.add_color_stop_rgba(0, 0.45, 0.90, 1.0, 0.55 * a_gir)
        g.add_color_stop_rgba(1, 0.45, 0.90, 1.0, 0)
        ctx.set_source(g)
        ctx.arc(self.cx, self.cy, self.R * 1.2 * sc, 0, 2 * math.pi)
        ctx.fill()
        kure, olc = self._kure_goruntusu(l0, f0, t)
        ctx.save()
        ctx.translate(self.cx, self.cy)
        ctx.scale(sc / olc, sc / olc)
        ctx.translate(-kure.get_width() / 2, -kure.get_height() / 2)
        ctx.set_source_surface(kure, 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_GOOD)
        ctx.paint_with_alpha(a_gir)
        ctx.restore()
        # enlem/boylam ızgarası (görünen yarıküre)
        ctx.save()
        ctx.translate(self.cx, self.cy)
        ctx.scale(sc, sc)
        ctx.translate(-self.cx, -self.cy)
        ctx.set_line_width(1.0 * u)
        ctx.set_source_rgba(1, 1, 1, 0.14 * a_gir)
        for lo in range(-180, 180, 20):
            lat_ = np.linspace(-80, 80, 60)
            x, y, c = self._ileri(np.full_like(lat_, lo), lat_, l0, f0)
            self._cizgi(ctx, x, y, c)
        for la in range(-60, 61, 20):
            lon_ = np.linspace(-180, 180, 120)
            x, y, c = self._ileri(lon_, np.full_like(lon_, la), l0, f0)
            self._cizgi(ctx, x, y, c)
        # akış çizgileri
        if self.akis:
            k = min(len(self.iz) - 1, int(t * 30))
            bas = max(0, k - 34)
            iz = self.iz[bas:k + 1]
            if len(iz) >= 2:
                x, y, c = self._ileri(iz[..., 0], iz[..., 1], l0, f0)
                hiz = self.iz_hiz / max(1e-6, self.iz_hiz.max())
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                ctx.set_line_width(4.2 * u)
                for j in range(iz.shape[1]):
                    if c[-1, j] <= 0.05:
                        continue
                    rr = (0.30 + 0.70 * hiz[j], 0.85 - 0.35 * hiz[j], 1.0 - 0.85 * hiz[j])   # mavi → turuncu
                    for q in range(1, len(iz)):
                        if abs(iz[q, j, 0] - iz[q - 1, j, 0]) > 30 or self.iz_kara[bas + q, j]:   # tarih çizgisi / kara
                            continue
                        ctx.set_source_rgba(*rr, 0.95 * (q / len(iz)) ** 1.5 * float(min(1, c[q, j] * 3)) * a_gir)
                        ctx.move_to(x[q - 1, j], y[q - 1, j])
                        ctx.line_to(x[q, j], y[q, j])
                        ctx.stroke()
        ctx.restore()
        # ülke etiketleri
        for i, u_ in enumerate(self.ulkeler):
            ai = z.cikis(z.aralik(t, 0.9 + 0.4 * i, 0.5))
            x, y, c = self._ileri(np.array([u_["merkez"][0]]), np.array([u_["merkez"][1]]), l0, f0)
            if ai <= 0 or c[0] < 0.2 or not u_["etiket"]:
                continue
            xs, ys = self.cx + (x[0] - self.cx) * sc, self.cy + (y[0] - self.cy) * sc
            ysf = z.yazi(z.buyuk(u_["etiket"]), int(30 * u), "kalin", (1, 1, 1))
            ww, hh = ysf.get_width() + 26 * u, ysf.get_height() + 10 * u
            z.yuvarlak_dikdortgen(ctx, xs - ww / 2, ys - 60 * u - hh / 2, ww, hh, hh / 2)
            ctx.set_source_rgba(*u_["renk"], 0.9 * ai)
            ctx.fill()
            ctx.set_source_rgba(1, 1, 1, 0.9 * ai)
            ctx.set_line_width(2 * u)
            ctx.move_to(xs, ys - 60 * u + hh / 2)
            ctx.line_to(xs, ys)
            ctx.stroke()
            z.yuzey_ciz(ctx, ysf, xs, ys - 60 * u, ai)
        self._baslik(ctx, t)
        self._paneller(ctx, t)

    @staticmethod
    def _cizgi(ctx, x, y, c):
        ilk = True
        for i in range(len(x)):
            if c[i] > 0:
                (ctx.move_to if ilk else ctx.line_to)(float(x[i]), float(y[i]))
                ilk = False
            else:
                ilk = True
        ctx.stroke()

    def _baslik(self, ctx, t):
        b = self.s.get("baslik")
        if not b:
            return
        u = self.u
        a = z.cikis(z.aralik(t, 0.2, 0.5))
        ys = z.yazi(z.buyuk(str(b)), int(56 * u), "kalin", (1, 1, 1), en_genis=int(self.w * 0.86), golge=int(4 * u))
        z.yuzey_ciz(ctx, ys, self.w / 2, self.h * (0.075 if self.dikey else 0.08), a)

    def _paneller(self, ctx, t):
        pan = (self.s.get("panel") or [])[:2]
        if not pan:
            return
        u = self.u
        n = len(pan)
        pw = min(self.w * 0.40, 420 * u)
        ph = 120 * u
        y = (self.cy + self.R * 1.08) if self.dikey else self.h * 0.12
        if not self.dikey:   # yatayda sağ üst köşe, alt alta
            xs = [self.w - pw - 40 * u] * n
            ys_ = [y + i * (ph + 20 * u) for i in range(n)]
        else:
            top = n * pw + (n - 1) * 24 * u
            xs = [self.w / 2 - top / 2 + i * (pw + 24 * u) for i in range(n)]
            ys_ = [y] * n
        for i, p in enumerate(pan):
            a = z.cikis(z.aralik(t, 1.0 + 0.3 * i, 0.5))
            if a <= 0:
                continue
            x0, y0 = xs[i], ys_[i] + (1 - a) * 20 * u
            z.yuvarlak_dikdortgen(ctx, x0, y0, pw, ph, 16 * u)
            ctx.set_source_rgba(0.55, 0.88, 1.0, 0.14 * a)
            ctx.fill_preserve()
            ctx.set_source_rgba(0.60, 0.92, 1.0, 0.55 * a)
            ctx.set_line_width(2 * u)
            ctx.stroke()
            ys1 = z.yazi(z.buyuk(str(p.get("baslik") or "")), int(24 * u), "orta", (0.75, 0.92, 1.0),
                         en_genis=int(pw * 0.9))
            ys2 = z.yazi(str(p.get("deger") or ""), int(46 * u), "kalin", (1, 1, 1), en_genis=int(pw * 0.9))
            z.yuzey_ciz(ctx, ys1, x0 + pw / 2, y0 + 30 * u, a)
            z.yuzey_ciz(ctx, ys2, x0 + pw / 2, y0 + 78 * u, a)


def kaydet():
    sahneler.TURLER.setdefault("kure", Kure)


kaydet()
