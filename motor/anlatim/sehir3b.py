"""Faz-151: TARİHÎ ŞEHİR ZAMAN MAKİNESİ (3B) — Konstantinopolis dönem dönem, gerçek perspektif kamerayla.

Katmanlar (hepsi veri paketinden: motor/anlatim/veri/kayip_sehirler.json):
  * Kara ve deniz: paketin kıyı çokgenleri (TEMSİLÎ kıyı).
  * Theodosius kara surları (413'ten itibaren): sur gövdesi + ~55 m arayla kuleler (gerçek düzen: ~96 kule) +
    kapılar (bugünkü kapı konumlarından; YAKLAŞIK). Deniz surları kıyı boyunca (439'dan itibaren).
  * Anıtlar: bilinen ölçülerle sade 3B biçimler (ör. Ayasofya kubbe tepesi ≈ 55,6 m, kubbe çapı ≈ 31 m;
    Süleymaniye kubbe tepesi ≈ 53 m; Galata Kulesi ≈ 67 m). Yapım/yıkım/dönüşüm yılları ve kesinlik pakette.
    Dönüşüm: Ayasofya'ya 1453 sonrası minareler; Havariyun Kilisesi (5 kubbeli haç plan) → Fatih Camii.
  * Mahalle dokusu: dönemin nüfus TAHMİNİNE göre yoğunlaşan/seyrelen konut kümeleri — TEMSİLÎ (konutların
    yeri ve sayısı ölçü değildir; şehrin çekirdekten batıya büyümesi ve 1453 öncesi seyrelmesi kaynaklarla uyumlu).
  * Haliç zinciri yalnız 1453 döneminde.
Kamera: dönem geçişlerinde AYNI noktadan bakar (karşılaştırma), yeni yapılar yerden yükselir, yıkılanlar çöker ve
kesik çizgili iz bırakır; sonda Ayasofya'ya yakın plan.

  {"tur": "sehir3b", "sehir": "konstantinopolis", "baslik": "KONSTANTİNOPOLİS: 1300 YIL",
   "donemler": [330, 560, 1200, 1453, 1500, 1620], "yakin": "Ayasofya"}
"""
from __future__ import annotations

import math
from functools import lru_cache

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import dikey_duzen as dd
from motor.anlatim import gz_ortak as go
from motor.anlatim import kayip_sehir as ks
from motor.anlatim import sahneler
from motor.anlatim import sehir_katman as sk
from motor.anlatim import uc_boyut as ub

MERKEZ = (28.957, 41.013)
TAS = (0.86, 0.80, 0.68)
SUR = (0.80, 0.74, 0.62)
KIREMIT = (0.72, 0.38, 0.26)
KURSUN = (0.62, 0.66, 0.70)     # kurşun kaplı kubbe
KAPILAR = [("Altın Kapı", 28.9227, 40.9934), ("Belgrad Kapı", 28.9205, 40.9985), ("Silivrikapı", 28.9179, 41.0055),
           ("Mevlevihane Kapı", 28.9175, 41.0120), ("Topkapı", 28.9206, 41.0187), ("Edirnekapı", 28.9333, 41.0313)]
# yaklaşık nüfus — kaynaklarda geniş aralık (TAHMİN); konut yoğunluğu buna göre TEMSİLÎ
NUFUS = {560: ("400–500 bin", 0.95), 1200: ("300–400 bin", 0.80), 1453: ("40–50 bin", 0.22), 1500: ("80–100 bin", 0.45),
         1620: ("500–700 bin", 1.0), 330: ("?", 0.35)}


def xy(lon, lat):
    return ((lon - MERKEZ[0]) * 111320 * math.cos(math.radians(MERKEZ[1])), (lat - MERKEZ[1]) * 110574)


def _icinde(px, py, poli):
    ic = False
    n = len(poli)
    for i in range(n):
        x1, y1 = poli[i]
        x2, y2 = poli[(i + 1) % n]
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1 + 1e-12) + x1:
            ic = not ic
    return ic


