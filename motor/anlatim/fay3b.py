"""Faz-151: 3B FAY KIRILMASI LABORATUVARI — fay düzlemi, kırılma ilerlemesi, kayma dağılımı, zemin büyütmesi.

Hesaplar (fay_hesap; çizimden ayrı, test_faz151):
  kırılma uzunluğu  L  = 10^(−2,44 + 0,59·M) km        Wells & Coppersmith (1994), yer altı uzunluğu (RLD)
  kırılma genişliği W  = 10^(−1,01 + 0,32·M) km        aynı çalışma (RW), sismojenik kalınlıkla sınırlı
  en büyük kayma  MD = 10^(−5,46 + 0,82·M) m          aynı çalışma (yüzey en büyük yer değiştirme)
  kayma dağılımı  D(x,z) = MD·√(1−(2x/L)²)·√(1−(z/W)²) eliptik model (TEMSİLÎ biçim)
  kırılma cephesi r(t) = v_r·t, v_r = 0,8·Vs = 2,8 km/s; iki yönlü (bilateral) ya da tek yönlü
  zemin büyütmesi A ≈ √(ρ_kaya·Vs_kaya / (ρ_zemin·Vs_zemin))   empedans oranı (enerji korunumu, basit 1B)
Gözlenen değerler (kaynak kartından, "gozlenen") verilirse hesaplananın yanında ÖLÇÜLMÜŞ olarak gösterilir.
Kayma görselde ×abartı ile büyütülür (ekranda yazılı).

  {"tur": "fay3b", "baslik": "1999 İZMİT: FAY NASIL KIRILDI?", "buyukluk": 7.4, "derinlik_km": 15, "egim": 90,
   "tur_fay": "sag_yanal", "yon": "iki", "gozlenen": {"kirilma_km": 145, "kayma_m": 5.0, "kaynak": "k2"},
   "zeminler": [{"ad": "Adapazarı ovası", "vs": 250, "x_km": -25}, {"ad": "kaya", "vs": 1500, "x_km": 25}],
   "kaynak": "k1"}
"""
from __future__ import annotations

import math

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import dikey_duzen as dd
from motor.anlatim import gz_ortak as go
from motor.anlatim import sahneler
from motor.anlatim import uc_boyut as ub

VS_KABUK = 3.5
VR_ORAN = 0.8
RHO_KAYA, RHO_ZEMIN = 2600.0, 2000.0


def fay_hesap(M: float, derinlik_km: float, sismojenik_km: float = 20.0) -> dict:
    L = 10 ** (-2.44 + 0.59 * M)
    W = min(10 ** (-1.01 + 0.32 * M), sismojenik_km)
    MD = 10 ** (-5.46 + 0.82 * M)
    return {"L": L, "W": W, "MD": MD, "vr": VR_ORAN * VS_KABUK, "D": min(derinlik_km, W)}


def kayma(x, zd, h):
    """x: doğrultu boyunca (km, merkez 0), zd: derinlik (km, 0 yüzey). Eliptik dağılım."""
    a = np.clip(1 - (2 * np.asarray(x) / h["L"]) ** 2, 0, None)
    b = np.clip(1 - (np.asarray(zd) / h["W"]) ** 2, 0, None)
    return h["MD"] * np.sqrt(a) * np.sqrt(b)


def buyutme(vs_zemin: float, vs_kaya: float = 1500.0) -> float:
    return math.sqrt(RHO_KAYA * vs_kaya / (RHO_ZEMIN * vs_zemin))


