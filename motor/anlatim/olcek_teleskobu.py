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
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import sahneler

# SI tabanına çarpanlar (uzunluk → m, alan → m², hacim → m³)
BIRIMLER = {
    "uzunluk": {"fm": 1e-15, "pm": 1e-12, "å": 1e-10, "nm": 1e-9, "µm": 1e-6, "um": 1e-6, "mikron": 1e-6, "mm": 1e-3, "cm": 1e-2, "m": 1.0, "km": 1e3,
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
    from motor.anlatim import evren_katalog as ek
    for n in (spec.get("nesneler") or [])[:16]:
        if n.get("katalog"):   # Faz-146: doğrulanmış katalog — değer/birim/kaynak buradan (modelinki yok sayılır)
            if n["katalog"] not in ek.KATALOG:
                raise OlcekHatasi(f"katalogda '{n['katalog']}' yok")
            if boyut != "uzunluk":
                raise OlcekHatasi("katalog nesneleri yalnız 'uzunluk' boyutunda")
            n = {**ek.nesne(n["katalog"]), "oran": n.get("oran"), **({"ad": n["ad"]} if n.get("ad") else {})}
        v = si(n.get("deger"), n.get("birim") or "", boyut)
        out.append({"ad": str(n.get("ad") or "?"), "deger": float(n["deger"]), "birim": n.get("birim"), "si": v,
                    "cap": capa(v, boyut), "guven": "yaklasik" if n.get("guven") == "yaklasik" else "olculmus",
                    "kaynak": n.get("kaynak"), "oran_iddia": n.get("oran"), "cizim": n.get("cizim"),
                    "katalog": n.get("katalog")})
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
    if v >= 1e9:
        s = f"{v / 1e9:.3g}".replace(".", ",") + " milyar"
    elif v >= 1e6:
        s = f"{v / 1e6:.3g}".replace(".", ",") + " milyon"
    elif abs(v - round(v)) < 1e-9 and v >= 1:
        s = f"{int(round(v)):,}".replace(",", ".")
    else:
        s = f"{v:,.2f}".rstrip("0").rstrip(".").replace(",", "X").replace(".", ",").replace("X", ".") if v >= 1 \
            else f"{v:.3g}".replace(".", ",")
    return f"{'~' if n['guven'] == 'yaklasik' else ''}{s} {n['birim']}"


class Teleskop(sahneler.Sahne):
    """Faz-146: nesneler yan yana (küçükten büyüğe) gerçek oranlarında; kamera odaktan odağa logaritmik kayar.
    Zemin ölçeğe göre değişir: mikro dünya (bokeh) → yeryüzü (ufuk, gökyüzü) → uzay (paralaks yıldız alanı)."""

    GENISLIK = {"dag": 2.6, "insan": 0.3, "kule": 0.3, "bakteri": 1.0}

    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        try:
            self.ns = coz(spec)
        except OlcekHatasi:
            self.ns = []
        self.sira = list(range(len(self.ns)))
        if spec.get("yon") == "kucult":
            self.sira.reverse()
        self.hedef = min(self.w * 0.56, self.h * 0.36)
        k = max(1, len(self.ns))
        self.dur = (self.sure - 0.8) / k
        self.sesler = [(0.0, "vuus")] + [(0.5 + i * self.dur, "pop") for i in range(k)]
        # dünya konumları (m): yan yana, aralık küçük olanın yarısı
        x = 0.0
        for i, n in enumerate(self.ns):
            gen = n["cap"] * self.GENISLIK.get(n.get("cizim"), 1.0)
            if i:
                x += self.ns[i - 1]["_gen"] / 2 + 0.35 * min(gen, self.ns[i - 1]["_gen"]) + gen / 2
            n["_gen"], n["_x"] = gen, x
            from motor.anlatim import evren_katalog as ek
            n["_boyut"] = max(n["cap"] * ek.DIKEY_YER.get(n.get("cizim"), 1.0), gen)   # kadraja sığacak en büyük ölçü
        rng = np.random.default_rng(17)
        self.yildiz = [rng.random((260, 3)) for _ in range(3)]   # 3 paralaks katmanı: (x, y, parlaklık)
        self.bokeh = rng.random((24, 4))

    def _kamera(self, t):
        """(piksel/metre, dünya x merkezi)"""
        if not self.ns:
            return 1.0, 0.0
        p = max(0.0, (t - 0.5) / self.dur)
        i = min(int(p), len(self.sira) - 1)
        a = self.ns[self.sira[i]]
        if i + 1 >= len(self.sira):
            return self.hedef / a["_boyut"], a["_x"]
        b = self.ns[self.sira[i + 1]]
        q = z.kis(max(0.0, (p - i - 0.45) / 0.55))
        la, lb = math.log(a["_boyut"]), math.log(b["_boyut"])
        s = self.hedef / math.exp(la + (lb - la) * q)
        # konum: a'nın EKRANDAKİ kayması doğrusal (0 → son konumu); böylece geçişte iki nesne de kadrajda kalır
        sb = self.hedef / b["_boyut"]
        kay = q * (a["_x"] - b["_x"]) * sb
        return s, a["_x"] - kay / s

    def _olcek(self, t):
        return self._kamera(t)[0]

    def _ortam(self, m):
        """Ekranın kapsadığı metreye göre ortam ağırlıkları (mikro, yeryüzü, uzay)."""
        lg = math.log10(max(m, 1e-30))
        mikro = 1 - z.kis((lg + 3.0) / 1.5)
        uzay = z.kis((lg - 4.6) / 1.6)
        return mikro, max(0.0, 1 - mikro - uzay), uzay

    def _zemin(self, ctx, s, t, taban_y):
        w, h, u = self.w, self.h, self.u
        mik, yer, uz = self._ortam(self.w / s)
        renk = lambda a, b, c: tuple(mik * x + yer * y + uz * zz for x, y, zz in zip(a, b, c))   # noqa: E731
        g = cairo.LinearGradient(0, 0, 0, h)
        g.add_color_stop_rgb(0, *renk((0.02, 0.10, 0.12), (0.05, 0.10, 0.28), (0.0, 0.0, 0.02)))
        g.add_color_stop_rgb(taban_y / h, *renk((0.04, 0.20, 0.22), (0.85, 0.45, 0.30), (0.02, 0.02, 0.06)))
        g.add_color_stop_rgb(1, *renk((0.01, 0.06, 0.07), (0.06, 0.05, 0.06), (0.0, 0.0, 0.02)))
        ctx.set_source(g)
        ctx.paint()
        log_s = math.log10(max(s, 1e-300))
        if uz > 0.01:   # paralaks yıldız alanı — sonsuz yakınlaşma (log-periyodik katmanlar)
            for k, kat in enumerate(self.yildiz):
                hiz = 0.25 + 0.2 * k
                for kopya in (0.0, 0.5):
                    f = (-log_s * hiz + kopya) % 1.0
                    olc = 10 ** f
                    a = math.sin(math.pi * f) * uz
                    for x, y, b in kat:
                        px = w / 2 + (x - 0.5) * w * 1.4 / olc * 1.6
                        py = h * 0.45 + (y - 0.5) * h * 1.2 / olc * 1.6
                        if 0 <= px <= w and 0 <= py <= h:
                            ctx.set_source_rgba(0.85, 0.9, 1.0, a * (0.25 + 0.6 * b))
                            ctx.arc(px, py, (0.6 + 1.4 * b) * u * (1.2 - 0.6 * f), 0, 2 * math.pi)
                            ctx.fill()
        if mik > 0.01:   # mikro dünya: süzülen bulanık daireler
            for x, y, r, b in self.bokeh:
                px = (x * w + t * 8 * u * (b - 0.5)) % w
                py = (y * h * 0.8 + t * 5 * u) % (h * 0.8)
                rr = (20 + 70 * r) * u
                gr = cairo.RadialGradient(px, py, 0, px, py, rr)
                gr.add_color_stop_rgba(0, 0.4, 0.9, 0.85, 0.10 * mik)
                gr.add_color_stop_rgba(1, 0.4, 0.9, 0.85, 0)
                ctx.set_source(gr)
                ctx.arc(px, py, rr, 0, 2 * math.pi)
                ctx.fill()
        if yer > 0.01:   # yeryüzü: ufuk parlaması + zemin
            gr = cairo.LinearGradient(0, taban_y, 0, h)
            gr.add_color_stop_rgba(0, 0.10, 0.09, 0.10, yer)
            gr.add_color_stop_rgba(1, 0.03, 0.03, 0.04, yer)
            ctx.set_source(gr)
            ctx.rectangle(0, taban_y, w, h - taban_y)
            ctx.fill()
            ctx.set_source_rgba(1, 0.75, 0.5, 0.35 * yer)
            ctx.set_line_width(2 * u)
            ctx.move_to(0, taban_y)
            ctx.line_to(w, taban_y)
            ctx.stroke()

    def ciz(self, ctx, t):
        from motor.anlatim import evren_katalog as ek
        w, h, u = self.w, self.h, self.u
        taban_y = h * (0.66 if self.dikey else 0.84)
        s, xm = self._kamera(t) if self.ns else (1.0, 0.0)
        self._zemin(ctx, s, t, taban_y)
        if self.ns:
            self._mercek(ctx, s)
        b = self.s.get("baslik")
        if b:
            ys = z.yazi(z.buyuk(str(b)), int(52 * u), "kalin", (1, 1, 1), en_genis=int(w * 0.86), golge=int(3 * u))
            z.yuzey_ciz(ctx, ys, w / 2, h * (0.10 if self.dikey else 0.09), z.cikis(z.aralik(t, 0.05, 0.4)))
        if not self.ns:
            return
        self._olcek_cubugu(ctx, s, taban_y)
        palet = [(0.35, 0.75, 1.0), (1.0, 0.55, 0.40), (0.55, 0.95, 0.65), (1.0, 0.82, 0.35), (0.80, 0.60, 1.0),
                 (0.40, 0.95, 0.95), (1.0, 0.50, 0.75), (0.9, 0.9, 0.6)]
        gorunen = []
        for i in reversed(range(len(self.ns))):
            n = self.ns[i]
            d = n["cap"] * s
            x = w / 2 + (n["_x"] - xm) * s
            if d > 3e6 or x + n["_gen"] * s / 2 < -w or x - n["_gen"] * s / 2 > 2 * w:   # dev nesne kenarı da görünür
                continue
            cz = ek.CIZERLER.get(n.get("cizim"))
            if d >= EN_KUCUK_PX:
                if cz:
                    cz(ctx, x, taban_y, d, t)
                else:
                    r = d / 2
                    renk = palet[i % len(palet)]
                    ctx.set_source_rgba(*renk, 0.16)
                    ctx.arc(x, taban_y - r, r, 0, 2 * math.pi)
                    ctx.fill_preserve()
                    ctx.set_source_rgba(*renk, 0.95)
                    ctx.set_line_width(min(3 * u, max(1.0, d * 0.08)))
                    ctx.stroke()
                gorunen.append((i, d, x, "yaklasik" if n["guven"] == "yaklasik" else "olcekli"))
            else:
                ctx.set_source_rgba(1, 1, 1, 0.95)
                ctx.arc(x, taban_y - 3 * u, 3 * u, 0, 2 * math.pi)
                ctx.fill()
                gorunen.append((i, d, x, "temsili"))
        if not gorunen:
            return
        p0 = max(0.0, (t - 0.5) / self.dur)
        q0 = p0 - int(p0)
        gecis = math.sin(math.pi * min(1.0, max(0.0, (q0 - 0.45) / 0.55))) if int(p0) + 1 < len(self.sira) else 0.0
        la = max(0.0, 1 - 2.5 * gecis)   # geçişte etiketler söner, sayaç öne çıkar
        odak = min(gorunen, key=lambda g_: abs(math.log(max(self.ns[g_[0]]["_boyut"] * s, 1e-3) / self.hedef)))
        i, d, x, cip = odak
        yuk = d * ek.DIKEY_YER.get(self.ns[i].get("cizim"), 1.0)
        self._etiket(ctx, self.ns[i], cip, x, max(h * 0.27, min(taban_y - h * 0.22, taban_y - min(yuk, h * 0.5) - 64 * u)), sol=False, a=la)
        if i > 0:   # bir küçüğü: solunda küçülerek kalır
            k_ = next((g_ for g_ in gorunen if g_[0] == i - 1), None)
            if k_ and k_[2] > 0:
                yk = max(6 * u, k_[1] * ek.DIKEY_YER.get(self.ns[i - 1].get("cizim"), 1.0))
                ey = taban_y - yk - 120 * u
                lx = max(110 * u, min(k_[2], x - self.ns[i]["_gen"] * s / 2 - 110 * u))   # odağın gövdesinden uzak
                ctx.set_source_rgba(1, 1, 1, 0.55 * la)
                ctx.set_line_width(1.5 * u)
                ctx.move_to(k_[2], taban_y - yk - 4 * u)
                ctx.line_to(lx, ey + 50 * u)
                ctx.stroke()
                self._etiket(ctx, self.ns[i - 1], k_[3], lx, ey, sol=False, a=la)
        # yolculuk sayacı: geçişte ekranın kapsadığı genişlik (10'un kuvveti) — kesintisiz ölçek hissi
        if gecis > 0.02:
            m = w / s
            us = int(math.floor(math.log10(m)))
            on = z.yazi("10", int(84 * u), "kalin", (1, 1, 1), golge=int(4 * u))
            us_ = z.yazi(str(us).replace("-", "−"), int(44 * u), "kalin", (1, 0.92, 0.6), golge=int(3 * u))
            bi = z.yazi(" m", int(84 * u), "kalin", (1, 1, 1), golge=int(4 * u))
            top = on.get_width() + us_.get_width() + bi.get_width()
            x0, yc = w / 2 - top / 2, h * (0.40 if self.dikey else 0.45)
            z.yuzey_ciz(ctx, on, x0 + on.get_width() / 2, yc, 0.85 * gecis)
            z.yuzey_ciz(ctx, us_, x0 + on.get_width() + us_.get_width() / 2, yc - 26 * u, 0.85 * gecis)
            z.yuzey_ciz(ctx, bi, x0 + on.get_width() + us_.get_width() + bi.get_width() / 2, yc, 0.85 * gecis)
            ys = z.yazi(f"ekran genişliği ≈ {uzunluk_yazi(m)}", int(24 * u), "orta", (0.85, 0.9, 1.0), golge=int(2 * u))
            z.yuzey_ciz(ctx, ys, w / 2, h * (0.40 if self.dikey else 0.45) + 66 * u, 0.85 * gecis)
        # oran rozeti
        p = max(0.0, (t - 0.5) / self.dur)
        j = min(int(p), len(self.sira) - 1)
        ilk, son = (j - 1, j) if (p - j) <= 0.5 else (j, j + 1)
        if 0 <= ilk and son < len(self.sira):
            a_, b_ = self.ns[self.sira[ilk]], self.ns[self.sira[son]]
            buyuk, kucuk = (a_, b_) if a_["si"] > b_["si"] else (b_, a_)
            ys = z.yazi(f"{buyuk['ad']} / {kucuk['ad']} = {oran_yazi(buyuk['si'] / kucuk['si'])} kat", int(30 * u),
                        "kalin", (1, 0.92, 0.6), en_genis=int(w * 0.86), golge=int(3 * u))
            z.yuzey_ciz(ctx, ys, w / 2, h * (0.19 if self.dikey else 0.17), 0.95)
        kaynak = str(self.ns[i].get("kaynak") or "")
        ys = z.yazi("Oranlar kodla hesaplandı · nesneler gerçek oranında" + (f" · {kaynak}" if kaynak.startswith(
            "katalog") else ""), int(17 * u), "duz", (0.8, 0.84, 0.92), en_genis=int(w * 0.9))
        z.yuzey_ciz(ctx, ys, w / 2, taban_y + 64 * u, 0.8)

    def _etiket(self, ctx, n, cip, x, y, sol, a=1.0):
        u = self.u
        ad = z.yazi(n["ad"], int(30 * u), "kalin", (1, 1, 1), golge=int(3 * u))
        dg = z.yazi(deger_yazi(n), int(24 * u), "orta", (0.85, 0.9, 1.0), golge=int(2 * u))
        metin, renk = CIPLER[cip]
        cy = z.yazi(metin, int(15 * u), "kalin", (0.05, 0.05, 0.08))
        gen = max(ad.get_width(), dg.get_width(), cy.get_width() + 20 * u)
        x0 = x if sol else x - gen / 2
        x0 = min(max(x0, 20 * u), self.w - gen - 20 * u)
        if a <= 0.01:
            return
        z.yuzey_ciz(ctx, ad, x0 + ad.get_width() / 2, y - 28 * u, a)
        z.yuzey_ciz(ctx, dg, x0 + dg.get_width() / 2, y + 2 * u, a)
        cw, ch = cy.get_width() + 18 * u, cy.get_height() + 8 * u
        r_ = ch / 2
        ctx.new_sub_path()
        ctx.arc(x0 + cw - r_, y + 20 * u + r_, r_, -math.pi / 2, math.pi / 2)
        ctx.arc(x0 + r_, y + 20 * u + r_, r_, math.pi / 2, 3 * math.pi / 2)
        ctx.close_path()
        ctx.set_source_rgba(*renk, 0.95 * a)
        ctx.fill()
        z.yuzey_ciz(ctx, cy, x0 + cw / 2, y + 20 * u + ch / 2, a)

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
                        (1e-9, "nm", 1e-9), (1e-12, "pm", 1e-12), (1e-15, "fm", 1e-15)):
        if m >= esik:
            v = m / c
            if v < 1000:
                yaz = f"{v:.3g}".replace(".", ",")
            elif v < 1e6:
                yaz = f"{int(round(v, -int(math.log10(v)) + 2)):,}".replace(",", ".")
            elif v < 1e9:
                yaz = f"{v / 1e6:.3g}".replace(".", ",") + " milyon"
            else:
                yaz = f"{v / 1e9:.3g}".replace(".", ",") + " milyar"
            return f"{yaz} {ad}"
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
            if not n.get("katalog") and n.get("kaynak") not in kimlikler:
                h.append(f"sahne {i}: ölçek teleskobu '{n.get('ad')}' değeri kaynak kartı olmadan — kart kimliği ver")
    return h


def kaydet():
    sahneler.TURLER.setdefault("teleskop", Teleskop)


kaydet()