@lru_cache(maxsize=2)
def konutlar(sehir="konstantinopolis"):
    """Sur içi konut adayları: (x, y, w, d, h, aci, yas) — yas: çekirdeğe uzaklıktan (0 merkez → 1 uç) TEMSİLÎ."""
    p = ks.paketler()[sehir]
    yarimada = [xy(*q) for q in next(k for k in p["karalar"] if k["ad"] == "Tarihî yarımada")["nokta"]]
    anit = [xy(y["lon"], y["lat"]) for y in p["yapilar"]]
    cekirdek = xy(28.982, 41.010)   # Augustaion / Ayasofya çevresi (kentin çekirdeği)
    rng = np.random.default_rng(7)
    out = []
    xs = [q[0] for q in yarimada]
    ys = [q[1] for q in yarimada]
    for gx in np.arange(min(xs), max(xs), 72):
        for gy in np.arange(min(ys), max(ys), 72):
            px, py = gx + rng.uniform(-8, 8), gy + rng.uniform(-8, 8)   # mahalle adası (sokaklarla ayrılmış)
            if not _icinde(px, py, yarimada):
                continue
            if min(math.hypot(px - a, py - b) for a, b in anit) < 95:
                continue
            uz = math.hypot(px - cekirdek[0], py - cekirdek[1])
            out.append((px, py, rng.uniform(40, 58), rng.uniform(40, 58), rng.uniform(7, 14), rng.uniform(-12, 12),
                        min(1.0, uz / 5200), rng.random()))
    return out


