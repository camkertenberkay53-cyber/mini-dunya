"""Faz-144: ÖLÇEK TELESKOBU — kamera küçükten büyüğe (ya da tersi) logaritmik yakınlaşır; her nesne GERÇEK oranında.

Doğruluk:
  * Bütün birim çevirileri ve oranlar KODDA hesaplanır (model oran yazmaz; yazarsa %3 toleransla doğrulanır).
  * Her nesne bir boyut taşır: uzunluk (çap/boy), alan, hacim. Aynı sahnede tek boyut; karışırsa sahne reddedilir.
  * Ekranda her nesnenin yanında bir çip:
      ÖLÇEKLİ  — büyüklük gerçek oranında çizildi (değer ölçülmüş/kaynaklı)
      YAKLAŞIK — oran gerçek ama değer kaynağında yaklaşık ("guven": "yaklasik")
      TEMSİLİ  — ekranda gerçek boyutu 1,5 pikselden küçük kalıyor → yerini gösteren işaret çizildi, boyut temsilî
  * hesap_kaydi(): her çevirinin ve oranın açık dökümü (rapora ve kontrol-kareleri'ne yazılır).

  {"tur": "teleskop", "baslik": "EVRENDE NE KADAR KÜÇÜĞÜZ?", "boyut": "uzunluk", "yon": "buyut",
   "nesneler": [{"ad": "İnsan", "deger": 1.7, "birim": "m", "kaynak": "k1"},
                {"ad": "Everest", "deger": 8849, "birim": "m", "kaynak": "k2"},
                {"ad": "Dünya (çap)", "deger": 12742, "birim": "km", "kaynak": "k3", "guven": "yaklasik"}]}
"""
from __future__ import annotations

import math

import cairo

from motor.anlatim import cizim as z
from motor.anlatim import sahneler

# SI tabanına çarpanlar (uzunluk → m, alan → m², hacim → m³)
BIRIMLER = {
    "uzunluk": {"nm": 1e-9, "µm": 1e-6, "um": 1e-6, "mikron": 1e-6, "mm": 1e-3, "cm": 1e-2, "m": 1.0, "km": 1e3,
                "mil": 1609.344, "deniz mili": 1852.0, "ft": 0.3048, "inç": 0.0254, "au": 1.495978707e11,
                "ışık yılı": 9.4607304725808e15, "isik yili": 9.4607304725808e15, "parsek": 3.0856775814913673e16},
    "alan": {"mm²": 1e-6, "cm²": 1e-4, "m²": 1.0, "dönüm": 1000.0, "hektar": 1e4, "ha": 1e4, "km²": 1e6,
             "km2": 1e6, "m2": 1.0},
    "hacim": {"ml": 1e-6, "l": 1e-3, "litre": 1e-3, "m³": 1.0, "m3": 1.0, "km³": 1e9, "km3": 1e9},
}
CIPLER = {"olcekli": ("ÖLÇEKLİ", (0.36, 0.82, 0.55)), "yaklasik": ("YAKLAŞIK", (1.0, 0.74, 0.30)),
          "temsili": ("TEMSİLİ", (0.70, 0.70, 0.78))}
ORAN_TOLERANS = 0.03
EN_KUCUK_PX = 1.5


class OlcekHatasi(ValueError):
    pass


def si(deger, birim: str, boyut: str) -> float:
    tablo = BIRIMLER.get(boyut)
    if tablo is None:
        raise OlcekHatasi(f"bilinmeyen boyut: {boyut}")
    b = str(birim).strip().lower().replace("^2", "²").replace("^3", "³")
    if b not in tablo:
        raise OlcekHatasi(f"'{birim}' bir {boyut} birimi değil")
    v = float(deger)
    if not math.isfinite(v) or v <= 0:
        raise OlcekHatasi(f"geçersiz değer: {deger}")
    return v * tablo[b]


