"""Faz-143: GÜÇ NEHRİ — devletlerin gücü zaman içinde akan şeritler (akış grafiği) olarak; olaylar şeritte düğüm.

Göstergeler:
  alan    — yüzölçümü, tarihî sınır verisinden KODLA hesaplanır (historical-basemaps anlık kesitleri, eşit alanlı).
            Sınırlar yaklaşıktır → her zaman "yaklaşık"; kesitler arası ani sıçrama (veri tutarsızlığı) "belirsiz".
  nufus / ekonomi / ordu — YALNIZ senaryonun kaynak kartlarıyla verdiği değerler çizilir (kaynaksız değer çizilmez);
            her değer bir güven seviyesi taşır.

Güven seviyeleri ekranda ayrışır:
  olculmus  dolu şerit         · yaklasik  dolu + kesik kenar
  tahmin    çizgili (taralı)   · belirsiz  soluk, geniş yumuşak bant
Verisi olmayan dönemde şerit ÇİZİLMEZ (boşluk kalır; uydurma yok).

  {"tur": "nehir", "baslik": "OSMANLI NASIL BÜYÜDÜ?", "yil_bas": 1300, "yil_son": 1700, "gosterge": "alan",
   "devletler": ["Osmanlı", "Bizans", "Memlük", "Safevi"],
   "olaylar": [{"yil": 1453, "etiket": "İstanbul", "devlet": "Osmanlı"}],
   "veri": [{"devlet": "Osmanlı", "yil": 1600, "deger": 22, "guven": "tahmin", "kaynak": "k3"}]}   # alan dışı
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import sahneler

GUVENLER = ("olculmus", "yaklasik", "tahmin", "belirsiz")
GOSTERGE_AD = {"alan": "yüzölçümü", "nufus": "nüfus", "ekonomi": "ekonomik kapasite", "ordu": "askerî güç"}
SICRAMA = 0.45   # ardışık kesitler arasında %45'ten büyük ani değişim → veri tutarsızlığı (belirsiz)


def alan_serisi(ad: str, y0: int, y1: int) -> list[tuple[int, float, str]]:
    """[(yıl, km², güven)] — yalnız sınır verisinde bulunan kesitler; bulunmayan kesit atlanır."""
    from motor.anlatim import cografya as cg
    from motor.anlatim import harita_ek as ek
    yillar = [y for y in cg.HB_YILLAR if y0 - 120 <= y <= y1 + 120]
    out = []
    for y in yillar:
        try:
            g, _, p = cg._devlet_dilimde(ad, y)
        except cg.CografyaHatasi:
            continue
        a = ek.alan_km2(g)
        if a > 1000:
            out.append((y, a, "yaklasik"))
    # veri tutarsızlığı: büyük bir sıçramanın hemen ardından ters yönde belirgin değişim (V / Λ) — fetih ya da
    # çöküş gibi gerçek tek yönlü değişimler değil, kesitler arası sınır çizim farkı olasılığı → "belirsiz"
    oran = [(out[i][1] - out[i - 1][1]) / max(out[i][1], out[i - 1][1]) for i in range(1, len(out))]
    for i in range(len(oran) - 1):
        if abs(oran[i]) > SICRAMA and oran[i] * oran[i + 1] < 0 and abs(oran[i + 1]) > 0.15:
            for k in (i, i + 1, i + 2):
                out[k] = (out[k][0], out[k][1], "belirsiz")
    return out


def veri_serisi(veri: list[dict], ad: str, kaynaklar: set | None = None) -> list[tuple[int, float, str]]:
    """Senaryonun verdiği kaynaklı değerler; kaynak kartı yoksa ya da güven geçersizse atlanır."""
    out = []
    for d in veri or []:
        if str(d.get("devlet")) != ad:
            continue
        if not d.get("kaynak") or (kaynaklar is not None and d["kaynak"] not in kaynaklar):
            continue
        g = d.get("guven") if d.get("guven") in GUVENLER else None
        try:
            out.append((int(d["yil"]), float(d["deger"]), g or "tahmin"))
        except (KeyError, TypeError, ValueError):
            continue
    return sorted(out)


def degerde(seri, yil):
    """Doğrusal ara değer; serinin dışında None (dış değer uydurulmaz). Güven: iki ucun zayıf olanı."""
    if not seri or yil < seri[0][0] or yil > seri[-1][0]:
        return None, None
    for (ya, va, ga), (yb, vb, gb) in zip(seri, seri[1:]):
        if ya <= yil <= yb:
            p = (yil - ya) / max(1, yb - ya)
            return va + (vb - va) * p, max(ga, gb, key=GUVENLER.index)
    return seri[-1][1], seri[-1][2]


class Nehir(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.y0, self.y1 = int(spec.get("yil_bas") or 1300), int(spec.get("yil_son") or 1700)
        if self.y1 <= self.y0:
            self.y1 = self.y0 + 100
        self.gosterge = spec.get("gosterge") if spec.get("gosterge") in GOSTERGE_AD else "alan"
        kaynaklar = set(spec.get("_kaynaklar") or []) or None
        self.devletler = []
        for i, ad in enumerate((spec.get("devletler") or [])[:6]):
            seri = (alan_serisi(ad, self.y0, self.y1) if self.gosterge == "alan"
                    else veri_serisi(spec.get("veri"), ad, kaynaklar))
            if not seri:
                continue
            from motor.anlatim import cografya as cg
            renk = z.ADLI_RENK.get(cg.sade(ad), z.DEVLET_RENKLERI[i % len(z.DEVLET_RENKLERI)])
            self.devletler.append({"ad": ad, "seri": seri, "renk": renk})
        self.yillar = np.linspace(self.y0, self.y1, 160)
        self.degerler = np.zeros((len(self.devletler), len(self.yillar)))
        self.guven = np.full((len(self.devletler), len(self.yillar)), "", dtype=object)
        for i, d in enumerate(self.devletler):
            ys_ = [p[0] for p in d["seri"]]
            pchip = None
            if len(ys_) >= 3:   # akan, yumuşak şerit (değer aralığı korunur, aşma yok)
                from scipy.interpolate import PchipInterpolator
                pchip = PchipInterpolator(ys_, [p[1] for p in d["seri"]])
            for j, y in enumerate(self.yillar):
                v, g = degerde(d["seri"], y)
                if v is not None:
                    self.degerler[i, j], self.guven[i, j] = (float(pchip(y)) if pchip else v), g
        self.olaylar = [o for o in spec.get("olaylar") or [] if self.y0 <= int(o.get("yil", -9999)) <= self.y1][:6]
        self.sesler = [(0.0, "vuus")] + [(self._t_yil(int(o["yil"])), "pop") for o in self.olaylar]

    # zaman ekseni: dikeyde yukarıdan aşağı, yatayda soldan sağa
    def _t_yil(self, y):
        return 0.6 + (y - self.y0) / (self.y1 - self.y0) * self.sure * 0.75

    def _eksen(self):
        u = self.u
        if self.dikey:
            return (self.h * 0.20, self.h * 0.72, self.w * 0.12, self.w * 0.88)   # zaman y0..y1, kalınlık x0..x1
        return (self.w * 0.10, self.w * 0.92, self.h * 0.20, self.h * 0.82)

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        ust, alt = z.zemin_renkleri((0.10, 0.09, 0.08), (0.05, 0.04, 0.04), 0.02)
        g = cairo.LinearGradient(0, 0, 0, h)
        g.add_color_stop_rgb(0, *ust)
        g.add_color_stop_rgb(1, *alt)
        ctx.set_source(g)
        ctx.paint()
        b = self.s.get("baslik")
        if b:
            a = z.cikis(z.aralik(t, 0.1, 0.5))
            ys = z.yazi(z.buyuk(str(b)), int(54 * u), "baslik", (0.98, 0.94, 0.84), en_genis=int(w * 0.86))
            z.yuzey_ciz(ctx, ys, w / 2, h * (0.09 if self.dikey else 0.08), a)
        if not self.devletler:
            return
        t0, t1, k0, k1 = self._eksen()
        ilerleme = z.kis((t - 0.6) / max(0.1, self.sure * 0.75))
        n = len(self.yillar)
        son_j = max(1, int(ilerleme * (n - 1)))
        top = self.degerler.sum(axis=0)
        olcek = (k1 - k0) * 0.92 / max(1e-9, top.max())
        orta = (k0 + k1) / 2
        alt_sinir = orta - top * olcek / 2   # ortalanmış akış (silüet) tabanı

        def nokta(j, kal):
            zaman = t0 + (t1 - t0) * j / (n - 1)
            return (kal, zaman) if self.dikey else (zaman, kal)

        taban = alt_sinir.copy()
        for i, d in enumerate(self.devletler):
            v = self.degerler[i] * olcek
            ust_ = taban + v
            # şeridi, güven seviyesi değişen parçalara böl
            j = 0
            while j < son_j:
                if v[j] <= 0:
                    j += 1
                    continue
                gv = self.guven[i, j]
                k = j
                while k < son_j and v[k + 1 if k + 1 < n else k] > 0 and self.guven[i, k] == gv:
                    k += 1
                self._parca(ctx, taban, ust_, j, min(k + 1, son_j), nokta, d["renk"], gv)
                j = k + 1
            taban = ust_
        self._lejant(ctx, t)
        # zaman çizgisi + yıl sayacı
        j = son_j
        yil = int(self.yillar[min(j, n - 1)])
        ctx.set_source_rgba(1, 0.92, 0.7, 0.85)
        ctx.set_line_width(2.5 * u)
        x0, y0 = nokta(j, k0 - 10 * u)
        x1, y1 = nokta(j, k1 + 10 * u)
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y1)
        ctx.stroke()
        ys = z.yazi(str(yil), int(44 * u), "kalin", (1, 0.92, 0.7))
        if self.dikey:
            z.yuzey_ciz(ctx, ys, k1 - ys.get_width() / 2, y0 - ys.get_height() / 2 - 4 * u, 1)
        else:
            z.yuzey_ciz(ctx, ys, x0, k0 - 34 * u, 1)
        # olaylar: şeritte parlayan düğüm
        for o in self.olaylar:
            jo = int((int(o["yil"]) - self.y0) / (self.y1 - self.y0) * (n - 1))
            if jo > son_j:
                continue
            a = z.cikis(z.kis((son_j - jo) / 6))
            ad = o.get("devlet")
            idx = next((i for i, d in enumerate(self.devletler) if d["ad"] == ad), None)
            alt_ = alt_sinir[jo] + self.degerler[:idx, jo].sum() * olcek if idx is not None else orta
            kal = alt_ + (self.degerler[idx, jo] * olcek / 2 if idx is not None else 0)
            x, y = nokta(jo, kal)
            for r_, al in ((18, 0.25), (9, 0.9)):
                ctx.set_source_rgba(1, 0.95, 0.75, al * a)
                ctx.arc(x, y, r_ * u, 0, 2 * math.pi)
                ctx.fill()
            ye = z.yazi(f"{o['yil']} · {o.get('etiket', '')}", int(22 * u), "orta", (1, 1, 1), golge=int(2 * u))
            dx = 26 * u + ye.get_width() / 2
            z.yuzey_ciz(ctx, ye, x + (dx if x < w * 0.6 else -dx), y, a)
        # alt bilgi: kaynak + güven lejantı
        alt_y = h * (0.755 if self.dikey else 0.93)
        kaynak = ("Yüzölçümü: historical-basemaps sınırlarından hesaplandı — yaklaşık" if self.gosterge == "alan"
                  else f"{GOSTERGE_AD[self.gosterge].capitalize()}: senaryo kaynak kartları")
        ys = z.yazi(kaynak, int(18 * u), "duz", (0.85, 0.82, 0.75), en_genis=int(w * 0.9))
        z.yuzey_ciz(ctx, ys, w / 2, alt_y, 0.8)
        ys = z.yazi("dolu: ölçülmüş/yaklaşık · çizgili: tahmin · soluk: belirsiz · boşluk: veri yok", int(16 * u),
                    "duz", (0.75, 0.72, 0.66), en_genis=int(w * 0.9))
        z.yuzey_ciz(ctx, ys, w / 2, alt_y + 24 * u, 0.75)

    def _lejant(self, ctx, t):
        """Devlet adları üstte renkli çiplerde (şerit içi etiketler olay etiketleriyle çakışıyordu)."""
        u = self.u
        a = z.cikis(z.aralik(t, 0.3, 0.5))
        cipler = [(d, z.yazi(z.buyuk(d["ad"]), int(22 * u), "kalin", (1, 1, 1))) for d in self.devletler]
        ara = 22 * u
        top = sum(ys.get_width() + 34 * u for _, ys in cipler) + ara * (len(cipler) - 1)
        x = self.w / 2 - top / 2
        y = self.h * (0.155 if self.dikey else 0.15)
        for d, ys in cipler:
            ctx.set_source_rgba(*d["renk"], 0.95 * a)
            ctx.arc(x + 9 * u, y, 8 * u, 0, 2 * math.pi)
            ctx.fill()
            z.yuzey_ciz(ctx, ys, x + 24 * u + ys.get_width() / 2, y, a)
            x += ys.get_width() + 34 * u + ara

    def _parca(self, ctx, taban, ust, j0, j1, nokta, renk, guven):
        if j1 <= j0:
            return
        u = self.u
        ctx.save()
        ctx.new_path()
        for j in range(j0, j1 + 1):
            x, y = nokta(j, ust[j])
            (ctx.move_to if j == j0 else ctx.line_to)(x, y)
        for j in range(j1, j0 - 1, -1):
            x, y = nokta(j, taban[j])
            ctx.line_to(x, y)
        ctx.close_path()
        alfa = {"olculmus": 0.92, "yaklasik": 0.85, "tahmin": 0.55, "belirsiz": 0.38}.get(guven, 0.85)
        ctx.set_source_rgba(*(z.acik(renk, 0.45) if guven == "belirsiz" else renk), alfa)
        ctx.fill_preserve()
        if guven == "tahmin":   # tarama
            ctx.save()
            ctx.clip_preserve()
            ctx.set_source_rgba(1, 1, 1, 0.22)
            ctx.set_line_width(2 * u)
            for k in range(-int(self.h), int(self.w + self.h), int(14 * u)):
                ctx.move_to(k, 0)
                ctx.line_to(k + self.h, self.h)
            ctx.stroke()
            ctx.restore()
        if guven == "yaklasik":
            ctx.set_dash([8 * u, 6 * u])
        ctx.set_source_rgba(*z.acik(renk, 0.5), 0.8 if guven != "belirsiz" else 0.3)
        ctx.set_line_width(1.6 * u)
        ctx.stroke()
        ctx.restore()


def kaydet():
    sahneler.TURLER.setdefault("nehir", Nehir)


kaydet()