def anit_modeli(ad, x, y, b, yil, ilerleme=1.0):
    """Anıt → yüz listesi. b: yükselme oranı (0..1). Ölçüler kaynaklardaki bilinen değerlerden (yuvarlanmış)."""
    Y = []
    k = dict(cizgi=(0.25, 0.2, 0.15))
    if ad == "Ayasofya":
        Y += ub.kutu(x, y, 0, 75, 70, 25 * b, TAS, aci=30, **k)
        if b > 0.6:
            Y += ub.silindir(x, y, 25 * b, 16, 15 * b, TAS, dilim=16)
            Y += ub.kubbe(x, y, 40 * b, 15.5, KURSUN, dilim=16, kat=5)
            for s in (-1, 1):
                Y += ub.kubbe(x + s * 22 * math.cos(math.radians(30)), y + s * 22 * math.sin(math.radians(30)),
                              25 * b, 12, KURSUN, dilim=12, kat=3)
        if yil >= 1500:   # Osmanlı dönemi minareleri (1481-1574 arasında eklendi; burada 1500 katmanında)
            for dx, dy in ((-40, -38), (40, -38), (-40, 38), (40, 38)):
                c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
                mx, my = x + dx * c - dy * s, y + dx * s + dy * c
                Y += ub.silindir(mx, my, 0, 2.2, 55 * b, (0.92, 0.9, 0.85), dilim=8)
                Y += ub.koni(mx, my, 55 * b, 2.6, 8, KURSUN, dilim=8)
    elif ad in ("Süleymaniye", "Sultanahmet Camii", "Fatih Camii"):
        ol = {"Süleymaniye": (70, 60, 13.25, 40, 4, 70), "Sultanahmet Camii": (64, 72, 11.75, 31, 6, 64),
              "Fatih Camii": (60, 60, 13.0, 30, 2, 58)}[ad]
        Y += ub.kutu(x, y, 0, ol[0], ol[1], 22 * b, TAS, **k)
        if b > 0.6:
            Y += ub.silindir(x, y, 22 * b, ol[2] + 1, (ol[3] - 22) * b, TAS, dilim=16)
            Y += ub.kubbe(x, y, ol[3] * b, ol[2], KURSUN, dilim=16, kat=5)
            for s in (-1, 1):
                Y += ub.kubbe(x + s * ol[0] * 0.3, y, 22 * b, ol[2] * 0.55, KURSUN, dilim=10, kat=3)
        konum = [(-1, -1), (1, -1), (-1, 1), (1, 1), (0, -1.4), (0, 1.4)][:ol[4]]
        for i, (sx, sy) in enumerate(konum):
            mx, my = x + sx * (ol[0] * 0.6), y + sy * (ol[1] * 0.6)
            Y += ub.silindir(mx, my, 0, 2.2, ol[5] * b, (0.93, 0.92, 0.88), dilim=8)
            Y += ub.koni(mx, my, ol[5] * b, 2.6, 8, KURSUN, dilim=8)
    elif ad == "Havariyun Kilisesi":   # haç planlı, 5 kubbe (Justinianus)
        for dx, dy in ((0, 0), (32, 0), (-32, 0), (0, 32), (0, -32)):
            Y += ub.kutu(x + dx, y + dy, 0, 30, 30, 18 * b, TAS, **k)
            if b > 0.6:
                Y += ub.kubbe(x + dx, y + dy, 18 * b, 9, KURSUN, dilim=10, kat=3)
    elif ad == "Galata Kulesi":
        Y += ub.silindir(x, y, 0, 8.5, 52 * b, (0.78, 0.74, 0.66), dilim=14)
        Y += ub.koni(x, y, 52 * b, 9.5, 15 * b, (0.40, 0.35, 0.32), dilim=14)
    elif ad == "Konstantin Sütunu":
        Y += ub.kutu(x, y, 0, 9, 9, 6, TAS, **k)
        Y += ub.silindir(x, y, 6, 1.7, 30 * b, (0.62, 0.45, 0.40), dilim=10)
    elif ad == "Valens Su Kemeri":
        a = math.radians(70)
        for i in range(-30, 31):
            px, py = x + i * 15 * math.cos(a), y + i * 15 * math.sin(a)
            Y += ub.kutu(px, py, 0, 5, 6, 25 * b, (0.74, 0.62, 0.48), aci=70)
        Y += ub.duvar((x - 455 * math.cos(a), y - 455 * math.sin(a)), (x + 455 * math.cos(a), y + 455 * math.sin(a)),
                      22 * b, 6, 3 * b, (0.74, 0.62, 0.48))
    elif ad == "Hipodrom":
        a = math.radians(-40)
        c, s = math.cos(a), math.sin(a)
        for dy in (-60, 60):
            p0 = (x - 225 * c - dy * s, y - 225 * s + dy * c)
            p1 = (x + 225 * c - dy * s, y + 225 * s + dy * c)
            Y += ub.duvar(p0, p1, 0, 14, 10 * b, (0.82, 0.76, 0.64))
        Y += ub.silindir(x + 40 * c, y + 40 * s, 0, 1.5, 25 * b, (0.70, 0.55, 0.45), dilim=4)   # Dikilitaş
    elif ad in ("Büyük Saray", "Topkapı Sarayı"):
        rng = np.random.default_rng(len(ad))
        for i in range(7):
            Y += ub.kutu(x + rng.uniform(-90, 90), y + rng.uniform(-70, 70), 0, rng.uniform(25, 45),
                         rng.uniform(18, 35), rng.uniform(10, 18) * b, (0.88, 0.84, 0.74), cati=KIREMIT, **k)
        if ad == "Topkapı Sarayı":
            Y += ub.kutu(x - 20, y, 0, 8, 8, 28 * b, (0.88, 0.84, 0.74), **k)
            Y += ub.koni(x - 20, y, 28 * b, 6, 10 * b, KURSUN, dilim=8)
    elif ad in ("Pantokrator Manastırı", "Kariye (Khora)"):
        n = 3 if ad.startswith("Pantokrator") else 1
        for i in range(n):
            Y += ub.kutu(x + (i - (n - 1) / 2) * 28, y, 0, 26, 22, 14 * b, (0.82, 0.62, 0.50), **k)
            if b > 0.6:
                Y += ub.kubbe(x + (i - (n - 1) / 2) * 28, y, 14 * b, 6.5, KURSUN, dilim=10, kat=3)
    elif ad == "Tekfur Sarayı":
        Y += ub.kutu(x, y, 0, 30, 12, 20 * b, (0.80, 0.60, 0.48), **k)
    elif ad == "Yerebatan Sarnıcı":   # yer altı: yalnız ayak izi
        Y.append(ub.zemin_cokgen([(x - 69, y - 32), (x + 69, y - 32), (x + 69, y + 32), (x - 69, y + 32)], 0.5,
                                 (0.35, 0.45, 0.55), alfa=0.8 * b))
    elif ad in ("Theodosius Limanı", "Julianus Limanı"):
        r = 220 if ad.startswith("Theodosius") else 160
        for i in range(10):   # mendirek (yay)
            a0, a1 = math.pi * (1.05 + i / 10 * 0.9), math.pi * (1.05 + (i + 1) / 10 * 0.9)
            Y += ub.duvar((x + r * math.cos(a0), y + r * 0.6 * math.sin(a0) - 40),
                          (x + r * math.cos(a1), y + r * 0.6 * math.sin(a1) - 40), 0, 10, 4 * b, (0.7, 0.68, 0.62))
        rng = np.random.default_rng(3)
        for i in range(int(6 * b)):   # gemiler (TEMSİLÎ)
            Y += ub.kutu(x + rng.uniform(-r * 0.6, r * 0.6), y + rng.uniform(-50, 30), 0, 18, 5, 3, (0.45, 0.32, 0.22))
    elif ad == "Altın Kapı":
        Y += ub.kutu(x, y, 0, 40, 14, 22 * b, (0.90, 0.86, 0.76), **k)
    else:
        Y += ub.kutu(x, y, 0, 30, 30, 15 * b, TAS, **k)
    return Y


