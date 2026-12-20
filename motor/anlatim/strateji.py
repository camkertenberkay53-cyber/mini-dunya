"""Faz-148/6: STRATEJİ LABORATUVARI — bir seferi/savaşı ayrı katmanlarda açar: ARAZİ → ORDULAR → İKMAL → KARARLAR.
Her öğe bir KANIT etiketi taşır ve ekranda kesin ayrışır:
  belgeli  — kaynak kartıyla desteklenen; dolu çizgi + yeşil "BELGELİ" çipi
  varsayim — yorum/olası senaryo; kesik çizgi + taralı + kırmızı "VARSAYIM" çipi
Arazi: Natural Earth coğrafi bölgeler (sıradağ, plato, çöl; gerçek adlarıyla) + zirve noktaları.

  {"tur": "strateji", "baslik": "MOHAÇ 1526: KARARLAR", "bolge": [14, 42, 24, 49],
   "taraflar": [{"ad": "Osmanlı", "renk": "#c0392b"}, {"ad": "Macar", "renk": "#2e86de"}],
   "ordular": [{"ad": "Osmanlı ordusu", "taraf": 0, "lon": 20.4, "lat": 44.8, "hedef": [18.7, 45.98],
                "kanit": "belgeli", "kaynak": "k1"}],
   "ikmal": [{"taraf": 0, "yol": [[28.9, 41.0], [21.0, 42.7], [20.4, 44.8]], "kanit": "belgeli", "kaynak": "k2"}],
   "kararlar": [{"metin": "Tuna nehri köprüyle geçilir", "lon": 19.3, "lat": 45.3, "kanit": "belgeli", "kaynak": "k3"},
                {"metin": "Macar ordusu Budin'de beklese ne olurdu?", "kanit": "varsayim"}]}
"""
from __future__ import annotations

import math
from functools import lru_cache

import cairo

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go
from motor.anlatim import sahneler

KATMAN_ADI = {"arazi": "ARAZİ", "ordular": "ORDULAR", "ikmal": "İKMAL HATLARI", "kararlar": "KARARLAR"}
ARAZI_SINIF = {"Range/mtn": "sıradağ", "Plateau": "plato", "Desert": "çöl", "Plain": "ova", "Basin": "havza",
               "Lowland": "alçak ova", "Valley": "vadi", "Foothills": "etek"}


