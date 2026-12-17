"""Faz-145: FİZİK SİMÜLASYONLARI — bilimsel doğruluk önce; basitleştirilmiş model asla gerçek tahmin gibi sunulmaz.

Her sahne bir MODEL KARTI taşır (ekranda + rapora): denklemler, varsayımlar, girdi değerleri ve kaynakları.
Ekranda her zaman "BASİTLEŞTİRİLMİŞ MODEL" çipi ve zaman hızlandırma oranı görünür.

Modeller
  tsunami — sığ su dalga hızı c = √(g·d); varış süresi t = ∫ dx / c(x) (sayısal); kıyıya yaklaşırken yükselme
            Green yasası A = A₀·(d₀/d)^¼ (yalnız d ≥ 10 m'de geçerli — daha sığda hesaplanmaz, "kırılma bölgesi").
            Derinlik profili TEMSİLÎ (açık deniz derinliğinden kıta sahanlığına düzgün geçiş); gerçek batimetri değil.
  deprem  — P ve S dalgaları sabit ortalama kabuk hızlarıyla (Vp 6,0 km/s, Vs 3,5 km/s) dairesel yayılır;
            varış süresi t = mesafe / V; S−P farkı. Gerçek yer kabuğu katmanlı ve heterojen — model bunu yok sayar.

  {"tur": "fizik", "model": "tsunami", "baslik": "TSUNAMİ NEDEN KIYIDA BÜYÜR?", "derinlik_m": 4000,
   "genlik_m": 1, "mesafe_km": 600, "kaynak": "k2"}
  {"tur": "fizik", "model": "deprem", "baslik": "DEPREM DALGALARI", "yerler": [{"ad": "İstanbul", "mesafe_km": 60}],
   "kaynak": "k4"}
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import sahneler

G = 9.81
VP, VS = 6.0, 3.5          # km/s — kıtasal üst kabuk ortalaması (model varsayımı)
GREEN_EN_SIG = 10.0        # m — Green yasasının uygulandığı en sığ derinlik
SAHANLIK_M = 150.0         # temsilî kıta sahanlığı derinliği
SAHANLIK_KM = 60.0         # temsilî sahanlık genişliği


class FizikHatasi(ValueError):
    pass


# ---------------------------------------------------------------- tsunami
def derinlik_profili(d0: float, L_km: float, n: int = 2000):
    """x (m, kıyıdan uzaklık değil: kaynaktan kıyıya), d (m). Açık deniz → yamaç → sahanlık → kıyı (10 m)."""
    x = np.linspace(0, L_km * 1000, n)
    kiyi = L_km * 1000
    sah_bas = kiyi - SAHANLIK_KM * 1000
    yamac_bas = sah_bas - 40_000
    d = np.full(n, float(d0))
    m = (x >= yamac_bas) & (x < sah_bas)
    p = (x[m] - yamac_bas) / (sah_bas - yamac_bas)
    d[m] = d0 + (SAHANLIK_M - d0) * (0.5 - 0.5 * np.cos(np.pi * p))
    m = x >= sah_bas
    p = (x[m] - sah_bas) / (kiyi - sah_bas)
    d[m] = SAHANLIK_M + (GREEN_EN_SIG - SAHANLIK_M) * p
    return x, d


def tsunami_coz(spec: dict) -> dict:
    try:
        d0, a0, L = float(spec.get("derinlik_m") or 4000), float(spec.get("genlik_m") or 1), float(spec.get("mesafe_km") or 500)
    except (TypeError, ValueError) as e:
        raise FizikHatasi(f"geçersiz sayı: {e}") from e
    if not (200 <= d0 <= 11000):
        raise FizikHatasi(f"açık deniz derinliği {d0} m gerçekçi aralıkta değil (200-11.000 m)")
    if not (0.01 <= a0 <= 30):
        raise FizikHatasi(f"açık deniz dalga yüksekliği {a0} m aralık dışı (0,01-30 m)")
    if not (SAHANLIK_KM + 60 <= L <= 20000):
        raise FizikHatasi(f"mesafe {L} km aralık dışı")
    x, d = derinlik_profili(d0, L)
    c = np.sqrt(G * d)
    dt = np.diff(x) / ((c[1:] + c[:-1]) / 2)
    t = np.concatenate([[0], np.cumsum(dt)])            # s, sayısal integral (yamuk kuralı)
    A = a0 * (d0 / d) ** 0.25                             # Green yasası
    return {"x": x, "d": d, "c": c, "t": t, "A": A, "d0": d0, "a0": a0, "L": L,
            "sure_dk": float(t[-1] / 60), "c0_kmsa": float(math.sqrt(G * d0) * 3.6),
            "c_kiyi_kmsa": float(c[-1] * 3.6), "A_kiyi": float(A[-1])}


# ---------------------------------------------------------------- deprem
def deprem_coz(spec: dict) -> list[dict]:
    out = []
    for y in (spec.get("yerler") or [])[:5]:
        try:
            r = float(y["mesafe_km"])
        except (KeyError, TypeError, ValueError) as e:
            raise FizikHatasi(f"yer mesafesi geçersiz: {y}") from e
        if not (1 <= r <= 2000):
            raise FizikHatasi(f"{y.get('ad')}: {r} km bu basit kabuk modeli için aralık dışı (1-2.000 km)")
        out.append({"ad": str(y.get("ad") or "?"), "r": r, "tp": r / VP, "ts": r / VS, "sp": r / VS - r / VP})
    if not out:
        raise FizikHatasi("deprem modelinde en az 1 yer (mesafe_km) gerekir")
    return sorted(out, key=lambda y: y["r"])


def model_karti(spec: dict) -> dict:
    """Rapor + ekran için: model adı, denklemler, varsayımlar, girdiler, çıktılar."""
    m = spec.get("model")
    if m == "tsunami_harita":   # Faz-147: gerçek deniz tabanında 2B sığ su simülasyonu
        from motor.anlatim import tsunami_sim
        try:
            return tsunami_sim.model_karti(spec)
        except tsunami_sim.TsunamiHatasi as e:
            raise FizikHatasi(str(e)) from e
    if m == "tsunami":
        r = tsunami_coz(spec)
        return {"model": "tsunami", "kaynak": spec.get("kaynak"),
                "denklemler": ["c = √(g·d)", "t = ∫ dx / c(x)", "A = A0·(d0/d)^(1/4) (Green yasası)"],
                "varsayimlar": ["doğrusal sığ su dalgası (dalga boyu derinlikten çok büyük)", "derinlik profili TEMSİLÎ "
                                "(gerçek batimetri değil)", f"Green yasası yalnız d ≥ {GREEN_EN_SIG:g} m'de; kırılma ve "
                                "karaya taşma modellenmez", "sürtünme ve kırınım yok"],
                "girdiler": {"derinlik_m": r["d0"], "genlik_m": r["a0"], "mesafe_km": r["L"]},
                "ciktilar": {"varis_dk": round(r["sure_dk"], 1), "hiz_acik_kmsa": round(r["c0_kmsa"]),
                             "hiz_kiyi_kmsa": round(r["c_kiyi_kmsa"]), "yukseklik_10m_m": round(r["A_kiyi"], 2)}}
    if m == "deprem":
        ys = deprem_coz(spec)
        return {"model": "deprem", "kaynak": spec.get("kaynak"),
                "denklemler": ["t_P = r / Vp", "t_S = r / Vs", "S−P = r·(1/Vs − 1/Vp)"],
                "varsayimlar": [f"homojen kabuk: Vp = {VP} km/s, Vs = {VS} km/s (ortalama)", "dairesel yayılma, "
                                "derinlik ve katmanlar yok sayıldı", "gerçek varış süreleri birkaç saniye farklı olabilir"],
                "girdiler": {y["ad"]: y["r"] for y in ys},
                "ciktilar": {y["ad"]: {"P_sn": round(y["tp"], 1), "S_sn": round(y["ts"], 1), "S-P_sn": round(y["sp"], 1)}
                             for y in ys}}
    raise FizikHatasi(f"bilinmeyen model: {m}")


def denetle(sahneler_: list[dict], kimlikler: set) -> list[str]:
    h = []
    from motor.anlatim import tsunami_sim
    h += tsunami_sim.denetle(sahneler_, kimlikler)   # pahalı simülasyon denetimde koşmaz; yalnız alan denetimi
    for i, s_ in enumerate(sahneler_, 1):
        if s_.get("tur") != "fizik" or s_.get("model") == "tsunami_harita":
            continue
        try:
            model_karti(s_)
        except FizikHatasi as e:
            h.append(f"sahne {i}: fizik simülasyonu — {e}")
        if s_.get("kaynak") not in kimlikler:
            h.append(f"sahne {i}: fizik simülasyonunun girdileri (derinlik, mesafe…) kaynak kartı olmadan — 'kaynak' ver")
    return h


def _sayi(v, ond=0):
    s = f"{v:,.{ond}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return s


def _cip(ctx, x, y, metin, renk, u, boy=16):
    ys = z.yazi(metin, int(boy * u), "kalin", (0.05, 0.05, 0.08))
    cw, ch = ys.get_width() + 20 * u, ys.get_height() + 10 * u
    r = ch / 2
    ctx.new_sub_path()
    ctx.arc(x + cw - r, y + r, r, -math.pi / 2, math.pi / 2)
    ctx.arc(x + r, y + r, r, math.pi / 2, 3 * math.pi / 2)
    ctx.close_path()
    ctx.set_source_rgba(*renk, 0.95)
    ctx.fill()
    z.yuzey_ciz(ctx, ys, x + cw / 2, y + ch / 2, 1)
    return cw


class Fizik(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.model = spec.get("model")
        try:
            self.kart = model_karti(spec)
            self.r = tsunami_coz(spec) if self.model == "tsunami" else deprem_coz(spec)
        except FizikHatasi:
            self.kart, self.r = None, None
        self.anim = self.sure - 1.0      # simülasyonun oynadığı süre (son 1 sn sonuç)
        if self.model == "tsunami" and self.r:
            self.hiz = self.r["t"][-1] / self.anim
        elif self.model == "deprem" and self.r:
            self.hiz = max(y["ts"] for y in self.r) * 1.15 / self.anim
        else:
            self.hiz = 1.0
        self.sesler = [(0.0, "vuus")]

    def _zemin(self, ctx):
        w, h = self.w, self.h
        ust, alt = z.zemin_renkleri((0.05, 0.08, 0.12), (0.01, 0.02, 0.04), 0.02)
        g = cairo.LinearGradient(0, 0, 0, h)
        g.add_color_stop_rgb(0, *ust)
        g.add_color_stop_rgb(1, *alt)
        ctx.set_source(g)
        ctx.paint()

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        self._zemin(ctx)
        b = self.s.get("baslik")
        if b:
            ys = z.yazi(z.buyuk(str(b)), int(50 * u), "kalin", (1, 1, 1), en_genis=int(w * 0.86))
            z.yuzey_ciz(ctx, ys, w / 2, h * (0.09 if self.dikey else 0.08), z.cikis(z.aralik(t, 0.05, 0.4)))
        if not self.r:
            return
        ts = max(0.0, t - 0.4) * self.hiz          # simülasyon saati (s)
        if self.model == "tsunami":
            self._tsunami(ctx, ts)
        else:
            self._deprem(ctx, ts)
        # çipler: her zaman görünür
        y = h * (0.15 if self.dikey else 0.14)
        x = w / 2 - 220 * u
        x += _cip(ctx, x, y, "BASİTLEŞTİRİLMİŞ MODEL", (1.0, 0.74, 0.30), u) + 12 * u
        _cip(ctx, x, y, f"ZAMAN ×{_sayi(self.hiz)}", (0.62, 0.80, 1.0), u)
        # model kartı (alt)
        self._kart_ciz(ctx, t)

    def _kart_ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        k = self.kart
        satirlar = ["  ·  ".join(k["denklemler"])] + ["• " + v for v in k["varsayimlar"][:3]]
        y = h * ((0.645 if self.model == "deprem" else 0.62) if self.dikey else 0.80)
        a = 0.85
        for i, s in enumerate(satirlar):
            ys = z.yazi(s, int((20 if i == 0 else 16) * u), "orta" if i == 0 else "duz",
                        (0.95, 0.92, 0.80) if i == 0 else (0.75, 0.80, 0.88), en_genis=int(w * 0.88))
            z.yuzey_ciz(ctx, ys, w / 2, y + ys.get_height() / 2, a)
            y += ys.get_height() + 6 * u

    # ------------------------------------------------ tsunami çizimi
    def _tsunami(self, ctx, ts):
        w, h, u = self.w, self.h, self.u
        r = self.r
        x0, x1 = w * 0.06, w * 0.94
        deniz_y = h * (0.34 if self.dikey else 0.36)
        dip_en = h * (0.56 if self.dikey else 0.72)
        X = x0 + (x1 - x0) * r["x"] / r["x"][-1]
        D = deniz_y + (dip_en - deniz_y) * np.sqrt(r["d"] / r["d0"])   # derinlik ekseni karekök ölçekli (TEMSİLÎ)
        # deniz
        ctx.new_path()
        ctx.move_to(X[0], deniz_y)
        # dalga: dalga tepesinin konumu t(x)=ts noktasında, Gauss paket, yükseklik görsel olarak büyütülmüş
        konum = float(np.interp(ts, r["t"], r["x"]))
        A_g = float(np.interp(konum, r["x"], r["A"]))
        gen = 40_000 + 0 * konum
        bir_px = 18 * u / r["a0"]                     # 1 m dalga = 18 px (DİKEY ABARTILI — ekranda yazılı)
        tepe = np.exp(-((r["x"] - konum) / gen) ** 2) * r["A"] * bir_px
        tepe = np.minimum(tepe, (deniz_y - h * 0.22))
        for xi, yi in zip(X[::4], (deniz_y - tepe)[::4]):
            ctx.line_to(xi, yi)
        for xi, di in zip(X[::-4], D[::-4]):
            ctx.line_to(xi, di)
        ctx.close_path()
        g = cairo.LinearGradient(0, deniz_y, 0, dip_en)
        g.add_color_stop_rgba(0, 0.20, 0.55, 0.85, 0.9)
        g.add_color_stop_rgba(1, 0.03, 0.12, 0.30, 0.95)
        ctx.set_source(g)
        ctx.fill()
        # deniz tabanı
        ctx.new_path()
        ctx.move_to(X[0], D[0])
        for xi, di in zip(X[::4], D[::4]):
            ctx.line_to(xi, di)
        ctx.line_to(X[-1], deniz_y - 6 * u)
        ctx.line_to(x1 + 30 * u, deniz_y - 30 * u)
        ctx.line_to(x1 + 30 * u, dip_en + 20 * u)
        ctx.line_to(X[0], dip_en + 20 * u)
        ctx.close_path()
        ctx.set_source_rgb(0.33, 0.26, 0.18)
        ctx.fill()
        # okuma paneli: dalga tepesinin altındaki gerçek değerler
        d_k = float(np.interp(konum, r["x"], r["d"]))
        c_k = math.sqrt(G * d_k) * 3.6
        xk = x0 + (x1 - x0) * konum / r["x"][-1]
        ctx.set_source_rgba(1, 1, 1, 0.5)
        ctx.set_line_width(1.5 * u)
        ctx.set_dash([5 * u, 5 * u])
        ctx.move_to(xk, deniz_y - min(float(tepe.max()), deniz_y - h * 0.22) - 10 * u)
        ctx.line_to(xk, dip_en)
        ctx.stroke()
        ctx.set_dash([])
        satir = [(f"{_sayi(c_k)} km/sa", "hız √(g·d)"), (f"{_sayi(d_k)} m", "derinlik"),
                 (f"{_sayi(A_g, 1)} m", "dalga yüksekliği"), (f"{_sayi(ts / 60)} dk", "geçen süre")]
        py = h * (0.235 if self.dikey else 0.22)
        n = len(satir)
        for i, (deger, ad) in enumerate(satir):
            cx = w * (0.14 + 0.24 * i) if self.dikey else w * (0.2 + 0.2 * i)
            ys = z.yazi(deger, int(32 * u), "kalin", (1, 0.92, 0.6))
            z.yuzey_ciz(ctx, ys, cx, py, 1)
            ys = z.yazi(ad, int(15 * u), "duz", (0.8, 0.85, 0.95))
            z.yuzey_ciz(ctx, ys, cx, py + 28 * u, 0.85)
        ys = z.yazi("dalga yüksekliği ve derinlik ekseni ölçekli değil (temsilî); değerler hesaplanan gerçek model "
                    "çıktısı", int(14 * u), "duz", (0.7, 0.75, 0.82), en_genis=int(w * 0.9))
        z.yuzey_ciz(ctx, ys, w / 2, dip_en + 40 * u, 0.7)
        if n:
            ys = z.yazi("AÇIK DENİZ", int(16 * u), "kalin", (0.8, 0.9, 1))
            z.yuzey_ciz(ctx, ys, x0 + 60 * u, dip_en + 6 * u - 30 * u, 0.6)
            ys = z.yazi("KIYI", int(16 * u), "kalin", (0.95, 0.88, 0.7))
            z.yuzey_ciz(ctx, ys, x1 - 20 * u, deniz_y - 50 * u, 0.8)

    # ------------------------------------------------ deprem çizimi
    def _deprem(self, ctx, ts):
        w, h, u = self.w, self.h, self.u
        ys_ = self.r
        cx, cy = w * 0.5, h * (0.42 if self.dikey else 0.48)
        R = min(w * 0.42, h * (0.18 if self.dikey else 0.30))
        rmax = ys_[-1]["r"] * 1.1

        def ekran(r_km):   # mesafe ekseni KAREKÖK ölçekli (yakın yerler ayrışsın) — ekranda yazılı
            return R * math.sqrt(max(0.0, r_km) / rmax)
        # mesafe halkaları (gerçek km etiketli)
        ctx.set_line_width(1 * u)
        adim = 10 ** math.floor(math.log10(rmax / 2))
        for kk in (adim, adim * 2, adim * 5, adim * 10):
            if kk > rmax:
                continue
            ctx.set_source_rgba(1, 1, 1, 0.10)
            ctx.arc(cx, cy, ekran(kk), 0, 2 * math.pi)
            ctx.stroke()
            ks = z.yazi(f"{_sayi(kk)} km", int(13 * u), "duz", (0.7, 0.75, 0.85))
            z.yuzey_ciz(ctx, ks, cx, cy - ekran(kk) - 8 * u, 0.6)
        # P ve S dalga cepheleri
        for v, renk, ad in ((VP, (0.40, 0.80, 1.0), "P"), (VS, (1.0, 0.45, 0.35), "S")):
            rr = ekran(v * ts)
            if rr <= 0 or rr > R * 1.3:
                continue
            for k in range(3):
                ctx.set_source_rgba(*renk, (0.85 if k == 0 else 0.25) * max(0.0, 1 - rr / (R * 1.3)))
                ctx.set_line_width((4 if k == 0 else 2) * u)
                ctx.arc(cx, cy, max(1.0, rr - k * 10 * u), 0, 2 * math.pi)
                ctx.stroke()
        # merkez
        ctx.set_source_rgba(1, 0.9, 0.4, 1)
        ctx.arc(cx, cy, 7 * u, 0, 2 * math.pi)
        ctx.fill()
        # yerler: açıları eşit dağıt
        for i, y in enumerate(ys_):
            a = -math.pi / 2 + 0.6 + (i * 2 + (i % 2) * len(ys_)) % (2 * len(ys_)) * math.pi / len(ys_)
            px, py = cx + ekran(y["r"]) * math.cos(a), cy + ekran(y["r"]) * math.sin(a)
            p_geldi, s_geldi = ts >= y["tp"], ts >= y["ts"]
            ctx.set_source_rgba(*((1.0, 0.45, 0.35) if s_geldi else (0.40, 0.80, 1.0) if p_geldi else (1, 1, 1)), 1)
            ctx.arc(px, py, 7 * u, 0, 2 * math.pi)
            ctx.fill()
            ad = z.yazi(y["ad"], int(24 * u), "kalin", (1, 1, 1), golge=int(2 * u))
            dx = 1 if math.cos(a) >= 0 else -1
            z.yuzey_ciz(ctx, ad, px + dx * (14 * u + ad.get_width() / 2), py - 12 * u, 1)
            bilgi = (f"S−P {_sayi(y['sp'], 1)} sn" if s_geldi else f"P {_sayi(y['tp'], 1)} sn" if p_geldi
                     else f"{_sayi(y['r'])} km")
            bs = z.yazi(bilgi, int(18 * u), "orta", (0.9, 0.92, 1.0), golge=int(2 * u))
            z.yuzey_ciz(ctx, bs, px + dx * (14 * u + bs.get_width() / 2), py + 14 * u, 0.95)
        # saat ve lejant
        sa = z.yazi(f"{_sayi(ts, 1)} sn", int(40 * u), "kalin", (1, 0.92, 0.6))
        z.yuzey_ciz(ctx, sa, w / 2, h * (0.235 if self.dikey else 0.22), 1)
        lj = z.yazi(f"P dalgası {_sayi(VP, 1)} km/s (önce gelir)  ·  S dalgası {_sayi(VS, 1)} km/s (sonra, sarsıcı)  ·  "
                    "mesafe ekseni karekök ölçekli",
                    int(16 * u), "orta", (0.85, 0.88, 0.95), en_genis=int(w * 0.9))
        z.yuzey_ciz(ctx, lj, w / 2, cy + R + 30 * u, 0.85)


def fizik_sahnesi(spec, w, h, sure):
    if spec.get("model") == "tsunami_harita":
        from motor.anlatim import tsunami_sim
        return tsunami_sim.TsunamiHarita(spec, w, h, sure)
    return Fizik(spec, w, h, sure)


def kaydet():
    sahneler.TURLER.setdefault("fizik", fizik_sahnesi)


kaydet()
