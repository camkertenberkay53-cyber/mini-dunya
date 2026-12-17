"""Faz-148/7: KAYIP ŞEHİRLERİ YENİDEN KURMA — belgelenmiş konum + yapım/yıkım yılı verisinden 2.5D (eğik bakış)
şehir rekonstrüksiyonu. Veri paketi: motor/anlatim/veri/kayip_sehirler.json (her şehir elle derlenir, kaynakçalı).

Dürüstlük kuralları (ekranda çip olarak):
  * Kıyı çizgileri TEMSİLÎ (elle sadeleştirilmiş, yaklaşık); surlar YAKLAŞIK hat.
  * Yapılar: "yerinde" = bugün ayakta, konumu ölçülebilir → "BUGÜN YERİNDE"; "yaklasik" → "YAKLAŞIK KONUM".
  * Yapı biçimleri temsilîdir (kubbe, kule, sütun simgesi) — mimari model değildir; yükseklikler ölçeği abartılı.
  * "yil" verilirse yalnız o yıl ayakta olan yapılar çizilir (yapim ≤ yıl < yikim).

  {"tur": "kayip_sehir", "sehir": "konstantinopolis", "yil": 1450, "baslik": "1453'TE KONSTANTİNOPOLİS",
   "vurgu": ["Ayasofya", "Theodosius Kara Surları", "Galata Kulesi"]}
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import cairo

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go
from motor.anlatim import sahneler

VERI = Path(__file__).parent / "veri" / "kayip_sehirler.json"
EGIM = 0.58          # eğik bakış: kuzey-güney sıkıştırma
YUK_ABARTI = 4.0     # yapı yüksekliği abartısı (okunurluk; ekranda yazılı)


@lru_cache(maxsize=1)
def paketler() -> dict:
    return json.loads(VERI.read_text(encoding="utf-8"))


class KayipSehir(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.p = paketler().get(str(spec.get("sehir") or "konstantinopolis"))
        self.sesler = [(0.0, "vuus")]
        if not self.p:
            return
        try:
            self.yil = int(spec["yil"]) if spec.get("yil") is not None else None
        except (TypeError, ValueError):
            self.yil = None
        self.yapilar = [y for y in self.p["yapilar"] if self._ayakta(y)]
        self.surlar = [s for s in self.p["surlar"] if self._ayakta(s)]
        vurgu = [str(v) for v in (spec.get("vurgu") or [])]
        sirali = [y["ad"] for y in self.yapilar + self.surlar]
        self.vurgu = [v for v in vurgu if v in sirali] or [y["ad"] for y in self.yapilar[:4]]
        self.lon0, self.lat0, self.lon1, self.lat1 = self.p["bolge"]
        self.km_x = 111.32 * math.cos(math.radians((self.lat0 + self.lat1) / 2))
        self.dur = (self.sure - 1.5) / max(1, len(self.vurgu))
        self.sesler += [(1.2 + i * self.dur, "pop") for i in range(len(self.vurgu))]

    def _ayakta(self, y):
        if self.yil is None:
            return True
        return y.get("yapim", -1e9) <= self.yil < y.get("yikim", 1e9)

    # eğik izdüşüm: kamera merkezi (km) ve ölçek (px/km)
    def _kamera(self, t):
        genel = ((self.lon0 + self.lon1) / 2 - 0.01, (self.lat0 + self.lat1) / 2,
                 self.w * (1.35 if self.dikey else 1.0) / ((self.lon1 - self.lon0) * self.km_x))
        if t < 1.2 or not self.vurgu:
            return genel
        i = min(int((t - 1.2) / self.dur), len(self.vurgu) - 1)
        f = (t - 1.2) / self.dur - i
        hedef = self._konum(self.vurgu[i])
        if not hedef:
            return genel
        yak = z.yumusak(min(1.0, f / 0.35)) * (1 - z.yumusak(max(0.0, (f - 0.8) / 0.2)) * (i == len(self.vurgu) - 1) * 0)
        olc = genel[2] * (1 + 1.1 * yak)
        return (genel[0] + (hedef[0] - genel[0]) * yak * 0.85, genel[1] + (hedef[1] - genel[1]) * yak * 0.85, olc)

    def _konum(self, ad):
        for y in self.yapilar:
            if y["ad"] == ad:
                return y["lon"], y["lat"]
        for s in self.surlar:
            if s["ad"] == ad and s.get("nokta"):
                n = s["nokta"][len(s["nokta"]) // 2]
                return n[0], n[1]
        return None

    def _xy(self, lon, lat, yuk_m=0.0, kam=None):
        cx, cy, olc = kam
        x = self.w / 2 + (lon - cx) * self.km_x * olc
        y = self.h * (0.40 if self.dikey else 0.52) - (lat - cy) * 111.32 * olc * EGIM - yuk_m / 1000 * olc * YUK_ABARTI
        return x, y

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h, (0.06, 0.08, 0.12), (0.02, 0.03, 0.05))
        if not self.p:
            return
        kam = self._kamera(t)
        ctx.save()
        self._taban(ctx, t, kam)
        self._yapilar_ve_etiketler(ctx, t, kam)
        ctx.restore()
        self._ust_yazilar(ctx, t)

    def _taban(self, ctx, t, kam):
        """Deniz, karalar, surlar (Faz-149: katmanlı rekonstrüksiyon da kullanır)."""
        w, h, u = self.w, self.h, self.u
        # deniz
        x0, y0 = self._xy(self.lon0, self.lat1, 0, kam)
        x1, y1 = self._xy(self.lon1, self.lat0, 0, kam)
        g = cairo.LinearGradient(0, y0, 0, y1)
        g.add_color_stop_rgb(0, 0.10, 0.25, 0.38)
        g.add_color_stop_rgb(1, 0.06, 0.16, 0.28)
        ctx.set_source(g)
        ctx.rectangle(x0, y0, x1 - x0, y1 - y0)
        ctx.fill()
        # dalga pırıltısı
        for k in range(40):
            px = x0 + ((k * 97.3 + t * 20 * u) % max(1, (x1 - x0)))
            py = y0 + ((k * 53.7) % max(1, (y1 - y0)))
            ctx.set_source_rgba(0.7, 0.85, 1.0, 0.10)
            ctx.rectangle(px, py, 14 * u, 1.5 * u)
            ctx.fill()
        # karalar (kıyı yüksekliği: hafif kabartma kenarı)
        for kara in self.p["karalar"]:
            for kat, renk in ((6, (0.30, 0.26, 0.20)), (0, (0.62, 0.55, 0.42))):
                ctx.new_path()
                for i, (lo, la) in enumerate(kara["nokta"]):
                    (ctx.move_to if i == 0 else ctx.line_to)(*self._xy(lo, la, kat * -1, kam))
                ctx.close_path()
                ctx.set_source_rgb(*renk)
                ctx.fill()
        # surlar: duvar + kuleler (yükseklikli)
        for s in self.surlar:
            nokta = s.get("nokta")
            if not nokta and s.get("kiyi"):
                kara = next((k for k in self.p["karalar"] if k["ad"] == s["kiyi"]), None)
                nokta = kara["nokta"] if kara else None
            if not nokta:
                continue
            vurgulu = s["ad"] in getattr(self, "vurgu", []) and self._etkin(s["ad"], t) > 0
            yuk = 12 if s.get("kiyi") else 20
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            for i, (a, b) in enumerate(zip(nokta, nokta[1:] + ([nokta[0]] if s.get("kiyi") else []))):
                pa, pb = self._xy(*a, 0, kam), self._xy(*b, 0, kam)
                qa, qb = self._xy(*a, yuk, kam), self._xy(*b, yuk, kam)
                ctx.move_to(*pa)
                ctx.line_to(*pb)
                ctx.line_to(*qb)
                ctx.line_to(*qa)
                ctx.close_path()
                ctx.set_source_rgb(*((0.95, 0.80, 0.50) if vurgulu else (0.80, 0.74, 0.62)))
                ctx.fill()
                ctx.set_source_rgba(0.35, 0.30, 0.25, 0.8)
                ctx.set_line_width(1 * u)
                ctx.move_to(*qa)
                ctx.line_to(*qb)
                ctx.stroke()
                if not s.get("kiyi"):   # kuleler
                    for q in (0.0, 0.5):
                        lo, la = a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q
                        bx, by = self._xy(lo, la, 0, kam)
                        tx, ty = self._xy(lo, la, yuk * 1.5, kam)
                        kw = max(2.0, 4 * u * kam[2] / (w / 13))
                        ctx.rectangle(bx - kw, ty, 2 * kw, by - ty)
                        ctx.set_source_rgb(0.72, 0.66, 0.55)
                        ctx.fill()
    def _yapilar_ve_etiketler(self, ctx, t, kam):
        w, h, u = self.w, self.h, self.u
        # yapılar (güneyden kuzeye: öndekiler sonra)
        for y in sorted(self.yapilar, key=lambda y: -y["lat"]):
            self._yapi(ctx, y, t, kam)
        # etiket: vurgulanan (sırayla)
        for i, ad in enumerate(self.vurgu):
            a = self._etkin(ad, t)
            if a <= 0:
                continue
            kon = self._konum(ad)
            if not kon:
                continue
            yap = next((y for y in self.yapilar + self.surlar if y["ad"] == ad), {})
            x, yy = self._xy(*kon, yap.get("yuk", 20) * 1.2, kam)
            ys = z.yazi(ad, int(30 * u), "kalin", (1, 1, 1), golge=int(4 * u))
            ex, ey = min(max(x, ys.get_width() / 2 + 20 * u), w - ys.get_width() / 2 - 20 * u), yy - 70 * u
            ctx.set_source_rgba(1, 1, 1, 0.7 * a)
            ctx.set_line_width(1.5 * u)
            ctx.move_to(x, yy)
            ctx.line_to(ex, ey + 20 * u)
            ctx.stroke()
            z.yuzey_ciz(ctx, ys, ex, ey - 10 * u, a)
            alt = (f"yapım {yap['yapim']}" if yap.get("yapim") else "") + (
                f" · yıkım {yap['yikim']}" if yap.get("yikim") else "")
            ys2 = z.yazi(alt, int(18 * u), "orta", (0.95, 0.9, 0.8), golge=int(3 * u))
            z.yuzey_ciz(ctx, ys2, ex, ey + 18 * u, a)
            yerinde = yap.get("konum") == "yerinde"
            go.cip(ctx, ex - 70 * u, ey + 34 * u, "BUGÜN YERİNDE" if yerinde else "YAKLAŞIK KONUM",
                   go.BELGE if yerinde else go.TEMSILI, u, boy=13, a=a)

    def _ust_yazilar(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.baslik(ctx, self, t, self.s.get("baslik"))
        go.cipler(ctx, self, [("REKONSTRÜKSİYON", go.MODEL), ("KIYI TEMSİLİ", go.TEMSILI),
                              ("YÜKSEKLİK ×4", go.VERI)])
        if self.yil is not None:
            ys = z.yazi(f"{self.yil}", int(46 * u), "kalin", (1, 0.9, 0.6), golge=int(3 * u))
            z.yuzey_ciz(ctx, ys, w - ys.get_width() / 2 - 30 * u, h * (0.17 if self.dikey else 0.16), 1)
        alt = h * (0.69 if self.dikey else 0.92)
        go.satirlar(ctx, self, [self.p.get("not", ""), "Yapı biçimleri temsilî simgelerdir; mimari model değildir."], alt,
                    boy=14)

    def _etkin(self, ad, t):
        if ad not in self.vurgu:
            return 0.0
        i = self.vurgu.index(ad)
        bas = 1.2 + i * self.dur
        return z.cikis(z.aralik(t, bas + 0.3, 0.4)) * (1 - z.cikis(z.aralik(t, bas + self.dur - 0.2, 0.3)))

    def _yapi(self, ctx, y, t, kam):
        u = self.u
        x, yb = self._xy(y["lon"], y["lat"], 0, kam)
        yuk = y.get("yuk", 15)
        _, yt = self._xy(y["lon"], y["lat"], yuk, kam)
        s = max(3.0, kam[2] * 0.2)   # taban yarı genişliği (px)
        parlak = self._etkin(y["ad"], t)
        renk = (1.0, 0.92, 0.70) if parlak > 0 else (0.92, 0.88, 0.80)
        if parlak > 0:
            g = cairo.RadialGradient(x, yb, 0, x, yb, s * 6)
            g.add_color_stop_rgba(0, 1, 0.85, 0.5, 0.5 * parlak)
            g.add_color_stop_rgba(1, 1, 0.85, 0.5, 0)
            ctx.set_source(g)
            ctx.arc(x, yb, s * 6, 0, 2 * math.pi)
            ctx.fill()
        tur = y.get("tur")
        ctx.set_source_rgb(*renk)
        if tur == "kubbe":
            ctx.rectangle(x - s, yt + (yb - yt) * 0.45, 2 * s, (yb - yt) * 0.55)
            ctx.fill()
            ctx.arc(x, yt + (yb - yt) * 0.45, s, math.pi, 2 * math.pi)
            ctx.fill()
        elif tur in ("kule", "sutun"):
            k = s * (0.45 if tur == "kule" else 0.25)
            ctx.rectangle(x - k, yt, 2 * k, yb - yt)
            ctx.fill()
            if tur == "kule":
                ctx.move_to(x - k * 1.4, yt)
                ctx.line_to(x, yt - k * 2.5)
                ctx.line_to(x + k * 1.4, yt)
                ctx.close_path()
                ctx.fill()
        elif tur == "kemer":
            ctx.set_line_width(max(1.5, s * 0.35))
            for k in range(-3, 4):
                ctx.arc(x + k * s * 0.7, yb, s * 0.35, math.pi, 2 * math.pi)
                ctx.stroke()
        elif tur == "liman":
            ctx.set_source_rgba(0.85, 0.85, 0.9, 0.8)
            ctx.set_line_width(max(1.5, s * 0.3))
            ctx.arc(x, yb, s * 2.2, 0.15 * math.pi, 0.85 * math.pi)
            ctx.stroke()
        elif tur == "meydan":
            ctx.save()
            ctx.translate(x, yb)
            ctx.scale(1, EGIM)
            ctx.set_source_rgba(0.90, 0.84, 0.70, 0.9)
            ctx.rectangle(-s * 3.5, -s * 0.9, s * 7, s * 1.8)
            ctx.fill()
            ctx.restore()
        else:   # saray, sarnıç, kapı: blok
            ctx.rectangle(x - s * 1.6, yt, 3.2 * s, yb - yt)
            ctx.fill()
            ctx.set_source_rgba(0, 0, 0, 0.25)
            ctx.rectangle(x + s * 0.4, yt, 1.2 * s, yb - yt)
            ctx.fill()


def kaydet():
    sahneler.TURLER.setdefault("kayip_sehir", KayipSehir)


kaydet()