def _hex(r):
    try:
        r = str(r).lstrip("#")
        return tuple(int(r[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except (ValueError, TypeError):
        return None


@lru_cache(maxsize=8)
def arazi(bolge: tuple):
    from shapely.geometry import box, shape
    from motor.anlatim import cografya as cg
    kutu = box(*bolge)
    bolgeler, zirveler = [], []
    for f in cg.ne("ne_10m_geography_regions_polys")["features"]:
        p = f["properties"]
        sinif = ARAZI_SINIF.get(p.get("featurecla") or p.get("FEATURECLA"))
        if not sinif or not f.get("geometry"):
            continue
        g = shape(f["geometry"]).buffer(0)
        if g.intersects(kutu):
            bolgeler.append((g.intersection(kutu), sinif, p.get("NAME_TR") or p.get("NAME") or ""))
    for f in cg.ne("ne_10m_geography_regions_elevation_points")["features"]:
        p = f["properties"]
        lo, la = f["geometry"]["coordinates"][:2]
        if bolge[0] <= lo <= bolge[2] and bolge[1] <= la <= bolge[3]:
            zirveler.append((lo, la, p.get("name_tr") or p.get("name") or "", p.get("elevation")))
    return bolgeler, zirveler


EN_AZ_GEN, EN_AZ_YUK = 2.6, 1.7   # derece — daha dar kutuda arazi/kıyı verisi seyrek, kare boş kalıyordu (Faz-153)


def bolge_genislet(b: tuple) -> tuple:
    """Faz-153: kale/şehir ölçeğinde (ör. 0,4°×0,2°) verilen bölge, merkez korunarak okunur ölçeğe açılır."""
    b0, b1, b2, b3 = b
    if b2 < b0:
        b0, b2 = b2, b0
    if b3 < b1:
        b1, b3 = b3, b1
    cx, cy = (b0 + b2) / 2, (b1 + b3) / 2
    gx, gy = max(b2 - b0, EN_AZ_GEN), max(b3 - b1, EN_AZ_YUK)
    return (round(cx - gx / 2, 3), round(cy - gy / 2, 3), round(cx + gx / 2, 3), round(cy + gy / 2, 3))


class Strateji(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        try:
            self.bolge = tuple(float(v) for v in spec["bolge"])
        except (KeyError, TypeError, ValueError):
            self.bolge = (14, 40, 30, 48)
        self.bolge = bolge_genislet(self.bolge)
        self.taraflar = []
        for i, t in enumerate((spec.get("taraflar") or [])[:4]):
            self.taraflar.append((str(t.get("ad") or f"Taraf {i + 1}"),
                                  _hex(t.get("renk")) or z.DEVLET_RENKLERI[i % len(z.DEVLET_RENKLERI)]))
        if not self.taraflar:
            self.taraflar = [("Taraf 1", (0.80, 0.25, 0.20)), ("Taraf 2", (0.20, 0.50, 0.85))]
        self.ordular = list((spec.get("ordular") or [])[:8])
        self.ikmal = list((spec.get("ikmal") or [])[:6])
        self.kararlar = list((spec.get("kararlar") or [])[:5])
        istenen = [k for k in (spec.get("katmanlar") or list(KATMAN_ADI)) if k in KATMAN_ADI]
        self.katmanlar = istenen or list(KATMAN_ADI)
        self.dur = (self.sure - 0.5) / len(self.katmanlar)
        bw, bh = self.bolge[2] - self.bolge[0], self.bolge[3] - self.bolge[1]
        mw = w * (0.96 if self.dikey else 0.70)
        mh = mw * bh / bw / math.cos(math.radians((self.bolge[1] + self.bolge[3]) / 2))
        lim = h * (0.40 if self.dikey else 0.74)
        if mh > lim:
            mw, mh = mw * lim / mh, lim
        self.H = go.Harita(self.bolge, ((w - mw) / 2 if self.dikey else w * 0.02, h * (0.15 if self.dikey else 0.14),
                                        mw, mh))
        try:
            self.arazi = arazi(self.bolge)
        except Exception:   # noqa: BLE001
            self.arazi = ([], [])
        self.sesler = [(0.0, "vuus")] + [(0.3 + i * self.dur, "pop") for i in range(1, len(self.katmanlar))]

    def _a(self, katman, t):
        if katman not in self.katmanlar:
            return 0.0
        return z.cikis(z.aralik(t, 0.3 + self.katmanlar.index(katman) * self.dur, 0.6))

    def _taraf(self, i):
        try:
            return self.taraflar[int(i)]
        except (TypeError, ValueError, IndexError):
            return self.taraflar[0]

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h, (0.09, 0.10, 0.09), (0.02, 0.03, 0.02))
        go.baslik(ctx, self, t, self.s.get("baslik"))
        self.H.taban(ctx, kara=(0.30, 0.31, 0.26), deniz=(0.10, 0.17, 0.24), kiyi=(0.6, 0.65, 0.7), cozunurluk=0.7)
        ctx.save()
        ctx.rectangle(self.H.x, self.H.y, self.H.w, self.H.h)
        ctx.clip()
        a = self._a("arazi", t)
        if a > 0:
            self._arazi(ctx, a)
        a = self._a("ikmal", t)
        if a > 0:
            self._ikmal(ctx, t, a)
        a = self._a("ordular", t)
        if a > 0:
            self._ordular(ctx, t, a)
        ctx.restore()
        a = self._a("kararlar", t)
        if a > 0:
            self._kararlar(ctx, t, a)
        self._katman_yigini(ctx, t)
        go.cipler(ctx, self, [("BELGELİ", go.BELGE), ("VARSAYIM", go.VARSAYIM), ("NATURAL EARTH ARAZİ", go.VERI)])

    def _arazi(self, ctx, a):
        u = self.u
        bolgeler, zirveler = self.arazi
        for g, sinif, ad in bolgeler:
            for poli in getattr(g, "geoms", [g]):
                if poli.geom_type != "Polygon":
                    continue
                ctx.new_path()
                for k, (lo, la) in enumerate(poli.exterior.coords):
                    (ctx.move_to if k == 0 else ctx.line_to)(*self.H.xy(lo, la))
                ctx.close_path()
                renk = {"sıradağ": (0.55, 0.45, 0.35), "plato": (0.6, 0.55, 0.4), "çöl": (0.85, 0.72, 0.45)}.get(
                    sinif, (0.45, 0.55, 0.40))
                ctx.set_source_rgba(*renk, 0.40 * a)
                ctx.fill_preserve()
                ctx.save()
                ctx.clip()
                if sinif == "sıradağ":   # dağ taraması
                    ctx.set_source_rgba(0.9, 0.85, 0.75, 0.13 * a)
                    ctx.set_line_width(1.0 * u)
                    x0, y0, x1, y1 = (*self.H.xy(*poli.bounds[:2]), *self.H.xy(*poli.bounds[2:]))
                    yy = min(y0, y1)
                    while yy < max(y0, y1):
                        xx = min(x0, x1)
                        while xx < max(x0, x1):
                            ctx.move_to(xx, yy + 6 * u)
                            ctx.line_to(xx + 5 * u, yy)
                            ctx.line_to(xx + 10 * u, yy + 6 * u)
                            xx += 26 * u
                        yy += 20 * u
                    ctx.stroke()
                ctx.restore()
            if ad and g.area > (self.bolge[2] - self.bolge[0]) * (self.bolge[3] - self.bolge[1]) * 0.02:
                c = g.representative_point()
                ys = z.yazi(z.buyuk(ad), int(15 * u), "kalin", (0.95, 0.92, 0.85), golge=int(2 * u),
                            harf_araligi=int(2 * u))
                z.yuzey_ciz(ctx, ys, *self.H.xy(c.x, c.y), 0.8 * a)
        for lo, la, ad, yuk in zirveler[:6]:
            x, y = self.H.xy(lo, la)
            ctx.set_source_rgba(1, 1, 1, 0.9 * a)
            ctx.move_to(x, y - 6 * u)
            ctx.line_to(x + 5 * u, y + 3 * u)
            ctx.line_to(x - 5 * u, y + 3 * u)
            ctx.close_path()
            ctx.fill()

    def _kanit_cizgisi(self, ctx, kanit):
        u = self.u
        if kanit == "belgeli":
            ctx.set_dash([])
        else:
            ctx.set_dash([10 * u, 7 * u])

    def _ikmal(self, ctx, t, a):
        u = self.u
        for k, ik in enumerate(self.ikmal):
            ad, renk = self._taraf(ik.get("taraf", 0))
            yol = [self.H.xy(float(p[0]), float(p[1])) for p in ik.get("yol") or [] if len(p) >= 2]
            if len(yol) < 2:
                continue
            ctx.set_source_rgba(*z.acik(renk, 0.25), 0.9 * a)
            ctx.set_line_width(4 * u)
            self._kanit_cizgisi(ctx, ik.get("kanit"))
            ctx.move_to(*yol[0])
            for p in yol[1:]:
                ctx.line_to(*p)
            ctx.stroke()
            ctx.set_dash([])
            # ikmal akışı: hat boyunca kayan kareler
            uz = [math.dist(p, q) for p, q in zip(yol, yol[1:])]
            top = sum(uz) or 1
            for j in range(6):
                d = ((t * 60 * u + j * top / 6) % top)
                for (p, q), l in zip(zip(yol, yol[1:]), uz):
                    if d <= l:
                        f = d / max(l, 1e-6)
                        x, y = p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f
                        ctx.set_source_rgba(1, 1, 1, 0.9 * a)
                        ctx.rectangle(x - 3 * u, y - 3 * u, 6 * u, 6 * u)
                        ctx.fill()
                        break
                    d -= l

    def _ordular(self, ctx, t, a):
        u = self.u
        etiketler = []
        for k, o in enumerate(self.ordular):
            try:
                x, y = self.H.xy(float(o["lon"]), float(o["lat"]))
            except (KeyError, TypeError, ValueError):
                continue
            ad, renk = self._taraf(o.get("taraf", 0))
            belgeli = o.get("kanit") == "belgeli"
            hedef = o.get("hedef")
            if hedef and len(hedef) >= 2:
                hx, hy = self.H.xy(float(hedef[0]), float(hedef[1]))
                ilerle = z.yumusak(z.aralik(t, 0.3 + self.katmanlar.index("ordular") * self.dur + 0.4, self.dur * 0.8))
                ctx.set_source_rgba(*renk, 0.9 * a)
                ctx.set_line_width(5 * u)
                self._kanit_cizgisi(ctx, o.get("kanit"))
                cx, cy = go.yay(ctx, (x, y), (hx, hy), egim=0.12, ilerleme=max(0.02, ilerle))
                ctx.stroke()
                ctx.set_dash([])
                q = max(0.02, ilerle)   # birlik simgesi yay boyunca ilerler
                x, y = ((1 - q) ** 2 * x + 2 * (1 - q) * q * cx + q * q * hx,
                        (1 - q) ** 2 * y + 2 * (1 - q) * q * cy + q * q * hy)
                if ilerle > 0.95:   # ok başı
                    aci = math.atan2(hy - cy, hx - cx)
                    ctx.move_to(hx, hy)
                    ctx.line_to(hx - 16 * u * math.cos(aci - 0.4), hy - 16 * u * math.sin(aci - 0.4))
                    ctx.line_to(hx - 16 * u * math.cos(aci + 0.4), hy - 16 * u * math.sin(aci + 0.4))
                    ctx.close_path()
                    ctx.fill()
            # birlik simgesi: NATO tarzı dikdörtgen; varsayım → taralı
            bw, bh = 34 * u, 22 * u
            ctx.rectangle(x - bw / 2, y - bh / 2, bw, bh)
            ctx.set_source_rgba(*renk, 0.95 * a)
            ctx.fill_preserve()
            if not belgeli:
                ctx.save()
                ctx.clip_preserve()
                ctx.set_source_rgba(1, 1, 1, 0.45 * a)
                ctx.set_line_width(2 * u)
                for k2 in range(-3, 6):
                    ctx.move_to(x - bw / 2 + k2 * 8 * u, y + bh / 2)
                    ctx.line_to(x - bw / 2 + k2 * 8 * u + bh, y - bh / 2)
                ctx.stroke()
                ctx.restore()
            ctx.set_source_rgba(1, 1, 1, a)
            ctx.set_line_width(2 * u)
            ctx.stroke()
            ctx.move_to(x - bw / 2, y - bh / 2)
            ctx.line_to(x + bw / 2, y + bh / 2)
            ctx.move_to(x + bw / 2, y - bh / 2)
            ctx.line_to(x - bw / 2, y + bh / 2)
            ctx.stroke()
            etiketler.append((x, y, bw, bh, str(o.get("ad") or ad), belgeli))
        # etiketler: önce bütün simgeler engel; sonra her etikete çakışmayan en yakın yer (gerekirse kılavuz çizgi)
        engel = [(x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2) for x, y, bw, bh, _, _ in etiketler]
        for x, y, bw, bh, metin, belgeli in etiketler:
            ys = z.yazi(metin, int(17 * u), "kalin", (1, 1, 1), golge=int(3 * u))
            ew, eh = max(ys.get_width(), 90 * u) + 10 * u, ys.get_height() + 34 * u
            secim = None
            for r in (1.0, 2.2, 3.4):
                for aci in (-90, 90, 0, 180, -45, -135, 45, 135):
                    kx = x + math.cos(math.radians(aci)) * (bw / 2 + ew / 2) * r
                    ky = y + math.sin(math.radians(aci)) * (bh / 2 + eh / 2) * r
                    kutu = (kx - ew / 2, ky - eh / 2, kx + ew / 2, ky + eh / 2)
                    if not any(kutu[0] < b[2] and b[0] < kutu[2] and kutu[1] < b[3] and b[1] < kutu[3] for b in engel):
                        secim = (kx, ky, kutu, r)
                        break
                if secim:
                    break
            if not secim:
                secim = (x, y - bh / 2 - eh / 2, None, 1.0)
            kx, ky, kutu, r = secim
            if kutu:
                engel.append(kutu)
            if r > 1:
                ctx.set_source_rgba(1, 1, 1, 0.6 * a)
                ctx.set_line_width(1.4 * u)
                ctx.move_to(x, y)
                ctx.line_to(kx, ky)
                ctx.stroke()
            z.yuzey_ciz(ctx, ys, kx, ky - 9 * u, a)
            go.cip(ctx, kx - 40 * u, ky + 4 * u, "BELGELİ" if belgeli else "VARSAYIM",
                   go.BELGE if belgeli else go.VARSAYIM, u, boy=12, a=a)

    def _kararlar(self, ctx, t, a):
        w, h, u = self.w, self.h, self.u
        y = self.H.y + self.H.h + 24 * u
        bas = 0.3 + self.katmanlar.index("kararlar") * self.dur
        for k, kr in enumerate(self.kararlar):
            ak = z.cikis(z.aralik(t, bas + k * 0.5, 0.4))
            if ak <= 0:
                continue
            belgeli = kr.get("kanit") == "belgeli"
            renk = go.BELGE if belgeli else go.VARSAYIM
            ys = z.yazi(f"{k + 1}. {kr.get('metin', '')}", int(19 * u), "orta", (1, 1, 1), en_genis=int(w * 0.62))
            kh = ys.get_height() + 16 * u
            ctx.set_source_rgba(0.08, 0.09, 0.10, 0.85 * ak)
            ctx.rectangle(w * 0.04, y, w * 0.92, kh)
            ctx.fill()
            ctx.set_source_rgba(*renk, ak)
            ctx.rectangle(w * 0.04, y, 6 * u, kh)
            ctx.fill()
            if not belgeli:
                ctx.set_dash([6 * u, 4 * u])
                ctx.set_line_width(1.5 * u)
                ctx.rectangle(w * 0.04, y, w * 0.92, kh)
                ctx.stroke()
                ctx.set_dash([])
            z.yuzey_ciz(ctx, ys, w * 0.07 + ys.get_width() / 2, y + kh / 2, ak)
            go.cip(ctx, w * 0.96 - 110 * u, y + kh / 2 - 12 * u, "BELGELİ" if belgeli else "VARSAYIM", renk, u, boy=13,
                   a=ak)
            if kr.get("lon") is not None and kr.get("lat") is not None:
                try:
                    mx, my = self.H.xy(float(kr["lon"]), float(kr["lat"]))
                    ctx.set_source_rgba(*renk, ak)
                    ctx.arc(mx, my, 13 * u, 0, 2 * math.pi)
                    ctx.fill()
                    yn = z.yazi(str(k + 1), int(16 * u), "kalin", (0.05, 0.05, 0.05))
                    z.yuzey_ciz(ctx, yn, mx, my, ak)
                except (TypeError, ValueError):
                    pass
            y += kh + 8 * u

    def _katman_yigini(self, ctx, t):
        """Sağ üstte katman listesi: açılan katman işaretlenir (laboratuvar paneli)."""
        u = self.u
        x = self.H.x + self.H.w - 150 * u
        y = self.H.y + 10 * u
        for k in self.katmanlar:
            a = self._a(k, t)
            ctx.set_source_rgba(0.05, 0.06, 0.07, 0.75)
            ctx.rectangle(x, y, 140 * u, 26 * u)
            ctx.fill()
            ctx.set_source_rgba(0.4 + 0.6 * a, 0.9, 0.5 + 0.2 * a, 0.3 + 0.7 * a)
            ctx.rectangle(x + 6 * u, y + 7 * u, 12 * u, 12 * u)
            ctx.fill()
            ys = z.yazi(KATMAN_ADI[k], int(14 * u), "kalin", (1, 1, 1) if a > 0.5 else (0.6, 0.6, 0.6))
            z.yuzey_ciz(ctx, ys, x + 26 * u + ys.get_width() / 2, y + 13 * u, 1)
            y += 30 * u


def denetle(sahneler_: list[dict], kimlikler: set) -> list[str]:
    h = []
    for i, s_ in enumerate(sahneler_, 1):
        if s_.get("tur") != "strateji":
            continue
        for grup in ("ordular", "ikmal", "kararlar"):
            for o in s_.get(grup) or []:
                k = o.get("kanit")
                if k not in ("belgeli", "varsayim"):
                    h.append(f"sahne {i}: strateji '{grup}' öğesinde 'kanit' yok (belgeli / varsayim)")
                elif k == "belgeli" and o.get("kaynak") not in kimlikler:
                    h.append(f"sahne {i}: strateji '{grup}' öğesi 'belgeli' ama kaynak kartı yok — kart ver ya da "
                             "'varsayim' yap")
    return h


def kaydet():
    sahneler.TURLER.setdefault("strateji", Strateji)


kaydet()
