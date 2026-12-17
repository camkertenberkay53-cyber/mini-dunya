"""Faz-149/C: KATMANLI ŞEHİR REKONSTRÜKSİYONU — aynı şehir, dönem dönem; kamera sabit, yapılar kaynak verisine
göre yükselir, yıkılır ya da dönüşür. Kayıp Şehir (Faz-148) tek yılı gösterir; bu motor ZAMANI ve BELİRSİZLİĞİ
anlatır:
  * Dönem şeridi: paketin dönemleri (ör. 330 → 560 → 1200 → 1453 → 1500 → 1620); yıl sürekli akar.
  * Her dönem geçişinde "ne değişti" kartı VERİDEN hesaplanır (yeni yapılar, yıkılanlar, dönüşenler).
  * Kesinlik üç kademe, ekranda ayrı görünür:
      yerinde  — bugün ayakta (dolu)                       → "BUGÜN AYAKTA"
      kalinti  — kazı/kalıntıyla doğrulanmış (dolu + tarama) → "KAZI / KALINTI"
      kaynak   — yalnız yazılı kaynakta, konum tartışmalı (soluk + belirsizlik halkası ± m) → "YALNIZ YAZILI KAYNAK"
  * Tarih aralığı (yapim_aralik / yikim_aralik) verilmişse yapı o aralıkta yavaşça belirir/söner ve
    "TARİH BELİRSİZ" yazar — tek yıl uydurulmaz.
  * Yıkılan yapı kesik çizgili hayalet olarak kalır; "yerine" alanı varsa dönüşüm oku çizilir
    (ör. Havariyun Kilisesi → Fatih Camii, 1461-1470).

  {"tur": "sehir_katman", "sehir": "konstantinopolis", "baslik": "BİR ŞEHRİN 1300 YILI",
   "donemler": [330, 560, 1200, 1453, 1500, 1620]}
"""
from __future__ import annotations

import math

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go
from motor.anlatim import kayip_sehir as ks
from motor.anlatim import sahneler

KESINLIK = {"yerinde": ("BUGÜN AYAKTA", (0.40, 0.85, 0.55)), "kalinti": ("KAZI / KALINTI", (0.55, 0.80, 1.0)),
            "kaynak": ("YALNIZ YAZILI KAYNAK", (1.0, 0.70, 0.40))}


def aralik(y: dict, alan: str):
    a = y.get(alan + "_aralik")
    if a and len(a) == 2:
        return float(a[0]), float(a[1]), True
    v = y.get(alan)
    return (float(v), float(v), False) if v is not None else (None, None, False)


def durum(y: dict, yil: float) -> dict:
    """Bir yapının verilen yıldaki hâli: var (0..1), hayalet (yıkıldıktan sonra), belirsiz (aralık içinde)."""
    a0, a1, ab = aralik(y, "yapim")
    b0, b1, bb = aralik(y, "yikim")
    var = 0.0 if a0 is None or yil < a0 else (1.0 if yil >= a1 or a1 == a0 else (yil - a0) / (a1 - a0))
    belirsiz = ab and a0 is not None and a0 <= yil < a1
    hayalet = 0.0
    if b0 is not None and yil >= b0:
        f = 1.0 if (yil >= b1 or b1 == b0) else (yil - b0) / (b1 - b0)
        var *= 1 - f
        hayalet = f
        belirsiz = belirsiz or (bb and yil < b1)
    return {"var": var, "hayalet": hayalet, "belirsiz": belirsiz}


