"""Faz-148/4: ÇOK ÖLÇEKLİ EŞ ZAMANLI GÖRÜNTÜLEME — aynı olayın farklı ölçeklerdeki görünümleri aynı saatte,
yan yana paneller hâlinde. Her panel kendi başına bir sahnedir (teleskop, fizik, küre, akış, görünmez…);
paneller aynı zaman çizgisinde oynar, aralarındaki "büyüteç" çizgileri ölçek bağını gösterir.

  {"tur": "panel", "baslik": "BİR DEPREM ÜÇ ÖLÇEKTE", "paneller": [
      {"etiket": "KITA", "tur": "fizik", "model": "deprem", "yerler": [...], "kaynak": "k1"},
      {"etiket": "BÖLGE", "tur": "fizik", "model": "tsunami", ...},
      {"etiket": "GEZEGEN İÇİ", "tur": "gorunmez", "model": "ic_yapi"}]}
Paneller 2-4; panel içi başlıklar kapatılır (ana başlık yeter), "etiket" panelin köşesinde çip olur.
Her panel "yakinlik" (varsayılan 1,6) kat büyük çizilip ortadan kırpılır → içerik paneli doldurur.
"""
from __future__ import annotations

import cairo

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go
from motor.anlatim import sahneler

PANEL_TURLERI = ("fizik", "teleskop", "kure", "akis", "gorunmez", "alternatif", "nokta", "olcek", "yazi", "nehir",
                 "zaman_katman", "strateji", "kayip_sehir", "astronomi", "deprem_lab", "sehir_katman", "fay3b",
                 "sehir3b")


def kutular(n, w, h, dikey, u):
    if dikey:
        ust, alt_ = h * 0.15, h * 0.68
        if n <= 3:
            ph = (alt_ - ust - (n - 1) * 14 * u) / n
            return [(w * 0.04, ust + i * (ph + 14 * u), w * 0.92, ph) for i in range(n)]
        pw, ph = (w * 0.92 - 12 * u) / 2, (alt_ - ust - 14 * u) / 2
        return [(w * 0.04 + (i % 2) * (pw + 12 * u), ust + (i // 2) * (ph + 14 * u), pw, ph) for i in range(n)]
    ust, alt_ = h * 0.15, h * 0.88
    pw = (w * 0.96 - (n - 1) * 12 * u) / n
    return [(w * 0.02 + i * (pw + 12 * u), ust, pw, alt_ - ust) for i in range(n)]


class Panel(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.cocuk = []
        ps = [p for p in (spec.get("paneller") or []) if p.get("tur") in PANEL_TURLERI][:4]
        self.kutular = kutular(max(1, len(ps)), w, h, self.dikey, self.u)
        for p, (x, y, pw, ph) in zip(ps, self.kutular):
            alt = {k: v for k, v in p.items() if k != "etiket"}
            alt["baslik"] = alt.get("baslik") if p.get("baslik_goster") else None
            k = max(1.0, min(2.2, float(p.get("yakinlik") or 1.6)))   # merkez kırpma büyütmesi
            try:
                s = sahneler.sahne(alt, int(pw * k), int(ph * k), sure)
            except Exception:   # noqa: BLE001 — bozuk panel atlanır
                continue
            s._panel_k = k
            self.cocuk.append((s, str(p.get("etiket") or ""), (x, y, pw, ph)))
        self.sesler = [(0.0, "vuus")] + [(0.4 + i * 0.5, "pop") for i in range(len(self.cocuk))]

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h)
        go.baslik(ctx, self, t, self.s.get("baslik"))
        for i, (s, etiket, (x, y, pw, ph)) in enumerate(self.cocuk):
            a = z.cikis(z.aralik(t, 0.3 + i * 0.5, 0.5))
            if a <= 0:
                continue
            srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(s.w), int(s.h))
            s.ciz(cairo.Context(srf), max(0.0, t - 0.3 - i * 0.5))
            ox, oy = (s.w - pw) / 2, (s.h - ph) / 2   # merkezden kırp
            ctx.save()
            r = 14 * u
            ctx.new_sub_path()
            ctx.arc(x + pw - r, y + r, r, -1.5708, 0)
            ctx.arc(x + pw - r, y + ph - r, r, 0, 1.5708)
            ctx.arc(x + r, y + ph - r, r, 1.5708, 3.1416)
            ctx.arc(x + r, y + r, r, 3.1416, 4.7124)
            ctx.close_path()
            ctx.clip_preserve()
            ctx.set_source_surface(srf, x - ox, y - oy)
            ctx.paint_with_alpha(a)
            ctx.restore()
            ctx.set_source_rgba(1, 1, 1, 0.35 * a)
            ctx.set_line_width(2 * u)
            ctx.stroke()
            if etiket:
                go.cip(ctx, x + 12 * u, y + 12 * u, z.buyuk(etiket), (1.0, 0.85, 0.40), u, boy=17, a=a)
            if i:   # ölçek bağı: önceki panelden büyüteç çizgileri
                px, py, ppw, pph = self.cocuk[i - 1][2]
                ctx.set_source_rgba(1.0, 0.85, 0.4, 0.45 * a)
                ctx.set_line_width(1.5 * u)
                ctx.set_dash([5 * u, 5 * u])
                if self.dikey and len(self.cocuk) <= 3:
                    for xx in (x + pw * 0.3, x + pw * 0.7):
                        ctx.move_to(xx, py + pph)
                        ctx.line_to(xx, y)
                else:
                    for yy in (y + ph * 0.3, y + ph * 0.7):
                        ctx.move_to(px + ppw, yy)
                        ctx.line_to(x, yy)
                ctx.stroke()
                ctx.set_dash([])


def kaydet():
    sahneler.TURLER.setdefault("panel", Panel)


kaydet()
