"""Faz-149/B: SENKRON ÇOK ÖLÇEKLİ DEPREM LABORATUVARI — TEK kaynak, TEK simülasyon saati; aynı an üç ölçekte:
  1) yer altı blok kesiti: odak (hiposantr) derinliğinden küresel P/S cepheleri, fay kırılmasının ilerleyişi
  2) yüzey haritası: cephelerin yüzeyle kesişimi (√(R² − D²)) ve istasyonlara varış
  3) sismogramlar: her istasyonda P ve S varışı (zamanlar HESAPLI; dalga biçimi sentetik, genlik temsilî)
Kamera blok kesitten haritaya geçerken saat durmaz; sismogram şeridi hep görünür.

Model (ekranda yazılı):
  homojen yarı uzay Vp = 6,0 km/s, Vs = 3,5 km/s; hiposantral uzaklık r = √(Δ² + D²); t = r / V
  kırılma uzunluğu L = 10^(−2,44 + 0,59·M) km (Wells & Coppersmith 1994, yer altı kırılma uzunluğu)
  kırılma hızı ≈ 0,8·Vs (tek yönlü); genlik ∝ 1/r (geometrik yayılma), S/P genlik oranı temsilî

  {"tur": "deprem_lab", "baslik": "17 AĞUSTOS 1999: DALGALAR NASIL YAYILDI?", "buyukluk": 7.4, "derinlik_km": 15,
   "istasyonlar": [{"ad": "İzmit", "mesafe_km": 10}, {"ad": "İstanbul", "mesafe_km": 90, "yon": 300}],
   "kaynak": "k2"}
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go
from motor.anlatim import sahneler

VP, VS = 6.0, 3.5
KIRILMA_ORAN = 0.8


class DepremHatasi(ValueError):
    pass


def kirilma_uzunlugu(M: float) -> float:
    return 10 ** (-2.44 + 0.59 * M)


def coz(spec: dict) -> dict:
    try:
        M = float(spec.get("buyukluk") or 7.0)
        D = float(spec.get("derinlik_km") or 10)
    except (TypeError, ValueError) as e:
        raise DepremHatasi(f"geçersiz sayı: {e}") from e
    if not (4.0 <= M <= 9.5) or not (1 <= D <= 700):
        raise DepremHatasi("büyüklük 4-9,5 / derinlik 1-700 km aralığında olmalı")
    ist = []
    for i, s in enumerate((spec.get("istasyonlar") or [])[:4]):
        try:
            d = float(s["mesafe_km"])
        except (KeyError, TypeError, ValueError) as e:
            raise DepremHatasi(f"istasyon mesafesi geçersiz: {s}") from e
        if not (0 <= d <= 1500):
            raise DepremHatasi(f"{s.get('ad')}: {d} km bu yerel model için aralık dışı (0-1500 km)")
        r = math.hypot(d, D)
        ist.append({"ad": str(s.get("ad") or f"İst {i + 1}"), "d": d, "r": r, "tp": r / VP, "ts": r / VS,
                    "yon": float(s.get("yon", 40 + i * 95)) % 360})
    if not ist:
        raise DepremHatasi("en az 1 istasyon gerekir")
    L = kirilma_uzunlugu(M)
    return {"M": M, "D": D, "L": L, "kirilma_sn": L / (KIRILMA_ORAN * VS), "ist": sorted(ist, key=lambda s: s["r"]),
            "T": max(s["ts"] for s in ist) * 1.25 + 3}


def model_karti(spec: dict) -> dict:
    r = coz(spec)
    return {"model": "deprem_lab", "kaynak": spec.get("kaynak"),
            "denklemler": ["r = √(Δ² + D²)", "t_P = r/Vp, t_S = r/Vs", "L = 10^(−2,44+0,59M)"],
            "varsayimlar": [f"homojen yarı uzay Vp {VP}, Vs {VS} km/s", "nokta kaynaktan küresel cephe",
                            "sismogram sentetik, genlik temsilî (∝ 1/r)", "kırılma tek yönlü, hız 0,8·Vs"],
            "girdiler": {"buyukluk": r["M"], "derinlik_km": r["D"]},
            "ciktilar": {"kirilma_uzunlugu_km": round(r["L"], 1), "kirilma_suresi_sn": round(r["kirilma_sn"], 1),
                         **{s["ad"]: {"P_sn": round(s["tp"], 1), "S_sn": round(s["ts"], 1),
                                      "S-P_sn": round(s["ts"] - s["tp"], 1)} for s in r["ist"]}}}


def sismogram(t: np.ndarray, s: dict, kirilma_sn: float) -> np.ndarray:
    """Sentetik iz: P (yüksek frekans, küçük) + S (düşük frekans, büyük), genlik ∝ 1/r; süre kırılma süresiyle uzar."""
    out = np.zeros_like(t)
    for t0, f, A in ((s["tp"], 6.0, 0.25), (s["ts"], 2.5, 1.0)):
        x = t - t0
        zarf = np.where(x > 0, (1 - np.exp(-x / 0.15)) * np.exp(-x / max(1.5, kirilma_sn * 0.5)), 0)
        out += A * zarf * np.sin(2 * math.pi * f * x + 0.7 * np.sin(2 * math.pi * 0.9 * x))
    return out * 30 / max(s["r"], 5)


class DepremLab(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        try:
            self.r = coz(spec)
            self.kart = model_karti(spec)
        except DepremHatasi:
            self.r = None
            return
        self.hiz = self.r["T"] / (self.sure - 0.8)
        self.Rkm = max(s["d"] for s in self.r["ist"]) * 1.15 + 5   # harita yarıçapı (km)
        self.sesler = [(0.0, "vuus")] + [(0.4 + (s["tp"] / self.r["T"]) ** 0.4 * (self.sure - 0.8), "pop")
                                         for s in self.r["ist"]]

    def _sim(self, t):
        """Zaman kontrolü: yakın alanda ağır çekim, uzak alanda hızlı — saat hiç durmaz (ts = T·p^2,5)."""
        p = min(1.0, max(0.0, (t - 0.4) / (self.sure - 0.8)))
        return self.r["T"] * p ** 2.5

    def _hiz_an(self, t):
        p = min(1.0, max(1e-3, (t - 0.4) / (self.sure - 0.8)))
        return 2.5 * self.r["T"] * p ** 1.5 / (self.sure - 0.8)

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h, (0.06, 0.06, 0.07), (0.01, 0.01, 0.02))
        go.baslik(ctx, self, t, self.s.get("baslik"))
        if not self.r:
            return
        ts = self._sim(t)
        ust = h * (0.15 if self.dikey else 0.14)
        ana = (w * 0.03, ust, w * 0.94, h * (0.33 if self.dikey else 0.50)) if self.dikey else \
            (w * 0.02, ust, w * 0.56, h * 0.70)
        sis = (w * 0.04, ana[1] + ana[3] + 34 * u, w * 0.92, h * 0.19) if self.dikey else \
            (w * 0.60, ust + 20 * u, w * 0.38, h * 0.60)
        gec = z.yumusak(z.aralik(t, self.sure * 0.42, self.sure * 0.12))   # blok → harita (saat akarken)
        if gec < 1:
            self._blok(ctx, ana, ts, 1 - gec, 1 + gec * 0.6)
        if gec > 0:
            self._harita(ctx, ana, ts, gec)
        self._sismogram(ctx, sis, ts)
        ys = z.yazi(f"t = {ts:5.1f} sn".replace(".", ","), int(34 * u), "kalin", (1, 0.9, 0.6), golge=int(3 * u))
        z.yuzey_ciz(ctx, ys, ana[0] + ana[2] - ys.get_width() / 2 - 10 * u, ana[1] + 26 * u, 1)
        go.cipler(ctx, self, [("BASİTLEŞTİRİLMİŞ MODEL", go.MODEL), (f"ZAMAN ×{max(0.1, self._hiz_an(t)):.1f}".replace(".", ","), go.VERI),
                              ("SİSMOGRAM SENTETİK", go.TEMSILI)])
        y0 = sis[1] + sis[3] + 16 * u if self.dikey else h * 0.88
        M, L = self.r["M"], self.r["L"]
        go.satirlar(ctx, self, [f"M {M:.1f} · odak derinliği {self.r['D']:g} km · kırılma uzunluğu ≈ {L:.0f} km "
                                f"(Wells & Coppersmith 1994) · kırılma ≈ {self.r['kirilma_sn']:.0f} sn".replace(".", ","),
                                "r = √(Δ² + D²) · t_P = r/6,0 · t_S = r/3,5 km/s (homojen kabuk) · sismogram biçimi ve "
                                "genliği temsilî, varış zamanları hesaplı"], y0, boy=14)

    # -------------------------------------------------- 1) blok kesit (2.5D)
    def _blok(self, ctx, kutu, ts, a, yak=1.0):
        u = self.u
        x, y, bw, bh = kutu
        D = self.r["D"]
        Rb = max(D * 2.5, 40.0)                  # yakın alan: blok yarı genişliği (km) — haritadan küçük ölçek
        derin = max(D * 2.2, 30)
        olc = bw * 0.62 / (Rb * 2) * yak         # px/km (yatay)
        cx = x + bw * 0.42
        ust_y = y + bh * 0.38                    # yüzeyin ön kenarı
        dz = min(bh * 0.50, derin * olc * 1.0) / derin   # düşey ölçek = yatay (abartısız, sığarsa)
        ox, oy = 0.45, -0.32                     # derinlik ekseni eğik öteleme (2.5D)
        gen = Rb * olc
        ctx.save()
        ctx.rectangle(*kutu)
        ctx.clip()
        # üst yüz (yüzey) — paralelkenar
        def yuz(px, pz):   # px: km (doğu), pz: km (kuzey, derinlik eksenine eğik)
            return cx + px * olc + pz * olc * ox, ust_y + pz * olc * oy
        p = [yuz(-Rb, 0), yuz(Rb, 0), yuz(Rb, Rb), yuz(-Rb, Rb)]
        ctx.move_to(*p[0])
        for q in p[1:]:
            ctx.line_to(*q)
        ctx.close_path()
        ctx.set_source_rgba(0.30, 0.42, 0.25, a)
        ctx.fill()
        # ön yüz (kesit): yüzey → derinlik
        ctx.rectangle(cx - gen, ust_y, 2 * gen, derin * dz)
        g = cairo.LinearGradient(0, ust_y, 0, ust_y + derin * dz)
        g.add_color_stop_rgba(0, 0.55, 0.45, 0.32, a)
        g.add_color_stop_rgba(1, 0.30, 0.22, 0.16, a)
        ctx.set_source(g)
        ctx.fill()
        # yan yüz
        q = [(cx + gen, ust_y), yuz(Rb, Rb), (yuz(Rb, Rb)[0], yuz(Rb, Rb)[1] + derin * dz),
             (cx + gen, ust_y + derin * dz)]
        ctx.move_to(*q[0])
        for k in q[1:]:
            ctx.line_to(*k)
        ctx.close_path()
        ctx.set_source_rgba(0.24, 0.18, 0.13, a)
        ctx.fill()
        # odak + cepheler (ön yüzde kesit olarak): yarıçap km → px (yatay olc, düşey dz)
        hx, hy = cx, ust_y + D * dz
        ctx.save()
        ctx.rectangle(cx - gen, ust_y, 2 * gen, derin * dz)
        ctx.clip()
        for V, renk in ((VP, (0.40, 0.80, 1.0)), (VS, (1.0, 0.40, 0.30))):
            R = V * ts
            if R <= 0:
                continue
            ctx.save()
            ctx.translate(hx, hy)
            ctx.scale(olc, dz)
            ctx.arc(0, 0, R, 0, 2 * math.pi)
            ctx.restore()
            ctx.set_source_rgba(*renk, 0.9 * a)
            ctx.set_line_width(3 * u)
            ctx.stroke()
        ctx.restore()
        # yüzeyde cephe izleri (elips: √(R² − D²))
        for V, renk in ((VP, (0.40, 0.80, 1.0)), (VS, (1.0, 0.40, 0.30))):
            R = V * ts
            if R > D and math.sqrt(R * R - D * D) < Rb:
                rs = math.sqrt(R * R - D * D)
                ctx.new_path()
                for k in range(0, 181, 6):   # yalnız arka yarı (yüzey kuzeye doğru)
                    aci = math.radians(k)
                    px, py = yuz(rs * math.cos(aci), rs * math.sin(aci) * 0.999)
                    (ctx.move_to if k == 0 else ctx.line_to)(px, py)
                ctx.set_source_rgba(*renk, 0.85 * a)
                ctx.set_line_width(2.5 * u)
                ctx.stroke()
        # fay kırılması: merkez üssünden yüzeyde ilerler (tek yönlü)
        kir = min(self.r["L"], KIRILMA_ORAN * VS * ts, Rb * 0.95)
        if kir > 0:
            p0, p1 = yuz(0, 0), yuz(kir * 0.8, kir * 0.6)
            ctx.set_source_rgba(1, 0.15, 0.1, a)
            ctx.set_line_width(4 * u)
            ctx.move_to(*p0)
            ctx.line_to(*p1)
            ctx.stroke()
        ctx.set_source_rgba(1, 0.95, 0.4, a)
        ctx.arc(hx, hy, 7 * u, 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()
        if a > 0.3:
            for metin, px, py in ((f"odak · {D:g} km derinlik", hx + 14 * u, hy), ("merkez üssü", cx + 10 * u, ust_y - 10 * u)):
                ys = z.yazi(metin, int(17 * u), "kalin", (1, 1, 1), golge=int(3 * u))
                z.yuzey_ciz(ctx, ys, px + ys.get_width() / 2, py, a)

    # -------------------------------------------------- 2) yüzey haritası
    def _harita(self, ctx, kutu, ts, a):
        u = self.u
        x, y, bw, bh = kutu
        cx, cy = x + bw / 2, y + bh / 2 + 10 * u
        Rpx = min(bw, bh) * 0.44
        olc = Rpx / self.Rkm
        ctx.set_source_rgba(0.16, 0.22, 0.17, a)
        ctx.arc(cx, cy, Rpx, 0, 2 * math.pi)
        ctx.fill()
        adim = 10 ** math.floor(math.log10(self.Rkm / 2))
        for kk in (adim, 2 * adim, 5 * adim):
            if kk < self.Rkm:
                ctx.set_source_rgba(1, 1, 1, 0.12 * a)
                ctx.set_line_width(1 * u)
                ctx.arc(cx, cy, kk * olc, 0, 2 * math.pi)
                ctx.stroke()
                ys = z.yazi(f"{kk:g} km", int(13 * u), "duz", (0.8, 0.85, 0.8))
                z.yuzey_ciz(ctx, ys, cx, cy - kk * olc - 8 * u, 0.7 * a)
        D = self.r["D"]
        for V, renk in ((VP, (0.40, 0.80, 1.0)), (VS, (1.0, 0.40, 0.30))):
            R = V * ts
            if R > D:
                rs = math.sqrt(R * R - D * D) * olc
                if rs < Rpx * 1.2:
                    ctx.set_source_rgba(*renk, 0.9 * a)
                    ctx.set_line_width(3 * u)
                    ctx.arc(cx, cy, rs, 0, 2 * math.pi)
                    ctx.stroke()
        kir = min(self.r["L"], KIRILMA_ORAN * VS * ts) * olc
        ctx.set_source_rgba(1, 0.15, 0.1, a)
        ctx.set_line_width(4 * u)
        ctx.move_to(cx, cy)
        ctx.line_to(cx + kir * 0.8, cy - kir * 0.6)
        ctx.stroke()
        for s in self.r["ist"]:
            ac = math.radians(s["yon"])
            px, py = cx + s["d"] * olc * math.sin(ac), cy - s["d"] * olc * math.cos(ac)
            renk = (1.0, 0.4, 0.3) if ts >= s["ts"] else (0.4, 0.8, 1.0) if ts >= s["tp"] else (1, 1, 1)
            ctx.set_source_rgba(*renk, a)
            ctx.move_to(px, py - 8 * u)
            ctx.line_to(px + 7 * u, py + 5 * u)
            ctx.line_to(px - 7 * u, py + 5 * u)
            ctx.close_path()
            ctx.fill()
            ys = z.yazi(s["ad"], int(18 * u), "kalin", (1, 1, 1), golge=int(3 * u))
            z.yuzey_ciz(ctx, ys, px, py - 20 * u, a)
        ctx.set_source_rgba(1, 0.95, 0.4, a)
        ctx.arc(cx, cy, 6 * u, 0, 2 * math.pi)
        ctx.fill()

    # -------------------------------------------------- 3) sismogramlar
    def _sismogram(self, ctx, kutu, ts):
        u = self.u
        x, y, bw, bh = kutu
        T = self.r["T"]
        n = len(self.r["ist"])
        sh = bh / n
        ctx.set_source_rgba(0.03, 0.04, 0.05, 0.9)
        ctx.rectangle(x, y, bw, bh)
        ctx.fill()
        tt = np.linspace(0, T, 600)
        for i, s in enumerate(self.r["ist"]):
            yc = y + sh * (i + 0.5)
            iz = sismogram(tt, s, self.r["kirilma_sn"])
            # her iz kendi tepe değerine göre ölçeklenir, uzaklıkla hafif küçülür (temsilî; 1/r tam uygulansa uzak
            # istasyonlar görünmezdi — ekranda "genlik temsilî" yazıyor)
            en = max(1e-9, float(np.abs(iz).max())) * (s["r"] / self.r["ist"][0]["r"]) ** 0.25
            gor = tt <= ts
            ctx.set_source_rgba(0.85, 0.95, 0.9, 0.95)
            ctx.set_line_width(1.4 * u)
            ilk = True
            for tv, v, g in zip(tt, iz, gor):
                if not g:
                    break
                px, py = x + 90 * u + tv / T * (bw - 100 * u), yc - v / en * sh * 0.45
                (ctx.move_to if ilk else ctx.line_to)(px, py)
                ilk = False
            ctx.stroke()
            for t0, renk, harf in ((s["tp"], (0.4, 0.8, 1.0), "P"), (s["ts"], (1.0, 0.4, 0.3), "S")):
                px = x + 90 * u + t0 / T * (bw - 100 * u)
                ctx.set_source_rgba(*renk, 0.8 if ts >= t0 else 0.25)
                ctx.set_line_width(1.5 * u)
                ctx.move_to(px, yc - sh * 0.45)
                ctx.line_to(px, yc + sh * 0.45)
                ctx.stroke()
                if ts >= t0:
                    ys = z.yazi(harf, int(14 * u), "kalin", renk)
                    z.yuzey_ciz(ctx, ys, px + 8 * u, yc - sh * 0.35, 1)
            ys = z.yazi(s["ad"], int(15 * u), "kalin", (1, 1, 1))
            z.yuzey_ciz(ctx, ys, x + 8 * u + ys.get_width() / 2, yc - 8 * u, 1)
            if ts >= s["ts"]:
                ys = z.yazi(f"S−P {s['ts'] - s['tp']:.1f} sn".replace(".", ","), int(12 * u), "orta", (0.9, 0.9, 0.7))
                z.yuzey_ciz(ctx, ys, x + 8 * u + ys.get_width() / 2, yc + 10 * u, 1)
        px = x + 90 * u + min(ts, T) / T * (bw - 100 * u)
        ctx.set_source_rgba(1, 0.9, 0.5, 0.8)
        ctx.set_line_width(1.5 * u)
        ctx.move_to(px, y)
        ctx.line_to(px, y + bh)
        ctx.stroke()


def denetle(sahneler_: list[dict], kimlikler: set) -> list[str]:
    h = []
    for i, s_ in enumerate(sahneler_, 1):
        if s_.get("tur") != "deprem_lab":
            continue
        try:
            coz(s_)
        except DepremHatasi as e:
            h.append(f"sahne {i}: deprem laboratuvarı — {e}")
        if s_.get("kaynak") not in kimlikler:
            h.append(f"sahne {i}: deprem laboratuvarı girdileri (büyüklük, derinlik, mesafeler) kaynak kartı olmadan")
    return h


def kaydet():
    sahneler.TURLER.setdefault("deprem_lab", DepremLab)


kaydet()
