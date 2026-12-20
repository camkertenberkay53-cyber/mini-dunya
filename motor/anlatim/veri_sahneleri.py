"""Faz-136: Bilgi Topu için harita dışı, ücretsiz (yerel çizim) sahne türleri — videolar yalnız harita + top olmasın.

  nokta  — nokta-veri: N nokta önce ızgara olarak belirir, sonra gruplara ayrılıp oranları gösterir
           {"tur": "nokta", "baslik": "DÜNYA 100 KİŞİ OLSAYDI", "birim": "1 nokta = 80 milyon kişi",
            "gruplar": [{"etiket": "Asya", "deger": 59}, {"etiket": "Afrika", "deger": 18}, ...]}
  olcek  — ölçek karşılaştırması: çubuklar (ya da oran çok büyükse alanı orantılı daireler) sırayla büyür
           {"tur": "olcek", "baslik": "EN YÜKSEK YAPILAR", "birim": "m",
            "ogeler": [{"etiket": "Eyfel", "deger": 330}, {"etiket": "Burj Halife", "deger": 828}]}
  yazi   — kinetik yazı: 1-3 satır büyük yazı vurularak gelir, vurgu satırı renkli
           {"tur": "yazi", "satirlar": ["1 SAATTE", "1.670 KM"], "vurgu": 1, "alt": "Dünya ekvatorda böyle döner"}

Hepsi koyu 'veri' zemininde; içerik dikeyde ekranın %12-%70'i arasında kalır (alttaki altyazıya binmez).
"""
from __future__ import annotations

import math

import cairo

from motor.anlatim import cizim as z
from motor.anlatim import sahneler

PALETLER = {   # video görünümüne göre (uretim '_stil' verir): canli / gece / altin
    "canli": [(0.20, 0.72, 0.98), (1.00, 0.42, 0.33), (0.99, 0.80, 0.25), (0.42, 0.86, 0.55), (0.72, 0.52, 0.98)],
    "gece": [(0.36, 0.62, 1.00), (0.98, 0.36, 0.52), (0.40, 0.95, 0.85), (1.00, 0.78, 0.36), (0.78, 0.60, 1.00)],
    "altin": [(1.00, 0.70, 0.28), (0.96, 0.40, 0.30), (0.98, 0.90, 0.62), (0.55, 0.78, 0.90), (0.85, 0.55, 0.85)],
    "sepya": [(0.86, 0.62, 0.36), (0.72, 0.36, 0.28), (0.95, 0.85, 0.62), (0.52, 0.62, 0.58), (0.70, 0.56, 0.70)],
    "buz": [(0.45, 0.80, 1.00), (1.00, 0.50, 0.55), (0.70, 1.00, 0.90), (1.00, 0.85, 0.50), (0.80, 0.70, 1.00)],
}
ZEMIN = {"sepya": ((0.17, 0.13, 0.10), (0.06, 0.04, 0.03)), "buz": ((0.08, 0.16, 0.24), (0.02, 0.05, 0.09)),"canli": ((0.06, 0.10, 0.20), (0.02, 0.04, 0.09)), "gece": ((0.04, 0.05, 0.12), (0.0, 0.0, 0.03)),
         "altin": ((0.16, 0.08, 0.05), (0.05, 0.02, 0.02))}


def _sayi(x: float) -> str:
    if abs(x - round(x)) < 1e-6:
        return f"{int(round(x)):,}".replace(",", ".")
    return f"{x:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")


