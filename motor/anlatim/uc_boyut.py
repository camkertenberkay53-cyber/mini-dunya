"""Faz-151: hafif 3B çizim çekirdeği (CPU, Python + Cairo; GPU yok).

  * Kamera: hedef noktası etrafında yörünge (sapma/yaw, eğim/pitch, uzaklık) + perspektif izdüşüm.
  * Yüzler (çokgen) dünya koordinatında; ışık yönüyle Lambert gölgeleme + uzaklığa göre atmosfer (pus).
  * Ressam algoritması: yüzler kameraya uzaklığa göre arkadan öne çizilir.
  * Hazır biçimler: kutu (bina/kule), prizma (sur parçası), kubbe (yarım küre dilimleri), koni çatı, silindir (sütun).
Matematik (izdüşüm, normal, gölge) buradadır; sahneler yalnız biçim listesi üretir — hesap ile animasyon ayrı.
Birim: metre; x doğu, y kuzey, z yukarı.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import cairo
import numpy as np

ISIK = np.array([-0.62, -0.48, 0.48])   # yüzeyden GÜNEŞE doğru (güneybatı, alçak ikindi güneşi)
ISIK = ISIK / np.linalg.norm(ISIK)
GUNES_RENK = np.array([1.0, 0.86, 0.66])   # sıcak ışık
GOLGE_RENK = np.array([0.55, 0.62, 0.80])  # gök yansıması (gölge tarafı soğuk)


@dataclass
class Kamera:
    hedef: tuple            # (x, y, z) m
    yaw: float              # derece (0: güneyden kuzeye bakar)
    pitch: float            # derece (aşağı bakış açısı)
    uzaklik: float          # m
    odak: float             # piksel cinsinden odak uzaklığı
    merkez: tuple           # ekran merkezi (px)

    def __post_init__(self):
        y, p = math.radians(self.yaw), math.radians(self.pitch)
        ileri = np.array([math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), -math.sin(p)])
        self.konum = np.array(self.hedef, float) - ileri * self.uzaklik
        sag = np.cross(ileri, [0, 0, 1.0])
        sag /= np.linalg.norm(sag)
        ust = np.cross(sag, ileri)
        self.R = np.stack([sag, ust, ileri])

    def izdus(self, P):
        """(N,3) dünya → (N,2) ekran, (N,) derinlik. Kameranın arkası derinlik ≤ 0."""
        P = np.asarray(P, float).reshape(-1, 3)
        c = (P - self.konum) @ self.R.T
        d = c[:, 2]
        dd = np.maximum(d, 1e-3)
        x = self.merkez[0] + c[:, 0] / dd * self.odak
        y = self.merkez[1] - c[:, 1] / dd * self.odak
        return np.column_stack([x, y]), d


@dataclass
class Yuz:
    noktalar: np.ndarray     # (k,3)
    renk: tuple              # (r,g,b) temel renk
    alfa: float = 1.0
    cizgi: tuple | None = None
    parlak: float = 0.0      # kendinden ışık (0..1), ör. vurgulu yapı
    kesik: bool = False      # kesik çizgi (yıkılmış / temsilî)
    etiket: str = ""         # bilgi
    derin_ek: float = 0.0    # sıralama düzeltmesi


@dataclass
class Sahne3B:
    yuzler: list = field(default_factory=list)

    def ekle(self, y):
        self.yuzler.append(y)

    def ciz(self, ctx, kam: Kamera, pus_renk=(0.75, 0.80, 0.88), pus_mesafe=9000.0, u=1.0):
        if not self.yuzler:
            return
        # bütün köşeler tek seferde izdüşürülür (hız: binlerce yüz)
        sayi = [len(y.noktalar) for y in self.yuzler]
        P = np.concatenate([y.noktalar for y in self.yuzler]).astype(float)
        ek, d = kam.izdus(P)
        bas = np.concatenate([[0], np.cumsum(sayi)[:-1]])
        P0, P1, P2 = P[bas], P[bas + 1], P[bas + 2]
        n = np.cross(P1 - P0, P2 - P0)
        nn = np.linalg.norm(n, axis=1)
        n = n / np.maximum(nn, 1e-9)[:, None]
        bakis = np.einsum("ij,ij->i", n, P0 - kam.konum)
        lam = np.clip(n @ ISIK, 0, 1)
        dmin = np.minimum.reduceat(d, bas)
        dort = np.add.reduceat(d, bas) / np.array(sayi)
        sira = []
        for k, y in enumerate(self.yuzler):
            if dmin[k] <= 1 or nn[k] == 0:
                continue
            if bakis[k] > 0 and y.alfa >= 1.0:   # arka yüz
                continue
            sira.append((dort[k] + y.derin_ek, k))
        sira.sort(key=lambda a: -a[0])
        pr = np.array(pus_renk)
        for dd, k in sira:
            y = self.yuzler[k]
            e = ek[bas[k]:bas[k] + sayi[k]]
            r = np.array(y.renk) * (GOLGE_RENK * 0.50 + GUNES_RENK * 0.70 * lam[k]) \
                + y.parlak * np.array([1.0, 0.85, 0.55]) * 0.5
            pus = min(0.85, (max(dd - y.derin_ek, 0) / pus_mesafe) ** 1.3)
            r = np.clip(r * (1 - pus) + pr * pus, 0, 1)
            ctx.new_path()
            ctx.move_to(*e[0])
            for q in e[1:]:
                ctx.line_to(*q)
            ctx.close_path()
            ctx.set_source_rgba(r[0], r[1], r[2], y.alfa)
            if y.kesik:
                ctx.set_line_width(1.5 * u)
                ctx.set_dash([5 * u, 4 * u])
                ctx.stroke()
                ctx.set_dash([])
            elif y.cizgi:
                ctx.fill_preserve()
                ctx.set_source_rgba(*y.cizgi, 0.35 * y.alfa)
                ctx.set_line_width(0.8 * u)
                ctx.stroke()
            else:
                ctx.fill()


# ------------------------------------------------------------------ biçimler (yüz listesi döndürür)
def kutu(x, y, z0, w, d, h, renk, cati=None, aci=0.0, **k):
    """Eksen hizalı (aci derece döndürülmüş) kutu; cati verilirse üst yüz o renk."""
    c, s = math.cos(math.radians(aci)), math.sin(math.radians(aci))
    kose = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    alt = [(x + a * c - b * s, y + a * s + b * c) for a, b in kose]
    A = [np.array([px, py, z0]) for px, py in alt]
    B = [np.array([px, py, z0 + h]) for px, py in alt]
    yuz = []
    for i in range(4):
        j = (i + 1) % 4
        yuz.append(Yuz(np.array([A[i], A[j], B[j], B[i]]), renk, **k))
    yuz.append(Yuz(np.array([B[0], B[1], B[2], B[3]]), cati or renk, **k))
    return yuz


def duvar(p0, p1, z0, kalinlik, h, renk, mazgal=0.0, **k):
    """İki nokta arası sur parçası (prizma) + isteğe bağlı mazgal dişleri."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    v = p1 - p0
    L = float(np.linalg.norm(v))
    if L < 1e-6:
        return []
    m = (p0 + p1) / 2
    aci = math.degrees(math.atan2(v[1], v[0]))
    yuz = kutu(m[0], m[1], z0, L, kalinlik, h, renk, aci=aci, **k)
    if mazgal > 0:
        n = max(1, int(L / (mazgal * 2)))
        for i in range(n):
            q = (i + 0.5) / n
            px, py = p0 + v * q
            yuz += kutu(px, py, z0 + h, mazgal, kalinlik, mazgal * 0.8, renk, aci=aci, **k)
    return yuz


