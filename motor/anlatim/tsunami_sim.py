"""Faz-147: GERÇEK TSUNAMİ SİMÜLASYONU — gerçek deniz tabanı üzerinde doğrusal sığ su denklemleri (2B).

Fizik (doğrusal sığ su, C-ızgara, ileri-geri zaman adımı):
    ∂η/∂t = −∇·(h u)        ∂u/∂t = −g ∂η/∂x        ∂v/∂t = −g ∂η/∂y
  * h: Natural Earth batimetri eş-derinlik katmanlarından (0/200/1000/…/10000 m) raster + yumuşatma — KADEMELİ,
    gerçek ölçüm ızgarası değil (modelin kartında yazılı).
  * Kıyı: yansıtıcı duvar (karaya akı yok). Açık sınırlar: sönümleyici kuşak (yapay yansıma olmasın).
  * Kaynak: deniz yüzeyinde Gauss tümsek (genlik, yarıçap senaryo kartından) — gerçek fay kırılması modellenmez.
  * Doğrusal: kıyıda kırılma, karaya taşma, sürtünme yok → kıyı yükseklikleri TAHMİN DEĞİL, gösterim.
Çıktılar: anlık η alanları, varış süresi haritası (|η| ≥ eşik ilk an), yerlere varış süreleri.

  {"tur": "fizik", "model": "tsunami_harita", "baslik": "1755 LİZBON TSUNAMİSİ", "bolge": [-25, 25, 5, 50],
   "merkez": [-10.5, 36.5], "genlik_m": 5, "yaricap_km": 80, "sure_saat": 5,
   "yerler": [{"ad": "Lizbon", "lon": -9.14, "lat": 38.72}], "kaynak": "k3"}
"""
from __future__ import annotations

import math
from functools import lru_cache

import cairo
import cv2
import numpy as np
from PIL import Image, ImageDraw

from motor.anlatim import cizim as z
from motor.anlatim import sahneler

G = 9.81
R_DUNYA = 6_371_000.0
KATMANLAR = [("L_0", 0), ("K_200", 200), ("J_1000", 1000), ("I_2000", 2000), ("H_3000", 3000), ("G_4000", 4000),
             ("F_5000", 5000), ("E_6000", 6000), ("D_7000", 7000), ("C_8000", 8000), ("B_9000", 9000),
             ("A_10000", 10000)]
SIG_EN_AZ = 20.0      # m — kıyı hücrelerinde en az derinlik (sayısal kararlılık; kademeli verinin ilk basamağı)
ESIK_M = 0.02         # varış eşiği: |η| ≥ 2 cm (kaynak genliğine göre ölçeklenir)


class TsunamiHatasi(ValueError):
    pass


def _poligon_cizgisi(geom, lon0, lat1, olc):
    tur, koord = geom["type"], geom["coordinates"]
    polis = [koord] if tur == "Polygon" else koord if tur == "MultiPolygon" else []
    for p in polis:
        for i, halka in enumerate(p):
            yield i, [((x - lon0) * olc, (lat1 - y) * olc) for x, y in halka]


@lru_cache(maxsize=4)
def batimetri(lon0: float, lat0: float, lon1: float, lat1: float, cozunurluk: float = 0.05) -> np.ndarray:
    """(H, W) derinlik (m; kara = 0). Kuzey üstte. Her katman 'en az bu derinlik' alanıdır."""
    from motor.anlatim import cografya as cg
    olc = 1 / cozunurluk
    W, H = int(round((lon1 - lon0) * olc)), int(round((lat1 - lat0) * olc))
    if W * H > 2_500_000:
        raise TsunamiHatasi("bölge çok büyük — en çok ~2,5 milyon hücre")
    derin = np.zeros((H, W), np.float32)
    for ad, d in KATMANLAR:
        im = Image.new("L", (W, H), 0)
        dr = ImageDraw.Draw(im)
        for f in cg.ne(f"ne_10m_bathymetry_{ad}")["features"]:
            for i, nokta in _poligon_cizgisi(f["geometry"], lon0, lat1, olc):
                if len(nokta) >= 3:
                    dr.polygon(nokta, fill=0 if i else 255)   # iç halkalar (adalar/sığlıklar) delik
        m = np.asarray(im) > 0
        derin[m] = max(d, SIG_EN_AZ) if d == 0 else d
    deniz = derin > 0
    # kademeleri yumuşat (yalnız deniz içinde; kıyı çizgisi korunur)
    yum = cv2.GaussianBlur(derin, (0, 0), 3.0)
    agirlik = cv2.GaussianBlur(deniz.astype(np.float32), (0, 0), 3.0)
    derin = np.where(deniz, np.maximum(yum / np.maximum(agirlik, 1e-3), SIG_EN_AZ), 0).astype(np.float32)
    return derin