class VeriSahnesi(sahneler.Sahne):
    """Ortak zemin: koyu degrade + yavaş kayan ince nokta ızgarası + başlık."""

    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.stil = spec.get("_stil") if spec.get("_stil") in PALETLER else "canli"
        self.palet = PALETLER[self.stil]
        self.sesler = [(0.0, "vuus")]
        # içerik alanı (dikeyde altyazı bölgesine inmez)
        self.y0, self.y1 = (self.h * 0.22, self.h * 0.70) if self.dikey else (self.h * 0.22, self.h * 0.84)

    def zemin(self, ctx, t):
        ust, alt = ZEMIN[self.stil]
        g = cairo.LinearGradient(0, 0, 0, self.h)
        g.add_color_stop_rgb(0, *ust)
        g.add_color_stop_rgb(1, *alt)
        ctx.set_source(g)
        ctx.paint()
        u = self.u
        ara = 54 * u
        kay = (t * 12 * u) % ara
        ctx.set_source_rgba(1, 1, 1, 0.045)
        y = -ara + kay
        while y < self.h + ara:
            x = -ara + kay * 0.5
            while x < self.w + ara:
                ctx.arc(x, y, 1.6 * u, 0, 2 * math.pi)
                ctx.fill()
                x += ara
            y += ara

    def baslik_ciz(self, ctx, t, metin, y=None):
        if not metin:
            return
        u = self.u
        a = z.cikis(z.aralik(t, 0.05, 0.5))
        ys = z.yazi(z.buyuk(str(metin)), int((64 if self.dikey else 56) * u), "kalin", (1, 1, 1),
                    harf_araligi=int(2 * u), en_genis=int(self.w * 0.86))
        yy = y if y is not None else self.h * (0.13 if self.dikey else 0.11)
        z.yuzey_ciz(ctx, ys, self.w / 2, yy - (1 - a) * 24 * u, a)
        ctx.set_source_rgba(*self.palet[0], 0.9 * a)
        ctx.rectangle(self.w / 2 - 70 * u * a, yy + ys.get_height() / 2 + 8 * u, 140 * u * a, 6 * u)
        ctx.fill()


