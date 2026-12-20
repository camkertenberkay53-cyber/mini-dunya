"""Faz-148/5: ZAMAN KATMANLARI — aynı coğrafya, kamera sabit; yüzyıllar katman katman çözülerek değişir.

Veri: historical-basemaps anlık sınır kesitleri (yalnız veride bulunan yıllar; ara yıl uydurulmaz — istenen yıl en
yakın ÖNCEKİ kesite oturur ve ekranda gerçek kesit yılı yazar). Vurgulanan devletler Türkçe adlarıyla, diğerleri gri.
"odak" noktası (ör. İstanbul) her kesitte kimin sınırları içinde kaldığını HESAPLAR (nokta-çokgen testi).
Alt şerit: jeolojik katman gibi üst üste dizilen yıllar; o anki katman parlar.

  {"tur": "zaman_katman", "baslik": "İSTANBUL KİMİN ELİNDEYDİ?", "bolge": [18, 34, 46, 47],
   "yillar": [1100, 1200, 1300, 1400, 1500, 1600],
   "devletler": ["Bizans", "Osmanlı", "Anadolu Selçuklu", "Latin İmparatorluğu"],
   "odak": {"ad": "İstanbul", "lon": 28.98, "lat": 41.01, "sahipler": {"1100": "Bizans", "1453": "Osmanlı"},
            "kaynak": "k2"}}
"odak.sahipler" (yıl → devlet, kaynak kartından) verilirse o kullanılır; verilmezse sınır verisinden nokta testi —
nokta hiçbir çokgende değilse "belirsiz" yazar, en yakın devlete atamaz.
"""
from __future__ import annotations

import math
from functools import lru_cache

import cairo

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go
from motor.anlatim import sahneler


@lru_cache(maxsize=64)
def kesit(yil: int, bolge: tuple, devletler: tuple):
    """[(geometri, vurgu_indeksi|None, ad, hassasiyet)] — bölgeye kırpılmış."""
    from shapely.geometry import box, shape
    from motor.anlatim import cografya as cg
    kutu = box(*bolge)
    d = cg.devletler_yili(yil)
    vurgu = {}
    for i, ad in enumerate(devletler):
        try:
            g, _, _ = cg._devlet_dilimde(ad, yil)
            vurgu[i] = g.intersection(kutu)
        except Exception:   # noqa: BLE001 — o kesitte yok
            continue
    out = []
    for f in d["features"]:
        if not f.get("geometry"):
            continue
        try:
            g = shape(f["geometry"]).buffer(0)
        except Exception:   # noqa: BLE001
            continue
        if not g.intersects(kutu):
            continue
        g = g.intersection(kutu)
        p = f["properties"]
        out.append((g, None, p.get("NAME") or "", p.get("BORDERPRECISION") or 1))
    out += [(g, i, devletler[i], 1) for i, g in vurgu.items() if not g.is_empty]
    return out


def sahip(yil: int, bolge: tuple, devletler: tuple, lon: float, lat: float):
    from shapely.geometry import Point
    nok = Point(lon, lat)
    parcalar = list(reversed(kesit(yil, bolge, devletler)))   # vurgulananlar önce
    for g, i, ad, _ in parcalar:
        if g.contains(nok):
            return ad, i
    # nokta hiçbir çokgende değilse (kaba kıyı / eksik veri) TAHMİN YAPILMAZ — en yakın çokgen yanıltabilir
    # (ör. 1400 kesitinde Konstantinopolis Bizans çokgeninde değil; en yakını Osmanlı → yanlış olurdu)
    return None, None


def kadrajla(bolge: tuple, odak: dict | None, oran: float) -> tuple:
    """Faz-160: bölgeyi panel oranına (genişlik/yükseklik, piksel) getirir; odak varsa tam ortaya alır. Bölge yalnız
    BÜYÜR (verilen alan hep görünür kalır)."""
    import math as _m
    x0, y0, x1, y1 = bolge
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    try:
        if odak and odak.get("lon") is not None:
            cx, cy = float(odak["lon"]), float(odak["lat"])
    except (TypeError, ValueError):
        pass
    yg = max(cx - x0, x1 - cx, 0.5)   # odağa göre yarım genişlik (derece)
    yy = max(cy - y0, y1 - cy, 0.3)
    k = _m.cos(_m.radians(cy))
    # piksel oranı: (2*yg*k) / (2*yy) = oran
    if yg * k / yy > oran:
        yy = yg * k / oran
    else:
        yg = yy * oran / k
    return (round(cx - yg, 3), round(max(-85.0, cy - yy), 3), round(cx + yg, 3), round(min(85.0, cy + yy), 3))


