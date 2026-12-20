"""Faz-148/1: GÖRÜNMEYEN DÜNYA — gözle görülmeyen alanları fizik formülleriyle çizer.

model "manyetik": Dünya'nın manyetik alanı — dipol alan çizgileri r = L·R·sin²θ (eksen eğik), çizgiler boyunca
         akan yüklü parçacıklar; Güneş rüzgârı ve manyetopoz (Shue 1997 biçimi r = r₀·(2/(1+cos θ))^α,
         r₀ ≈ 10 R, α ≈ 0,5). Gece tarafındaki uzun kuyruk ve sıkışma modellenmez (TEMSİLÎ işaretli).
model "ic_yapi": Dünya'nın iç katmanları — PREM (Dziewonski & Anderson 1981) yarıçaplarıyla, kesit açılarak.
model "yolculuk": uzaydan manyetik alan → yaklaşma → kesit ile iç yapı (örnek: "uzaydan çekirdeğe").

  {"tur": "gorunmez", "model": "yolculuk", "baslik": "DÜNYAYI KORUYAN GÖRÜNMEZ KALKAN"}
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go
from motor.anlatim import sahneler

R_DUNYA_KM = 6371.0
DIPOL_EGIM = 9.4             # derece — IGRF-13 (2020) dipol ekseni ile dönme ekseni arası açı ≈ 9,4°
MANYETOPOZ_R0 = 10.0         # Dünya yarıçapı — tipik gündüz tarafı uzaklığı
SHUE_ALFA = 0.5
# PREM katman sınırları (km, merkezden yarıçap)
KATMANLAR = [("İç çekirdek", 1221.5, (1.00, 0.92, 0.55), "katı demir-nikel"),
             ("Dış çekirdek", 3480.0, (1.00, 0.60, 0.20), "sıvı demir-nikel"),
             ("Alt manto", 5701.0, (0.85, 0.30, 0.18), "katı, yavaş akan kaya"),
             ("Üst manto", 6346.6, (0.62, 0.22, 0.15), "Moho'ya kadar"),
             ("Kabuk", 6371.0, (0.45, 0.38, 0.30), "ortalama ≈ 24 km (PREM)")]


def alan_cizgisi(L: float, egim_derece: float, n: int = 120):
    """Dipol alan çizgisi (R birimiyle, 2B meridyen düzlemi): r = L·sin²θ; θ dipol ekseninden ölçülür."""
    th0 = math.asin(math.sqrt(1 / L))   # yüzeye değdiği kolatitüd
    th = np.linspace(th0, math.pi - th0, n)
    r = L * np.sin(th) ** 2
    e = math.radians(egim_derece)
    x, y = r * np.sin(th), r * np.cos(th)   # y: dipol ekseni (kuzey yukarı)
    xr = x * math.cos(e) - y * math.sin(e)
    yr = x * math.sin(e) + y * math.cos(e)
    return xr, yr


def manyetopoz(th):
    return MANYETOPOZ_R0 * (2 / (1 + np.cos(th))) ** SHUE_ALFA


class Gorunmez(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.model = spec.get("model") if spec.get("model") in ("manyetik", "ic_yapi", "yolculuk") else "manyetik"
        self.sesler = [(0.0, "vuus")]
        rng = np.random.default_rng(3)
        self.ruzgar = rng.random((160, 3))
        self.cizgiler = [(L, *alan_cizgisi(L, DIPOL_EGIM)) for L in (1.4, 1.9, 2.6, 3.6, 5.0, 7.0, 9.5)]

    def _merkez(self):
        return self.w * (0.74 if self.dikey else 0.66), self.h * (0.38 if self.dikey else 0.50)

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h, (0.02, 0.03, 0.07), (0.0, 0.0, 0.02))
        go.baslik(ctx, self, t, self.s.get("baslik"))
        if self.model == "manyetik":
            self._manyetik(ctx, t, 1.0)
        elif self.model == "ic_yapi":
            self._ic_yapi(ctx, t, 0.0)
        else:   # yolculuk: ilk %55 alan, sonra yaklaşıp kesit
            gec = z.yumusak(z.aralik(t, self.sure * 0.45, self.sure * 0.18))
            if gec < 1:
                self._manyetik(ctx, t, 1 + gec * 2.6, 1 - gec)
            if gec > 0:
                self._ic_yapi(ctx, t - self.sure * 0.55, gec)

    # ------------------------------------------------ manyetik alan
    def _manyetik(self, ctx, t, yak=1.0, a=1.0):
        from motor.anlatim import evren_katalog as ek
        w, h, u = self.w, self.h, self.u
        cx, cy = self._merkez()
        R = (w * 0.064 if self.dikey else h * 0.075) * yak   # Dünya yarıçapı (px); manyetopoz burnu ekranın solunda
        # Güneş rüzgârı: soldan gelir, manyetopozdan sapar (akış çizgisi yaklaşık: sınırın teğeti boyunca)
        ctx.save()
        for x0, y0, hz in self.ruzgar:
            yy = (y0 - 0.5) * h * 1.1
            xx = ((x0 + t * (0.18 + 0.1 * hz)) % 1.2 - 0.6) * w * 1.6
            px, py = cx + xx, cy + yy
            dx, dy = px - cx, py - cy
            th = math.atan2(abs(dy), -dx)
            rmp = float(manyetopoz(np.array([th]))[0]) * R
            mesafe = math.hypot(dx, dy)
            if mesafe < rmp * 1.05:   # sınırın içine girmez → dış kenara itilir
                f = rmp * 1.05 / max(mesafe, 1e-6)
                px, py = cx + dx * f, cy + dy * f
            ctx.set_source_rgba(1.0, 0.85, 0.45, 0.55 * a)
            ctx.move_to(px, py)
            ctx.line_to(px - 18 * u, py)
            ctx.set_line_width(1.6 * u)
            ctx.stroke()
        # manyetopoz
        th = np.linspace(-2.3, 2.3, 120)
        r = manyetopoz(np.abs(th)) * R
        ctx.set_source_rgba(0.55, 0.80, 1.0, 0.55 * a)
        ctx.set_line_width(2.5 * u)
        ctx.set_dash([10 * u, 6 * u])
        for i, (tt, rr) in enumerate(zip(th, r)):
            x, y = cx - rr * math.cos(tt), cy + rr * math.sin(tt)
            (ctx.move_to if i == 0 else ctx.line_to)(x, y)
        ctx.stroke()
        ctx.set_dash([])
        # alan çizgileri (iki yarım) + akan parçacıklar
        for L, xr, yr in self.cizgiler:
            for yon in (1, -1):
                ctx.new_path()
                for i, (x, y) in enumerate(zip(xr * yon, yr)):
                    (ctx.move_to if i == 0 else ctx.line_to)(cx + x * R, cy - y * R)
                ctx.set_source_rgba(0.45, 0.85, 1.0, (0.65 - L * 0.04) * a)
                ctx.set_line_width(1.8 * u)
                ctx.stroke()
                for k in range(3):
                    q = (t * 0.25 * (2.5 / L) + k / 3 + (0.5 if yon < 0 else 0)) % 1
                    i = int(q * (len(xr) - 1))
                    ctx.set_source_rgba(0.8, 1.0, 1.0, 0.9 * a)
                    ctx.arc(cx + xr[i] * yon * R, cy - yr[i] * R, 2.6 * u, 0, 2 * math.pi)
                    ctx.fill()
        # Dünya
        ek.c_kure("dunya")(ctx, cx, cy + R, 2 * R, t)
        # etiketler
        if a > 0.3:
            for metin, x, y in (("GÜNEŞ RÜZGÂRI", w * 0.16, cy - h * 0.17),
                                (f"manyetopoz ≈ {MANYETOPOZ_R0:g} Dünya yarıçapı", cx - R * MANYETOPOZ_R0, cy + R * 7.5),
                                ("alan çizgileri (dipol)", cx + R * 5.5, cy - R * 4.2)):
                ys = z.yazi(metin, int(20 * u), "kalin", (0.9, 0.95, 1.0), golge=int(3 * u))
                z.yuzey_ciz(ctx, ys, min(max(x, ys.get_width() / 2 + 10 * u), w - ys.get_width() / 2 - 10 * u), y, a)
            go.cipler(ctx, self, [("FİZİK MODELİ", go.MODEL), ("DİPOL YAKLAŞIMI", go.VERI),
                                  ("GECE TARAFI TEMSİLİ", go.TEMSILI)])
            y0 = h * (0.66 if self.dikey else 0.86)
            go.satirlar(ctx, self, [f"r = L·R·sin²θ  ·  dipol ekseni ≈ {DIPOL_EGIM:g}° eğik (IGRF-13)",
                                    "manyetopoz: r = r₀·(2/(1+cos θ))^0,5 (Shue 1997 biçimi, r₀ ≈ 10 R)",
                                    "gerçek alan Güneş rüzgârıyla gündüz sıkışır, gece uzun kuyruk yapar"], y0, a=a)

    # ------------------------------------------------ iç yapı
    def _ic_yapi(self, ctx, t, a):
        from motor.anlatim import evren_katalog as ek
        w, h, u = self.w, self.h, self.u
        cx, cy = self.w / 2, self.h * (0.33 if self.dikey else 0.45)
        R = min(w * 0.36, h * (0.20 if self.dikey else 0.36))
        acil = z.yumusak(z.aralik(t, 0.3, 1.2))   # kesit dilimi açılır
        ek.c_kure("dunya")(ctx, cx, cy + R, 2 * R, t)
        # kesit: sağ üst çeyrek açılır (ön yüzden 90° dilim)
        bas, son = -math.pi / 2, -math.pi / 2 + math.pi / 2 * acil
        for i, (ad, r_km, renk, _) in enumerate(reversed(KATMANLAR)):
            rr = R * r_km / R_DUNYA_KM
            ctx.new_path()
            ctx.move_to(cx, cy)
            ctx.arc(cx, cy, rr, bas, son)
            ctx.close_path()
            g = cairo.RadialGradient(cx, cy, 0, cx, cy, rr)
            g.add_color_stop_rgb(0, *z.acik(renk, 0.25))
            g.add_color_stop_rgb(1, *renk)
            ctx.set_source(g)
            ctx.fill()
        if acil < 0.6:
            return
        # katman listesi (kesitin altında, renk işaretli) — gerçek yarıçaplar
        y_et = cy + R + 50 * u
        for i, (ad, r_km, renk, aciklama) in enumerate(KATMANLAR):
            ai = z.cikis(z.aralik(t, 1.2 + i * 0.5, 0.4))
            if ai <= 0:
                continue
            ic = 0 if i == 0 else KATMANLAR[i - 1][1]
            ey = y_et + i * 54 * u
            ctx.set_source_rgba(*renk, ai)
            ctx.arc(w * 0.12, ey, 11 * u, 0, 2 * math.pi)
            ctx.fill()
            ys = z.yazi(ad, int(26 * u), "kalin", (1, 1, 1), golge=int(2 * u))
            z.yuzey_ciz(ctx, ys, w * 0.12 + 24 * u + ys.get_width() / 2, ey - 9 * u, ai)
            alt = (f"{int(round(ic)):,}–{int(round(r_km)):,} km (merkezden) · {aciklama}").replace(",", ".")
            ys = z.yazi(alt, int(17 * u), "duz", (0.85, 0.85, 0.9), en_genis=int(w * 0.8))
            z.yuzey_ciz(ctx, ys, w * 0.12 + 24 * u + ys.get_width() / 2, ey + 15 * u, ai)
            # kesitte sınır çizgisi + yarıçap etiketi
            rr = R * r_km / R_DUNYA_KM
            ctx.set_source_rgba(1, 1, 1, 0.5 * ai)
            ctx.set_line_width(1.2 * u)
            ctx.arc(cx, cy, rr, -math.pi / 2, 0)
            ctx.stroke()
        go.cipler(ctx, self, [("PREM MODELİ", go.VERI), ("YARIÇAPLAR ÖLÇEKLİ", go.BELGE)])
        y0 = cy + R + 50 * u + 5 * 54 * u if self.dikey else h * 0.92
        go.satirlar(ctx, self, ["Katman yarıçapları PREM (Dziewonski & Anderson, 1981) — deprem dalgalarından çıkarılmış ortalama"], y0)


def kaydet():
    sahneler.TURLER.setdefault("gorunmez", Gorunmez)


kaydet()
