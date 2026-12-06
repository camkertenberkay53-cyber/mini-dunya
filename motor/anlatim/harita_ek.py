"""Faz-87 — harita kalitesi (hepsi yerel çizim, ek maliyet yok):

- arazi: dağ sıraları (gölgeli dağ simgeleri), çöller (kum noktaları), Türkçe bölge adları — Natural Earth (kamu malı)
- kıyı dalga çizgileri (eski harita), akan nehirler
- küre açılışı: dönen dünya hedef bölgeye döner ve yaklaşır, sonra haritaya geçer
- sınır büyümesi: aynı devletin yıllara göre gerçek sınırları sırayla açılır + akan yıl sayacı
- savaş (iki ordu birbirine yürür, çarpışma, toz), kuşatma (şehri saran halka, top atışları), ticaret yolu (kervanlar)
- 3B eğim: harita masaya yatırılmış gibi (şeritli perspektif, cairo — ek kütüphane yok)
- devlet alanı (km², eşit alanlı izdüşümle yaklaşık)
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import cografya as cg

# ====================================================================== arazi

# Natural Earth 1:50m'de olmayan, Anadolu anlatıları için önemli sıradağ — yaklaşık eksen (coğrafya, tarih değil)
EK_DAGLAR = [("Toros Dağları", [(29.6, 37.0), (31.4, 37.3), (32.8, 36.95), (34.6, 37.25), (36.2, 37.7),
                                (37.8, 38.1), (39.6, 38.35), (41.4, 38.5)], 0.42)]


@lru_cache(maxsize=1)
def _bolgeler():
    from shapely.geometry import LineString, shape
    out = []
    for f in cg.ne("ne_50m_geography_regions_polys")["features"]:
        p = f["properties"]
        sinif = p.get("FEATURECLA")
        if sinif not in ("Range/mtn", "Desert") or not f.get("geometry"):
            continue
        out.append({"tur": "dag" if sinif == "Range/mtn" else "col", "geo": shape(f["geometry"]).buffer(0),
                    "ad": p.get("NAME_TR") or p.get("NAME"), "ad_en": p.get("NAME"), "sr": p.get("SCALERANK") or 9})
    for ad, eksen, gen in EK_DAGLAR:
        out.append({"tur": "dag", "geo": LineString(eksen).buffer(gen), "ad": ad, "ad_en": "Taurus Mountains", "sr": 3})
    return out


def arazi(kutu, kara) -> list[dict]:
    """Görünen alandaki dağ/çöl bölgeleri (karayla kesilmiş). Veri inmezse boş (harita yine çizilir)."""
    try:
        b = _bolgeler()
    except cg.CografyaHatasi:
        return []
    out = []
    for r in b:
        if not r["geo"].intersects(kutu):
            continue
        g = r["geo"].intersection(kutu).intersection(kara)
        if not g.is_empty:
            out.append(dict(r, geo=g))
    return out


def arazi_katmani(Wc, Hc, tz, u, bolgeler) -> cairo.ImageSurface | None:
    """Dağ simgeleri + çöl kum noktaları + bölge adları tek saydam katmanda (devlet renklerinin ÜSTÜNE yarı saydam)."""
    if not bolgeler:
        return None
    from shapely.prepared import prep
    from shapely.geometry import Point
    ks = cairo.ImageSurface(cairo.FORMAT_ARGB32, Wc, Hc)
    c = cairo.Context(ks)
    olcek = tz.olcek

    def lonlat(x, y):
        return tz.lon0 + (x - tz.w / 2) / (tz.k * olcek), tz.lat0 - (y - tz.h / 2) / olcek

    rng = random.Random(11)
    daglar = []
    for r in bolgeler:
        pg = prep(r["geo"])
        minx, miny, maxx, maxy = r["geo"].bounds
        x0, y1 = tz.p(minx, miny)
        x1, y0 = tz.p(maxx, maxy)
        x0, x1, y0, y1 = max(0, x0), min(Wc, x1), max(0, y0), min(Hc, y1)
        if r["tur"] == "dag":
            ad = 40 * u
            say = 0
            y = y0
            sira = 0
            while y < y1 and say < 900:
                x = x0 + (ad / 2 if sira % 2 else 0)
                while x < x1 and say < 900:
                    jx, jy = x + rng.uniform(-0.25, 0.25) * ad, y + rng.uniform(-0.2, 0.2) * ad
                    if pg.contains(Point(*lonlat(jx, jy))):
                        daglar.append((jy, jx, ad * rng.uniform(0.75, 1.15)))
                        say += 1
                    x += ad
                y += ad * 0.62
                sira += 1
        else:
            ad = 13 * u
            say = 0
            y = y0
            while y < y1 and say < 3500:
                x = x0
                while x < x1 and say < 3500:
                    jx, jy = x + rng.uniform(-0.45, 0.45) * ad, y + rng.uniform(-0.45, 0.45) * ad
                    if pg.contains(Point(*lonlat(jx, jy))):
                        if rng.random() < 0.06:   # kum tepesi yayı
                            c.arc(jx, jy + 6 * u, 9 * u, math.pi * 1.15, math.pi * 1.85)
                            c.set_source_rgba(0.62, 0.45, 0.22, 0.45)
                            c.set_line_width(1.4 * u)
                            c.stroke()
                        else:
                            c.arc(jx, jy, 1.5 * u, 0, 2 * math.pi)
                            c.set_source_rgba(0.70, 0.52, 0.28, 0.45)
                            c.fill()
                        say += 1
                    x += ad
                y += ad
    for y, x, s in sorted(daglar):   # arkadakiler önce; eski harita tepesi: kavisli sırt + taramalı gölge yamacı
        tepe = (x + s * 0.05, y - s * 0.72)
        c.move_to(x - s * 0.66, y)
        c.curve_to(x - s * 0.36, y - s * 0.30, tepe[0] - s * 0.16, tepe[1], *tepe)
        c.curve_to(tepe[0] + s * 0.16, tepe[1], x + s * 0.40, y - s * 0.30, x + s * 0.66, y)
        c.close_path()
        c.set_source_rgba(0.92, 0.86, 0.73, 0.22)
        c.fill_preserve()
        path = c.copy_path()
        c.new_path()
        c.save()   # gölge yamacı taraması
        c.append_path(path)
        c.clip()
        c.set_source_rgba(0.42, 0.30, 0.17, 0.55)
        c.set_line_width(1.1 * u)
        k = tepe[0] + s * 0.02
        while k < x + s * 0.7:
            c.move_to(k, tepe[1])
            c.line_to(k - s * 0.18, y)
            k += s * 0.11
        c.stroke()
        c.restore()
        c.move_to(x - s * 0.66, y)
        c.curve_to(x - s * 0.36, y - s * 0.30, tepe[0] - s * 0.16, tepe[1], *tepe)
        c.curve_to(tepe[0] + s * 0.16, tepe[1], x + s * 0.40, y - s * 0.30, x + s * 0.66, y)
        c.set_source_rgba(0.30, 0.20, 0.11, 0.80)
        c.set_line_width(1.6 * u)
        c.stroke()
    # bölge adları (yalnız büyük/önemli bölgeler; italik, silik)
    for r in bolgeler:
        if r["sr"] > 3 or not r.get("ad") or r["geo"].area < 0.6:
            continue
        p = r["geo"].representative_point()
        x, y = tz.p(p.x, p.y)
        if not (0.05 * Wc < x < 0.95 * Wc and 0.05 * Hc < y < 0.95 * Hc):
            continue
        ad_ = (r.get("ad_en") or r["ad"]) if z.dil() == "en" else r["ad"]
        ys = z.yazi(z.buyuk(ad_), int(22 * u), "italik", (0.33, 0.22, 0.12), harf_araligi=int(5 * u))
        z.yuzey_ciz(c, ys, x, y + 26 * u, 0.62)
    return ks


def kiyi_cizgileri(c, yol_fn, kara, deniz_desen, u):
    """Eski harita kıyı dalga çizgileri: kıyıdan uzaklaşan 3 ince halka (kalın açık çizgi − dar deniz çizgisi)."""
    for d, al in ((30, 0.22), (18, 0.30), (8, 0.40)):
        for halkalar in kara:
            yol_fn(c, halkalar[:1])
        c.set_source_rgba(*z.RENK["deniz_kiyi"], al)
        c.set_line_width(2 * d * u + 1.6 * u)
        c.stroke_preserve()
        c.set_source(deniz_desen)
        c.set_line_width(2 * d * u - 1.6 * u)
        c.stroke()


def nehir_akisi(ctx, nehirler, u, t):
    """Nehirler devlet renklerinin üstünde görünür; üstünde akan parıltı (kesik çizgi kayar)."""
    if not nehirler:
        return
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for n in nehirler:
        ctx.move_to(*n[0])
        for p in n[1:]:
            ctx.line_to(*p)
    path = ctx.copy_path()
    ctx.new_path()
    ctx.append_path(path)
    ctx.set_source_rgba(*z.RENK["nehir"], 0.85)
    ctx.set_line_width(2.4 * u)
    ctx.stroke()
    ctx.append_path(path)
    ctx.set_dash([7 * u, 22 * u], -t * 34 * u)
    ctx.set_source_rgba(0.88, 0.97, 1.0, 0.75)
    ctx.set_line_width(1.6 * u)
    ctx.stroke()
    ctx.restore()


# ====================================================================== küre açılışı

KURE_SN = 1.7


@lru_cache(maxsize=2)
def _kure_kara(ince: bool = False):
    """Küre kıyıları: uzakta kaba (hızlı), yakınlaşınca ince (ayrıntılı) veri."""
    from shapely.geometry import shape
    halkalar = []
    for f in cg.ne("ne_50m_land")["features"]:
        g = shape(f["geometry"]).simplify(0.03 if ince else 0.2)
        for p in getattr(g, "geoms", [g]):
            if p.geom_type == "Polygon" and p.area > (0.01 if ince else 0.3):
                halkalar.append(np.radians(np.asarray(p.exterior.coords)))
    return halkalar


def _orto(ll, lon0, lat0, R, cx, cy):
    lon, lat = ll[:, 0], ll[:, 1]
    cl = np.cos(lat)
    dl = lon - lon0
    x = R * cl * np.sin(dl)
    y = R * (math.cos(lat0) * np.sin(lat) - math.sin(lat0) * cl * np.cos(dl))
    c = math.sin(lat0) * np.sin(lat) + math.cos(lat0) * cl * np.cos(dl)
    arka = c < 0
    if arka.any():   # arka yüzdeki noktalar ufuk çemberine bastırılır
        n = np.hypot(x, y) + 1e-9
        x = np.where(arka, x / n * R, x)
        y = np.where(arka, y / n * R, y)
    return cx + x, cy - y, c


def kure_halkalari(geo) -> list:
    out = []
    g = geo.simplify(0.04)
    for p in getattr(g, "geoms", [g]):
        if p.geom_type == "Polygon" and not p.is_empty:
            out.append(np.radians(np.asarray(p.exterior.coords)))
    return out


def kure_ciz(ctx, w, h, u, t, hedef, km_son, devletler=()):
    """t ∈ [0, KURE_SN]: dünya dönerek hedefe gelir ve haritanın ölçeğine kadar yaklaşır."""
    o = z.sinus(min(1.0, t / (KURE_SN - 0.55)))   # dönüş/yaklaşma geçişten önce biter (harita ile aynı ölçek)
    lon0 = math.radians(hedef[0] - 75 * (1 - o))
    lat0 = math.radians(hedef[1] * o + 12 * (1 - o))
    R0, R1 = 0.40 * min(w, h), 6371.0 * w / max(300.0, km_son)
    R = math.exp(math.log(R0) + (math.log(R1) - math.log(R0)) * o ** 2.0)
    cx, cy = w / 2, h / 2
    # uzay: koyu zemin + sabit yıldızlar
    g = cairo.RadialGradient(cx, cy, 0, cx, cy, max(w, h) * 0.75)
    g.add_color_stop_rgb(0, 0.10, 0.11, 0.15)
    g.add_color_stop_rgb(1, 0.03, 0.03, 0.05)
    ctx.set_source(g)
    ctx.paint()
    rng = random.Random(5)
    for _ in range(140):
        x, y, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0.6, 1.8) * u
        ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 0.97, 0.9, rng.uniform(0.25, 0.8) * (0.6 + 0.4 * math.sin(t * 3 + x)))
        ctx.fill()
    # atmosfer ışıması
    a = cairo.RadialGradient(cx, cy, R * 0.98, cx, cy, R * 1.12)
    a.add_color_stop_rgba(0, 0.55, 0.75, 0.85, 0.55)
    a.add_color_stop_rgba(1, 0.55, 0.75, 0.85, 0)
    ctx.set_source(a)
    ctx.arc(cx, cy, R * 1.12, 0, 2 * math.pi)
    ctx.fill()
    ctx.save()
    ctx.arc(cx, cy, R, 0, 2 * math.pi)
    ctx.clip()
    d = cairo.RadialGradient(cx - R * 0.35, cy - R * 0.35, R * 0.1, cx, cy, R)
    d.add_color_stop_rgb(0, *z.RENK["deniz_ust"])
    d.add_color_stop_rgb(1, *z.RENK["deniz_alt"])
    ctx.set_source(d)
    ctx.paint()
    # enlem/boylam ağı (15°)
    ctx.set_source_rgba(0.75, 0.85, 0.88, 0.18)
    ctx.set_line_width(1.2 * u)
    for lo in range(-180, 180, 15):
        ll = np.radians(np.array([(lo, la) for la in range(-90, 91, 5)], float))
        x, y, c = _orto(ll, lon0, lat0, R, cx, cy)
        _parca_ciz(ctx, x, y, c)
    for la in range(-75, 90, 15):
        ll = np.radians(np.array([(lo, la) for lo in range(-180, 181, 5)], float))
        x, y, c = _orto(ll, lon0, lat0, R, cx, cy)
        _parca_ciz(ctx, x, y, c)
    ctx.set_line_width(1.2 * u)
    for ring in _kure_kara(R > 0.8 * max(w, h)):
        x, y, c = _orto(ring, lon0, lat0, R, cx, cy)
        if (c < 0).all() or x.max() < 0 or x.min() > w or y.max() < 0 or y.min() > h:
            continue
        ctx.move_to(x[0], y[0])
        for i in range(1, len(x)):
            ctx.line_to(x[i], y[i])
        ctx.close_path()
    ctx.set_source_rgb(*z.RENK["kara"])
    ctx.fill_preserve()
    ctx.set_source_rgba(*z.RENK["kiyi"], 0.8)
    ctx.stroke()
    for halkalar_, renk in devletler:   # anlatılan devlet(ler) kürede de renkli (halkalar önceden sadeleştirilmiş, radyan)
        for ring in halkalar_:
            x, y, c = _orto(ring, lon0, lat0, R, cx, cy)
            if (c < 0).all() or x.max() < 0 or x.min() > w or y.max() < 0 or y.min() > h:
                continue
            ctx.move_to(x[0], y[0])
            for i in range(1, len(x)):
                ctx.line_to(x[i], y[i])
            ctx.close_path()
        ctx.set_source_rgba(*renk, 0.85)
        ctx.fill()
    # gölgelendirme (küre hacmi)
    s = cairo.RadialGradient(cx - R * 0.4, cy - R * 0.45, R * 0.2, cx, cy, R * 1.05)
    s.add_color_stop_rgba(0, 1, 1, 1, 0.10)
    s.add_color_stop_rgba(0.6, 0, 0, 0, 0)
    s.add_color_stop_rgba(1, 0, 0, 0, 0.45)
    ctx.set_source(s)
    ctx.paint()
    ctx.restore()
    # hedef nabzı
    nab = (t * 1.4) % 1.0
    hx, hy, hc = _orto(np.radians(np.array([hedef], float)), lon0, lat0, R, cx, cy)
    if hc[0] < 0.1:
        return
    cx, cy = float(hx[0]), float(hy[0])
    ctx.arc(cx, cy, (10 + 40 * nab) * u, 0, 2 * math.pi)
    ctx.set_source_rgba(1, 0.85, 0.4, 0.8 * (1 - nab))
    ctx.set_line_width(3 * u)
    ctx.stroke()
    ctx.arc(cx, cy, 8 * u, 0, 2 * math.pi)
    ctx.set_source_rgb(*z.RENK["vurgu"])
    ctx.fill()


def _parca_ciz(ctx, x, y, c):
    acik = False
    for i in range(len(x)):
        if c[i] >= 0:
            if acik:
                ctx.line_to(x[i], y[i])
            else:
                ctx.move_to(x[i], y[i])
                acik = True
        else:
            acik = False
    ctx.stroke()


# ====================================================================== 3B eğim (şeritli perspektif)

EGIM_Z = 1.22   # eğimde zemin bu kadar geniş açıyla çizilir (üst kenar uzakta → daha çok alan görünür)


def homografi(kaynak, hedef) -> np.ndarray:
    A, b = [], []
    for (x, y), (X, Y) in zip(kaynak, hedef):
        A.append([x, y, 1, 0, 0, 0, -X * x, -X * y])
        b.append(X)
        A.append([0, 0, 0, x, y, 1, -Y * x, -Y * y])
        b.append(Y)
    v = np.linalg.solve(np.array(A, float), np.array(b, float))
    return np.append(v, 1.0).reshape(3, 3)


class Egim:
    """Zemin (w×h) → masaya yatırılmış görünüm. Kaynak yamuk (üstü geniş) tam ekrana gerilir."""

    def __init__(self, w, h, ust=1.0, alt=0.66, bant=72):
        self.w, self.h = w, h
        kaynak = [((0.5 - ust / 2) * w, 0), ((0.5 + ust / 2) * w, 0), ((0.5 + alt / 2) * w, h), ((0.5 - alt / 2) * w, h)]
        hedef = [(0, 0), (w, 0), (w, h), (0, h)]
        self.H = homografi(kaynak, hedef)
        self.Hi = np.linalg.inv(self.H)
        self.bantlar = []
        for i in range(bant):   # üstte sıkışma fazla → bantlar üstte daha ince
            y0 = h * (i / bant) ** 1.15
            y1 = h * ((i + 1) / bant) ** 1.15
            ym = (y0 + y1) / 2
            sxl, _ = self._ters(0, ym)
            sxr, _ = self._ters(w, ym)
            _, sy0 = self._ters(w / 2, y0)
            _, sy1 = self._ters(w / 2, y1)
            yy = (sy1 - sy0) / max(1e-6, y1 - y0)
            self.bantlar.append((y0, y1, cairo.Matrix((sxr - sxl) / w, 0, 0, yy, sxl, sy0 - yy * y0)))

    def _ters(self, x, y):
        v = self.Hi @ np.array([x, y, 1.0])
        return v[0] / v[2], v[1] / v[2]

    def ileri(self, x, y):
        v = self.H @ np.array([x, y, 1.0])
        return v[0] / v[2], v[1] / v[2]

    def bas(self, ctx, zemin: cairo.ImageSurface):
        for y0, y1, m in self.bantlar:
            ctx.save()
            ctx.rectangle(0, math.floor(y0), self.w, math.ceil(y1) - math.floor(y0) + 1)
            ctx.clip()
            desen = cairo.SurfacePattern(zemin)
            desen.set_matrix(m)
            desen.set_filter(cairo.FILTER_GOOD)
            desen.set_extend(cairo.EXTEND_PAD)
            ctx.set_source(desen)
            ctx.paint()
            ctx.restore()
        # uzaklık sisi (üst kenar) — derinlik hissi
        g = cairo.LinearGradient(0, 0, 0, self.h * 0.32)
        g.add_color_stop_rgba(0, 0.93, 0.88, 0.78, 0.55)
        g.add_color_stop_rgba(1, 0.93, 0.88, 0.78, 0)
        ctx.set_source(g)
        ctx.rectangle(0, 0, self.w, self.h * 0.32)
        ctx.fill()


class EgikIz:
    """Eğik görünümde (lon, lat) → ekran: geniş zemin izdüşümü + homografi. Etiketler dik ve net kalır."""

    def __init__(self, iz, egim: Egim):
        self.iz, self.e = iz, egim
        self.w, self.h = iz.w, iz.h
        self.olcek = iz.olcek * EGIM_Z

    def p(self, lon, lat):
        return self.e.ileri(*self.iz.p(lon, lat))


# ====================================================================== alan

def alan_km2(geo) -> float:
    """Sinüzoidal (eşit alanlı) izdüşümle yaklaşık alan."""
    import shapely
    g = shapely.transform(geo, lambda c: np.column_stack([c[:, 0] * 111.32 * np.cos(np.radians(c[:, 1])),
                                                         c[:, 1] * 110.57]))
    return float(g.area)


def alan_metni(km2: float) -> str:
    if z.dil() == "en":
        return f"≈ {km2 / 1e6:.1f} million km²" if km2 >= 1e6 else f"≈ {round(km2 / 1e3):,}k km²"
    if km2 >= 1e6:
        return f"≈ {km2 / 1e6:.1f} milyon km²".replace(".", ",")
    return f"≈ {round(km2 / 1e3):,} bin km²".replace(",", ".")


# ====================================================================== savaş / kuşatma / ticaret

def _yon(merkez, hedef):
    return math.atan2(-(hedef[1] - merkez[1]), hedef[0] - merkez[0])   # ekran açısı (y aşağı)


def taraf_yonleri(yer, taraflar_geo):
    """Her tarafın geldiği yön (ekran açısı): devletin toprağı yerin hangi yanındaysa oradan; yoksa batı/doğu."""
    out = []
    for i, geo in enumerate(taraflar_geo):
        if geo is not None and not geo.is_empty:
            p = geo.representative_point()
            if math.hypot(p.x - yer[0], p.y - yer[1]) > 0.3:
                out.append(_yon(yer, (p.x, p.y)))
                continue
        out.append(math.pi if i == 0 else 0.0)
    if len(out) == 2:   # iki ordu tam karşı karşıya: ikinci taraf ilkinin karşısından (toprağına en yakın yarıdan)
        out[1] = out[0] + math.pi
    return out


def birlik_ciz(ctx, x, y, aci, renk, u, alfa, bayrak=False):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(aci + math.pi / 2)
    w, h = 50 * u, 27 * u
    z.yuvarlak_dikdortgen(ctx, -w / 2, -h / 2, w, h, 4 * u)
    ctx.set_source_rgba(1, 0.96, 0.86, 0.85 * alfa)   # açık hale: aynı renkli toprak üstünde de seçilsin
    ctx.set_line_width(7 * u)
    ctx.stroke_preserve()
    ctx.set_source_rgba(*renk, 0.95 * alfa)
    ctx.fill_preserve()
    ctx.set_source_rgba(*z.koyu(renk, 0.45), alfa)
    ctx.set_line_width(2.4 * u)
    ctx.stroke()
    ctx.rectangle(-w / 2 + 4 * u, -h / 2 + 3 * u, w - 8 * u, 3.5 * u)
    ctx.set_source_rgba(1, 0.97, 0.9, 0.7 * alfa)
    ctx.fill()
    if bayrak:
        ctx.move_to(0, -h / 2)
        ctx.line_to(0, -h / 2 - 30 * u)
        ctx.set_source_rgba(0.2, 0.14, 0.08, alfa)
        ctx.set_line_width(2.5 * u)
        ctx.stroke()
        ctx.move_to(0, -h / 2 - 30 * u)
        ctx.line_to(20 * u, -h / 2 - 24 * u)
        ctx.line_to(0, -h / 2 - 17 * u)
        ctx.close_path()
        ctx.set_source_rgba(*renk, alfa)
        ctx.fill()
    ctx.restore()


def cadir_ciz(ctx, x, y, renk, u, alfa, bayrak=False):
    s = 30 * u
    ctx.save()
    ctx.move_to(x - s, y + s * 0.45)
    ctx.line_to(x, y - s * 0.65)
    ctx.line_to(x + s, y + s * 0.45)
    ctx.close_path()
    ctx.set_source_rgba(1, 0.96, 0.86, 0.85 * alfa)
    ctx.set_line_width(7 * u)
    ctx.stroke_preserve()
    ctx.set_source_rgba(*renk, 0.95 * alfa)
    ctx.fill_preserve()
    ctx.set_source_rgba(*z.koyu(renk, 0.45), alfa)
    ctx.set_line_width(2.4 * u)
    ctx.stroke()
    ctx.move_to(x, y - s * 0.65)
    ctx.line_to(x, y + s * 0.45)
    ctx.set_source_rgba(1, 0.95, 0.85, 0.7 * alfa)
    ctx.set_line_width(1.6 * u)
    ctx.stroke()
    if bayrak:
        ctx.move_to(x, y - s * 0.65)
        ctx.line_to(x, y - s * 1.5)
        ctx.set_source_rgba(0.2, 0.14, 0.08, alfa)
        ctx.set_line_width(2.4 * u)
        ctx.stroke()
        ctx.move_to(x, y - s * 1.5)
        ctx.line_to(x + 22 * u, y - s * 1.32)
        ctx.line_to(x, y - s * 1.12)
        ctx.close_path()
        ctx.set_source_rgba(*renk, alfa)
        ctx.fill()
    ctx.restore()


def toz(ctx, x, y, u, t, tohum, adet=22, yaricap=150):
    """Çarpışma tozu: dışa yayılan, büyüyen ve sönen bulutçuklar (t: patlamadan beri geçen sn)."""
    if t < 0 or t > 2.2:
        return
    rng = random.Random(tohum)
    for _ in range(adet):
        a = rng.uniform(0, 2 * math.pi)
        hiz = rng.uniform(0.35, 1.0) * yaricap * u
        k = z.cikis(min(1.0, t / 1.6))
        px, py = x + math.cos(a) * hiz * k, y + math.sin(a) * hiz * k * 0.7
        r = (14 + 30 * k) * u * rng.uniform(0.7, 1.3)
        al = 0.62 * (1 - t / 2.2)
        g = cairo.RadialGradient(px, py, 0, px, py, r)
        g.add_color_stop_rgba(0, 0.36, 0.30, 0.24, al)
        g.add_color_stop_rgba(0.55, 0.50, 0.44, 0.36, al * 0.6)
        g.add_color_stop_rgba(1, 0.55, 0.48, 0.40, 0)
        ctx.set_source(g)
        ctx.arc(px, py, r, 0, 2 * math.pi)
        ctx.fill()


def parlama(ctx, x, y, u, t, boy=150):
    if t < 0 or t > 0.6:
        return
    k = t / 0.6
    r = boy * u * z.cikis(k) + 1
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, 1, 0.97, 0.80, 0.95 * (1 - k))
    g.add_color_stop_rgba(0.35, 1, 0.62, 0.15, 0.75 * (1 - k))
    g.add_color_stop_rgba(1, 0.85, 0.25, 0.05, 0)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()
    ctx.arc(x, y, r * 1.1, 0, 2 * math.pi)
    ctx.set_source_rgba(0.35, 0.12, 0.05, 0.55 * (1 - k))
    ctx.set_line_width(5 * u)
    ctx.stroke()


def savas_ciz(ctx, sv, iz, u, t, sure):
    """sv: {"konum", "taraflar": [{"renk", "yon"}], "kazanan": 0|1|None, "tc": çarpışma anı}."""
    x, y = iz.p(*sv["konum"])
    tc = sv["tc"]
    cokus = sv.get("cokus", tc + 0.6)
    yaklas = z.sinus(z.aralik(t, max(0.15, tc - 2.2), min(2.2, max(0.5, tc - 0.15))))   # Faz-89: önce diziliş, sonra yürüyüş
    for i, tr in enumerate(sv["taraflar"]):
        mesafe = 420 - 335 * yaklas   # u cinsinden
        alfa = z.kis(z.aralik(t, 0.1, 0.4))
        if t > tc:
            sonra = z.yumusak(z.aralik(t, cokus, 1.6))
            if sv["kazanan"] is None:
                mesafe = 85 + 12 * math.sin((t - tc) * 6 + i)
            elif sv["kazanan"] == i:
                mesafe = 85 - 45 * sonra
            else:
                mesafe = 85 + 220 * sonra
                alfa *= 1 - 0.6 * sonra
        ux, uy = math.cos(tr["yon"]), math.sin(tr["yon"])   # yerden tarafa doğru birim vektör
        nx, ny = -uy, ux
        for sira in range(2):
            for j in range(-2, 3):
                bob = math.sin(t * 7 + j * 1.3 + sira) * 2.5 * u
                d = (mesafe + sira * 40) * u
                bx = x + ux * d + nx * j * 60 * u + ux * bob
                by = y + uy * d + ny * j * 60 * u + uy * bob
                birlik_ciz(ctx, bx, by, tr["yon"] + math.pi, tr["renk"], u, alfa, bayrak=(sira == 1 and j == 0))
    kanat_oklari(ctx, sv, x, y, u, t)
    cephe_hatti(ctx, sv, x, y, u, t)
    toz(ctx, x, y, u, t - tc, 3, adet=26, yaricap=190)
    toz(ctx, x, y, u, t - tc - 1.1, 4, adet=16, yaricap=140)
    parlama(ctx, x, y, u, t - tc, 210)
    from motor.anlatim import harita_fx as fx
    fx.carpisma(ctx, x, y, u, t, tc, cokus + 0.8)   # Faz-90: savaş boyunca çarpışma ışıkları, kıvılcım, şok halkası
    if t >= tc:
        a = z.zipla(z.aralik(t, tc, 0.45))
        z.yuzey_ciz(ctx, z.rozet("savas", int(104 * u), z.RENK["vurgu"]), x, y, 1.0, a)


def _ok_ciz(ctx, pts, renk, u, alfa, kalin=18):
    """Kavisli kalın saldırı oku (ışımalı gövde + üçgen uç)."""
    if len(pts) < 2:
        return
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    for gen, al, rk in ((kalin + 12, 0.25, (1, 0.96, 0.86)), (kalin, 0.92, renk)):
        ctx.move_to(*pts[0])
        for p in pts[1:-1]:
            ctx.line_to(*p)
        ctx.set_source_rgba(*rk, al * alfa)
        ctx.set_line_width(gen * u)
        ctx.stroke()
    (x0, y0), (x1, y1) = pts[-3] if len(pts) > 2 else pts[0], pts[-1]
    a = math.atan2(y1 - y0, x1 - x0)
    L, W = 40 * u, 26 * u
    ctx.move_to(x1 + math.cos(a) * L * 0.4, y1 + math.sin(a) * L * 0.4)
    ctx.line_to(x1 - math.cos(a) * L * 0.6 + math.cos(a + math.pi / 2) * W, y1 - math.sin(a) * L * 0.6 + math.sin(a + math.pi / 2) * W)
    ctx.line_to(x1 - math.cos(a) * L * 0.6 - math.cos(a + math.pi / 2) * W, y1 - math.sin(a) * L * 0.6 - math.sin(a + math.pi / 2) * W)
    ctx.close_path()
    ctx.set_source_rgba(*renk, alfa)
    ctx.fill_preserve()
    ctx.set_source_rgba(1, 0.96, 0.86, 0.8 * alfa)
    ctx.set_line_width(2.5 * u)
    ctx.stroke()
    ctx.restore()


def kanat_oklari(ctx, sv, x, y, u, t):
    """Faz-89: kazanan taraf (yoksa ilk taraf) düşmanı iki kanattan sarar — çarpışmadan hemen önce çizilir."""
    i = sv["kazanan"] if sv.get("kazanan") is not None else 0
    tr, kar = sv["taraflar"][i], sv["taraflar"][1 - i]
    a = z.yumusak(z.aralik(t, sv["tc"] - 0.9, 1.8))
    if a <= 0:
        return
    ux, uy = math.cos(tr["yon"]), math.sin(tr["yon"])       # kazanan tarafa doğru
    kx, ky = math.cos(kar["yon"]), math.sin(kar["yon"])     # kaybeden tarafa doğru
    nx, ny = -uy, ux
    for yan in (1, -1):
        bas = (x + ux * 150 * u + nx * yan * 170 * u, y + uy * 150 * u + ny * yan * 170 * u)
        orta = (x + nx * yan * 260 * u, y + ny * yan * 260 * u)
        son = (x + kx * 150 * u + nx * yan * 110 * u, y + ky * 150 * u + ny * yan * 110 * u)
        egri = z.egri_noktalari([bas, orta, son])
        kes, _uc, _a = z.yol_kesiti(egri, a)
        _ok_ciz(ctx, kes, tr["renk"], u, min(1.0, a * 2.5), kalin=17)


def cephe_hatti(ctx, sv, x, y, u, t):
    """Faz-89: çarpışma anından itibaren iki ordu arasında dalgalanan cephe hattı; kazanan ittikçe hat kaybedene
    kayar, çöküşte kesik kesik dağılır."""
    tc, cokus = sv["tc"], sv.get("cokus", sv["tc"] + 0.6)
    if t < tc - 0.2:
        return
    i = sv["kazanan"]
    al = z.kis(z.aralik(t, tc - 0.2, 0.4))
    it = 0.0
    if i is not None:
        it = z.yumusak(z.aralik(t, tc, max(0.4, cokus - tc))) * 45 + z.yumusak(z.aralik(t, cokus, 1.2)) * 70
    kar = sv["taraflar"][1 - i]["yon"] if i is not None else sv["taraflar"][1]["yon"]
    kx, ky = math.cos(kar), math.sin(kar)
    nx, ny = -ky, kx
    dagil = z.aralik(t, cokus, 1.0) if i is not None else 0.0
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for gen, rk, a2 in ((14, (1, 0.9, 0.6), 0.35), (6, (0.55, 0.08, 0.06), 0.95)):
        ilk = True
        for k in range(-20, 21):
            s_ = k / 20 * 200 * u
            dalga = math.sin(k * 0.9 + t * 7) * 9 * u + math.sin(k * 2.3 - t * 4) * 4 * u
            px = x + nx * s_ + kx * (it * u + dalga)
            py = y + ny * s_ + ky * (it * u + dalga)
            if ilk:
                ctx.move_to(px, py)
                ilk = False
            else:
                ctx.line_to(px, py)
        if dagil > 0:
            ctx.set_dash([max(1.0, (1 - dagil) * 40) * u, dagil * 30 * u + 1])
        ctx.set_source_rgba(*rk, a2 * al * (1 - 0.7 * dagil))
        ctx.set_line_width(gen * u)
        ctx.stroke()
    ctx.restore()


def kusatma_ciz(ctx, ks, iz, u, t, sure):
    """ks: {"konum", "renk", "dustu": bool, "atislar": [(an, açı)]}."""
    x, y = iz.p(*ks["konum"])
    kapan = z.sinus(z.aralik(t, 0.2, sure * 0.4))
    r = (330 - 185 * kapan) * u
    # surlar
    ctx.save()
    ctx.arc(x, y, 62 * u, 0, 2 * math.pi)
    ctx.set_source_rgba(1, 0.96, 0.86, 0.85)
    ctx.set_line_width(18 * u)
    ctx.stroke_preserve()
    ctx.set_source_rgba(0.55, 0.47, 0.36, 0.95)
    ctx.set_line_width(12 * u)
    ctx.stroke()
    for k in range(24):   # mazgallar
        a = k / 24 * 2 * math.pi
        ctx.rectangle(x + math.cos(a) * 68 * u - 4 * u, y + math.sin(a) * 68 * u - 4 * u, 8 * u, 8 * u)
    ctx.set_source_rgba(0.42, 0.35, 0.26, 0.95)
    ctx.fill()
    ctx.restore()
    dus = ks["dustu"] and t > sure * 0.78
    merkez_renk = ks["renk"] if dus else (0.35, 0.33, 0.40)
    z.yuzey_ciz(ctx, z.rozet("kale", int(92 * u), merkez_renk), x, y, 1.0,
                z.zipla(z.aralik(t, 0.1, 0.5)) * (1 + 0.12 * z.zipla(z.aralik(t, sure * 0.78, 0.4)) if dus else 1))
    # kuşatan halka: çadır/birlikler
    alfa = z.kis(z.aralik(t, 0.1, 0.5))
    for k in range(14):   # kuşatma ordusu: çadırlar ve sancaklar
        a = k / 14 * 2 * math.pi + 0.05 * math.sin(t * 0.8)
        bx, by = x + math.cos(a) * r, y + math.sin(a) * r * 0.92
        cadir_ciz(ctx, bx, by, ks["renk"], u, alfa, bayrak=(k % 3 == 0))
    # top atışları: namlu parlaması → yay çizen gülle → surda duman
    for an, a in ks["atislar"]:
        g = t - an
        if g < 0 or g > 1.6:
            continue
        bx, by = x + math.cos(a) * r, y + math.sin(a) * r * 0.92
        hx, hy = x + math.cos(a) * 70 * u, y + math.sin(a) * 70 * u
        parlama(ctx, bx, by, u, g, 55)
        if g < 0.5:
            k = g / 0.5
            gx = bx + (hx - bx) * k
            gy = by + (hy - by) * k - math.sin(k * math.pi) * 60 * u
            ctx.arc(gx, gy, 6 * u, 0, 2 * math.pi)
            ctx.set_source_rgb(0.12, 0.1, 0.08)
            ctx.fill()
        toz(ctx, hx, hy, u, g - 0.5, int(an * 100), adet=8, yaricap=50)


def ticaret_ciz(ctx, pts, ikon_ad, u, t, renk=(0.86, 0.66, 0.22)):
    """Rota boyunca sürekli ilerleyen 3 kervan (döngü)."""
    if len(pts) < 2:
        return
    for k in range(3):
        f = ((t * 0.09) + k / 3) % 1.0
        _, uc, _aci = z.yol_kesiti(pts, f)
        al = min(1.0, f / 0.08, (1 - f) / 0.08)
        z.yuzey_ciz(ctx, z.rozet(ikon_ad or "kervan", int(62 * u), renk), uc[0], uc[1] - 36 * u, max(0.0, al))
