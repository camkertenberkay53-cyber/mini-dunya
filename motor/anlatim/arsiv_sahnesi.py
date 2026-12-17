"""Faz-137: 'arsiv' sahnesi — gerçek tarihî eser (portre, minyatür, ferman/belge, gravür, eski harita) belgesel
diliyle: bulanık büyütülmüş kopyası zemini doldurur, keskin eser çerçevesiyle önde durur; ikisi zıt yönde yavaşça
kayar (derinlik), kamera esere doğru yaklaşır (Ken Burns), üstünden ışık süzülür; müze etiketi gibi ad/tarih plakası.

  {"tur": "arsiv", "ara": "Mehmed II portrait Gentile Bellini", "tip": "portre|minyatur|belge|gravur|harita",
   "baslik": "FATİH SULTAN MEHMET", "alt": "Gentile Bellini, 1480", "anlatim": [...]}

Eser (kamu malı, Wikimedia Commons) render'dan önce gorsel_paket.on_hazirlik ile indirilir ('_dosya'). İnemezse
sahne yazı ağırlıklı belgesel kartına döner (ad + alt yazı, eski kâğıt) — video düşmez.
"""
from __future__ import annotations

import math
import os

import cairo
from PIL import Image, ImageFilter

from motor.anlatim import cizim as z
from motor.anlatim import sahneler