class ZamanKatman(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        from motor.anlatim import cografya as cg
        try:
            self.bolge = tuple(float(v) for v in spec.get("bolge") or (18, 34, 46, 47))
        except (TypeError, ValueError):
            self.bolge = (18, 34, 46, 47)
        istenen = [int(y) for y in (spec.get("yillar") or [1200, 1300, 1400, 1500]) if str(y).lstrip("-").isdigit()]
        self.yillar = sorted({cg.hb_yili(y) for y in istenen})[:8] or [cg.hb_yili(1500)]
        self.devletler = tuple(str(d) for d in (spec.get("devletler") or [])[:6])
        self.odak = spec.get("odak") if isinstance(spec.get("odak"), dict) else None
        if self.dikey:   # Faz-160: dikey ekranda harita paneli dolu (0,46h) ve odak tam ortada
            self.bolge = kadrajla(self.bolge, self.odak, w * 0.96 / (h * 0.46))
        bw, bh = self.bolge[2] - self.bolge[0], self.bolge[3] - self.bolge[1]
        mw = w * (0.96 if self.dikey else 0.66)
        mh = mw * bh / bw / math.cos(math.radians((self.bolge[1] + self.bolge[3]) / 2))
        lim = h * (0.46 if self.dikey else 0.74)
        if mh > lim:
            mw, mh = mw * lim / mh, lim
        self.H = go.Harita(self.bolge, ((w - mw) / 2 if self.dikey else w * 0.03, h * (0.135 if self.dikey else 0.14),
                                        mw, mh))
        self.renk = [z.ADLI_RENK.get(cg.sade(a), z.DEVLET_RENKLERI[i % len(z.DEVLET_RENKLERI)])
                     for i, a in enumerate(self.devletler)]
        self.yuzeyler = {}
        self.dur = (self.sure - 0.6) / len(self.yillar)
        self.sesler = [(0.0, "vuus")] + [(0.3 + i * self.dur, "pop") for i in range(1, len(self.yillar))]

    def _yuzey(self, yil):
        if yil in self.yuzeyler:
            return self.yuzeyler[yil]
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(self.w), int(self.h))
        c = cairo.Context(srf)
        u = self.u
        try:
            parcalar = kesit(yil, self.bolge, self.devletler)
        except Exception:   # noqa: BLE001
            parcalar = []
        for g, i, ad, hass in parcalar:
            for poli in getattr(g, "geoms", [g]):
                if poli.geom_type != "Polygon":
                    continue
                c.new_path()
                for halka in [poli.exterior, *poli.interiors]:
                    for k, (lo, la) in enumerate(halka.coords):
                        (c.move_to if k == 0 else c.line_to)(*self.H.xy(lo, la))
                    c.close_path()
                c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
                if i is None:
                    c.set_source_rgba(0.45, 0.45, 0.48, 0.35)
                else:
                    c.set_source_rgba(*self.renk[i], 0.82)
                c.fill_preserve()
                c.set_source_rgba(1, 1, 1, 0.55 if i is not None else 0.18)
                c.set_line_width((1.6 if i is not None else 0.8) * u)
                if hass and hass < 2 and i is not None:
                    c.set_dash([6 * u, 4 * u])   # BORDERPRECISION 1: yaklaşık sınır
                c.stroke()
                c.set_dash([])
        self.yuzeyler[yil] = srf
        return srf

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h, (0.10, 0.09, 0.08), (0.03, 0.03, 0.03))
        go.baslik(ctx, self, t, self.s.get("baslik"))
        self.H.taban(ctx, kara=(0.22, 0.21, 0.19), deniz=(0.07, 0.11, 0.16), kiyi=(0.5, 0.55, 0.6), cozunurluk=0.7)
        p = max(0.0, (t - 0.3) / self.dur)
        i = min(int(p), len(self.yillar) - 1)
        f = z.yumusak(min(1.0, max(0.0, (p - i - 0.65) / 0.35))) if i + 1 < len(self.yillar) else 0.0
        ctx.save()
        ctx.rectangle(self.H.x, self.H.y, self.H.w, self.H.h)
        ctx.clip()
        ctx.set_source_surface(self._yuzey(self.yillar[i]), 0, 0)
        ctx.paint_with_alpha(1 - f)
        if f > 0:
            ctx.set_source_surface(self._yuzey(self.yillar[i + 1]), 0, 0)
            ctx.paint_with_alpha(f)
        ctx.restore()
        yil = self.yillar[i + 1] if f > 0.5 else self.yillar[i]
        # odak noktası: sabit hedef + o kesitteki sahibi (hesaplanır)
        if self.odak:
            try:
                ox, oy = self.H.xy(float(self.odak["lon"]), float(self.odak["lat"]))
                elle = {int(k): v for k, v in (self.odak.get("sahipler") or {}).items() if str(k).lstrip("-").isdigit()}
                if elle:   # kaynak kartından verilen sahiplik önceliklidir (kesit yılına en yakın önceki kayıt)
                    onceki = [k for k in elle if k <= yil]
                    ad = elle[max(onceki)] if onceki else None
                    vi = self.devletler.index(ad) if ad in self.devletler else None
                else:
                    ad, vi = sahip(yil, self.bolge, self.devletler, float(self.odak["lon"]), float(self.odak["lat"]))
            except (KeyError, TypeError, ValueError):
                ad, vi, ox, oy = None, None, None, None
            if ox is not None:
                ctx.set_source_rgba(1, 1, 1, 0.95)
                ctx.set_line_width(2 * u)
                for r in (8, 16):
                    ctx.arc(ox, oy, r * u, 0, 2 * math.pi)
                    ctx.stroke()
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ctx.move_to(ox + dx * 18 * u, oy + dy * 18 * u)
                    ctx.line_to(ox + dx * 28 * u, oy + dy * 28 * u)
                ctx.stroke()
                if self.odak.get("ad"):   # Faz-160: odak haritada adıyla görünür (yalnız nişangâh değil)
                    ys_ = z.yazi(str(self.odak["ad"]).upper(), int(24 * u), "kalin", (1, 1, 1))
                    z.yuzey_ciz(ctx, ys_, ox, oy - 44 * u, 1)
                metin = (f"{self.odak.get('ad', '')}: {ad}" if ad
                         else f"{self.odak.get('ad', '')}: sınır verisinde belirsiz")
                ys = z.yazi(metin, int(26 * u), "kalin", (1, 1, 1), golge=int(3 * u))
                z.yuzey_ciz(ctx, ys, w / 2, self.H.y + self.H.h + 36 * u, 1)
        # lejant (vurgulanan devletler)
        ly = self.H.y + self.H.h + 72 * u
        x = w * 0.06
        for ad, renk in zip(self.devletler, self.renk):
            ys = z.yazi(ad, int(18 * u), "orta", (1, 1, 1))
            if x + ys.get_width() + 30 * u > w * 0.96:
                x, ly = w * 0.06, ly + 30 * u
            ctx.set_source_rgba(*renk, 1)
            ctx.rectangle(x, ly - 7 * u, 14 * u, 14 * u)
            ctx.fill()
            z.yuzey_ciz(ctx, ys, x + 20 * u + ys.get_width() / 2, ly, 1)
            x += ys.get_width() + 40 * u
        self._serit(ctx, i, f)
        go.cipler(ctx, self, [("TARİHÎ SINIR VERİSİ", go.BELGE), ("KESİK ÇİZGİ: YAKLAŞIK SINIR", go.TEMSILI)])

    def _serit(self, ctx, i, f):
        """Jeolojik katman şeridi: yıllar alttan üste; o anki katman parlak."""
        w, h, u = self.w, self.h, self.u
        n = len(self.yillar)
        x0, gen = (w * 0.06, w * 0.88) if self.dikey else (w * 0.72, w * 0.25)
        alt = h * 0.70 if self.dikey else self.H.y + self.H.h
        kat = (h * 0.06 if self.dikey else self.H.h * 0.9) / n
        for k, y in enumerate(self.yillar):
            yy = alt - (k + 1) * kat
            parlak = (1 - f) if k == i else (f if k == i + 1 else 0)
            ctx.set_source_rgba(0.55 + 0.4 * parlak, 0.45 + 0.35 * parlak, 0.32 + 0.1 * parlak, 0.35 + 0.6 * parlak)
            ctx.rectangle(x0, yy + 1 * u, gen, kat - 2 * u)
            ctx.fill()
            ys = z.yazi(f"{y}" if y > 0 else f"MÖ {-y}", int(min(20, kat / u * 0.6) * u), "kalin",
                        (1, 1, 1) if parlak > 0.5 else (0.85, 0.8, 0.75))
            z.yuzey_ciz(ctx, ys, x0 + 14 * u + ys.get_width() / 2, yy + kat / 2, 0.6 + 0.4 * parlak)


def kaydet():
    sahneler.TURLER.setdefault("zaman_katman", ZamanKatman)


kaydet()
