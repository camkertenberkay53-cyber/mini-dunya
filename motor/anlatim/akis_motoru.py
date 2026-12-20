"""Faz-148/3: CANLI DÜNYA AKIŞ MOTORU — büyük ölçekli hareketleri GERÇEK veriyle canlandırır.

model "ucus": dünya hava yolu ağı — OpenFlights rota veritabanı (2014 anlık görüntüsü, ODbL; jpatokal/openflights).
       Her havalimanı çifti büyük daire yayı; seçilen rotalarda akan uçak parçacıkları; "odak" (IATA kodu, ör. IST)
       verilirse o merkezin bağlantıları vurgulanır ve sayılır.
model "nufus": dünyanın şehirleri — Natural Earth yerleşim yerleri (pop_max); parlayan noktalar nüfusla ölçekli,
       en kalabalık şehirler sırayla etiketlenir.

  {"tur": "akis", "model": "ucus", "baslik": "DÜNYANIN HAVA YOLU AĞI", "odak": "IST"}
"""
from __future__ import annotations

import csv
import io
import math
import urllib.request
from functools import lru_cache
from pathlib import Path

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go
from motor.anlatim import sahneler

OF_URL = "https://raw.githubusercontent.com/jpatokal/openflights/master/data/{ad}.dat"


class AkisHatasi(RuntimeError):
    pass


def _onbellek() -> Path:
    from motor.anlatim import cografya as cg
    return cg._kok() / "akis"


def _indir(ad: str) -> str:
    hedef = _onbellek() / f"{ad}.dat"
    if hedef.exists():
        return hedef.read_text(encoding="utf-8", errors="replace")
    hedef.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(OF_URL.format(ad=ad), timeout=120) as r:
            veri = r.read()
    except Exception as e:   # noqa: BLE001
        raise AkisHatasi(f"OpenFlights {ad} indirilemedi: {type(e).__name__}") from None
    gecici = hedef.with_suffix(".tmp")
    gecici.write_bytes(veri)
    gecici.replace(hedef)
    return veri.decode("utf-8", errors="replace")


@lru_cache(maxsize=1)
def ucus_agi():
    """(havalimanları {id: (iata, şehir, lon, lat)}, benzersiz çiftler [(a, b)], havalimanı başına bağlantı sayısı)."""
    ap = {}
    for s in csv.reader(io.StringIO(_indir("airports"))):
        try:
            ap[s[0]] = (s[4] if s[4] != "\\N" else "", s[2], float(s[7]), float(s[6]))
        except (IndexError, ValueError):
            continue
    ciftler = set()
    for s in csv.reader(io.StringIO(_indir("routes"))):
        if len(s) > 5 and s[3] in ap and s[5] in ap and s[3] != s[5]:
            ciftler.add(tuple(sorted((s[3], s[5]))))
    derece = {}
    for a, b in ciftler:
        derece[a] = derece.get(a, 0) + 1
        derece[b] = derece.get(b, 0) + 1
    return ap, sorted(ciftler), derece


def buyuk_daire(lon1, lat1, lon2, lat2, n=48):
    """Büyük daire noktaları (lon, lat) — küresel doğrusal ara değer (slerp)."""
    f1, l1, f2, l2 = map(math.radians, (lat1, lon1, lat2, lon2))
    a = np.array([math.cos(f1) * math.cos(l1), math.cos(f1) * math.sin(l1), math.sin(f1)])
    b = np.array([math.cos(f2) * math.cos(l2), math.cos(f2) * math.sin(l2), math.sin(f2)])
    om = math.acos(max(-1.0, min(1.0, float(a @ b))))
    if om < 1e-6:
        return np.array([[lon1, lat1], [lon2, lat2]])
    q = np.linspace(0, 1, n)[:, None]
    p = (np.sin((1 - q) * om) * a + np.sin(q * om) * b) / math.sin(om)
    return np.column_stack([np.degrees(np.arctan2(p[:, 1], p[:, 0])), np.degrees(np.arcsin(np.clip(p[:, 2], -1, 1)))])


@lru_cache(maxsize=1)
def sehirler():
    from motor.anlatim import cografya as cg
    out = []
    for f in cg.ne("ne_10m_populated_places_simple")["features"]:
        p = f["properties"]
        try:
            out.append((p.get("name") or "?", float(p["longitude"]), float(p["latitude"]), float(p.get("pop_max") or 0)))
        except (KeyError, TypeError, ValueError):
            continue
    return sorted(out, key=lambda s: -s[3])