class Arsiv(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.tip = spec.get("tip") if spec.get("tip") in ("portre", "minyatur", "belge", "gravur", "harita") else "portre"
        self.sesler = [(0.0, "vuus")]
        self.eser = self.zemin = None
        dosya = spec.get("_dosya")
        if dosya and os.path.exists(dosya):
            try:
                im = Image.open(dosya).convert("RGB")
                # keskin eser: ekranın %78 genişliği / %58 yüksekliğine sığar (dikeyde altyazı bölgesi boş kalır)
                en_w, en_h = w * (0.76 if self.dikey else 0.50), h * (0.42 if self.dikey else 0.60)
                o = min(en_w / im.width, en_h / im.height) * 1.18   # Ken Burns payı
                self.eser = z.pil_yuzey(im.resize((max(2, int(im.width * o)), max(2, int(im.height * o))),
                                                  Image.LANCZOS).convert("RGBA"))
                self.olc0 = 1 / 1.18
                # zemin: ekranı dolduran, bulanık, koyulaştırılmış kopya
                oz = max(w / im.width, h / im.height) * 1.15
                bz = im.resize((max(2, int(im.width * oz / 4)), max(2, int(im.height * oz / 4))))
                bz = bz.filter(ImageFilter.GaussianBlur(6)).resize((int(im.width * oz), int(im.height * oz)))
                self.zemin = z.pil_yuzey(bz.convert("RGBA"))
            except Exception:   # noqa: BLE001 — bozuk dosya: yazı kartına düş
                self.eser = self.zemin = None
        self.doku = z.kagit_dokusu(w, h, 13)
        self.vinyet = z.vinyet(w, h, 0.75)

    # -------------------------------------------------------------------------------------------------
    def _plaka(self, ctx, t, y):
        u = self.u
        a = z.cikis(z.aralik(t, 0.5, 0.6))
        if a <= 0:
            return
        ad = self.s.get("baslik") or ""
        alt = self.s.get("alt") or ""
        ys1 = z.yazi(z.buyuk(str(ad)), int(44 * u), "baslik", (0.98, 0.94, 0.84), harf_araligi=int(3 * u),
                     en_genis=int(self.w * 0.8)) if ad else None
        ys2 = z.yazi(str(alt), int(28 * u), "italik", (0.86, 0.80, 0.68), en_genis=int(self.w * 0.8)) if alt else None
        if not (ys1 or ys2):
            return
        gen = max(x.get_width() for x in (ys1, ys2) if x) + 70 * u
        yuk = sum(x.get_height() for x in (ys1, ys2) if x) + 34 * u
        x0 = self.w / 2 - gen / 2
        ctx.save()
        z.yuvarlak_dikdortgen(ctx, x0, y, gen, yuk, 6 * u)
        ctx.set_source_rgba(0.06, 0.04, 0.03, 0.78 * a)
        ctx.fill_preserve()
        ctx.set_source_rgba(0.78, 0.62, 0.32, 0.9 * a)
        ctx.set_line_width(2 * u)
        ctx.stroke()
        ctx.restore()
        yy = y + 17 * u
        for ys in (ys1, ys2):
            if ys:
                z.yuzey_ciz(ctx, ys, self.w / 2, yy + ys.get_height() / 2, a)
                yy += ys.get_height()

    def _cerceve(self, ctx, x, y, w, h, a):
        u = self.u
        ctx.save()
        if self.tip == "belge":   # kâğıt kenarı + gölge
            ctx.set_source_rgba(0, 0, 0, 0.45 * a)
            ctx.rectangle(x + 10 * u, y + 14 * u, w, h)
            ctx.fill()
        else:   # yaldızlı çerçeve (portre / minyatür / gravür / harita)
            for k, renk, al in ((26, (0.30, 0.20, 0.08), 0.95), (18, (0.80, 0.62, 0.28), 0.95), (8, (0.45, 0.32, 0.12), 1)):
                ctx.set_source_rgba(*renk, al * a)
                ctx.rectangle(x - k * u, y - k * u, w + 2 * k * u, h + 2 * k * u)
                ctx.fill()
        ctx.restore()

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        p = z.kis(t / self.sure)
        if self.eser is None:   # yedek: eski kâğıt üstünde ad + alt yazı (eser inmedi)
            ctx.set_source_rgb(0.15, 0.11, 0.08)
            ctx.paint()
            ctx.set_source_surface(self.doku, 0, 0)
            ctx.paint_with_alpha(0.2)
            self._plaka(ctx, t, h * (0.36 if self.dikey else 0.40))
            ctx.set_source_surface(self.vinyet, 0, 0)
            ctx.paint()
            return
        # 1) bulanık zemin, esere zıt yönde kayar
        zx = -math.sin(p * 1.2) * 18 * u
        z.yuzey_ciz(ctx, self.zemin, w / 2 + zx, h / 2, 1.0)
        ctx.set_source_rgba(0.03, 0.02, 0.01, 0.55)
        ctx.paint()
        # 2) keskin eser: Ken Burns (yaklaşma + hafif kayma); portrede yüzün olduğu üst üçte bire doğru
        olc = self.olc0 * (1.0 + 0.10 * z.yumusak(p))
        ew, eh = self.eser.get_width() * olc, self.eser.get_height() * olc
        cx = w / 2 + math.sin(p * 1.2) * 14 * u
        cy = h * (0.37 if self.dikey else 0.40)
        a = z.cikis(z.aralik(t, 0.0, 0.6))
        # görünen pencere sabit (çerçeve), içinde eser büyür → kamera esere yaklaşıyor hissi
        pw, ph = self.eser.get_width() * self.olc0, self.eser.get_height() * self.olc0
        self._cerceve(ctx, cx - pw / 2, cy - ph / 2, pw, ph, a)
        ctx.save()
        ctx.rectangle(cx - pw / 2, cy - ph / 2, pw, ph)
        ctx.clip()
        odak_y = -0.18 if self.tip == "portre" else 0.0   # portrede yüze doğru
        ctx.translate(cx, cy + odak_y * (eh - ph))
        ctx.scale(olc, olc)
        ctx.translate(-self.eser.get_width() / 2, -self.eser.get_height() / 2)
        ctx.set_source_surface(self.eser, 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_GOOD)
        ctx.paint_with_alpha(a)
        ctx.restore()
        # 3) eserin üstünden süzülen ışık
        ctx.save()
        ctx.rectangle(cx - pw / 2, cy - ph / 2, pw, ph)
        ctx.clip()
        lx = cx - pw / 2 + ((t * 0.18) % 1.6 - 0.3) * pw
        g = cairo.LinearGradient(lx - pw * 0.2, cy - ph / 2, lx + pw * 0.2, cy + ph / 2)
        g.add_color_stop_rgba(0, 1, 0.95, 0.85, 0)
        g.add_color_stop_rgba(0.5, 1, 0.95, 0.85, 0.10)
        g.add_color_stop_rgba(1, 1, 0.95, 0.85, 0)
        ctx.set_source(g)
        ctx.paint()
        ctx.restore()
        ctx.set_source_surface(self.vinyet, 0, 0)
        ctx.paint()
        # 4) müze plakası: dikeyde eserin altında (altyazı bölgesinin üstünde), yatayda altta
        self._plaka(ctx, t, min(cy + ph / 2 + 34 * u, h * (0.66 if self.dikey else 0.80)))
        # 5) kaynak notu
        ys = z.yazi("Wikimedia Commons · kamu malı", int(18 * u), "duz", (0.8, 0.76, 0.68))
        z.yuzey_ciz(ctx, ys, w - ys.get_width() / 2 - 20 * u, (cy - ph / 2) - 40 * u if self.dikey else h - 24 * u, 0.6)


def kaydet():
    sahneler.TURLER.setdefault("arsiv", Arsiv)


kaydet()