def capa(v_si: float, boyut: str) -> float:
    """Çizim için doğrusal ölçü: uzunluk aynen; alan → eş alanlı dairenin çapı; hacim → eş hacimli kürenin çapı."""
    if boyut == "alan":
        return 2 * math.sqrt(v_si / math.pi)
    if boyut == "hacim":
        return 2 * (3 * v_si / (4 * math.pi)) ** (1 / 3)
    return v_si


def coz(spec: dict) -> list[dict]:
    """Nesneleri SI'ya çevirir, küçükten büyüğe dizer, ardışık oranları hesaplar. Hata → OlcekHatasi."""
    boyut = spec.get("boyut") or "uzunluk"
    out = []
    for n in (spec.get("nesneler") or [])[:7]:
        v = si(n.get("deger"), n.get("birim") or "", boyut)
        out.append({"ad": str(n.get("ad") or "?"), "deger": float(n["deger"]), "birim": n.get("birim"), "si": v,
                    "cap": capa(v, boyut), "guven": "yaklasik" if n.get("guven") == "yaklasik" else "olculmus",
                    "kaynak": n.get("kaynak"), "oran_iddia": n.get("oran")})
    if len(out) < 2:
        raise OlcekHatasi("en az 2 nesne gerekir")
    out.sort(key=lambda n: n["si"])
    for a, b in zip(out, out[1:]):
        b["oran"] = b["si"] / a["si"]
        if a["si"] == b["si"]:
            raise OlcekHatasi(f"{a['ad']} ile {b['ad']} aynı büyüklükte")
    for n in out:
        if n.get("oran_iddia") and n.get("oran"):
            fark = abs(float(n["oran_iddia"]) - n["oran"]) / n["oran"]
            if fark > ORAN_TOLERANS:
                raise OlcekHatasi(f"{n['ad']}: senaryodaki oran ×{n['oran_iddia']} ama hesap ×{n['oran']:.4g} "
                                  f"(%{fark * 100:.0f} fark)")
    return out


def hesap_kaydi(spec: dict) -> list[str]:
    boyut = spec.get("boyut") or "uzunluk"
    try:
        ns = coz(spec)
    except OlcekHatasi as e:
        return [f"HATA: {e}"]
    taban = {"uzunluk": "m", "alan": "m²", "hacim": "m³"}[boyut]
    satir = [f"boyut: {boyut} · taban birim: {taban}"]
    for n in ns:
        satir.append(f"{n['ad']}: {n['deger']:g} {n['birim']} = {n['si']:.6g} {taban}"
                     + (f" → çizim çapı {n['cap']:.6g} m" if boyut != "uzunluk" else "")
                     + f" [{n['guven']}; kaynak {n['kaynak']}]")
    for a, b in zip(ns, ns[1:]):
        satir.append(f"{b['ad']} / {a['ad']} = {b['si']:.6g} / {a['si']:.6g} = ×{b['oran']:.6g}")
    satir.append(f"uç oran: ×{ns[-1]['si'] / ns[0]['si']:.6g}")
    return satir