class Sehir3B(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.p = ks.paketler().get(str(spec.get("sehir") or "konstantinopolis"))
        self.sesler = [(0.0, "vuus")]
        if not self.p:
            return
        d = spec.get("donemler") or [x["yil"] for x in self.p.get("donemler", [])]
        self.donemler = sorted(int(x) for x in d)[:7]
        self.donem_ad = {x["yil"]: x["ad"] for x in self.p.get("donemler", [])}
        self.yakin = spec.get("yakin") or "Ayasofya"
        self.son_yakin = 4.0 if self.yakin else 0.0
        self.dd = (self.sure - 0.6 - self.son_yakin) / len(self.donemler)
        self.konut = konutlar(spec.get("sehir") or "konstantinopolis")
        yd = next(k for k in self.p["karalar"] if k["ad"] == "Tarihî yarımada")["nokta"]
        self.deniz_suru = [xy(*q) for q in yd[:14]]
        self.kara_suru = [xy(*q) for q in next(s for s in self.p["surlar"] if s.get("nokta"))["nokta"]]
        self.sesler += [(0.3 + i * self.dd, "pop") for i in range(1, len(self.donemler))]
        self.dz = dd.bolgeler(w, h, self.dikey)
        # kara maskesi (10 m/piksel) — kıyı çokgenlerinden
        from PIL import Image, ImageDraw
        lon0, lat0, lon1, lat1 = self.p["bolge"]
        (x0, y0), (x1, y1) = xy(lon0, lat0), xy(lon1, lat1)
        self.mkutu = (x0, y0, x1, y1)
        mw, mh = int((x1 - x0) / 10), int((y1 - y0) / 10)
        im = Image.new("L", (mw, mh), 0)
        dr = ImageDraw.Draw(im)
        for kara in self.p["karalar"]:
            dr.polygon([((xy(*q)[0] - x0) / 10, (y1 - xy(*q)[1]) / 10) for q in kara["nokta"]], fill=255)
        self.maske = np.asarray(im) > 0

    # zaman: dönem içinde son %35'te yıl bir sonrakine akar
    def _yil(self, t):
        p = max(0.0, (t - 0.3) / self.dd)
        i = min(int(p), len(self.donemler) - 1)
        f = p - i
        if i + 1 < len(self.donemler) and f > 0.65:
            q = z.yumusak((f - 0.65) / 0.35)
            return self.donemler[i] + (self.donemler[i + 1] - self.donemler[i]) * q, i
        return float(self.donemler[i]), i

    def _kamera(self, t):
        x, y, bw, bh = self.dz["ana"]
        odak = (bh if self.dikey else bw) * (1.05 if self.dikey else 0.9)
        gx, gy = xy(28.962, 41.0115)
        genel = dict(hedef=(gx, gy, 0), yaw=30 + 8 * math.sin(t * 0.12), pitch=34, uzaklik=3300)
        son = self.sure - self.son_yakin
        if self.yakin and t > son - 0.4:
            yap = next((y for y in self.p["yapilar"] if y["ad"] == self.yakin), None)
            if yap:
                hx, hy = xy(yap["lon"], yap["lat"])
                q = z.yumusak(min(1.0, (t - son + 0.4) / 2.2))
                genel = dict(hedef=(gx + (hx - gx) * q, gy + (hy - gy) * q, 25 * q),
                             yaw=32 + 30 * q + 6 * max(0.0, t - son) * q, pitch=34 - 6 * q, uzaklik=3300 - 2880 * q)
        return ub.Kamera(merkez=(x + bw / 2, y + bh * 0.52), odak=odak, **genel)

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        if not self.p:
            return
        yil, i = self._yil(t)
        son = self.sure - self.son_yakin
        if self.yakin and t > son:
            yil, i = float(self.donemler[-1]), len(self.donemler) - 1
        kam = self._kamera(t)
        # gökyüzü + kara/deniz: yer düzlemi ışın izleme (yakın planda da kaybolmaz)
        zem = ub.zemin_isin(kam, int(w), int(h), self.maske, self.mkutu, (0.66, 0.61, 0.47), (0.16, 0.33, 0.46),
                            (0.32, 0.48, 0.70), (0.88, 0.82, 0.72))
        ctx.set_source_surface(go.yuzey(zem[..., :3]), 0, 0)
        ctx.paint()
        S = ub.Sahne3B()

        hal = {y["ad"]: sk.durum(y, yil) for y in self.p["yapilar"]}
        # surlar (yapım yılına göre)
        kara_b = z.yumusak(min(1.0, max(0.0, (yil - 400) / 13)))
        if kara_b > 0:
            for a, b in zip(self.kara_suru, self.kara_suru[1:]):
                L = math.dist(a, b)
                for k in range(int(L // 55) + 1):   # kuleler ≈ 55 m arayla
                    q = k * 55 / max(L, 1)
                    tx, ty = a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q
                    S.yuzler += ub.kutu(tx, ty, 0, 10, 10, 20 * kara_b, SUR, cizgi=(0.3, 0.25, 0.2))
                S.yuzler += ub.duvar(a, b, 0, 5, 12 * kara_b, SUR)
            for ad, lo, la in KAPILAR:
                gx, gy = xy(lo, la)
                S.yuzler += ub.kutu(gx, gy, 0, 22, 16, 24 * kara_b, (0.90, 0.85, 0.72), cizgi=(0.3, 0.25, 0.2))
        deniz_b = z.yumusak(min(1.0, max(0.0, (yil - 430) / 10)))
        if deniz_b > 0:
            for a, b in zip(self.deniz_suru, self.deniz_suru[1:]):
                S.yuzler += ub.duvar(a, b, 0, 4, 8 * deniz_b, SUR)
        # mahalle dokusu (TEMSİLÎ yoğunluk: dönemin nüfus tahmini; çekirdekten dışa)
        yog = self._yogunluk(yil)
        for px, py, kw, kd, kh, ac, yas, r in self.konut:
            if yas > yog or r > 0.55 + 0.45 * yog:
                continue
            ton = 0.9 + 0.2 * r
            S.yuzler += ub.kutu(px, py, 0, kw, kd, kh, (0.86 * ton, 0.80 * ton, 0.70 * ton),
                                cati=(0.72 * ton, 0.38 * ton, 0.26 * ton), aci=ac)
        # anıtlar: yükselme / çöküş
        onceki = self.donemler[i - 1] if i > 0 else self.donemler[0] - 1
        yeni = set(sk.degisim(self.p, onceki, self.donemler[i])["yeni"])
        for yap in self.p["yapilar"]:
            dh = hal[yap["ad"]]
            ax, ay = xy(yap["lon"], yap["lat"])
            if dh["var"] > 0.02:
                yz = anit_modeli(yap["ad"], ax, ay, dh["var"], yil)
                if yap["ad"] in yeni or yap["ad"] == self.yakin and t > son:   # bu dönemin yenileri parlar
                    for f in yz:
                        f.parlak = 0.55
                S.yuzler += yz
            elif dh["hayalet"] > 0:
                S.yuzler += [ub.Yuz(f.noktalar, f.renk, alfa=0.9, kesik=True)
                             for f in ub.kutu(ax, ay, 0, 40, 40, 6, (1, 1, 1))]
        # Haliç zinciri (1453)
        if 1440 <= yil <= 1460:
            a, b = xy(28.9840, 41.0165), xy(28.9770, 41.0225)
            S.yuzler += ub.duvar(a, b, 0, 3, 2, (0.15, 0.15, 0.15))
        S.ciz(ctx, kam, pus_renk=(0.80, 0.80, 0.82), pus_mesafe=16000, u=u)
        self._etiketler(ctx, t, yil, i, kam, hal)
        self._ust(ctx, t, yil, i, hal)

    @staticmethod
    def _pitch(kam):
        return math.degrees(math.asin(-kam.R[2][2]))

    def _yogunluk(self, yil):
        ys = sorted(NUFUS)
        if yil <= ys[0]:
            return NUFUS[ys[0]][1]
        for a, b in zip(ys, ys[1:]):
            if a <= yil <= b:
                f = (yil - a) / (b - a)
                return NUFUS[a][1] + (NUFUS[b][1] - NUFUS[a][1]) * f
        return NUFUS[ys[-1]][1]

    def _etiketler(self, ctx, t, yil, i, kam, hal):
        """Bu dönemde yeni olan anıtlar: konum + kesinlik çipi (çakışmasız)."""
        u = self.u
        onceki = self.donemler[i - 1] if i > 0 else self.donemler[0] - 1
        yeni = set(sk.degisim(self.p, onceki, self.donemler[i])["yeni"])
        if self.yakin and t > self.sure - self.son_yakin:
            yeni = {self.yakin}
        a = z.cikis(z.aralik(t - 0.3 - i * self.dd, 0.9, 0.4)) if t < self.sure - self.son_yakin else \
            z.cikis(z.aralik(t, self.sure - self.son_yakin + 1.5, 0.5))
        if a <= 0:
            return
        yer = []
        for yap in self.p["yapilar"]:
            if yap["ad"] not in yeni:
                continue
            ax, ay = xy(yap["lon"], yap["lat"])
            ekr, d = kam.izdus([(ax, ay, yap.get("yuk", 20) * 1.1)])
            sx, sy = ekr[0]
            if d[0] <= 0:
                continue
            sx, sy = float(sx), float(sy)
            ys = z.yazi(yap["ad"], int(22 * u), "kalin", (1, 1, 1), golge=int(3 * u))
            ex, ey = min(max(sx, ys.get_width() / 2 + 14 * u), self.w - ys.get_width() / 2 - 14 * u), sy - 70 * u
            while any(abs(ey - b) < 50 * u and abs(ex - c) < 200 * u for c, b in yer):
                ey -= 52 * u
            yer.append((ex, ey))
            ctx.set_source_rgba(1, 1, 1, 0.8 * a)
            ctx.set_line_width(1.5 * u)
            ctx.move_to(sx, sy)
            ctx.line_to(ex, ey + 16 * u)
            ctx.stroke()
            z.yuzey_ciz(ctx, ys, ex, ey - 6 * u, a)
            ad, renk = sk.KESINLIK.get(yap.get("kesinlik"), sk.KESINLIK["kaynak"])
            go.cip(ctx, ex - 60 * u, ey + 10 * u, ad, renk, u, boy=11, a=a)

    def _ust(self, ctx, t, yil, i, hal):
        w, h, u = self.w, self.h, self.u
        go.baslik(ctx, self, t, self.s.get("baslik"), y_oran=0.06 if self.dikey else 0.06)
        ad = self.donem_ad.get(self.donemler[i], "")
        ys = z.yazi(f"{int(yil)}" + (f" · {ad}" if ad else ""), int(28 * u), "kalin", (1, 0.92, 0.65), golge=int(3 * u))
        z.yuzey_ciz(ctx, ys, w / 2, self.dz["ana"][1] + 26 * u, 1)
        ayakta = sum(1 for v in hal.values() if v["var"] >= 0.5)
        nufus = NUFUS.get(self.donemler[i], ("?", 0))[0]
        dd.veri_kartlari(ctx, self, [
            {"deger": nufus, "birim": "", "ad": "nüfus (kaynaklarda aralık)", "guven": "tahmin"},
            {"deger": str(ayakta), "birim": "anıt", "ad": "ayakta (paket verisinden)", "guven": "hesaplanmis"},
            {"deger": "×1", "birim": "ölçek", "ad": "anıt ölçüleri; mahalle dokusu temsilî", "guven": "temsili"}])
        vx, vy, vw, vh = self.dz["veri"]
        go.satirlar(ctx, self, ["Konumlar ve yapım yılları paket verisinden · kıyı ve konut dokusu temsilî · kesik çizgi:"
                                " yıkılmış yapı"], vy + vh + 6 * u if self.dikey else h * 0.93, boy=13)


def kaydet():
    sahneler.TURLER.setdefault("sehir3b", Sehir3B)


kaydet()