class Akis(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.model = spec.get("model") if spec.get("model") in ("ucus", "nufus") else "ucus"
        b = spec.get("bolge") or ([-20, 5, 80, 77] if self.dikey else [-180, -58, 180, 78])
        try:
            self.bolge = tuple(float(v) for v in b)
        except (TypeError, ValueError):
            self.bolge = (-180, -58, 180, 78)
        bw = self.bolge[2] - self.bolge[0]
        bh = self.bolge[3] - self.bolge[1]
        mw = w * (0.98 if self.dikey else 0.94)
        mh = mw * bh / bw
        if mh > h * (0.42 if self.dikey else 0.74):
            mh = h * (0.42 if self.dikey else 0.74)
            mw = mh * bw / bh
        self.H = go.Harita(self.bolge, ((w - mw) / 2, h * (0.22 if self.dikey else 0.16), mw, mh))
        self.sesler = [(0.0, "vuus")]
        self.hata = None
        try:
            if self.model == "ucus":
                self._ucus_hazirla(spec)
            else:
                self.sehir = [s for s in sehirler() if s[3] > 0 and self._icinde(s[1], s[2])][:3000]
        except Exception as e:   # noqa: BLE001
            self.hata = str(e)[:80]

    def _icinde(self, lon, lat):
        return self.bolge[0] <= lon <= self.bolge[2] and self.bolge[1] <= lat <= self.bolge[3]

    def _ucus_hazirla(self, spec):
        ap, ciftler, derece = ucus_agi()
        self.toplam = len(ciftler)
        odak_kod = str(spec.get("odak") or "").upper()
        self.odak = None
        if odak_kod:   # kod sonradan başka havalimanına geçtiyse (ör. IST 2019) 2014 verisindeki aynı şehrin merkezi
            aday = [k for k, v in ap.items() if v[0] == odak_kod]
            if aday:
                sehir = ap[aday[0]][1]
                aday += [k for k, v in ap.items() if v[1] == sehir]
                self.odak = max(aday, key=lambda k: derece.get(k, 0))
        rng = np.random.default_rng(5)
        # sabit katman: bütün rotalar (soluk) — bir kez çizilir
        x, y, mw, mh = self.H.x, self.H.y, self.H.w, self.H.h
        self.agi = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(self.w), int(self.h))
        c = cairo.Context(self.agi)
        c.set_line_width(0.6 * self.u)
        c.set_source_rgba(0.35, 0.65, 1.0, 0.045)
        self.akan, self.odak_hat = [], []
        for i, (a, b) in enumerate(ciftler):
            la, lb = ap[a], ap[b]
            if not (self._icinde(la[2], la[3]) or self._icinde(lb[2], lb[3])):
                continue
            yol = buyuk_daire(la[2], la[3], lb[2], lb[3], n=24)
            pts = [self.H.xy(lo, lt) for lo, lt in yol]
            for k, (p, q) in enumerate(zip(pts, pts[1:])):
                if abs(yol[k + 1][0] - yol[k][0]) > 90:   # tarih çizgisi
                    continue
                c.move_to(*p)
                c.line_to(*q)
            c.stroke()
            if self.odak and self.odak in (a, b):
                self.odak_hat.append(pts)
            elif rng.random() < 0.06:
                self.akan.append((pts, rng.random(), 0.25 + 0.5 * rng.random()))
        self.yogun = sorted(((derece[k], k) for k in derece if self._icinde(ap[k][2], ap[k][3])), reverse=True)[:12]
        self.ap = ap

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h, (0.01, 0.02, 0.05), (0.0, 0.0, 0.01))
        go.baslik(ctx, self, t, self.s.get("baslik"))
        self.H.taban(ctx, kara=(0.07, 0.08, 0.11), deniz=(0.01, 0.02, 0.05), kiyi=(0.18, 0.24, 0.32), cozunurluk=0.6)
        if self.hata:
            go.satirlar(ctx, self, [f"veri yüklenemedi: {self.hata}"], h * 0.5)
            return
        ctx.save()
        ctx.rectangle(self.H.x, self.H.y, self.H.w, self.H.h)
        ctx.clip()
        if self.model == "ucus":
            self._ucus(ctx, t)
        else:
            self._nufus(ctx, t)
        ctx.restore()
        self._yazilar(ctx, t)

    def _parilti(self, ctx, x, y, r, renk, a):
        g = cairo.RadialGradient(x, y, 0, x, y, r)
        g.add_color_stop_rgba(0, *renk, a)
        g.add_color_stop_rgba(1, *renk, 0)
        ctx.set_source(g)
        ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.fill()

    def _ucus(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        a0 = z.cikis(z.aralik(t, 0.2, 1.2))
        ctx.set_source_surface(self.agi, 0, 0)
        ctx.paint_with_alpha(a0)
        # akan uçaklar: her rota boyunca ışık noktası + kısa iz
        for pts, faz, hiz in self.akan:
            q = (t * hiz * 0.35 + faz) % 1.0
            i = q * (len(pts) - 1)
            k = int(i)
            f = i - k
            if k + 1 >= len(pts):
                continue
            x = pts[k][0] + (pts[k + 1][0] - pts[k][0]) * f
            y = pts[k][1] + (pts[k + 1][1] - pts[k][1]) * f
            if abs(pts[k + 1][0] - pts[k][0]) > w * 0.3:
                continue
            ctx.set_source_rgba(1.0, 0.85, 0.45, 0.9 * a0)
            ctx.arc(x, y, 1.6 * u, 0, 2 * math.pi)
            ctx.fill()
        # odak merkezi: bağlantıları sırayla çizilir
        if self.odak:
            ao = z.aralik(t, self.sure * 0.35, self.sure * 0.4)
            n = int(len(self.odak_hat) * ao)
            ctx.set_source_rgba(1.0, 0.45, 0.35, 0.65)
            ctx.set_line_width(1.2 * u)
            for pts in self.odak_hat[:n]:
                for p, q in zip(pts, pts[1:]):
                    if abs(q[0] - p[0]) < w * 0.3:
                        ctx.move_to(*p)
                        ctx.line_to(*q)
                ctx.stroke()
            ox, oy = self.H.xy(self.ap[self.odak][2], self.ap[self.odak][3])
            self._odak_n = n if ao > 0 else None
            if ao > 0:
                self._parilti(ctx, ox, oy, 26 * u, (1.0, 0.5, 0.35), 0.9)
        # en çok bağlantılı merkezler (veriden)
        for j, (d, k) in enumerate(self.yogun):
            aj = z.cikis(z.aralik(t, 1.2 + j * 0.25, 0.4))
            if aj <= 0:
                continue
            x, y = self.H.xy(self.ap[k][2], self.ap[k][3])
            self._parilti(ctx, x, y, (6 + d / 40) * u, (0.6, 0.85, 1.0), 0.8 * aj)

    def _yazilar(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        alt = h * (0.69 if self.dikey else 0.93)
        if self.model == "nufus":
            self._nufus_yazi(ctx, t, alt)
            return
        if getattr(self, "_odak_n", None) is not None:
            ys = z.yazi(f"{self.ap[self.odak][1]}: {self._odak_n} doğrudan bağlantı (2014)", int(26 * u),
                        "kalin", (1, 0.9, 0.85), golge=int(3 * u))
            z.yuzey_ciz(ctx, ys, w / 2, self.H.y + self.H.h + 40 * u, 1)
        go.cipler(ctx, self, [("GERÇEK VERİ", go.BELGE), ("OPENFLIGHTS 2014", go.VERI)])
        go.satirlar(ctx, self, [f"{self.toplam:,} havalimanı çifti arasında tarifeli rota (OpenFlights rota veritabanı, "
                                "2014 anlık görüntüsü, ODbL)".replace(",", "."),
                                "çizgiler büyük daire yayları · parlayan noktalar en çok bağlantılı merkezler · "
                                "akan ışıklar rotaların örneği"], alt)

    def _nufus(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        top = 0.0
        n = len(self.sehir)
        gorunen = int(n * z.cikis(z.aralik(t, 0.2, self.sure * 0.5)))
        for ad, lon, lat, p in self.sehir[::-1][n - gorunen:]:
            x, y = self.H.xy(lon, lat)
            r = (1.2 + math.sqrt(p) / 900) * u
            self._parilti(ctx, x, y, r * 2.4, (1.0, 0.78, 0.40), 0.55)
            top += p
        for j, (ad, lon, lat, p) in enumerate(self.sehir[:6]):
            aj = z.cikis(z.aralik(t, self.sure * 0.55 + j * 0.4, 0.4))
            if aj <= 0:
                continue
            x, y = self.H.xy(lon, lat)
            ys = z.yazi(f"{ad} · {p / 1e6:.1f} mn".replace(".", ","), int(18 * u), "kalin", (1, 1, 1), golge=int(3 * u))
            z.yuzey_ciz(ctx, ys, x, y - 16 * u, aj)

    def _nufus_yazi(self, ctx, t, alt):
        n = len(self.sehir)
        go.cipler(ctx, self, [("GERÇEK VERİ", go.BELGE), ("NATURAL EARTH", go.VERI)])
        go.satirlar(ctx, self, [f"{n:,} yerleşim yeri · nokta büyüklüğü kent nüfusuyla (pop_max) ölçekli".replace(",", "."),
                                "nüfus değerleri Natural Earth yerleşim yerleri katmanından (tahminî kent nüfusu)"], alt)


def kaydet():
    sahneler.TURLER.setdefault("akis", Akis)


kaydet()