def oran_yazi(r: float) -> str:
    if r < 10:
        return f"{r:.1f}".replace(".", ",")
    if r < 1e6:
        return f"{int(round(r)):,}".replace(",", ".")
    e = int(math.floor(math.log10(r)))
    m = r / 10 ** e
    ust = str(e).translate(str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻"))
    return f"{m:.1f}".replace(".", ",") + f"·10{ust}"


def deger_yazi(n: dict) -> str:
    v = n["deger"]
    s = (f"{int(round(v)):,}".replace(",", ".") if abs(v - round(v)) < 1e-9 and v >= 1
         else f"{v:.3g}".replace(".", ","))
    return f"{'~' if n['guven'] == 'yaklasik' else ''}{s} {n['birim']}"


class Teleskop(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        try:
            self.ns = coz(spec)
        except OlcekHatasi:
            self.ns = []
        if spec.get("yon") == "kucult":
            self.sira = list(reversed(range(len(self.ns))))
        else:
            self.sira = list(range(len(self.ns)))
        self.hedef = min(self.w * 0.62, self.h * 0.40)   # odaktaki nesnenin ekrandaki çapı
        k = max(1, len(self.ns))
        self.dur = (self.sure - 0.8) / k
        self.sesler = [(0.0, "vuus")] + [(0.5 + i * self.dur, "pop") for i in range(k)]

    def _olcek(self, t):
        """Ekran pikseli / metre — odak nesneleri arasında log-doğrusal, durakta yumuşak bekleme."""
        if not self.ns:
            return 1.0
        p = max(0.0, (t - 0.5) / self.dur)
        i = min(int(p), len(self.sira) - 1)
        f = p - i
        a = self.ns[self.sira[i]]["cap"]
        if i + 1 >= len(self.sira):
            return self.hedef / a
        b = self.ns[self.sira[i + 1]]["cap"]
        q = z.kis(max(0.0, (f - 0.45) / 0.55))   # önce dur, sonra kay
        return self.hedef / math.exp(math.log(a) + (math.log(b) - math.log(a)) * q)

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        ust, alt = z.zemin_renkleri((0.04, 0.06, 0.12), (0.0, 0.01, 0.03), 0.02)
        g = cairo.RadialGradient(w / 2, h * 0.55, 0, w / 2, h * 0.55, max(w, h) * 0.8)
        g.add_color_stop_rgb(0, *ust)
        g.add_color_stop_rgb(1, *alt)
        ctx.set_source(g)
        ctx.paint()
        if self.ns:
            self._mercek(ctx, self._olcek(t))
        b = self.s.get("baslik")
        if b:
            ys = z.yazi(z.buyuk(str(b)), int(52 * u), "kalin", (1, 1, 1), en_genis=int(w * 0.86))
            z.yuzey_ciz(ctx, ys, w / 2, h * (0.10 if self.dikey else 0.09), z.cikis(z.aralik(t, 0.05, 0.4)))
        if not self.ns:
            return
        s = self._olcek(t)
        taban_y = h * (0.70 if self.dikey else 0.86)
        tx = w / 2
        # ölçek çubuğu (sol alt): 10'un kuvveti
        self._olcek_cubugu(ctx, s, taban_y)
        palet = [(0.35, 0.75, 1.0), (1.0, 0.55, 0.40), (0.55, 0.95, 0.65), (1.0, 0.82, 0.35), (0.80, 0.60, 1.0),
                 (0.40, 0.95, 0.95), (1.0, 0.50, 0.75)]
        gorunen = []
        for i in reversed(range(len(self.ns))):
            n = self.ns[i]
            d = n["cap"] * s
            renk = palet[i % len(palet)]
            if d > max(w, h) * 6:
                continue   # ekranı tamamen aşan nesne: zemin gibi (yalnız kenarı görünmez)
            if d >= EN_KUCUK_PX:
                r = d / 2
                ctx.set_source_rgba(*renk, 0.16)
                ctx.arc(tx, taban_y - r, r, 0, 2 * math.pi)
                ctx.fill_preserve()
                ctx.set_source_rgba(*renk, 0.95)
                ctx.set_line_width(min(3 * u, max(1.0, d * 0.08)))
                ctx.stroke()
                gorunen.append((i, d, "yaklasik" if n["guven"] == "yaklasik" else "olcekli"))
            else:   # gerçek boyutu piksel altında → işaret
                ctx.set_source_rgba(*renk, 0.95)
                ctx.arc(tx, taban_y - 3 * u, 3 * u, 0, 2 * math.pi)
                ctx.fill()
                gorunen.append((i, d, "temsili"))
        # etiket: odaktaki nesne (çemberin üstünde) + içindeki bir küçüğü (sağda, kılavuz çizgili)
        odak = min(gorunen, key=lambda g_: abs(math.log(max(g_[1], 1e-3) / self.hedef)))
        i, d, cip = odak
        self._etiket(ctx, self.ns[i], cip, tx, max(h * 0.27, taban_y - min(d, h * 0.55) - 64 * u), sol=False)
        if i > 0:
            k_ = next(g_ for g_ in gorunen if g_[0] == i - 1)
            d2 = max(k_[1], 6 * u)
            yy = taban_y - d2 / 2
            ex = tx + max(d2 / 2, 6 * u) + 70 * u
            ctx.set_source_rgba(1, 1, 1, 0.55)
            ctx.set_line_width(1.5 * u)
            ctx.move_to(tx + d2 / 2 + 3 * u, yy)
            ctx.line_to(ex - 8 * u, yy - 50 * u)
            ctx.stroke()
            self._etiket(ctx, self.ns[i - 1], k_[2], ex, yy - 70 * u, sol=True)
        # oran rozeti: odaktaki geçiş
        p = max(0.0, (t - 0.5) / self.dur)
        j = min(int(p), len(self.sira) - 1)
        if j >= 1 or (p - j) > 0.5:
            a_ = self.ns[self.sira[max(0, j - 1 if (p - j) <= 0.5 else j)]]
            b_ = self.ns[self.sira[min(len(self.sira) - 1, j if (p - j) <= 0.5 else j + 1)]]
            if a_ is not b_:
                buyuk, kucuk = (a_, b_) if a_["si"] > b_["si"] else (b_, a_)
                r = buyuk["si"] / kucuk["si"]
                ys = z.yazi(f"{buyuk['ad']} / {kucuk['ad']} = {oran_yazi(r)} kat", int(30 * u), "kalin", (1, 0.92, 0.6),
                            en_genis=int(w * 0.86), golge=int(3 * u))
                z.yuzey_ciz(ctx, ys, w / 2, h * (0.19 if self.dikey else 0.17), 0.95)
        ys = z.yazi("Oranlar kodla hesaplandı · daireler gerçek oranında" + (
            " (alan → eş alanlı daire)" if self.s.get("boyut") == "alan" else
            " (hacim → eş hacimli küre)" if self.s.get("boyut") == "hacim" else ""),
            int(17 * u), "duz", (0.75, 0.8, 0.9), en_genis=int(w * 0.9))
        z.yuzey_ciz(ctx, ys, w / 2, taban_y + 64 * u, 0.75)

    def _etiket(self, ctx, n, cip, x, y, sol):
        u = self.u
        ad = z.yazi(n["ad"], int(30 * u), "kalin", (1, 1, 1), golge=int(3 * u))
        dg = z.yazi(deger_yazi(n), int(24 * u), "orta", (0.85, 0.9, 1.0), golge=int(2 * u))
        metin, renk = CIPLER[cip]
        cy = z.yazi(metin, int(15 * u), "kalin", (0.05, 0.05, 0.08))
        gen = max(ad.get_width(), dg.get_width(), cy.get_width() + 20 * u)
        x0 = x if sol else x - gen / 2
        x0 = min(max(x0, 20 * u), self.w - gen - 20 * u)
        z.yuzey_ciz(ctx, ad, x0 + ad.get_width() / 2, y - 28 * u, 1)
        z.yuzey_ciz(ctx, dg, x0 + dg.get_width() / 2, y + 2 * u, 1)
        cw, ch = cy.get_width() + 18 * u, cy.get_height() + 8 * u
        r_ = ch / 2
        ctx.new_sub_path()
        ctx.arc(x0 + cw - r_, y + 20 * u + r_, r_, -math.pi / 2, math.pi / 2)
        ctx.arc(x0 + r_, y + 20 * u + r_, r_, math.pi / 2, 3 * math.pi / 2)
        ctx.close_path()
        ctx.set_source_rgba(*renk, 0.95)
        ctx.fill()
        z.yuzey_ciz(ctx, cy, x0 + cw / 2, y + 20 * u + ch / 2, 1)

    def _mercek(self, ctx, s):
        """Teleskop vizörü: kenarda vinyet + yakınlaşmayla dönen ince log-ölçek çentikleri."""
        w, h, u = self.w, self.h, self.u
        cx, cy = w / 2, h * (0.45 if self.dikey else 0.52)
        R = min(w, h) * 0.47 if not self.dikey else w * 0.48
        g = cairo.RadialGradient(cx, cy, R * 0.92, cx, cy, max(w, h) * 0.75)
        g.add_color_stop_rgba(0, 0, 0, 0, 0)
        g.add_color_stop_rgba(0.25, 0, 0, 0, 0.45)
        g.add_color_stop_rgba(1, 0, 0, 0, 0.85)
        ctx.set_source(g)
        ctx.paint()
        don = -math.log10(max(s, 1e-300)) * 0.9   # her 10 kat yakınlaşma ≈ 52° dönüş
        ctx.set_line_width(1.6 * u)
        for k in range(72):
            a_ = don + k * 2 * math.pi / 72
            uzun = k % 6 == 0
            ctx.set_source_rgba(0.7, 0.85, 1.0, 0.55 if uzun else 0.25)
            r0, r1 = R, R + (16 if uzun else 8) * u
            ctx.move_to(cx + r0 * math.cos(a_), cy + r0 * math.sin(a_))
            ctx.line_to(cx + r1 * math.cos(a_), cy + r1 * math.sin(a_))
            ctx.stroke()
        ctx.set_source_rgba(0.7, 0.85, 1.0, 0.25)
        ctx.arc(cx, cy, R, 0, 2 * math.pi)
        ctx.stroke()

    def _olcek_cubugu(self, ctx, s, taban_y):
        u = self.u
        hedef_px = self.w * 0.22
        m = hedef_px / s
        e = math.floor(math.log10(m))
        m10 = 10 ** e
        px = m10 * s
        x0, y = 40 * u, taban_y + 22 * u
        ctx.set_source_rgba(1, 1, 1, 0.7)
        ctx.set_line_width(2 * u)
        ctx.move_to(x0, y - 6 * u); ctx.line_to(x0, y); ctx.line_to(x0 + px, y); ctx.line_to(x0 + px, y - 6 * u)
        ctx.stroke()
        ys = z.yazi(uzunluk_yazi(m10), int(17 * u), "orta", (1, 1, 1))
        z.yuzey_ciz(ctx, ys, x0 + px + 12 * u + ys.get_width() / 2, y - 3 * u, 0.8)


def uzunluk_yazi(m: float) -> str:
    for esik, ad, c in ((9.4607304725808e15, "ışık yılı", 9.4607304725808e15), (1.495978707e11, "AU", 1.495978707e11),
                        (1e3, "km", 1e3), (1, "m", 1), (1e-2, "cm", 1e-2), (1e-3, "mm", 1e-3), (1e-6, "µm", 1e-6),
                        (1e-9, "nm", 1e-9)):
        if m >= esik:
            v = m / c
            return (f"{v:g}" if v < 1e4 else f"10{str(int(round(math.log10(v)))).translate(str.maketrans('0123456789-', '⁰¹²³⁴⁵⁶⁷⁸⁹⁻'))}") + f" {ad}"
    return f"{m:.1e} m"


def denetle(sahneler_: list[dict], kimlikler: set) -> list[str]:
    h = []
    for i, s_ in enumerate(sahneler_, 1):
        if s_.get("tur") != "teleskop":
            continue
        try:
            coz(s_)
        except OlcekHatasi as e:
            h.append(f"sahne {i}: ölçek teleskobu — {e}")
        for n in s_.get("nesneler") or []:
            if n.get("kaynak") not in kimlikler:
                h.append(f"sahne {i}: ölçek teleskobu '{n.get('ad')}' değeri kaynak kartı olmadan — kart kimliği ver")
    return h


def kaydet():
    sahneler.TURLER.setdefault("teleskop", Teleskop)


kaydet()