def degisim(paket: dict, y0: float, y1: float) -> dict:
    """İki yıl arası değişim (veriden): yeni, yıkılan, dönüşen."""
    yeni, yikilan, donusen = [], [], []
    for y in paket["yapilar"]:
        d0, d1 = durum(y, y0), durum(y, y1)
        if d0["var"] < 0.5 <= d1["var"]:
            yeni.append(y["ad"])
        if d0["var"] >= 0.5 > d1["var"]:
            yikilan.append(y["ad"] + (f" → {y['yerine']}" if y.get("yerine") else "")
                           + (" (tarih belirsiz)" if y.get("yikim_aralik") else ""))
        for dn in y.get("donusum") or []:
            if y0 < dn["yil"] <= y1:
                donusen.append(f"{y['ad']}: {dn['not']} ({dn['yil']})")
    return {"yeni": yeni, "yikilan": yikilan, "donusen": donusen}


class SehirKatman(ks.KayipSehir):
    def __init__(self, spec, w, h, sure):
        spec = dict(spec)
        spec.pop("yil", None)
        super().__init__(spec, w, h, sure)
        if not self.p:
            return
        d = spec.get("donemler") or [x["yil"] for x in self.p.get("donemler", [])] or [330, 1453, 1600]
        self.donemler = sorted(int(x) for x in d)[:8]
        self.donem_ad = {x["yil"]: x["ad"] for x in self.p.get("donemler", [])}
        self.tum = list(self.p["yapilar"])
        self.surlar = list(self.p["surlar"])
        self.vurgu = []
        self.dd = (self.sure - 0.8) / len(self.donemler)
        self.sesler = [(0.0, "vuus")] + [(0.4 + i * self.dd, "pop") for i in range(1, len(self.donemler))]

    def _yil(self, t):
        p = max(0.0, (t - 0.4) / self.dd)
        i = min(int(p), len(self.donemler) - 1)
        f = p - i
        if i + 1 < len(self.donemler) and f > 0.55:   # dönemin son %45'inde yıl bir sonrakine akar
            q = z.yumusak((f - 0.55) / 0.45)
            return self.donemler[i] + (self.donemler[i + 1] - self.donemler[i]) * q, i, q
        return float(self.donemler[i]), i, 0.0

    def _kamera(self, t):
        cx, cy, olc = (self.lon0 + self.lon1) / 2 - 0.012, (self.lat0 + self.lat1) / 2 - 0.002, \
            self.w * (1.45 if self.dikey else 1.05) / ((self.lon1 - self.lon0) * self.km_x)
        return cx + 0.004 * math.sin(t * 0.25), cy, olc * (1 + 0.04 * math.sin(t * 0.2))

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h, (0.06, 0.08, 0.12), (0.02, 0.03, 0.05))
        if not self.p:
            return
        yil, i, q = self._yil(t)
        kam = self._kamera(t)
        self.yil = int(yil)
        self.surlar = [s for s in self.p["surlar"] if s.get("yapim", -1e9) <= yil]
        ctx.save()
        self._taban(ctx, t, kam)
        hal = {y["ad"]: durum(y, yil) for y in self.tum}
        # hayaletler (yıkılmış): kesik çizgili iz
        for y in self.tum:
            d = hal[y["ad"]]
            if d["hayalet"] > 0:
                x, yb = self._xy(y["lon"], y["lat"], 0, kam)
                _, yt = self._xy(y["lon"], y["lat"], y.get("yuk", 15), kam)
                s = max(3.0, kam[2] * 0.2)
                ctx.set_source_rgba(1, 1, 1, 0.55 * d["hayalet"])
                ctx.set_line_width(1.5 * u)
                ctx.set_dash([4 * u, 4 * u])
                ctx.rectangle(x - s * 1.4, yt, 2.8 * s, yb - yt)
                ctx.stroke()
                ctx.set_dash([])
                if y.get("yerine"):   # dönüşüm oku: aynı yere yeni yapı
                    ctx.set_source_rgba(1, 0.8, 0.4, 0.8 * d["hayalet"])
                    ctx.move_to(x - s * 2.2, yt - 6 * u)
                    ctx.curve_to(x - s * 3, yt - 30 * u, x + s * 3, yt - 30 * u, x + s * 2.2, yt - 6 * u)
                    ctx.stroke()
        # belirsizlik halkaları (konum tartışmalı / kalıntıdan): ± m → px
        for y in self.tum:
            d = hal[y["ad"]]
            b = y.get("belirsizlik_m")
            if b and d["var"] > 0.05:
                x, yb = self._xy(y["lon"], y["lat"], 0, kam)
                r = b / 1000 * kam[2]
                ctx.save()
                ctx.translate(x, yb)
                ctx.scale(1, ks.EGIM)
                ctx.arc(0, 0, r, 0, 2 * math.pi)
                ctx.restore()
                renk = KESINLIK.get(y.get("kesinlik"), KESINLIK["kaynak"])[1]
                ctx.set_source_rgba(*renk, 0.15 * d["var"])
                ctx.fill_preserve()
                ctx.set_source_rgba(*renk, 0.7 * d["var"])
                ctx.set_line_width(1.5 * u)
                ctx.set_dash([5 * u, 4 * u])
                ctx.stroke()
                ctx.set_dash([])
        # ayakta yapılar (görünürlük = var)
        for y in sorted(self.tum, key=lambda y: -y["lat"]):
            d = hal[y["ad"]]
            if d["var"] <= 0.01:
                continue
            ctx.push_group()
            self._yapi(ctx, y, t, kam)
            ctx.pop_group_to_source()
            alfa = d["var"] * (0.55 if y.get("kesinlik") == "kaynak" else 1.0)
            ctx.paint_with_alpha(alfa)
        # bu dönemde yeni olanların etiketleri (kesinlik çipi + kaynak)
        onceki = self.donemler[i - 1] if i > 0 else self.donemler[0] - 1
        simdiki = self.donemler[i]
        yeni_ad = degisim(self.p, onceki, simdiki)["yeni"] if q == 0 else []
        etiket_a = z.cikis(z.aralik(t - (0.4 + i * self.dd), 0.2, 0.4)) * (1 - q)
        yerlesik = []
        for y in self.tum:
            if y["ad"] not in yeni_ad or etiket_a <= 0:
                continue
            x, yt = self._xy(y["lon"], y["lat"], y.get("yuk", 15) * 1.2, kam)
            ad, renk = KESINLIK.get(y.get("kesinlik"), KESINLIK["kaynak"])
            ys = z.yazi(y["ad"], int(22 * u), "kalin", (1, 1, 1), golge=int(3 * u))
            ex, ey = min(max(x, ys.get_width() / 2 + 14 * u), w - ys.get_width() / 2 - 14 * u), yt - 46 * u
            while any(abs(ey - b) < 46 * u and abs(ex - a) < 180 * u for a, b in yerlesik):
                ey -= 48 * u
            yerlesik.append((ex, ey))
            ctx.set_source_rgba(1, 1, 1, 0.6 * etiket_a)
            ctx.set_line_width(1.2 * u)
            ctx.move_to(x, yt)
            ctx.line_to(ex, ey + 14 * u)
            ctx.stroke()
            z.yuzey_ciz(ctx, ys, ex, ey - 6 * u, etiket_a)
            go.cip(ctx, ex - 60 * u, ey + 12 * u, ad, renk, u, boy=11, a=etiket_a)
        ctx.restore()
        self._ust(ctx, t, yil, i, q)

    def _ust(self, ctx, t, yil, i, q):
        w, h, u = self.w, self.h, self.u
        go.baslik(ctx, self, t, self.s.get("baslik"))
        go.cipler(ctx, self, [("BUGÜN AYAKTA", KESINLIK["yerinde"][1]), ("KAZI / KALINTI", KESINLIK["kalinti"][1]),
                              ("YALNIZ YAZILI KAYNAK", KESINLIK["kaynak"][1])])
        # yıl sayacı + dönem adı
        ys = z.yazi(f"{int(yil)}", int(56 * u), "kalin", (1, 0.9, 0.6), golge=int(3 * u))
        z.yuzey_ciz(ctx, ys, w - ys.get_width() / 2 - 24 * u, h * (0.165 if self.dikey else 0.16), 1)
        ad = self.donem_ad.get(self.donemler[i], "")
        if ad and q < 0.5:
            ys = z.yazi(ad, int(20 * u), "orta", (1, 0.95, 0.85), golge=int(2 * u))
            z.yuzey_ciz(ctx, ys, w - ys.get_width() / 2 - 24 * u, h * (0.165 if self.dikey else 0.16) + 40 * u, 1 - q)
        # dönem şeridi (zaman çizgisi; dönemler orantılı)
        y_s = h * (0.60 if self.dikey else 0.84)
        x0, x1 = w * 0.06, w * 0.94
        a, b = self.donemler[0], self.donemler[-1]
        ctx.set_source_rgba(1, 1, 1, 0.25)
        ctx.set_line_width(3 * u)
        ctx.move_to(x0, y_s)
        ctx.line_to(x1, y_s)
        ctx.stroke()
        son_x = -1e9
        alt = False
        for d in self.donemler:
            x = x0 + (d - a) / max(1, b - a) * (x1 - x0)
            ctx.set_source_rgba(1, 0.9, 0.6, 0.9 if d <= yil else 0.35)
            ctx.arc(x, y_s, 6 * u, 0, 2 * math.pi)
            ctx.fill()
            alt = (not alt) if x - son_x < 50 * u else False   # sık yıllar: etiket üst/alt sırayla
            son_x = x
            ys = z.yazi(str(d), int(14 * u), "kalin", (1, 1, 1) if d <= yil else (0.6, 0.6, 0.6))
            z.yuzey_ciz(ctx, ys, x, y_s + (34 if alt else 18) * u, 1)
        x = x0 + (yil - a) / max(1, b - a) * (x1 - x0)
        ctx.set_source_rgba(1, 0.85, 0.4, 1)
        ctx.move_to(x, y_s - 12 * u)
        ctx.line_to(x - 7 * u, y_s - 24 * u)
        ctx.line_to(x + 7 * u, y_s - 24 * u)
        ctx.close_path()
        ctx.fill()
        # "ne değişti" kartı — bir önceki dönemden bu döneme (VERİDEN)
        if i > 0 and q < 0.6:
            dg = degisim(self.p, self.donemler[i - 1], self.donemler[i])
            satir = []
            if dg["yeni"]:
                satir.append("+ " + ", ".join(dg["yeni"]))
            if dg["yikilan"]:
                satir.append("− " + ", ".join(dg["yikilan"]))
            satir += ["↻ " + x for x in dg["donusen"]]
            if satir:
                ka = 1 - q / 0.6
                yy = y_s + 56 * u
                for s in satir[:4]:
                    ys = z.yazi(s, int(17 * u), "orta", (0.95, 0.95, 0.9), en_genis=int(w * 0.86))
                    z.yuzey_ciz(ctx, ys, w / 2, yy + ys.get_height() / 2, ka)
                    yy += ys.get_height() + 6 * u
        go.satirlar(ctx, self, ["Yapı yılları ve kesinlik paket verisinden (her yapının kaynağı kayıtlı) · kesik çizgi: "
                                "yıkılmış yapı · halka: konum belirsizliği · aralıklı tarih: tek yıl uydurulmaz",
                                "Kıyı ve yapı biçimleri temsilî; yükseklik ×4"], h * (0.70 if self.dikey else 0.93), boy=13)


def denetle(sahneler_: list[dict], kimlikler: set) -> list[str]:
    h = []
    for i, s_ in enumerate(sahneler_, 1):
        if s_.get("tur") == "sehir_katman" and str(s_.get("sehir")) not in ks.paketler():
            h.append(f"sahne {i}: katmanlı şehir '{s_.get('sehir')}' paketi yok (yalnız: {', '.join(ks.paketler())})")
    return h


def kaydet():
    sahneler.TURLER.setdefault("sehir_katman", SehirKatman)


kaydet()