class Nokta(VeriSahnesi):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        gruplar = [g for g in spec.get("gruplar") or [] if float(g.get("deger") or 0) > 0][:5]
        toplam = sum(float(g["deger"]) for g in gruplar) or 1.0
        self.N = 100
        sayilar = [int(round(float(g["deger"]) / toplam * self.N)) for g in gruplar]
        while sayilar and sum(sayilar) != self.N:   # yuvarlama farkını en büyük gruba yaz
            i = max(range(len(sayilar)), key=lambda k: sayilar[k])
            sayilar[i] += self.N - sum(sayilar)
        self.gruplar = [dict(g, n=n, renk=self.palet[i % len(self.palet)]) for i, (g, n) in enumerate(zip(gruplar, sayilar))]
        u = self.u
        # başlangıç ızgarası (10x10)
        r = (34 if self.dikey else 30) * u
        ox, oy = self.w / 2 - 4.5 * r, (self.y0 + self.y1) / 2 - 4.5 * r
        self.bas = [(ox + (i % 10) * r, oy + (i // 10) * r) for i in range(self.N)]
        # grup bölgeleri: dikeyde alt alta satırlar, yatayda yan yana sütunlar
        self.son, self.etiket = [None] * self.N, []
        k, n = 0, max(1, len(self.gruplar))
        for gi, g in enumerate(self.gruplar):
            if self.dikey:
                sat_h = (self.y1 - self.y0) / n
                gx0, gy0, gw, gh = self.w * 0.40, self.y0 + gi * sat_h, self.w * 0.52, sat_h
                cols = 10
                gx0, gw = self.w * 0.36, self.w * 0.58
            else:
                sut_w = self.w * 0.84 / n
                gx0, gy0, gw, gh = self.w * 0.08 + gi * sut_w, self.y0 + 40 * u, sut_w, self.y1 - self.y0 - 40 * u
                cols = 6
            ara = min(gw * (1.0 if self.dikey else 0.8) / cols, (40 if self.dikey else 46) * u)
            satir = math.ceil(max(1, g["n"]) / cols)
            yb = gy0 + (gh - satir * ara) / 2 + ara / 2 if self.dikey else gy0 + 115 * u + ara / 2   # yatay: etiketin altı
            xb = gx0 if self.dikey else gx0 + (gw - min(cols, g["n"]) * ara) / 2   # yatayda blok etiketin altında
            for j in range(g["n"]):
                self.son[k] = (xb + ara / 2 + (j % cols) * ara, yb + (j // cols) * ara, gi)
                k += 1
            self.etiket.append((gx0, gy0, gw, gh))
        self.sesler += [(self.sure * 0.32, "vuus")] + [(self.sure * 0.45 + 0.25 * i, "pop") for i in range(n)]

    def ciz(self, ctx, t):
        self.zemin(ctx, t)
        u = self.u
        self.baslik_ciz(ctx, t, self.s.get("baslik"))
        dagil = z.zipla(z.aralik(t, self.sure * 0.30, self.sure * 0.25))
        for i in range(self.N):
            a = z.cikis(z.aralik(t, 0.1 + i * 0.006, 0.3))
            if a <= 0:
                continue
            x0, y0 = self.bas[i]
            hedef = self.son[i]
            if hedef is None:
                x, y, renk = x0, y0, (0.85, 0.88, 0.95)
            else:
                gecik = z.kis(dagil * 1.15 - (i % 17) * 0.009)
                x = x0 + (hedef[0] - x0) * gecik
                y = y0 + (hedef[1] - y0) * gecik + math.sin(gecik * math.pi) * -30 * u
                renk = tuple(0.85 + (c - 0.85) * gecik for c in self.gruplar[hedef[2]]["renk"])
            rr = (11 if self.dikey else 9) * u * (0.6 + 0.4 * a)
            ctx.set_source_rgba(*renk, 0.16 * a)
            ctx.arc(x, y, rr * 1.45, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgba(*renk, a)
            ctx.arc(x, y, rr, 0, 2 * math.pi)
            ctx.fill()
        for gi, (g, (gx0, gy0, gw, gh)) in enumerate(zip(self.gruplar, self.etiket)):
            a = z.cikis(z.aralik(t, self.sure * 0.45 + 0.25 * gi, 0.5))
            if a <= 0:
                continue
            deger = _sayi(float(g["deger"]))
            ys1 = z.yazi(z.buyuk(str(g.get("etiket") or "")), int(34 * u), "kalin", (1, 1, 1),
                         en_genis=int((self.w * 0.34) if self.dikey else gw * 0.95))
            ys2 = z.yazi(f"%{g['n']}" if not g.get("deger_yazi") else str(g["deger_yazi"]), int(54 * u), "kalin",
                         g["renk"])
            if self.dikey:
                x = self.w * 0.20
                z.yuzey_ciz(ctx, ys2, x, gy0 + gh / 2 - 18 * u, a)
                z.yuzey_ciz(ctx, ys1, x, gy0 + gh / 2 + 30 * u, a)
            else:
                z.yuzey_ciz(ctx, ys1, gx0 + gw / 2, gy0 + 18 * u, a)
                z.yuzey_ciz(ctx, ys2, gx0 + gw / 2, gy0 + 64 * u, a)
            del deger
        birim = self.s.get("birim")
        if birim:
            a = z.cikis(z.aralik(t, self.sure * 0.2, 0.5))
            ys = z.yazi(str(birim), int(28 * u), "orta", (0.80, 0.85, 0.95))
            z.yuzey_ciz(ctx, ys, self.w / 2, self.y1 + 34 * u, 0.85 * a)


class Olcek(VeriSahnesi):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.ogeler = [o for o in spec.get("ogeler") or [] if float(o.get("deger") or 0) > 0][:5]
        d = [float(o["deger"]) for o in self.ogeler] or [1.0]
        self.daire = max(d) / max(1e-9, min(d)) > 30   # oran çok büyükse çubuk yerine alanı orantılı daire
        self.en = max(d)
        self.adim = self.sure * 0.6 / max(1, len(self.ogeler))
        self.sesler += [(0.3 + i * self.adim, "pop") for i in range(len(self.ogeler))]

    def ciz(self, ctx, t):
        self.zemin(ctx, t)
        u = self.u
        self.baslik_ciz(ctx, t, self.s.get("baslik"))
        n = max(1, len(self.ogeler))
        alan_w = self.w * 0.86
        hucre = alan_w / n
        taban = self.y1 - 70 * u
        yuk = taban - self.y0 - 60 * u
        birim = str(self.s.get("birim") or "")
        for i, o in enumerate(self.ogeler):
            a = z.yumusak(z.aralik(t, 0.3 + i * self.adim, max(0.6, self.adim * 1.2)))
            renk = self.palet[i % len(self.palet)]
            cx = self.w * 0.07 + hucre * (i + 0.5)
            v = float(o["deger"])
            if self.daire:
                rmax = min(hucre * 0.48, yuk * 0.5)
                r = max(3 * u, rmax * math.sqrt(v / self.en)) * z.zipla(a)
                cy = taban - rmax
                ctx.set_source_rgba(*renk, 0.22)
                ctx.arc(cx, cy, r * 1.12, 0, 2 * math.pi)
                ctx.fill()
                ctx.set_source_rgba(*renk, 0.95)
                ctx.arc(cx, cy, r, 0, 2 * math.pi)
                ctx.fill()
                ust = cy - rmax - 30 * u
            else:
                bh = max(4 * u, yuk * v / self.en) * a
                bw = min(hucre * 0.62, 150 * u)
                g = cairo.LinearGradient(0, taban - bh, 0, taban)
                g.add_color_stop_rgb(0, *z.acik(renk, 0.25))
                g.add_color_stop_rgb(1, *z.koyu(renk, 0.75))
                z.yuvarlak_dikdortgen(ctx, cx - bw / 2, taban - bh, bw, bh, min(14 * u, bh / 2))
                ctx.set_source(g)
                ctx.fill()
                ust = taban - bh - 34 * u
            if a > 0.05:
                ye = z.yazi(z.buyuk(str(o.get("etiket") or "")), int(28 * u), "orta", (0.86, 0.90, 0.98),
                            en_genis=int(hucre * 0.92))
                z.yuzey_ciz(ctx, ye, cx, taban + 32 * u, min(1.0, a * 1.5))
                deger = _sayi(v * a) + (f" {birim}" if birim else "")
                if self.daire:   # daire modunda değerler etiketin altında (uzun sayılar yan yana çakışmasın)
                    ys = z.yazi(deger, int(26 * u), "kalin", renk, en_genis=int(hucre * 0.95))
                    z.yuzey_ciz(ctx, ys, cx, taban + 32 * u + ye.get_height() / 2 + ys.get_height() / 2,
                                min(1.0, a * 1.5))
                else:
                    ys = z.yazi(deger, int(36 * u), "kalin", (1, 1, 1), en_genis=int(hucre * 0.95))
                    z.yuzey_ciz(ctx, ys, cx, ust, min(1.0, a * 1.5))
        ctx.set_source_rgba(1, 1, 1, 0.25)
        ctx.rectangle(self.w * 0.05, taban, self.w * 0.90, 2 * u)
        ctx.fill()


class Yazi(VeriSahnesi):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.satirlar = [str(x) for x in (spec.get("satirlar") or [spec.get("yazi") or ""]) if str(x).strip()][:3]
        self.vurgu = spec.get("vurgu", len(self.satirlar) - 1)
        self.ara = min(0.9, self.sure * 0.5 / max(1, len(self.satirlar)))
        self.sesler = [(0.05 + i * self.ara, "darbe") for i in range(len(self.satirlar))]

    def ciz(self, ctx, t):
        self.zemin(ctx, t)
        u = self.u
        n = max(1, len(self.satirlar))
        boy = int((150 if self.dikey else 120) * u)
        orta = (self.y0 + self.y1) / 2 - (30 * u if self.s.get("alt") else 0)
        sat_h = boy * 1.15
        for i, s in enumerate(self.satirlar):
            a = z.aralik(t, 0.05 + i * self.ara, 0.35)
            if a <= 0:
                continue
            vurgu = i == self.vurgu
            renk = self.palet[1] if vurgu else (1, 1, 1)
            ys = z.yazi(z.buyuk(s), boy, "kalin", renk, en_genis=int(self.w * 0.9))
            olc = 1.0 + (1 - z.cikis(a)) * 0.6                      # büyükten oturarak gelir
            sars = math.sin(a * 40) * (1 - a) * 8 * u               # oturuşta kısa sarsıntı
            y = orta + (i - (n - 1) / 2) * sat_h
            z.yuzey_ciz(ctx, ys, self.w / 2 + sars, y, z.cikis(min(1.0, a * 2)), olcek=olc)
            if vurgu and a >= 1:
                gen = ys.get_width() * min(1.0, (t - 0.4 - i * self.ara) * 2)
                if gen > 0:
                    ctx.set_source_rgba(*self.palet[1], 0.9)
                    ctx.rectangle(self.w / 2 - gen / 2, y + ys.get_height() / 2 + 4 * u, gen, 8 * u)
                    ctx.fill()
        alt = self.s.get("alt")
        if alt:
            a = z.cikis(z.aralik(t, 0.1 + n * self.ara, 0.5))
            ys = z.yazi(str(alt), int(36 * u), "orta", (0.85, 0.88, 0.95), en_genis=int(self.w * 0.8))
            z.yuzey_ciz(ctx, ys, self.w / 2, orta + (n - 1) / 2 * sat_h + boy * 0.62 + 30 * u + ys.get_height() / 2, a)


VERI_TURLERI = {"nokta": Nokta, "olcek": Olcek, "yazi": Yazi}


def kaydet():
    for k, v in VERI_TURLERI.items():
        sahneler.TURLER.setdefault(k, v)


kaydet()