def kubbe(x, y, z0, r, renk, dilim=12, kat=4, **k):
    yuz = []
    for i in range(kat):
        f0, f1 = math.pi / 2 * i / kat, math.pi / 2 * (i + 1) / kat
        for j in range(dilim):
            a0, a1 = 2 * math.pi * j / dilim, 2 * math.pi * (j + 1) / dilim
            P = [(r * math.cos(f) * math.cos(a), r * math.cos(f) * math.sin(a), r * math.sin(f))
                 for f, a in ((f0, a0), (f0, a1), (f1, a1), (f1, a0))]
            yuz.append(Yuz(np.array([[x + p[0], y + p[1], z0 + p[2]] for p in P]), renk, **k))
    return yuz


def silindir(x, y, z0, r, h, renk, dilim=10, **k):
    yuz = []
    for j in range(dilim):
        a0, a1 = 2 * math.pi * j / dilim, 2 * math.pi * (j + 1) / dilim
        P = [(r * math.cos(a0), r * math.sin(a0), 0), (r * math.cos(a1), r * math.sin(a1), 0),
             (r * math.cos(a1), r * math.sin(a1), h), (r * math.cos(a0), r * math.sin(a0), h)]
        yuz.append(Yuz(np.array([[x + p[0], y + p[1], z0 + p[2]] for p in P]), renk, **k))
    return yuz