class Fay3B(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        try:
            self.M = float(spec.get("buyukluk") or 7.0)
            self.hd = float(spec.get("derinlik_km") or 12)
        except (TypeError, ValueError):
            self.M, self.hd = 7.0, 12.0
        self.h_ = fay_hesap(self.M, self.hd)
        self.egim = float(spec.get("egim") or 90)
        self.iki = spec.get("yon", "iki") != "tek"
        self.goz = spec.get("gozlenen") or {}
        self.zeminler = list((spec.get("zeminler") or [])[:3])
        L = self.h_["L"]
        self.Tsim = (L / 2 if self.iki else L) / self.h_["vr"] + 4
        self.abarti = 2000.0   # kayma görsel abartısı (m → km ölçeğinde görünür olsun)
        self.dz = dd.bolgeler(w, h, self.dikey)
        self.sesler = [(0.0, "vuus"), (0.6, "pop")]

    def _ts(self, t):   # zaman kontrolü: başta ağır çekim
        p = min(1.0, max(0.0, (t - 0.6) / (self.sure * 0.62)))
        return self.Tsim * p ** 1.6

    def _kamera(self, t):
        x, y, bw, bh = self.dz["ana"]
        p = t / self.sure
        yaw = -28 + 40 * z.yumusak(min(1.0, p / 0.8))      # yörünge: genel → fay yüzüne yakın plan
        pitch = 30 - 16 * z.yumusak(max(0.0, (p - 0.25) / 0.6))
        uz = 125 - 45 * z.yumusak(max(0.0, (p - 0.2) / 0.6))
        return ub.Kamera(hedef=(0, -8, -8), yaw=yaw, pitch=pitch, uzaklik=uz, odak=(bh if self.dikey else bw) * 0.95,
                         merkez=(x + bw / 2, y + bh * 0.52))

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h, (0.10, 0.12, 0.16), (0.02, 0.02, 0.04))
        hs = self.h_
        ts = self._ts(t)
        L, W = hs["L"], hs["W"]
        bx, by, bz = L * 0.75, 30.0, 24.0          # blok yarı uzunluk (km), yarı genişlik, derinlik
        kam = self._kamera(t)
        S = ub.Sahne3B()
        # kırılma cephesi ilerleme oranı ve o anki kayma (yüzeyde, doğrultu boyunca)
        hiposantr_x = 0.0 if self.iki else -L / 2
        r = hs["vr"] * ts
        xs = np.linspace(-bx, bx, 41)
        kirik = np.abs(xs - hiposantr_x) <= r
        yuzey_kayma = np.where(kirik, kayma(xs, 0.0, hs), 0.0)   # m
        # patlatılmış görünüm: güney blok fay düzleminden uzaklaşır → fay yüzeyi görünür (kesit kamerası)
        ac = 10.0 * z.yumusak(min(1.0, max(0.0, (t - 0.8) / 2.0)))
        seffaf = 1.0 - 0.78 * z.yumusak(min(1.0, max(0.0, (t - 1.2) / 1.8)))   # güney blok saydamlaşır (kesit)
        for taraf in (1, -1):
            y0, y1 = ((0.0, by) if taraf > 0 else (-by - ac, -ac))
            for k in range(len(xs) - 1):
                dk = taraf * 0.5 * (yuzey_kayma[k] + yuzey_kayma[k + 1]) / 2 * self.abarti / 1000
                x0, x1 = xs[k] + dk, xs[k + 1] + dk
                renk = self._zemin_renk(0.5 * (xs[k] + xs[k + 1]))
                S.ekle(ub.Yuz(np.array([[x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0]]), renk,
                              alfa=0.999 if taraf > 0 else min(0.999, seffaf), derin_ek=5.0 if taraf > 0 else -10.0))
            # yan yüzler (katmanlı kesit): dış kenarlar
            kenar = [((-bx, y0), (bx, y0)), ((bx, y0), (bx, y1)), ((bx, y1), (-bx, y1)), ((-bx, y1), (-bx, y0))]
            for (p0, p1) in kenar:
                if taraf > 0 and p0[1] == 0 and p1[1] == 0:
                    continue   # kuzey bloğun fay yüzü ayrı çizilir (fay düzlemi)
                for (z0, z1, renk) in ((0, -2, (0.70, 0.58, 0.40)), (-2, -bz * 0.45, (0.52, 0.42, 0.33)),
                                       (-bz * 0.45, -bz, (0.38, 0.32, 0.28))):
                    S.ekle(ub.Yuz(np.array([[p0[0], p0[1], z0], [p1[0], p1[1], z0], [p1[0], p1[1], z1],
                                             [p0[0], p0[1], z1]]), renk, cizgi=(0.1, 0.1, 0.1),
                                  alfa=1.0 if taraf > 0 else min(0.999, seffaf),
                                  derin_ek=0.0 if taraf > 0 else -10.0))
            # yüzeyde fayı dik kesen işaret çizgileri (yol/çit): sağ yanal kaymayla kırılır
            for xk in np.linspace(-bx * 0.8, bx * 0.8, 9):
                dk = taraf * 0.5 * float(np.where(np.abs(xk - hiposantr_x) <= r, kayma(xk, 0.0, hs), 0.0)) \
                    * self.abarti / 1000
                S.ekle(ub.Yuz(np.array([[xk + dk - 0.2, y0, 0.05], [xk + dk + 0.2, y0, 0.05],
                                         [xk + dk + 0.2, y1, 0.05], [xk + dk - 0.2, y1, 0.05]]),
                              (0.95, 0.92, 0.75), alfa=0.999 if taraf > 0 else min(0.999, seffaf),
                              derin_ek=2.0 if taraf > 0 else -11.0))
        # kuzey bloğun fay yüzü (y = 0) — kırılmamış kısım kaya rengi
        S.ekle(ub.Yuz(np.array([[bx, 0, 0], [-bx, 0, 0], [-bx, 0, -bz], [bx, 0, -bz]]), (0.45, 0.38, 0.32),
                      derin_ek=1000.0))   # büyük çokgen: ortalama derinlik güvenilmez → hep önce çiz
        # fay düzlemi: hücre hücre kayma rengi; kırılan alan parlak (kırılma cephesi r(t) = v_r·t)
        nx, nz = 28, 9
        for i in range(nx):
            for j in range(nz):
                xa, xb = -L / 2 + L * i / nx, -L / 2 + L * (i + 1) / nx
                za, zb = W * j / nz, W * (j + 1) / nz
                xm, zm = (xa + xb) / 2, (za + zb) / 2
                kirildi = math.hypot(xm - hiposantr_x, zm - hs["D"]) <= r
                d_ = float(kayma(xm, zm, hs)) / hs["MD"]
                renk = (0.98, 0.20 + 0.65 * (1 - d_), 0.12) if kirildi else (0.55, 0.58, 0.62)
                S.ekle(ub.Yuz(np.array([[xb, -0.05, -za], [xa, -0.05, -za], [xa, -0.05, -zb], [xb, -0.05, -zb]]),
                              renk, alfa=0.97 if kirildi else 0.55, parlak=0.35 if kirildi else 0.0,
                              cizgi=(0.2, 0.1, 0.05), derin_ek=500.0))
        S.ciz(ctx, kam, pus_renk=(0.12, 0.14, 0.18), pus_mesafe=900, u=u)
        # hiposantr + kırılma cephesi (fay düzleminde elips: yarıçap r, düzlemle kesik)
        hx, hy = kam.izdus([(hiposantr_x, 0, -self.h_["D"])])[0][0]
        ctx.set_source_rgba(1, 0.95, 0.4, 1)
        ctx.arc(hx, hy, 8 * u, 0, 2 * math.pi)
        ctx.fill()
        if r > 0:
            aci = np.linspace(0, 2 * math.pi, 90)
            P = np.column_stack([hiposantr_x + r * np.cos(aci), np.zeros_like(aci), -self.h_["D"] + r * np.sin(aci)])
            ic = (P[:, 2] <= 0) & (P[:, 2] >= -W) & (np.abs(P[:, 0]) <= L / 2)
            ekr, _ = kam.izdus(P)
            ctx.set_source_rgba(1, 1, 0.6, 0.95)
            ctx.set_line_width(3 * u)
            ilk = True
            for (sx, sy), g in zip(ekr, ic):
                if g:
                    (ctx.move_to if ilk else ctx.line_to)(sx, sy)
                    ilk = False
                else:
                    ilk = True
            ctx.stroke()
        # zemin etiketleri (yüzeyde)
        for zz in self.zeminler:
            try:
                xk = float(zz["x_km"])
                vs = float(zz["vs"])
            except (KeyError, TypeError, ValueError):
                continue
            ekr, d = kam.izdus([(xk, -by * 0.5, 0.5)])
            if d[0] <= 0:
                continue
            sx, sy = ekr[0]
            A = buyutme(vs)
            ys = z.yazi(f"{zz.get('ad', '')} · Vs {int(vs)} m/s · ≈{A:.1f}× sarsıntı".replace(".", ","), int(18 * u),
                        "kalin", (1, 1, 1), golge=int(3 * u))
            z.yuzey_ciz(ctx, ys, min(max(sx, ys.get_width() / 2 + 10 * u), w - ys.get_width() / 2 - 10 * u), sy, 1)
        self._yazilar(ctx, t, ts, r)

    def _zemin_renk(self, x):
        if not self.zeminler:
            return (0.42, 0.52, 0.32)
        en = min(self.zeminler, key=lambda zz: abs(float(zz.get("x_km", 0)) - x))
        return (0.66, 0.58, 0.38) if float(en.get("vs", 1500)) < 600 else (0.48, 0.50, 0.46)

    def _yazilar(self, ctx, t, ts, r):
        w, h, u = self.w, self.h, self.u
        go.baslik(ctx, self, t, self.s.get("baslik"))
        hs = self.h_
        ys = z.yazi(f"t = {ts:4.1f} sn · kırılan: {min(hs['L'], r * (2 if self.iki else 1)):.0f} km".replace(".", ","),
                    int(26 * u), "kalin", (1, 0.9, 0.6), golge=int(3 * u))
        z.yuzey_ciz(ctx, ys, w / 2, self.dz["ana"][1] + 24 * u, 1)
        kart = [{"deger": f"{hs['L']:.0f}", "birim": "km", "ad": "kırılma uzunluğu (W&C 1994)", "guven": "hesaplanmis"},
                {"deger": f"{hs['MD']:.1f}".replace(".", ","), "birim": "m", "ad": "en büyük kayma (W&C 1994)",
                 "guven": "hesaplanmis"}]
        g = self.goz
        if g.get("kirilma_km"):
            kart.append({"deger": f"{float(g['kirilma_km']):.0f}", "birim": "km", "ad": "gözlenen yüzey kırığı",
                         "guven": "olculmus"})
        elif self.zeminler:
            vs = min(float(zz.get("vs", 1500)) for zz in self.zeminler)
            kart.append({"deger": f"{buyutme(vs):.1f}".replace(".", ","), "birim": "×", "ad": "yumuşak zeminde büyütme",
                         "guven": "hesaplanmis"})
        dd.veri_kartlari(ctx, self, kart)
        vx, vy, vw, vh = self.dz["veri"]
        go.satirlar(ctx, self, [f"kayma görselde ×{int(self.abarti)} abartılı · eliptik kayma dağılımı temsilî · "
                                f"kırılma hızı 0,8·Vs = {hs['vr']:.1f} km/s".replace(".", ","),
                                "zemin büyütmesi ≈ √(ρ·Vs kaya / ρ·Vs zemin) — basit 1B empedans oranı"],
                    vy + vh + 6 * u if self.dikey else h * 0.92, boy=13)


def denetle(sahneler_: list[dict], kimlikler: set) -> list[str]:
    h = []
    for i, s_ in enumerate(sahneler_, 1):
        if s_.get("tur") != "fay3b":
            continue
        try:
            M = float(s_.get("buyukluk"))
            if not 5.5 <= M <= 9.0:
                h.append(f"sahne {i}: fay3b büyüklük 5,5-9 aralığında olmalı (W&C ilişkileri)")
        except (TypeError, ValueError):
            h.append(f"sahne {i}: fay3b 'buyukluk' yok")
        if s_.get("kaynak") not in kimlikler:
            h.append(f"sahne {i}: fay3b girdileri kaynak kartı olmadan")
        g = s_.get("gozlenen") or {}
        if g and g.get("kaynak") not in kimlikler:
            h.append(f"sahne {i}: fay3b gözlenen değerler kaynak kartı olmadan — ölçülmüş diye gösterilemez")
    return h


def kaydet():
    sahneler.TURLER.setdefault("fay3b", Fay3B)


kaydet()