def coz(spec: dict, nx_en_cok: int = 520) -> dict:
    try:
        lon0, lat0, lon1, lat1 = (float(v) for v in spec["bolge"])
        mx, my = (float(v) for v in spec["merkez"])
        A, rk, sa = float(spec.get("genlik_m") or 1), float(spec.get("yaricap_km") or 60), float(spec.get("sure_saat") or 3)
    except (KeyError, TypeError, ValueError) as e:
        raise TsunamiHatasi(f"eksik/geçersiz alan: {e}") from e
    if not (lon0 < mx < lon1 and lat0 < my < lat1):
        raise TsunamiHatasi("merkez bölgenin dışında")
    if not (-75 <= lat0 < lat1 <= 75) or not (2 <= lon1 - lon0 <= 90) or not (2 <= lat1 - lat0 <= 70):
        raise TsunamiHatasi("bölge boyutu/enlem aralık dışı (2-90° × 2-70°, |enlem| ≤ 75)")
    if not (0.05 <= A <= 30) or not (10 <= rk <= 400) or not (0.25 <= sa <= 24):
        raise TsunamiHatasi("genlik (0,05-30 m) / yarıçap (10-400 km) / süre (0,25-24 sa) aralık dışı")
    coz_ = max(0.05, (lon1 - lon0) / nx_en_cok)
    h = batimetri(lon0, lat0, lon1, lat1, round(coz_, 4)).astype(np.float64)
    if h[int((lat1 - my) / coz_), int((mx - lon0) / coz_)] <= 0:
        raise TsunamiHatasi("merkez karada — kaynak denizde olmalı")
    Hh, Ww = h.shape
    lat = lat1 - (np.arange(Hh) + 0.5) * coz_
    dy = R_DUNYA * math.radians(coz_)
    dx = (dy * np.cos(np.radians(lat)))[:, None] * np.ones((1, Ww))
    # kaynak: Gauss tümsek (km → derece)
    yy, xx = np.meshgrid(lat, lon0 + (np.arange(Ww) + 0.5) * coz_, indexing="ij")
    mesafe = R_DUNYA * np.hypot(np.radians(xx - mx) * np.cos(np.radians(yy)), np.radians(yy - my)) / 1000
    deniz = h > 0
    eta = np.where(deniz, A * np.exp(-(mesafe / rk) ** 2), 0.0)
    u = np.zeros((Hh, Ww + 1))
    v = np.zeros((Hh + 1, Ww))
    # yüzlerde derinlik (karaya bakan yüz = 0 → yansıtıcı)
    hu = np.zeros_like(u)
    hu[:, 1:-1] = np.where(deniz[:, 1:] & deniz[:, :-1], np.minimum(h[:, 1:], h[:, :-1]), 0)
    hv = np.zeros_like(v)
    hv[1:-1, :] = np.where(deniz[1:, :] & deniz[:-1, :], np.minimum(h[1:, :], h[:-1, :]), 0)
    dxu = np.zeros_like(u)
    dxu[:, 1:-1] = (dx[:, 1:] + dx[:, :-1]) / 2
    dxu[:, 0], dxu[:, -1] = dx[:, 0], dx[:, -1]
    dt = 0.45 * min(dx.min(), dy) / math.sqrt(G * h.max())
    T = sa * 3600
    n_adim = int(math.ceil(T / dt))
    # sönümleme kuşağı (kenardan 6 % içeri)
    k = max(4, int(0.06 * min(Hh, Ww)))
    ky = np.minimum(np.arange(Hh), np.arange(Hh)[::-1])[:, None]
    kx = np.minimum(np.arange(Ww), np.arange(Ww)[::-1])[None, :]
    son = np.clip(np.minimum(ky, kx) / k, 0, 1)
    sonum = (0.90 + 0.10 * son ** 2)
    esik = max(ESIK_M, 0.01 * A)
    varis = np.full((Hh, Ww), np.nan)
    varis[np.abs(eta) >= esik] = 0
    enbuyuk = np.abs(eta).copy()
    kareler, kare_t = [], []
    n_kare = 150
    adim_kare = max(1, n_adim // n_kare)
    for n in range(n_adim + 1):
        if n % adim_kare == 0:
            kareler.append(eta.astype(np.float32).copy())
            kare_t.append(n * dt)
        # momentum
        u[:, 1:-1] -= G * dt * (eta[:, 1:] - eta[:, :-1]) / dxu[:, 1:-1]
        u[:, 1:-1] *= (hu[:, 1:-1] > 0)
        v[1:-1, :] -= G * dt * (eta[:-1, :] - eta[1:, :]) / dy   # satır 0 = kuzey; v kuzeye pozitif
        v[1:-1, :] *= (hv[1:-1, :] > 0)
        # süreklilik
        fx = hu * u
        fy = hv * v
        eta -= dt * ((fx[:, 1:] - fx[:, :-1]) / dx + (fy[:-1, :] - fy[1:, :]) / dy)
        eta *= deniz
        eta *= sonum
        u[:, 1:-1] *= (sonum[:, 1:] + sonum[:, :-1]) / 2
        yeni = np.isnan(varis) & (np.abs(eta) >= esik)
        varis[yeni] = (n + 1) * dt
        np.maximum(enbuyuk, np.abs(eta), out=enbuyuk)
    if not np.isfinite(np.nanmax(np.abs(kareler[-1]))):
        raise TsunamiHatasi("sayısal kararsızlık")
    yerler = []
    for y in (spec.get("yerler") or [])[:6]:
        try:
            ylon, ylat = float(y["lon"]), float(y["lat"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (lon0 < ylon < lon1 and lat0 < ylat < lat1):
            continue
        r, c = int((lat1 - ylat) / coz_), int((ylon - lon0) / coz_)
        # yerin en yakın deniz hücresi (kıyı kenti karada kalabilir) — 30 km içinde
        rr = max(1, int(30 / (coz_ * 111)))
        p = varis[max(0, r - rr):r + rr + 1, max(0, c - rr):c + rr + 1]
        tv = float(np.nanmin(p)) if np.isfinite(p).any() else None
        yerler.append({"ad": str(y.get("ad") or "?"), "lon": ylon, "lat": ylat,
                       "varis_dk": None if tv is None else round(tv / 60, 1)})
    return {"h": h.astype(np.float32), "kareler": kareler, "kare_t": np.array(kare_t), "varis": varis,
            "enbuyuk": enbuyuk.astype(np.float32), "bolge": (lon0, lat0, lon1, lat1), "coz": coz_, "dt": dt,
            "adim": n_adim, "A": A, "merkez": (mx, my), "yerler": yerler, "T": T}


def model_karti(spec: dict, r: dict | None = None) -> dict:
    r = r or coz(spec)
    return {"model": "tsunami_harita", "kaynak": spec.get("kaynak"),
            "denklemler": ["∂η/∂t = −∇·(h·u)", "∂u/∂t = −g·∇η", f"Δt = {r['dt']:.1f} sn · {r['adim']} adım"],
            "varsayimlar": ["doğrusal sığ su denklemleri; kırılma, karaya taşma, sürtünme yok",
                            "deniz tabanı Natural Earth eş-derinlik katmanlarından (kademeli, yumuşatılmış)",
                            "başlangıç dalgası Gauss tümsek (gerçek fay kırılması değil)",
                            "kıyı yüksekliği gösterimdir, tahmin değildir"],
                "girdiler": {"bolge": list(r["bolge"]), "merkez": list(r["merkez"]), "genlik_m": r["A"],
                             "yaricap_km": spec.get("yaricap_km"), "sure_saat": r["T"] / 3600,
                             "izgara": f"{r['h'].shape[1]}×{r['h'].shape[0]} ({r['coz']:.3f}°)"},
            "ciktilar": {y["ad"]: y["varis_dk"] for y in r["yerler"]}}


# ------------------------------------------------------------------ sahne
def _renk_lut():
    """η → renk 256 girişli LUT (BGR): tepe kırmızı-turuncu, çukur parlak mavi, sıfır = deniz rengi."""
    x = np.linspace(-1, 1, 256)[:, None]
    orta, tepe, cukur = np.array([0.10, 0.30, 0.50]), np.array([1.0, 0.30, 0.12]), np.array([0.20, 0.65, 1.0])
    rgb = np.where(x >= 0, orta * (1 - x) + tepe * x, orta * (1 + x) + cukur * -x)
    return rgb[:, ::-1].astype(np.float32)


class TsunamiHarita(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        try:
            self.r = coz(spec)
            self.kart = model_karti(spec, self.r)
        except Exception:   # noqa: BLE001 — sahne boş kalır, denetim zaten reddeder
            self.r, self.kart = None, None
            return
        self.anim = self.sure - 0.8
        self.hiz = self.r["T"] / self.anim
        self.sesler = [(0.0, "vuus")]
        hh = self.r["h"]
        Hh, Ww = hh.shape
        # harita kutusu: genişliğe sığdır (dikeyde üst-orta)
        oran = Ww / Hh
        mw, mh = (self.w * 0.94, self.h * 0.42) if self.dikey else (self.w * 0.70, self.h * 0.74)
        if mw / mh > oran:
            mw = mh * oran
        else:
            mh = mw / oran
        self.kutu = (int((self.w - mw) / 2 if self.dikey else self.w * 0.03), int(self.h * (0.20 if self.dikey else 0.14)),
                     int(mw), int(mh))
        # sabit zemin (derinlik renkleri + kara gölgesi) — bir kez
        d = np.clip(hh / 6000, 0, 1)
        deniz = hh > 0
        zemin = np.zeros((Hh, Ww, 3), np.float32)
        acik, koyu = np.array([0.55, 0.40, 0.12]), np.array([0.22, 0.10, 0.03])   # BGR: açık camgöbeği → lacivert
        zemin[deniz] = (acik * (1 - d[deniz, None] ** 0.5) + koyu * d[deniz, None] ** 0.5)
        kara = np.array([0.30, 0.42, 0.45])
        zemin[~deniz] = kara
        kenar = cv2.morphologyEx(deniz.astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)) > 0
        zemin[kenar] = (0.75, 0.85, 0.90)
        self.zemin = zemin
        self.deniz = deniz
        self.lut = _renk_lut()
        # saatlik varış cepheleri: varış ≤ saat maskesinin konturu (bir kez)
        v = np.nan_to_num(self.r["varis"], nan=1e12)
        self.cepheler = []
        sx, sy = self.kutu[2] / Ww, self.kutu[3] / Hh
        for saat in range(1, int(self.r["T"] // 3600) + 1):
            m = ((v <= saat * 3600) & deniz).astype(np.uint8)
            kont, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            yollar = [[(self.kutu[0] + (p[0][0] + 0.5) * sx, self.kutu[1] + (p[0][1] + 0.5) * sy) for p in c]
                      for c in kont if len(c) > 20]
            self.cepheler.append((saat, yollar))
        self.olcek_eta = max(0.05, float(np.percentile(np.abs(self.r["kareler"][len(self.r["kareler"]) // 3]), 99.5)))

    def _harita(self, ts):
        r = self.r
        k = np.searchsorted(r["kare_t"], ts)
        k = int(np.clip(k, 1, len(r["kareler"]) - 1))
        t0, t1 = r["kare_t"][k - 1], r["kare_t"][k]
        f = float(np.clip((ts - t0) / max(1e-6, t1 - t0), 0, 1))
        eta = r["kareler"][k - 1] * (1 - f) + r["kareler"][k] * f
        e = np.clip(eta / self.olcek_eta, -1, 1)
        idx = ((e + 1) * 127.5).astype(np.uint8)
        renk = self.lut[idx]
        guc = np.clip(np.abs(e) * 1.6, 0, 1)[..., None] * self.deniz[..., None]
        im = self.zemin * (1 - guc) + renk * guc
        x, y, mw, mh = self.kutu
        im = cv2.resize((np.clip(im, 0, 1) * 255).astype(np.uint8), (mw, mh), interpolation=cv2.INTER_LINEAR)
        bgra = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
        return cairo.ImageSurface.create_for_data(bytearray(bgra.tobytes()), cairo.FORMAT_ARGB32, mw, mh, mw * 4)

    def _xy(self, lon, lat):
        lon0, lat0, lon1, lat1 = self.r["bolge"]
        x, y, mw, mh = self.kutu
        return x + (lon - lon0) / (lon1 - lon0) * mw, y + (lat1 - lat) / (lat1 - lat0) * mh

    def ciz(self, ctx, t):
        from motor.anlatim.fizik_sahnesi import _cip, _sayi
        w, h, u = self.w, self.h, self.u
        ust, alt = z.zemin_renkleri((0.04, 0.06, 0.09), (0.01, 0.02, 0.03), 0.02)
        g = cairo.LinearGradient(0, 0, 0, h)
        g.add_color_stop_rgb(0, *ust)
        g.add_color_stop_rgb(1, *alt)
        ctx.set_source(g)
        ctx.paint()
        b = self.s.get("baslik")
        if b:
            ys = z.yazi(z.buyuk(str(b)), int(48 * u), "kalin", (1, 1, 1), en_genis=int(w * 0.9))
            z.yuzey_ciz(ctx, ys, w / 2, h * (0.07 if self.dikey else 0.06), 1)
        if not self.r:
            return
        ts = max(0.0, t - 0.4) * self.hiz
        ts = min(ts, self.r["T"])
        x, y, mw, mh = self.kutu
        ctx.set_source_surface(self._harita(ts), x, y)
        ctx.paint()
        ctx.set_source_rgba(1, 1, 1, 0.25)
        ctx.set_line_width(1.5 * u)
        ctx.rectangle(x, y, mw, mh)
        ctx.stroke()
        # saatlik varış cepheleri (geçmiş saatler): kesik açık çizgi + saat etiketi
        ctx.save()
        ctx.rectangle(x, y, mw, mh)
        ctx.clip()
        for saat, yollar in self.cepheler:
            if ts < saat * 3600:
                break
            ctx.set_source_rgba(1, 0.95, 0.75, 0.75)
            ctx.set_line_width(1.6 * u)
            ctx.set_dash([6 * u, 5 * u])
            en_uzun = None
            for yol in yollar:
                kenar_disi = [(px, py) for px, py in yol if x + 3 < px < x + mw - 3 and y + 3 < py < y + mh - 3]
                if len(kenar_disi) < 10:
                    continue
                ctx.move_to(*kenar_disi[0])
                for p_ in kenar_disi[1:]:
                    ctx.line_to(*p_)
                ctx.stroke()
                if en_uzun is None or len(kenar_disi) > len(en_uzun):
                    en_uzun = kenar_disi
            ctx.set_dash([])
            if en_uzun:
                px, py = min(en_uzun, key=lambda p_: p_[1])   # cephenin en kuzey noktası
                ys = z.yazi(f"{saat} sa", int(16 * u), "kalin", (1, 0.95, 0.75), golge=int(2 * u))
                z.yuzey_ciz(ctx, ys, px, py - 10 * u, 0.9)
        ctx.restore()
        # merkez
        mx, my = self._xy(*self.r["merkez"])
        ctx.set_source_rgba(1, 0.95, 0.5, 0.9)
        ctx.set_line_width(2 * u)
        for rr in (6, 12):
            ctx.arc(mx, my, rr * u, 0, 2 * math.pi)
            ctx.stroke()
        # yerler + varış
        for yer in self.r["yerler"]:
            px, py = self._xy(yer["lon"], yer["lat"])
            vd = yer["varis_dk"]
            geldi = vd is not None and ts / 60 >= vd
            ctx.set_source_rgba(*((1, 0.35, 0.3) if geldi else (1, 1, 1)), 1)
            ctx.arc(px, py, 5 * u, 0, 2 * math.pi)
            ctx.fill()
            metin = yer["ad"] + (f" · {_sayi(vd)} dk" if geldi else "")
            ys = z.yazi(metin, int(20 * u), "kalin", (1, 1, 1), golge=int(3 * u))
            dx = 10 * u + ys.get_width() / 2
            z.yuzey_ciz(ctx, ys, px + (dx if px < x + mw * 0.7 else -dx), py, 1)
        # saat + çipler
        sa, dk = int(ts // 3600), int(ts % 3600 // 60)
        ys = z.yazi(f"{sa} sa {dk:02d} dk", int(40 * u), "kalin", (1, 0.92, 0.6))
        z.yuzey_ciz(ctx, ys, w / 2, y + mh + 40 * u, 1)
        cy = h * (0.125 if self.dikey else 0.11)
        cx = w / 2 - 260 * u
        cx += _cip(ctx, cx, cy, "BASİTLEŞTİRİLMİŞ MODEL", (1.0, 0.74, 0.30), u) + 10 * u
        cx += _cip(ctx, cx, cy, f"ZAMAN ×{_sayi(self.hiz)}", (0.62, 0.80, 1.0), u) + 10 * u
        _cip(ctx, cx, cy, "SIĞ SU DENKLEMLERİ", (0.55, 0.92, 0.70), u)
        # lejant + model kartı
        ky = y + mh + 84 * u
        satirlar = ["kırmızı: su yükselmesi · mavi: çekilme · kesik çizgiler: saatlik varış cepheleri",
                    "  ·  ".join(self.kart["denklemler"][:2])] + ["• " + v for v in self.kart["varsayimlar"]]
        for i, s in enumerate(satirlar):
            ys = z.yazi(s, int((18 if i < 2 else 15) * u), "orta" if i < 2 else "duz",
                        (0.95, 0.92, 0.8) if i < 2 else (0.75, 0.8, 0.88), en_genis=int(w * 0.9))
            z.yuzey_ciz(ctx, ys, w / 2, ky + ys.get_height() / 2, 0.9)
            ky += ys.get_height() + 6 * u


def denetle(sahneler_: list[dict], kimlikler: set) -> list[str]:
    h = []
    for i, s_ in enumerate(sahneler_, 1):
        if s_.get("tur") == "fizik" and s_.get("model") == "tsunami_harita":
            try:
                lon0, lat0, lon1, lat1 = (float(v) for v in s_["bolge"])
                mx, my = (float(v) for v in s_["merkez"])
                if not (lon0 < mx < lon1 and lat0 < my < lat1):
                    raise TsunamiHatasi("merkez bölgenin dışında")
            except (KeyError, TypeError, ValueError, TsunamiHatasi) as e:
                h.append(f"sahne {i}: tsunami haritası — {e}")
            if s_.get("kaynak") not in kimlikler:
                h.append(f"sahne {i}: tsunami haritası girdileri (merkez, genlik) kaynak kartı olmadan")
    return h