def koni(x, y, z0, r, h, renk, dilim=10, **k):
    yuz = []
    for j in range(dilim):
        a0, a1 = 2 * math.pi * j / dilim, 2 * math.pi * (j + 1) / dilim
        yuz.append(Yuz(np.array([[x + r * math.cos(a0), y + r * math.sin(a0), z0],
                                 [x + r * math.cos(a1), y + r * math.sin(a1), z0], [x, y, z0 + h]]), renk, **k))
    return yuz


def zemin_cokgen(noktalar_xy, z, renk, alfa=0.999, **k):
    """Yer çokgeni: her zaman en önce çizilir (derin_ek), arka yüz elemesine takılmaz (alfa < 1)."""
    return Yuz(np.array([[p[0], p[1], z] for p in noktalar_xy]), renk, alfa=alfa, derin_ek=1e7, **k)


def zemin_isin(kam: Kamera, w: int, h: int, maske, kutu, renk_kara, renk_deniz, gok_ust, gok_ufuk, pus_mesafe=16000.0,
               olcek=4, ayrinti=False):
    """Yer düzlemi (z=0) ışın izleme ile: her ekran pikseli için kamera ışını yere değdiği noktada kara/deniz
    maskesine bakar. Yakın planda bile yer kaybolmaz (çokgen kırpma sorunu yok). maske: (H,W) bool, kutu: (x0,y0,x1,y1) m.
    Dönüş: BGRA uint8 (h, w, 4)."""
    import cv2
    W, H = max(2, w // olcek), max(2, h // olcek)
    xs = (np.arange(W) + 0.5) * olcek
    ys = (np.arange(H) + 0.5) * olcek
    X, Y = np.meshgrid((xs - kam.merkez[0]) / kam.odak, -(ys - kam.merkez[1]) / kam.odak)
    yon = X[..., None] * kam.R[0] + Y[..., None] * kam.R[1] + kam.R[2]
    dz = yon[..., 2]
    t = np.where(dz < -1e-6, -kam.konum[2] / np.minimum(dz, -1e-6), np.inf)
    sonlu = np.isfinite(t)
    px = np.where(sonlu, kam.konum[0] + yon[..., 0] * np.where(sonlu, t, 0), 0.0)
    py = np.where(sonlu, kam.konum[1] + yon[..., 1] * np.where(sonlu, t, 0), 0.0)
    x0, y0, x1, y1 = kutu
    mh, mw = maske.shape
    ix = np.clip(((px - x0) / (x1 - x0) * mw).astype(np.int64), 0, mw - 1)
    iy = np.clip(((y1 - py) / (y1 - y0) * mh).astype(np.int64), 0, mh - 1)
    icinde = sonlu & (px >= x0) & (px <= x1) & (py >= y0) & (py <= y1)
    kara = icinde & maske[iy, ix]
    # deniz: güneşe bakan yönde parıltı (yansıyan ışın · güneş) + hafif dalga dokusu; kara: renk oynaması
    yans = yon * np.array([1, 1, -1.0])
    yans = yans / np.linalg.norm(yans, axis=-1, keepdims=True)
    parilti = np.clip(yans @ ISIK, 0, 1) ** 18
    dalga = 0.92 + 0.08 * np.sin(px / 37.0 + py / 53.0) * np.sin(py / 29.0 - px / 71.0)
    deniz = np.array(renk_deniz) * dalga[..., None] + np.array([1.0, 0.85, 0.6]) * parilti[..., None] * 0.9
    kara_r = np.array(renk_kara) * (0.94 + 0.06 * np.sin(px / 140.0) * np.cos(py / 110.0))[..., None]
    renk = np.where(kara[..., None], kara_r, deniz)
    mesafe = np.where(np.isfinite(t), t, 1e9)
    pus = np.clip((mesafe / pus_mesafe) ** 1.2, 0, 0.9)[..., None]
    renk = renk * (1 - pus) + np.array(gok_ufuk) * pus
    gok = ~np.isfinite(t)
    q = np.clip((ys[:, None] / h) * np.ones((1, W)), 0, 1)[..., None]
    gok_renk = np.array(gok_ust) * (1 - q) + np.array(gok_ufuk) * q
    renk = np.where(gok[..., None], gok_renk, renk)
    bgr = (np.clip(renk[..., ::-1], 0, 1) * 255).astype(np.uint8)
    bgr = cv2.resize(bgr, (w, h), interpolation=cv2.INTER_LINEAR)
    bgra = np.dstack([bgr, np.full((h, w), 255, np.uint8)])
    if not ayrinti:
        return bgra
    # derinlik ve yer koordinatı da tam çözünürlükte (hızlı çizicinin derinlik tamponu + gölge testi için)
    tt = cv2.resize(np.where(sonlu, t, 1e30).astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    tt = np.where(tt > 1e28, np.inf, tt)
    PX = cv2.resize(px.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    PY = cv2.resize(py.astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
    return bgra, tt, PX, PY


def kirma_cati(x, y, z0, w, d, h, renk, aci=0.0, **k):
    """Kırma (dört yöne eğimli) çatı: mahya uzun kenar boyunca."""
    c, s_ = math.cos(math.radians(aci)), math.sin(math.radians(aci))
    def p(a, b, zz):
        return np.array([x + a * c - b * s_, y + a * s_ + b * c, zz])
    if w < d:
        w, d = d, w
        c, s_ = -s_, c
    m = max(0.0, w / 2 - d / 2)
    A, B, C, D = p(-w / 2, -d / 2, z0), p(w / 2, -d / 2, z0), p(w / 2, d / 2, z0), p(-w / 2, d / 2, z0)
    M1, M2 = p(-m, 0, z0 + h), p(m, 0, z0 + h)
    return [Yuz(np.array([A, B, M2, M1]), renk, **k), Yuz(np.array([C, D, M1, M2]), renk, **k),
            Yuz(np.array([B, C, M2]), renk, **k), Yuz(np.array([D, A, M1]), renk, **k)]


def golge(x, y, w, d, h, aci=0.0, alfa=0.38):
    """Güneşe göre yere düşen gölge (kutunun taban + tavan izdüşümünün dış zarfı)."""
    c, s_ = math.cos(math.radians(aci)), math.sin(math.radians(aci))
    ox, oy = -ISIK[0] / ISIK[2] * h, -ISIK[1] / ISIK[2] * h
    kose = [(x + a * c - b * s_, y + a * s_ + b * c) for a, b in
            ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
    pts = kose + [(px + ox, py + oy) for px, py in kose]
    # dış zarf (gift wrapping; 8 nokta)
    pts = sorted(set(pts))
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    alt, ust = [], []
    for q in pts:
        while len(alt) >= 2 and cross(alt[-2], alt[-1], q) <= 0:
            alt.pop()
        alt.append(q)
    for q in reversed(pts):
        while len(ust) >= 2 and cross(ust[-2], ust[-1], q) <= 0:
            ust.pop()
        ust.append(q)
    zarf = alt[:-1] + ust[:-1]
    return Yuz(np.array([[q[0], q[1], 0.3] for q in zarf]), (0.05, 0.06, 0.10), alfa=alfa, derin_ek=5e6, etiket="golge")
