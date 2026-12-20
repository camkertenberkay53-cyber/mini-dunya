"""Faz-81 — anlatım sahne türleri. Her sahne: hazırla (bir kez) + ciz(ctx, t) (t: sahne içi saniye).

Türler:
  harita       — gerçek coğrafya; devlet alanları yayılarak boyanır, şehirler, rotalar (yürüyen simge), oklar,
                 serpiştirme (köy köy), bölüm başlığı, sayaç, kamera kaydırma/yakınlaşma
  kart         — parşömen kart üzerinde sırayla açılan simgeli kalemler (kurum/sistem anlatımı)
  zaman        — zaman çizelgesi: yıllar ve olaylar akarak açılır
  karsilastirma — büyüyen çubuklarla sayı karşılaştırması (ordu büyüklüğü, gelir…)
  gorsel       — tarihî/AI görsel: Ken Burns + toz parçacıkları + renk + vinyet
  alinti       — birincil kaynaktan alıntı: kelime kelime beliren metin
Ortak katmanlar: bölüm başlığı (no + başlık), yıl damgası, kanal imzası. Altyazı kurgu aşamasında eklenir.
"""
from __future__ import annotations

import math
import os
import random

import cairo
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import cografya as cg
from motor.anlatim import harita_ek as ek
from motor.anlatim import harita_fx as fx


class Sahne:
    def __init__(self, spec: dict, w: int, h: int, sure: float):
        self.s, self.w, self.h, self.sure = spec, w, h, max(0.5, float(sure))
        self.dikey = h > w
        self.u = min(w, h) / 1080.0   # ölçek birimi (1080 tabanlı)

    def ciz(self, ctx: cairo.Context, t: float) -> None:
        raise NotImplementedError

    # ------------------------------------------------------------ ortak katmanlar
    def bilgi_hapi(self, ctx, t, metin):
        """Faz-84: yer/tarih etiketi — yüzlerin üstüne düşmesin diye dikeyde en üstte, yatayda altta; koyu yarı saydam
        hap zemin üstünde beyaz, okunur yazı."""
        if not metin:
            return
        u = self.u
        a = z.cikis(z.aralik(t, 0.4, 0.6)) * 0.95
        ys = z.yazi(metin, int(30 * u), "orta", (1, 0.97, 0.92))
        x, y = self.w / 2, self.h * (0.09 if self.dikey else 0.905)
        if self.dikey and self.s.get("baslik"):
            y = self.h * 0.155   # başlık çipinin altına
        ww, hh = ys.get_width() + 36 * u, ys.get_height() + 14 * u
        ctx.save()
        z.yuvarlak_dikdortgen(ctx, x - ww / 2, y - hh / 2, ww, hh, hh / 2)
        ctx.set_source_rgba(0.05, 0.03, 0.02, 0.55 * a)
        ctx.fill()
        ctx.restore()
        z.yuzey_ciz(ctx, ys, x, y, a)

    def kanca_y(self):
        """Kanca vurgu metninin dikey konumu: dikeyde üst bölge (yüzler genelde ortada), yatayda orta-üst."""
        return self.h * (0.22 if self.dikey else 0.30)

    def ust_katman(self, ctx, t):
        u = self.u
        b = self.s.get("baslik")
        if b:
            a = z.cikis(z.aralik(t, 0.15, 0.6))
            x0 = 54 * u - (1 - a) * 60 * u
            y0 = (150 if self.dikey else 60) * u
            no = str(b.get("no") or "").strip() if isinstance(b, dict) else ""
            metin = (b.get("metin") if isinstance(b, dict) else str(b)) or ""
            ys = z.yazi(z.buyuk(metin), int(54 * u), "baslik", (1, 1, 1), kontur=int(3 * u), kontur_renk=(0.12, 0.08, 0.05),
                        golge=int(6 * u), harf_araligi=int(2 * u))
            x = x0
            if no:
                r = 40 * u
                ctx.save()
                ctx.arc(x + r, y0 + r, r, 0, 2 * math.pi)
                ctx.set_source_rgba(1, 1, 1, a)
                ctx.fill()
                ctx.arc(x + r, y0 + r, r * 0.86, 0, 2 * math.pi)
                ctx.set_source_rgba(*z.RENK["vurgu"], a)
                ctx.fill()
                ctx.restore()
                z.yuzey_ciz(ctx, z.yazi(no, int(44 * u), "kalin"), x + r, y0 + r, a)
                x += 2 * r + 18 * u
            z.yuzey_ciz(ctx, ys, x, y0 + 40 * u - ys.get_height() / 2, a, merkez=False)
        yil = self.s.get("yil_damgasi")
        if yil:
            a = z.cikis(z.aralik(t, 0.3, 0.5))
            ys = z.yazi(str(yil), int(46 * u), "baslik", (1, 0.95, 0.85), kontur=int(3 * u), kontur_renk=(0.1, 0.07, 0.04),
                        golge=int(5 * u))
            z.yuzey_ciz(ctx, ys, self.w - 60 * u - ys.get_width() / 2, (240 if self.dikey else 70) * u, a)
        if self.s.get("imzasiz"):
            return
        imza = z.yazi(z.buyuk(z.kanal()["ad"]), int(22 * u), "kalin", (1, 1, 1), harf_araligi=int(4 * u), golge=int(3 * u))
        z.yuzey_ciz(ctx, imza, self.w - imza.get_width() / 2 - 40 * u, self.h - (300 if self.dikey else 40) * u, 0.55)


# ====================================================================== HARİTA

ENKUCUK_KM = 900          # dikey (Shorts) kamera en az genişlik
ENKUCUK_KM_YATAY = 1500   # yatay (uzun): aynı yükseklik için daha geniş alan


def _dogallastir(geo):
    """Faz-111: tarihî sınır verisinde bazı kenarlar cetvelle çizilmiş gibi uzun düz çizgi (dikdörtgen görünüm).
    0,4°'den uzun düz kenarlar sık noktalanır ve uzunluğuyla orantılı, düzgün, deterministik bir dalgayla bükülür
    (uçlar sabit kalır); ayrıntılı kenarlara dokunulmaz. Kıyı kesişimi sonra yapıldığı için deniz kenarı doğru kalır."""
    from shapely.geometry import MultiPolygon, Polygon
    try:
        def bk(halka):
            pts = list(halka.coords)
            out = []
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                L = math.hypot(x1 - x0, y1 - y0)
                if L < 0.4:
                    out.append((x0, y0))
                    continue
                n = max(2, int(L / 0.05))
                nx, ny = -(y1 - y0) / L, (x1 - x0) / L
                gen = min(0.35, L * 0.045)
                for k in range(n):
                    f = k / n
                    x, y = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
                    d = math.sin(math.pi * f) * gen * (math.sin(f * 9.4 + x0) + 0.45 * math.sin(f * 23.0 + y0)
                                                       + 0.2 * math.sin(f * 57.0))
                    out.append((x + nx * d, y + ny * d))
            out.append(pts[-1])
            return out
        parcalar = [p for p in getattr(geo, "geoms", [geo]) if p.geom_type == "Polygon"]
        yeni = [Polygon(bk(p.exterior), [bk(r) for r in p.interiors]).buffer(0) for p in parcalar]
        g = MultiPolygon([q for y in yeni for q in getattr(y, "geoms", [y]) if q.geom_type == "Polygon"])
        return g if not g.is_empty else geo
    except Exception:   # noqa: BLE001
        return geo

ROTA_TURLERI = ("rota", "ticaret", "sefer", "goc", "hareket", "harekat")   # Faz-160


class Harita(Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        from shapely.geometry import box, shape
        s = spec
        k0 = s.get("kamera") or {}
        if isinstance(k0.get("bas"), dict):   # Faz-154: {"bas", "son"} biçimi de kabul edilir (eski senaryolar)
            if isinstance(k0.get("son"), dict) and not s.get("kamera_son"):
                s = dict(s, kamera_son=k0["son"])
            k0 = k0["bas"]
        merkez = k0.get("merkez") or self._merkez_tahmini()
        # Faz-83: tarihî sınır verisi kaba; çok yakın kamerada köşeli görünür → en az ENKUCUK_KM genişlik
        enk = ENKUCUK_KM if self.dikey else ENKUCUK_KM_YATAY
        k1 = s.get("kamera_son") or {}
        # Faz-160 — kadraj motoru: anlatılan yer (vurgulu şehir / işaret / rota sonu) ekranın TAM ortasında açılır.
        hedef = self._hedef()
        rota_mu = bool(s.get("rotalar") or s.get("oklar")) or s.get("harita_turu") in ROTA_TURLERI
        if hedef is not None and not rota_mu:
            merkez = list(hedef)   # tek yer anlatılıyorsa: açılış ve kapanış aynı merkez, kamera yalnız yaklaşır
            k1 = dict(k1, merkez=list(hedef))
        elif hedef is not None:   # rota/ok: açılışta hedef görünür alanın iç %60'ında olmalı
            g0 = max(enk, float(k0.get("genislik_km") or 1600))
            iz0 = cg.Izdusum(tuple(merkez), g0, w, h)
            x, y = iz0.p(*hedef)
            if not (0.2 * w <= x <= 0.8 * w and 0.2 * h <= y <= 0.8 * h):
                nk = [hedef] + self._rota_noktalari()   # rotanın tamamını + hedefi ortalayıp sığdır
                xs, ys = [p_[0] for p_ in nk], [p_[1] for p_ in nk]
                merkez = [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2]
                kk = math.cos(math.radians(merkez[1]))
                gen_km = max((max(xs) - min(xs)) * kk, (max(ys) - min(ys)) * w / h) * 111.32 * 1.35
                k0 = dict(k0, genislik_km=max(g0, gen_km))
        self.k_bas = {"merkez": merkez, "genislik_km": max(enk, float(k0.get("genislik_km") or 1600))}
        # Faz-86: kamera_son verilmemişse odağa (rota sonu / vurgulu şehir / işaret) doğru yumuşak ilerleme + yakınlaşma
        odak = k1.get("merkez") or (list(hedef) if hedef is not None else self._odak(merkez))
        # Faz-160: odak yoksa artık rastgele yöne KAYMAZ (konu kadrajdan kaçıyordu) — yalnız yaklaşma (genişlik ×0,76)
        self.k_son = {"merkez": odak,
                      "genislik_km": max(enk * 0.92,
                                         float(k1.get("genislik_km") or self.k_bas["genislik_km"] * 0.76))}
        # görünen alanların birleşimi (+pay) → veri kırpma
        a = cg.Izdusum(self.k_bas["merkez"], self.k_bas["genislik_km"], w, h).sinir(0.6)
        b = cg.Izdusum(self.k_son["merkez"], self.k_son["genislik_km"], w, h).sinir(0.6)
        kutu = box(min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
        tol = min(self.k_bas["genislik_km"], self.k_son["genislik_km"]) / 111.32 / w * 1.5
        kara_geo = [shape(f["geometry"]).buffer(0).intersection(kutu) for f in cg.ne("ne_50m_land")["features"]]
        self.kara = self._diziler(kara_geo, tol, kutu)
        from shapely.ops import unary_union
        kara_birlesik = unary_union([g for g in kara_geo if not g.is_empty]).buffer(0.02)
        self._ambiyans_kur(kara_birlesik, int(s.get("yil") or 1500))
        self.gol = self._diziler([shape(f["geometry"]).buffer(0).intersection(kutu)
                                  for f in cg.ne("ne_50m_lakes")["features"]], tol, kutu)
        self.nehir = []
        if self.k_bas["genislik_km"] < 4000:
            for f in cg.ne("ne_50m_rivers_lake_centerlines")["features"]:
                g = shape(f["geometry"])
                if g.intersects(kutu):
                    g = g.intersection(kutu).simplify(tol)
                    for p in getattr(g, "geoms", [g]):
                        if hasattr(p, "coords") and len(p.coords) > 1:
                            self.nehir.append(np.asarray(p.coords))
        yil = int(s.get("yil") or 1500)
        self.devletler, self.raporlar = [], []
        for i, d in enumerate(s.get("devletler") or []):
            ad = d["ad"] if isinstance(d, dict) else str(d)
            d = d if isinstance(d, dict) else {"ad": ad}
            geo, kaynak_ad, _p, kullanilan = cg.devlet_bul(ad, int(d.get("yil") or yil))
            renk = z.hex_renk(d["renk"]) if d.get("renk") else z.ADLI_RENK.get(cg.sade(ad), z.DEVLET_RENKLERI[i % 8])
            geo = _dogallastir(geo)   # Faz-111: kaba (dikdörtgen gibi) tarihî sınır el çizimi gibi organikleşir
            gk = geo.intersection(kutu).intersection(kara_birlesik)   # Faz-83: sınırlar kıyıyı izlesin (denize taşmaz)
            merk = d.get("yayilma_merkezi")
            if merk:
                merk = cg.sehir_konumu(merk) if isinstance(merk, str) else tuple(merk)
            else:
                rp = gk.representative_point() if not gk.is_empty else geo.representative_point()
                merk = (rp.x, rp.y)
            etiket_nokta = gk.representative_point() if not gk.is_empty else None
            etiket = d.get("etiket") or ad
            if not d.get("etiket") and z.dil() == "en" and cg.sade(ad) in cg.DEVLET_ADLARI and kaynak_ad:
                etiket = kaynak_ad   # Faz-89: İngilizce kanalda Türkçe devlet adı ("Rusya") yerine kaynak adı
            self.devletler.append({"ad": ad, "etiket": etiket, "renk": renk, "diziler": self._diziler([gk], tol, kutu),
                                   "merkez": merk, "rakip": bool(d.get("rakip")), "geo": geo,
                                   "etiket_konum": (etiket_nokta.x, etiket_nokta.y) if etiket_nokta else None})
            self.raporlar.append({"devlet": ad, "kaynak": kaynak_ad, "sinir_yili": kullanilan})
        self.sehirler = []
        for c in s.get("sehirler") or []:
            c = c if isinstance(c, dict) else {"ad": c}
            self.sehirler.append({"ad": c["ad"], "konum": cg.sehir_konumu(c["ad"], c.get("konum")), "vurgu": c.get("vurgu")})
            if c.get("konum"):   # Faz-84: konumu verilen şehir aynı sahnenin rotalarında adıyla da kullanılabilsin
                cg.SEHIRLER.setdefault(cg.sade(c["ad"]), tuple(self.sehirler[-1]["konum"]))
        self.rotalar = []
        for r in s.get("rotalar") or []:
            yol = [cg.sehir_konumu(p) if isinstance(p, str) else tuple(p) for p in r.get("yol") or []]
            if len(yol) >= 2:
                renk = z.hex_renk(r["renk"]) if r.get("renk") else (0.98, 0.94, 0.86)
                self.rotalar.append({"yol": yol, "ikon": r.get("ikon") or "kervan", "renk": renk, "etiket": r.get("etiket"),
                                     "tur": r.get("tur") or "rota"})
        self.isaretler = []
        for m in s.get("isaretler") or []:
            yer = m.get("konum") or m.get("yer")
            pos = cg.sehir_konumu(yer) if isinstance(yer, str) else tuple(yer)
            self.isaretler.append({"ikon": m.get("ikon") or "bayrak", "konum": pos, "etiket": m.get("etiket"),
                                   "renk": z.hex_renk(m["renk"]) if m.get("renk") else z.RENK["vurgu"]})
        # Faz-81b: haritada yuvarlak dönem resmi madalyonları (yere iğneli; dosyası olmayan atlanır, uretim raporlar)
        self.madalyonlar = []
        for m in s.get("madalyonlar") or []:
            if not m.get("dosya") or not os.path.exists(m["dosya"]):
                continue
            yer = m.get("konum") or m.get("yer")
            pos = cg.sehir_konumu(yer) if isinstance(yer, str) else tuple(yer)
            self.madalyonlar.append({"konum": pos, "etiket": m.get("etiket"),
                                     "yuzey": _yuvarlak_resim(m["dosya"], int((400 if self.dikey else 300) * self.u)),
                                     "renk": z.hex_renk(m["renk"]) if m.get("renk") else z.RENK["vurgu"]})
        self.serpistir = None
        sp = s.get("serpistir")
        if sp and sp.get("devlet"):
            hedef = next((d for d in self.devletler if cg.sade(d["ad"]) == cg.sade(sp["devlet"])), None)
            geo = hedef["geo"].intersection(kutu) if hedef else None
            if geo is not None and not geo.is_empty:
                rng = random.Random(len(sp["devlet"]) * 7919)
                minx, miny, maxx, maxy = geo.bounds
                from shapely.geometry import Point
                pts, deneme = [], 0
                while len(pts) < int(sp.get("adet", 60)) and deneme < 6000:
                    deneme += 1
                    p = (rng.uniform(minx, maxx), rng.uniform(miny, maxy))
                    if geo.contains(Point(p)):
                        pts.append(p)
                self.serpistir = {"noktalar": pts, "ikon": sp.get("ikon"), "renk": (1, 0.97, 0.9)}
        self.sayac = s.get("sayac")
        self.deniz_adlari = []
        if self.k_bas["genislik_km"] > 600:
            for f in cg.ne("ne_50m_geography_marine_polys")["features"]:
                p = f["properties"]
                if p.get("scalerank", 9) <= 3 and p.get("label") and shape(f["geometry"]).intersects(kutu):
                    rp = shape(f["geometry"]).representative_point()
                    if kutu.contains(rp):
                        ad_ = DENIZ_TR.get(p["label"], None)
                        if ad_ and z.dil() == "en":   # Faz-89: İngilizce kanal — kaynaktaki İngilizce ad
                            ad_ = p["label"]
                        self.deniz_adlari.append((ad_, (rp.x, rp.y)))
        self._faz87_kur(s, kutu, kara_birlesik, tol)
        self.doku = z.kagit_dokusu(w, h)
        self.vinyet = z.vinyet(w, h, 0.5)

    def _faz87_kur(self, s, kutu, kara, tol):
        """Faz-87: küre açılışı, 3B eğim, sınır büyümesi, savaş, kuşatma, alan, efekt sesleri, etiket düzeni."""
        self._kutu, self._kara_geo, self._tol = kutu, kara, tol
        self._kutular, self._ofset, self.denetim = [], {}, {"cakisma": [], "gizlenen": [], "yazi_binme": 0}
        self._yazi_kutulari = []
        self.egim = bool(s.get("egim"))
        self.kanca_yazi = str(s.get("kanca_yazi") or "").strip()   # Faz-89: yalnız-harita videolarında açılış kancası
        self.kure = ek.KURE_SN if s.get("kure_acilis") else 0.0
        self.kure_off = self.kure * 0.75
        self.sure = max(1.0, self.sure - self.kure_off)   # harita animasyonları küreden sonra başlar
        self.alan_goster = bool(s.get("alan_goster"))
        if self.alan_goster:
            for d in self.devletler:
                d["alan"] = ek.alan_km2(d["geo"])
        # Faz-88: anlatımla uyum — sahnedeki cümlelerin başlangıç anları (harita zamanı; küre payı düşülmüş)
        self.anlar = [round(min(max(a - self.kure_off, 0.0), self.sure - 0.8), 2) for a in (s.get("_cumle_anlari") or [])]
        bul = lambda ad: next((d for d in self.devletler if cg.sade(d["ad"]) == cg.sade(str(ad))), None)  # noqa: E731
        # sınır büyümesi
        self.buyume = None
        by = s.get("buyume") or {}
        if by.get("devlet") and by.get("yillar"):
            adimlar = []
            for yy in sorted({int(v) for v in by["yillar"]})[:6]:
                try:
                    geo, _ka, _p, ky = cg.devlet_bul(by["devlet"], yy)
                except cg.CografyaHatasi:   # o yılın verisinde yoksa adım atlanır (sınır uydurulmaz)
                    continue
                gk = geo.intersection(kutu).intersection(kara)
                if not gk.is_empty:
                    adimlar.append({"yil": yy, "geo": gk, "kaynak_yil": ky})
            if len(adimlar) >= 2:
                n = len(adimlar)
                T0, T1 = 0.12 * self.sure, 0.85 * self.sure
                baslar = [T0 + (k - 1) * (T1 - T0) / (n - 1) for k in range(1, n)]
                if len(self.anlar) >= n:   # Faz-88: her yeni sınır, anlatımda yeni cümlenin başladığı anda açılır
                    baslar = [max(0.4, b) for b in self.anlar[1:n]]
                araliklar = [b - a for a, b in zip(baslar, baslar[1:] + [self.sure])]
                acilis = [max(0.6, min(1.4, g * 0.8)) for g in araliklar]
                ad = by["devlet"]
                merk = by.get("yayilma_merkezi")
                merk = (cg.sehir_konumu(merk) if isinstance(merk, str) else tuple(merk)) if merk else \
                    (lambda q: (q.x, q.y))(adimlar[0]["geo"].representative_point())
                d = bul(ad)
                self.buyume = {"ad": by.get("etiket") or ad, "merkez": merk, "adimlar": adimlar,
                               "baslar": baslar, "acilis": acilis,
                               "renk": d["renk"] if d else z.ADLI_RENK.get(cg.sade(ad), z.DEVLET_RENKLERI[0])}
                self.raporlar.append({"buyume": ad, "sinir_yillari": [a["kaynak_yil"] for a in adimlar]})
        # savaş
        self.savas = None
        sv = s.get("savas") or {}
        if sv.get("yer"):
            yer = cg.sehir_konumu(sv["yer"], sv.get("konum")) if isinstance(sv["yer"], str) else tuple(sv["yer"])
            taraflar = [str(a) for a in (sv.get("taraflar") or [])][:2]
            while len(taraflar) < 2:
                taraflar.append(f"taraf {len(taraflar) + 1}")
            varsayilan = ((0.70, 0.16, 0.15), (0.15, 0.42, 0.58))
            geos, renkler = [], []
            for i, ad in enumerate(taraflar):
                d = bul(ad)
                geos.append(d["geo"] if d else None)
                renkler.append(d["renk"] if d else z.ADLI_RENK.get(cg.sade(ad), varsayilan[i]))
            if renkler[0] == renkler[1]:
                renkler[1] = varsayilan[1] if renkler[0] != varsayilan[1] else varsayilan[0]
            kaz = cg.sade(str(sv.get("kazanan") or ""))
            self.savas = {"konum": yer, "etiket": sv.get("etiket"),
                          "taraflar": [{"renk": r, "yon": a} for r, a in zip(renkler, ek.taraf_yonleri(yer, geos))],
                          "kazanan": next((i for i, a in enumerate(taraflar) if kaz and cg.sade(a) == kaz), None),
                          "tc": min(self.sure * 0.55, max(1.6, self.sure * 0.40))}
            if len(self.anlar) >= 2:   # çarpışma ikinci cümleyle
                self.savas["tc"] = min(self.sure * 0.8, max(1.6, self.anlar[1]))
            # Faz-89: cephe çöküşü (kaybeden geri çekilir) 3. cümleyle
            self.savas["cokus"] = (min(self.sure * 0.9, self.anlar[2]) if len(self.anlar) >= 3
                                   else self.savas["tc"] + 0.8)
        # kuşatma
        self.kusatma = None
        ks = s.get("kusatma") or {}
        if ks.get("yer"):
            yer = cg.sehir_konumu(ks["yer"], ks.get("konum")) if isinstance(ks["yer"], str) else tuple(ks["yer"])
            ad = str(ks.get("kusatan") or "")
            d = bul(ad) if ad else None
            rng = random.Random(len(str(ks["yer"])) * 31)
            self.kusatma = {"konum": yer, "etiket": ks.get("etiket"),
                            "renk": d["renk"] if d else z.ADLI_RENK.get(cg.sade(ad), z.DEVLET_RENKLERI[0]),
                            "dustu": cg.sade(str(ks.get("sonuc") or "")) in ("dustu", "fethedildi", "alindi"),
                            "atislar": sorted((rng.uniform(self.sure * 0.32, self.sure * 0.86), rng.uniform(0, 2 * math.pi))
                                              for _ in range(8))}
            if len(self.anlar) >= 2:   # toplar ikinci cümleden itibaren gürler
                bas_ = max(self.anlar[1], 1.0)
                self.kusatma["atislar"] = sorted((bas_ + (self.sure * 0.9 - bas_) * k / 8 + rng.uniform(0, 0.3),
                                                  rng.uniform(0, 2 * math.pi)) for k in range(8))
        # Faz-89: rota zamanları cümlelere bağlı + kamera ordunun/kervanın başını takip eder
        self.rota_zaman = []
        for i, r in enumerate(self.rotalar):
            bas = min(0.8 + i * 0.6, self.sure * 0.4)
            sure_ = max(1.5, self.sure * 0.55)
            if i == 0 and len(self.anlar) >= 2:   # ilk rota 2. cümleyle başlar, sahne sonuna yakın biter
                bas = max(0.5, self.anlar[1] - 0.3)
                sure_ = max(1.5, self.sure * 0.88 - bas)
            self.rota_zaman.append((bas, sure_))
        self.takip = None
        if self.rotalar and s.get("kamera_takip", True) and not self.savas and not self.kusatma and not self.buyume:
            yol = self.rotalar[0]["yol"]
            boy_km = sum(math.hypot((b[0] - a[0]) * 111.32 * math.cos(math.radians((a[1] + b[1]) / 2)),
                                    (b[1] - a[1]) * 110.57) for a, b in zip(yol, yol[1:]))
            if boy_km > self.k_bas["genislik_km"] * 0.35:   # rota ekranda yeterince uzunsa takip anlamlı
                self.takip = {"yol": yol, "genislik": max(self.k_son["genislik_km"], self.k_bas["genislik_km"] * 0.72)}
        # efekt sesleri (sahne başına göre sn)
        o = self.kure_off
        self.sesler = [(0.0, "kure" if self.kure else "harita")]
        if self.savas:
            self.sesler += [(o + max(0.0, self.savas["tc"] - 1.2), "davul"), (o + self.savas["tc"], "carpisma")]
        if self.kusatma:
            self.sesler += [(o + an, "top") for an, _ in self.kusatma["atislar"][:5]]
        if self.buyume:
            self.sesler += [(o + b, "davul") for b in self.buyume["baslar"]]

    def _ambiyans_kur(self, kara, yil):
        """Faz-86: harita boş/durgun kalmasın — denizde yavaşça ilerleyen 1-2 gemi + ekranda süzülen bulut gölgeleri."""
        import random
        from PIL import Image, ImageDraw, ImageFilter
        from shapely.geometry import LineString, Point
        rng = random.Random(hash((round(self.k_bas["merkez"][0], 2), round(self.k_bas["merkez"][1], 2))) & 0xFFFF)
        w, h, u = self.w, self.h, self.u
        iz = cg.Izdusum(self.k_bas["merkez"], self.k_bas["genislik_km"], w, h)
        b = iz.sinir(-0.12)   # ekranın iç kısmı
        self.gemiler = []
        km = self.k_bas["genislik_km"]
        adim = km / 111.32 * 0.035   # sahne boyunca ~%3,5 ekran genişliği yol
        for _ in range(60):
            if len(self.gemiler) >= 2:
                break
            lon, lat = rng.uniform(b[0], b[2]), rng.uniform(b[1], b[3])
            yon = rng.choice([-1, 1])
            son = (lon + yon * adim, lat + rng.uniform(-0.3, 0.3) * adim)
            yol = LineString([(lon, lat), son])
            if kara.distance(Point(lon, lat)) < km / 111.32 * 0.03 or yol.intersects(kara):
                continue
            if any(abs(lon - g["bas"][0]) < (b[2] - b[0]) * 0.25 for g in self.gemiler):
                continue
            self.gemiler.append({"bas": (lon, lat), "son": son, "yon": yon})
        ikon = "galleon" if yil >= 1400 else "trireme"
        self.gemi_yuzey = {yon: z.ikon(ikon, int(54 * u), (0.97, 0.93, 0.84)) for yon in (-1, 1)}
        self.bulutlar = []
        for i in range(3):
            bw, bh = int(w * rng.uniform(0.5, 0.8)), int(h * rng.uniform(0.12, 0.2))
            img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            for _ in range(5):   # elipsler iç bölgede; bulanıklık kenara ulaşmadan söner (düz kenar çizgisi olmaz)
                ex, ey = rng.uniform(0.25, 0.45) * bw, rng.uniform(0.32, 0.42) * bh
                d.ellipse([ex, ey, ex + bw * rng.uniform(0.15, 0.25), ey + bh * rng.uniform(0.15, 0.25)], fill=(20, 14, 8, 60))
            img = img.filter(ImageFilter.GaussianBlur(min(bw, bh) * 0.09))
            self.bulutlar.append({"y": z.pil_yuzey(img), "x0": rng.uniform(-0.4, 0.7) * w, "y0": rng.uniform(0.05, 0.8) * h,
                                  "hiz": rng.uniform(0.012, 0.025) * w})

    def _ambiyans_ciz(self, ctx, t, iz):
        u = self.u
        oran = z.kis(t / self.sure)
        for g in self.gemiler:
            lon = g["bas"][0] + (g["son"][0] - g["bas"][0]) * oran
            lat = g["bas"][1] + (g["son"][1] - g["bas"][1]) * oran
            x, y = iz.p(lon, lat)
            y += math.sin(t * 2.2 + lon) * 2.5 * u   # hafif dalga sallantısı
            ctx.save()   # iz (dümen suyu)
            ctx.set_source_rgba(1, 1, 1, 0.25)
            ctx.set_line_width(2 * u)
            ctx.move_to(x - g["yon"] * 22 * u, y + 14 * u)
            ctx.line_to(x - g["yon"] * 70 * u, y + 16 * u)
            ctx.stroke()
            ctx.restore()
            srf = self.gemi_yuzey[g["yon"]]
            ctx.save()
            ctx.translate(x, y)
            if g["yon"] < 0:
                ctx.scale(-1, 1)
            z.yuzey_ciz(ctx, srf, 0, 0, 0.88 * z.kis(t / 0.8))
            ctx.restore()
        for b in self.bulutlar:   # bulut gölgeleri (soldan sağa süzülür)
            x = b["x0"] + b["hiz"] * t
            z.yuzey_ciz(ctx, b["y"], x, b["y0"], 0.5, merkez=False)

    def _pusula(self, ctx, t):
        """Faz-86c: köşede eski harita pusula gülü — hafifçe salınır (ibre canlı)."""
        u = self.u
        r = 64 * u
        cx, cy = (110 * u, self.h * 0.68) if self.dikey else (115 * u, self.h - 125 * u)
        a = z.cikis(z.aralik(t, 0.2, 0.8)) * 0.75
        if a <= 0:
            return
        ctx.save()
        ctx.translate(cx, cy)
        ctx.arc(0, 0, r, 0, 2 * math.pi)
        ctx.set_source_rgba(0.96, 0.92, 0.82, 0.55 * a)
        ctx.fill_preserve()
        ctx.set_source_rgba(0.35, 0.25, 0.14, 0.8 * a)
        ctx.set_line_width(2.2 * u)
        ctx.stroke()
        ctx.arc(0, 0, r * 0.82, 0, 2 * math.pi)
        ctx.set_line_width(1 * u)
        ctx.stroke()
        ctx.rotate(math.radians(4 * math.sin(t * 0.9)))
        for k in range(8):   # 8 kollu yıldız: ana yönler uzun/koyu, ara yönler kısa/açık
            ctx.save()
            ctx.rotate(k * math.pi / 4)
            uz = r * (0.78 if k % 2 == 0 else 0.45)
            for yan, renk in ((1, (0.62, 0.15, 0.13) if k == 0 else (0.35, 0.25, 0.14)), (-1, (0.95, 0.9, 0.8))):
                ctx.move_to(0, 0)
                ctx.line_to(0, -uz)
                ctx.line_to(yan * uz * 0.16, -uz * 0.25)
                ctx.close_path()
                ctx.set_source_rgba(*renk, 0.9 * a)
                ctx.fill()
            ctx.restore()
        ctx.restore()
        ys = z.yazi("N" if z.dil() == "en" else "K", int(26 * u), "baslik", (0.35, 0.25, 0.14))
        z.yuzey_ciz(ctx, ys, cx, cy - r - 16 * u, a)

    def _odak(self, merkez):
        """Kameranın süzüleceği nokta: merkezden odağa doğru %35 (odak ekran dışına kaçmaz)."""
        s, hedef = self.s, None
        for r in reversed(s.get("rotalar") or []):
            try:
                son = (r.get("yol") or [])[-1]
                hedef = cg.sehir_konumu(son) if isinstance(son, str) else tuple(son)
                break
            except (cg.CografyaHatasi, IndexError, TypeError):
                continue
        if hedef is None:
            for c in sorted(s.get("sehirler") or [], key=lambda c: not (isinstance(c, dict) and c.get("vurgu"))):
                try:
                    ad = c["ad"] if isinstance(c, dict) else c
                    hedef = cg.sehir_konumu(ad, c.get("konum") if isinstance(c, dict) else None)
                    break
                except (cg.CografyaHatasi, KeyError, TypeError):
                    continue
        if hedef is None:
            return list(merkez)
        return [merkez[0] + (hedef[0] - merkez[0]) * 0.35, merkez[1] + (hedef[1] - merkez[1]) * 0.35]

    def _hedef(self):
        """Faz-160: sahnenin anlattığı tek nokta — vurgulu şehir > işaret yeri > rota sonu > ilk şehir."""
        s = self.s
        adaylar = sorted([c for c in s.get("sehirler") or [] if isinstance(c, dict)], key=lambda c: not c.get("vurgu"))
        konumlar = {}
        for c in s.get("sehirler") or []:
            if isinstance(c, dict) and c.get("konum"):
                konumlar[str(c.get("ad"))] = c["konum"]
        for c in adaylar:
            if c.get("vurgu"):
                try:
                    return tuple(cg.sehir_konumu(c["ad"], c.get("konum")))
                except (cg.CografyaHatasi, KeyError, TypeError):
                    pass
        for m in s.get("isaretler") or []:
            if not isinstance(m, dict):
                continue
            try:
                if m.get("konum"):
                    return tuple(m["konum"])
                yer = str(m.get("yer") or "")
                return tuple(cg.sehir_konumu(yer, konumlar.get(yer)))
            except (cg.CografyaHatasi, TypeError, ValueError):
                continue
        for r in reversed(s.get("rotalar") or []):
            try:
                son = (r.get("yol") or [])[-1]
                return tuple(cg.sehir_konumu(son, konumlar.get(son)) if isinstance(son, str) else son)
            except (cg.CografyaHatasi, IndexError, TypeError, ValueError):
                continue
        for c in adaylar:
            try:
                return tuple(cg.sehir_konumu(c["ad"], c.get("konum")))
            except (cg.CografyaHatasi, KeyError, TypeError):
                continue
        return None

    def _rota_noktalari(self):
        konumlar = {str(c.get("ad")): c.get("konum") for c in self.s.get("sehirler") or [] if isinstance(c, dict)}
        out = []
        for r in (self.s.get("rotalar") or []) + (self.s.get("oklar") or []):
            for p_ in (r.get("yol") or []) if isinstance(r, dict) else []:
                try:
                    out.append(tuple(cg.sehir_konumu(p_, konumlar.get(p_)) if isinstance(p_, str) else p_)[:2])
                except (cg.CografyaHatasi, TypeError, ValueError):
                    continue
        return out

    def _merkez_tahmini(self):
        for c in (self.s.get("sehirler") or []):
            try:
                return list(cg.sehir_konumu(c["ad"] if isinstance(c, dict) else c, (c or {}).get("konum") if isinstance(c, dict) else None))
            except cg.CografyaHatasi:
                pass
        return [32.0, 38.5]

    @staticmethod
    def _diziler(geos, tol, kutu):
        out = []
        for g in geos:
            if g is None or g.is_empty:
                continue
            g = g.simplify(tol, preserve_topology=False)
            for p in getattr(g, "geoms", [g]):
                if p.geom_type != "Polygon" or p.is_empty or p.area < tol * tol * 4:
                    continue
                out.append([np.asarray(p.exterior.coords)] + [np.asarray(r.coords) for r in p.interiors])
        return out

    @staticmethod
    def _yol(ctx, iz, halkalar):
        for halka in halkalar:
            x = iz.w / 2 + (halka[:, 0] - iz.lon0) * iz.k * iz.olcek
            y = iz.h / 2 - (halka[:, 1] - iz.lat0) * iz.olcek
            ctx.move_to(x[0], y[0])
            for i in range(1, len(x)):
                ctx.line_to(x[i], y[i])
            ctx.close_path()

    # ------------------------------------------------------------ statik katmanlar (bir kez, büyük tuvale)
    TUVAL_EN_COK = 5200

    def _tuval_kur(self):
        """Kameranın göreceği tüm alanı EN YAKIN kameranın ölçeğinde tek büyük bitmap'e çizer; her kare yalnız bu
        bitmap'in ölçeklenip kaydırılmış hâlidir (kare başına vektör çizimi yok → hızlı)."""
        w, h = self.w, self.h
        k = math.cos(math.radians((self.k_bas["merkez"][1] + self.k_son["merkez"][1]) / 2))
        self.k = k
        ez = ek.EGIM_Z * 1.06 if self.egim else 1.0   # Faz-87: eğimde zemin daha geniş açıyla çizilir
        a = cg.Izdusum(self.k_bas["merkez"], self.k_bas["genislik_km"] * ez, w, h, k)
        b = cg.Izdusum(self.k_son["merkez"], self.k_son["genislik_km"] * ez, w, h, k)
        olcek = max(a.olcek, b.olcek) * ez
        if self.takip:   # Faz-89: takip kamerası daha yakına girer → zemin de o çözünürlükte
            olcek = max(olcek, cg.Izdusum(self.k_bas["merkez"], self.takip["genislik"], w, h, k).olcek)
        lon_min = min(a.sinir(0.08)[0], b.sinir(0.08)[0])
        lon_max = max(a.sinir(0.08)[2], b.sinir(0.08)[2])
        lat_min = min(a.sinir(0.08)[1], b.sinir(0.08)[1])
        lat_max = max(a.sinir(0.08)[3], b.sinir(0.08)[3])
        Wc = (lon_max - lon_min) * k * olcek
        Hc = (lat_max - lat_min) * olcek
        sinir = self.TUVAL_EN_COK / max(Wc, Hc)
        if sinir < 1:
            olcek *= sinir
            Wc, Hc = Wc * sinir, Hc * sinir
        self.Wc, self.Hc = int(Wc) + 2, int(Hc) + 2
        self.tz = cg.Izdusum(((lon_min + lon_max) / 2, (lat_min + lat_max) / 2), 1.0, self.Wc, self.Hc, k)
        self.tz.olcek = olcek
        self.uc = self.u * olcek / min(a.olcek, b.olcek)   # tuvaldeki çizgi kalınlığı birimi (ekranda ~u)
        u = self.uc
        taban = cairo.ImageSurface(cairo.FORMAT_RGB24, self.Wc, self.Hc)
        c = cairo.Context(taban)
        g = cairo.LinearGradient(0, 0, 0, self.Hc)
        g.add_color_stop_rgb(0, *z.RENK["deniz_ust"])
        g.add_color_stop_rgb(1, *z.RENK["deniz_alt"])
        c.set_source(g)
        c.paint()
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        # Faz-87: eski harita kıyı dalga çizgileri
        ek.kiyi_cizgileri(c, lambda cc, hh: self._yol(cc, self.tz, hh), self.kara, g, u)
        for halkalar in self.kara:
            self._yol(c, self.tz, halkalar)
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.set_source_rgb(*z.RENK["kara"])
        c.fill_preserve()
        c.set_source_rgba(*z.RENK["kiyi"], 0.85)
        c.set_line_width(1.6 * u)
        c.stroke()
        for halkalar in self.gol:
            self._yol(c, self.tz, halkalar)
        c.set_source_rgb(*z.RENK["deniz_ust"])
        c.fill()
        c.set_source_rgba(*z.RENK["nehir"], 0.75)
        c.set_line_width(1.6 * u)
        for n in self.nehir:
            x = self.tz.w / 2 + (n[:, 0] - self.tz.lon0) * k * olcek
            y = self.tz.h / 2 - (n[:, 1] - self.tz.lat0) * olcek
            c.move_to(x[0], y[0])
            for i in range(1, len(x)):
                c.line_to(x[i], y[i])
            c.stroke()
        # Faz-86: eski harita havası — her 5°'de çok silik boylam/enlem çizgileri
        c.set_source_rgba(0.35, 0.28, 0.18, 0.10)
        c.set_line_width(1.2 * u)
        c.set_dash([10 * u, 8 * u])
        lo0, la0 = self.tz.lon0, self.tz.lat0
        yarim_lon = self.Wc / 2 / (k * olcek)
        yarim_lat = self.Hc / 2 / olcek
        for lo in range(int((lo0 - yarim_lon) // 5 * 5), int(lo0 + yarim_lon) + 5, 5):
            x = self.tz.w / 2 + (lo - lo0) * k * olcek
            c.move_to(x, 0)
            c.line_to(x, self.Hc)
        for la in range(int((la0 - yarim_lat) // 5 * 5), int(la0 + yarim_lat) + 5, 5):
            y = self.tz.h / 2 - (la - la0) * olcek
            c.move_to(0, y)
            c.line_to(self.Wc, y)
        c.stroke()
        c.set_dash([])
        for ad, (lo, la) in self.deniz_adlari:
            x, y = self.tz.p(lo, la)
            if ad and 0.1 * self.Wc < x < 0.9 * self.Wc and 0.1 * self.Hc < y < 0.9 * self.Hc:
                ys = z.yazi(z.buyuk(ad), int(26 * u), "italik", (0.80, 0.90, 0.92), harf_araligi=int(5 * u))
                z.yuzey_ciz(c, ys, x, y, 0.55)
        self.taban = taban
        # Faz-87: arazi (dağ/çöl) katmanı + devlet renklerinin üstünde akan nehirler (tuval koordinatında)
        self.arazi_k = None
        if self.k_bas["genislik_km"] < 7000:
            self.arazi_k = ek.arazi_katmani(self.Wc, self.Hc, self.tz, u, ek.arazi(self._kutu, self._kara_geo))
        self.nehir_t = []
        for n in self.nehir:
            x = self.tz.w / 2 + (n[:, 0] - self.tz.lon0) * k * olcek
            y = self.tz.h / 2 - (n[:, 1] - self.tz.lat0) * olcek
            if np.hypot(np.diff(x), np.diff(y)).sum() > 90 * u:
                self.nehir_t.append(list(zip(x.tolist(), y.tolist())))
        if self.buyume:   # sınır büyümesi: her yıl bir katman + kazanılan topraklar için parıltı katmanı
            onceki = None
            for adim in self.buyume["adimlar"]:
                adim["katman"] = self._devlet_katmani(self._diziler([adim["geo"]], self._tol, self._kutu),
                                                      self.buyume["renk"], False)
                adim["yeni"] = None
                if onceki is not None:
                    fark = adim["geo"].difference(onceki)
                    if not fark.is_empty:
                        ys = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.Wc, self.Hc)
                        cc = cairo.Context(ys)
                        cc.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
                        for halkalar in self._diziler([fark], self._tol, self._kutu):
                            self._yol(cc, self.tz, halkalar)
                        cc.set_source_rgba(1, 0.86, 0.45, 0.55)
                        cc.fill_preserve()
                        cc.set_source_rgba(1, 0.92, 0.6, 0.95)
                        cc.set_line_width(5 * u)
                        cc.stroke()
                        adim["yeni"] = ys
                onceki = adim["geo"]
        # devlet katmanları (her biri ayrı; yayılma animasyonu ekranda daire kırpmasıyla)
        for d in self.devletler:
            d["katman"] = self._devlet_katmani(d["diziler"], d["renk"], d["rakip"])

    def _devlet_katmani(self, diziler, renk, rakip):
        u = self.uc
        ks = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.Wc, self.Hc)
        c = cairo.Context(ks)
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        for halkalar in diziler:
            self._yol(c, self.tz, halkalar)
        if rakip:
            c.set_source_rgba(*renk, 0.40)
            c.fill_preserve()
            c.save()
            c.clip_preserve()
            c.set_source_rgba(*renk, 0.72)
            c.set_line_width(6 * u)
            adim = int(22 * u) or 1
            for kk in range(-self.Hc, self.Wc + self.Hc, adim):
                c.move_to(kk, 0)
                c.line_to(kk + self.Hc, self.Hc)
            c.stroke()
            c.restore()
        else:
            c.set_source_rgba(*renk, 0.86)   # Faz-86b: daha belirgin (Faz-83'te 0,74)
            c.fill_preserve()
            c.save()   # Faz-86: sınır boyunca iç gölge (derinlik)
            c.clip_preserve()
            for gen, al in ((26, 0.10), (14, 0.14), (6, 0.18)):
                c.set_source_rgba(*z.koyu(renk, 0.35), al)
                c.set_line_width(gen * u)
                c.stroke_preserve()
            c.restore()
        c.set_source_rgba(*z.koyu(renk, 0.50), 0.95)   # Faz-86b: kalın koyu sınır + ince açık iç çizgi
        c.set_line_width(4.5 * u)
        c.stroke_preserve()
        c.set_source_rgba(1, 0.97, 0.9, 0.35)
        c.set_line_width(1.4 * u)
        c.stroke()
        return ks

    def _tuvale_don(self, ctx, iz):
        """ctx'i tuval koordinatlarından ekrana dönüştürür (çağıran save/restore yapar)."""
        a = iz.olcek / self.tz.olcek
        ctx.translate(self.w / 2 - (iz.lon0 - self.tz.lon0) * self.k * iz.olcek,
                      self.h / 2 + (iz.lat0 - self.tz.lat0) * iz.olcek)
        ctx.scale(a, a)
        ctx.translate(-self.Wc / 2, -self.Hc / 2)

    def _gorunur_etiket_noktasi(self, d):
        from shapely.geometry import box
        iz = cg.Izdusum(self.k_bas["merkez"], self.k_bas["genislik_km"], self.w, self.h, self.k)
        b = iz.sinir(-0.25)   # ekranın iç kısmı (kenarlardan pay)
        g = d["geo"].intersection(box(*b))
        if g.is_empty:
            return None
        p = g.representative_point()
        return (p.x, p.y)

    def _aday_noktalar(self, geo):
        """Devlet adı için görünen topraktaki aday noktalar (savaş alanı vb. doluysa başka yere konur)."""
        from shapely.geometry import Point, box
        from shapely.prepared import prep
        iz = cg.Izdusum(self.k_bas["merkez"], self.k_bas["genislik_km"], self.w, self.h, self.k)
        b = iz.sinir(-0.2)
        g = geo.intersection(box(*b))
        if g.is_empty:
            return []
        pg = prep(g)
        out = []
        for i in range(9):
            for j in range(9):
                q = (b[0] + (b[2] - b[0]) * (i + 0.5) / 9, b[1] + (b[3] - b[1]) * (j + 0.5) / 9)
                if pg.contains(Point(q)):
                    out.append(q)
        return out

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        if not hasattr(self, "taban"):
            self._tuval_kur()
            for d in self.devletler:
                d["etiket_konum"] = self._gorunur_etiket_noktasi(d)
                d["adaylar"] = self._aday_noktalar(d["geo"])
            if self.egim:
                self._egim = ek.Egim(w, h)
                self._egim_yuzey = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
            if self.kure:
                self._kure_dev = [(ek.kure_halkalari(d["geo"]), d["renk"]) for d in self.devletler[:3]]
        self._kutular, self._yazi_kutulari = [], []
        tt = max(0.0, t - self.kure_off)   # Faz-87: küre açılışından sonra harita zamanı
        iz = self._kamera(tt)
        if self.egim:   # Faz-87: masaya yatırılmış harita — zemin ayrı yüzeye, sonra perspektifle ekrana
            izg = cg.Izdusum((iz.lon0, iz.lat0), 1.0, w, h, self.k)
            izg.olcek = iz.olcek / ek.EGIM_Z
            c2 = cairo.Context(self._egim_yuzey)
            c2.set_operator(cairo.OPERATOR_CLEAR)
            c2.paint()
            c2.set_operator(cairo.OPERATOR_OVER)
            self._zemin(c2, tt, izg)
            self._egim.bas(ctx, self._egim_yuzey)
            goster = ek.EgikIz(izg, self._egim)
        else:
            self._zemin(ctx, tt, iz)
            goster = iz
        u_ = self.u
        if self.savas:   # savaş/kuşatma alanı yazılardan boş kalsın
            x, y = goster.p(*self.savas["konum"])
            self._kutu_ekle(x, y, 600 * u_, 470 * u_)
        if self.kusatma:
            x, y = goster.p(*self.kusatma["konum"])
            self._kutu_ekle(x, y, 300 * u_, 300 * u_)
        kart_y = self._kart_alani(tt, goster)   # Faz-113: bilgi kartı/büyük yazı alanı yazılardan önce ayrılır
        self._engeller(tt, goster)   # Faz-90: işaretler, şehir noktaları, sayaç, altyazı, kanca yazısı yazılardan korunur
        self._devlet_etiketleri(ctx, tt, goster)
        ctx.set_source_surface(self.doku, 0, 0)
        ctx.paint_with_alpha(0.10)
        self._ambiyans_ciz(ctx, tt, goster)
        fx.isik_supurme(ctx, w, h, u, tt, periyot=4.2, alfa=0.20)   # Faz-90/95: harita hiç durmaz — periyodik ışık yansıması
        fx.zerreler(ctx, w, h, u, tt, (1.0, 0.85, 0.6), adet=18, alfa=0.35)   # Faz-109: iki kanalda ortak ışık zerreleri
        for alan, bas in ((self.savas, "tc"), (self.kusatma, "tc")):   # Faz-92: savaş/kuşatma anında spot ışığı
            if alan and alan.get("konum"):
                tc = alan.get(bas) or alan.get("_tc") or self.sure * 0.35
                g = z.yumusak(z.aralik(tt, tc - 0.6, 0.8)) * (1 - z.yumusak(z.aralik(tt, self.sure - 0.6, 0.6)))
                if g > 0:
                    fx.spot(ctx, w, h, *goster.p(*alan["konum"]), 380 * u, 0.42 * g)
        self._pusula(ctx, tt)
        self._ping(ctx, goster, tt)
        self._ust_ogeler(ctx, tt, goster)
        if self.s.get("bilgi_karti") or self.s.get("buyuk_yazi"):   # Faz-112: iki kanalda ortak kart/büyük yazı
            from motor.anlatim import yaolsaydi as _yo
            _yo.ortak_katmanlar(ctx, self.s, w, h, self.sure, getattr(self, "anlar", []), tt, kart_y)
        if self.kure and t < ek.KURE_SN:   # dönen dünya hedefe yaklaşır, haritaya erir
            a = 1 - z.yumusak(z.aralik(t, ek.KURE_SN - 0.75, 0.75))
            ctx.push_group()
            ek.kure_ciz(ctx, w, h, u, t, self.k_bas["merkez"],
                        self.k_bas["genislik_km"] * (ek.EGIM_Z if self.egim else 1.0), self._kure_dev)
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(a)
        if self.kanca_yazi:   # büyük sarı kanca cümlesi: ilk karede vuruşla gelir, ilk cümle boyunca kalır
            son = max(2.5, min(self.sure * 0.5, (self.anlar[1] + self.kure_off) if len(self.anlar) > 1 else 4.5))
            a = z.zipla(z.aralik(t, 0.12, 0.45)) * (1 - z.aralik(t, son, 0.5))
            if a > 0:
                ys = z.yazi(z.buyuk(self.kanca_yazi), int(84 * u), "kalin", (1, 0.86, 0.25), kontur=int(8 * u),
                            kontur_renk=(0.08, 0.05, 0.02), golge=int(10 * u), en_genis=int(w * 0.88))
                z.yuzey_ciz(ctx, ys, w / 2, h * (0.2 if self.dikey else 0.17), min(1.0, a * 1.4), 0.75 + 0.25 * min(1.0, a))

    def _kart_alani(self, t, iz):
        """Faz-113: kart ekrandayken alanı engel; odak (savaş/işaret/şehir) üst yarıdaysa kart alta, değilse üste."""
        u, w, h = self.u, self.w, self.h
        kart_y = None
        k = self.s.get("bilgi_karti")
        anlar = list(getattr(self, "anlar", []) or [])
        if k:
            i = int(k.get("cumle", 0))
            bas = max(0.0, anlar[i] - 0.15) if i < len(anlar) else 0.4
            if t >= bas - 0.2:
                od = self._olay_noktalari()
                oy = iz.p(od[0][1], od[0][2])[1] if od else h * 0.5
                kh = 230 * u
                kart_y = h * 0.74 - kh - 20 * u if oy < h * 0.45 else h * 0.25
                self._kutu_ekle(w / 2, kart_y + kh / 2, w * 0.86, kh + 24 * u)
        b = self.s.get("buyuk_yazi")
        if b and b.get("yazi"):
            i = int(b.get("cumle", 0))
            bas = max(0.0, anlar[i] - 0.15) if i < len(anlar) else 0.3
            if bas - 0.2 <= t <= bas + 3.2:
                self._kutu_ekle(w / 2, h * 0.36 - 10 * u, w * 0.92, 200 * u)
        return kart_y

    def _olay_noktalari(self):
        """Faz-111: her cümleye bir odak (işaret → vurgulu şehir → şehir → savaş) — kamera vuruşu ve ping için."""
        if hasattr(self, "_olaylar"):
            return self._olaylar
        noktalar = [m["konum"] for m in self.isaretler if m.get("konum")]
        noktalar += [c["konum"] for c in self.sehirler if c.get("vurgu") and c.get("konum")]
        noktalar += [c["konum"] for c in self.sehirler if not c.get("vurgu") and c.get("konum")]
        if self.savas and self.savas.get("konum"):
            noktalar.append(self.savas["konum"])
        anlar = list(getattr(self, "anlar", []) or [0.0])
        self._olaylar = [(anlar[min(i, len(anlar) - 1)] + 0.4 + (0.6 if i >= len(anlar) else 0), float(p[0]),
                          float(p[1])) for i, p in enumerate(noktalar[:8])]
        return self._olaylar

    def _kamera(self, t):
        """Faz-95: temel kamera + sürekli hafif 'nefes' (el kamerası gibi kayma ve yakınlaşma) — harita hiçbir an
        donmuş resim gibi durmaz. Faz-111: her cümlede kamera o cümlenin odağına kayar ve hafifçe yaklaşır."""
        iz = self._kamera_temel(t)
        gk = iz.w / iz.olcek * 111.32
        d = gk * 0.010 / 111.32
        lon = iz.lon0 + math.sin(t * 0.83 + 0.7) * d / max(0.3, iz.k)
        lat = iz.lat0 + math.cos(t * 0.61) * d * 0.7
        yak = 0.0
        if not self.takip:
            for bas, elon, elat in self._olay_noktalari():
                if t < bas:
                    break
                f = z.yumusak(min(1.0, (t - bas) / 1.2))
                lon += (elon - lon) * 0.18 * f
                lat += (elat - lat) * 0.18 * f
                yak = 0.07 * math.exp(-max(0.0, t - bas - 1.2) / 2.5) * f
        return cg.Izdusum((lon, lat), gk * (1 - 0.018 * math.sin(t * 0.47) - yak), iz.w, iz.h, iz.k)

    def _ping(self, ctx, iz, t):
        """Faz-111: 2,2 sn'de bir odak noktalarından birinde (sırayla) parlayan halka — ekran hiç donmasın."""
        gorunen = [o for o in self._olay_noktalari() if o[0] + 0.8 <= t]
        if not gorunen:
            return
        per = 2.2
        k = int(t / per)
        f = (t - k * per) / 0.9
        if f > 1:
            return
        _, lon, lat = gorunen[k % len(gorunen)]
        x, y = iz.p(lon, lat)
        u = self.u
        fx.parilti(ctx, x, y, 110 * u * (0.6 + f), (1.0, 0.92, 0.6), 0.40 * (1 - f))
        for j in (0.0, 0.25):
            g = min(1.0, max(0.0, f - j) / (1 - j))
            ctx.arc(x, y, (20 + 120 * g) * u, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 1, 1, 0.8 * (1 - g))
            ctx.set_line_width(4 * u * (1 - g) + 1)
            ctx.stroke()

    def _kamera_temel(self, t):
        """Faz-89: rota varsa kamera ordunun başını izler (yumuşak, haritanın %60'ı kadar), yoksa baş→son geçişi."""
        w, h = self.w, self.h
        if not self.takip:
            return cg.ara_izdusum(self.k_bas, self.k_son, z.sinus(min(1.0, t / self.sure)), w, h, self.k)
        bas, sure_ = self.rota_zaman[0]
        a = z.kis(z.yumusak(z.aralik(t, bas, sure_)))   # rota çiziminin ilerlemesiyle aynı eğri (yol_kesiti)
        yol = self.takip["yol"]
        d = [0.0]
        for p, q in zip(yol, yol[1:]):
            d.append(d[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
        hedef = d[-1] * a
        j = next((k for k in range(1, len(d)) if d[k] >= hedef), len(d) - 1)
        f = (hedef - d[j - 1]) / max(1e-9, d[j] - d[j - 1])
        bas_lon = yol[j - 1][0] + (yol[j][0] - yol[j - 1][0]) * f
        bas_lat = yol[j - 1][1] + (yol[j][1] - yol[j - 1][1]) * f
        g = z.yumusak(z.aralik(t, max(0.0, bas - 0.6), 1.2)) * 0.6   # takip ağırlığı (başta genel görünüm)
        m0 = self.k_bas["merkez"]
        merkez = (m0[0] + (bas_lon - m0[0]) * g, m0[1] + (bas_lat - m0[1]) * g)
        gk = math.exp(math.log(self.k_bas["genislik_km"]) + (math.log(self.takip["genislik"]) -
                                                            math.log(self.k_bas["genislik_km"])) * g / 0.6)
        return cg.Izdusum(merkez, gk, w, h, self.k)

    def _desen(self, ctx, katman, iz):
        """Tuval katmanını ekrana (iz kamerasıyla) bağlayan desen."""
        ctx.save()
        self._tuvale_don(ctx, iz)
        mat = ctx.get_matrix()
        ctx.restore()
        mat.invert()
        desen = cairo.SurfacePattern(katman)
        desen.set_matrix(mat)
        desen.set_filter(cairo.FILTER_GOOD)
        return desen

    def _yayilarak(self, ctx, katman, iz, merkez, a, alfa=1.0):
        """Katmanı merkezden yumuşak kenarlı daire olarak yayarak boyar (a: 0→1)."""
        if a <= 0:
            return
        ctx.set_source(self._desen(ctx, katman, iz))
        if a >= 1:
            ctx.paint_with_alpha(alfa)
            return
        cx, cy = iz.p(*merkez)
        r = max(self.w, self.h) * 1.6 * a + 1
        m = cairo.RadialGradient(cx, cy, r * 0.70, cx, cy, r)
        m.add_color_stop_rgba(0, 0, 0, 0, alfa)
        m.add_color_stop_rgba(1, 0, 0, 0, 0)
        ctx.mask(m)

    def _zemin(self, ctx, t, iz):
        """Taban + devletler + sınır büyümesi + arazi + akan nehirler (eğimde perspektif öncesi yüzeye çizilir)."""
        ctx.save()
        self._tuvale_don(ctx, iz)
        ctx.set_source_surface(self.taban, 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_GOOD)
        ctx.paint()
        ctx.restore()
        n = max(1, len(self.devletler))
        for i, d in enumerate(self.devletler):   # devletler (yayılarak boyanır)
            bas = 0.1 + 0.25 * i / n * min(self.sure, 6)
            a_ = z.yumusak(z.aralik(t, bas, min(2.2, self.sure * 0.45)))
            self._yayilarak(ctx, d["katman"], iz, d["merkez"], a_)
            if a_ >= 1 and not d["rakip"]:   # Faz-90: ana devletin rengi nefes alır (renk canlılığı)
                self._yayilarak(ctx, d["katman"], iz, d["merkez"], 1.0, 0.22 * fx.nefes(t, i))
                if d["diziler"] and not self.buyume:   # Faz-95: sınırı boyunca akan parlak kesikli çizgi
                    g_ = z.yumusak(z.aralik(t, bas + min(2.2, self.sure * 0.45), 0.8))
                    ctx.save()
                    for poli in d["diziler"]:
                        self._yol(ctx, iz, poli[:1])
                    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
                    ctx.set_source_rgba(*d["renk"], 0.35 * g_)
                    ctx.set_line_width(9 * self.u)
                    ctx.stroke_preserve()
                    ctx.set_dash([26 * self.u, 18 * self.u], -t * 70 * self.u)
                    ctx.set_source_rgba(1, 0.96, 0.86, 0.85 * g_)
                    ctx.set_line_width(3.2 * self.u)
                    ctx.stroke()
                    ctx.restore()
        if self.buyume:
            B = self.buyume
            ad = B["adimlar"]
            BS, AC = B["baslar"], B["acilis"]
            son_tam = 0
            for k in range(1, len(ad)):
                if t >= BS[k - 1] + AC[k - 1]:
                    son_tam = k
            self._yayilarak(ctx, ad[son_tam]["katman"], iz, B["merkez"], 1.0, z.kis(z.aralik(t, 0.05, 0.6)))
            if son_tam + 1 < len(ad):
                k = son_tam + 1
                self._yayilarak(ctx, ad[k]["katman"], iz, B["merkez"], z.yumusak(z.aralik(t, BS[k - 1], AC[k - 1])))
            for k in range(1, len(ad)):   # kazanılan topraklar kısa süre altın parıltıyla vurgulanır
                g = z.aralik(t, BS[k - 1] + 0.3, AC[k - 1] + 1.0)
                if ad[k]["yeni"] is not None and 0 < g < 1:
                    ctx.set_source(self._desen(ctx, ad[k]["yeni"], iz))
                    ctx.paint_with_alpha(math.sin(g * math.pi) * 0.9)
        if self.arazi_k is not None or self.nehir_t:
            ctx.save()
            self._tuvale_don(ctx, iz)
            if self.arazi_k is not None:
                ctx.set_source_surface(self.arazi_k, 0, 0)
                ctx.get_source().set_filter(cairo.FILTER_GOOD)
                ctx.paint_with_alpha(0.85)
            ek.nehir_akisi(ctx, self.nehir_t, self.uc, t)
            ctx.restore()

    def _yazi_sil(self, ctx, ys, x, y, ilerleme):
        """Yazı soldan sağa açılarak belirir (kalemle yazılıyormuş gibi)."""
        if ilerleme <= 0:
            return
        if ilerleme >= 1:
            z.yuzey_ciz(ctx, ys, x, y, 1.0)
            return
        W, H = ys.get_width(), ys.get_height()
        ctx.save()
        ctx.rectangle(x - W / 2, y - H / 2 - 2, W * ilerleme + 1, H + 4)
        ctx.clip()
        z.yuzey_ciz(ctx, ys, x, y, min(1.0, ilerleme * 2.5))
        ctx.restore()

    def _devlet_etiketleri(self, ctx, t, iz):
        u = self.u
        n = max(1, len(self.devletler))
        for i, d in enumerate(self.devletler):
            bas = 0.1 + 0.25 * i / n * min(self.sure, 6)
            a = z.yumusak(z.aralik(t, bas, min(2.2, self.sure * 0.45)))
            if not d["etiket_konum"] or a <= 0.5:
                continue
            x, y = iz.p(*d["etiket_konum"])
            ys = z.yazi(z.buyuk(d["etiket"]), int(58 * u), "donem", (1, 0.97, 0.9), kontur=int(5 * u),
                        kontur_renk=z.koyu(d["renk"], 0.40), harf_araligi=int(6 * u), golge=int(6 * u))
            for c in self.sehirler:   # Faz-86: devlet adı şehir adına/noktasına binmesin — yukarı kaydır
                sx, sy = iz.p(*c["konum"])
                if abs(sx - x) < ys.get_width() / 2 + 70 * u and -40 * u < sy - y < 80 * u:
                    y = sy - 80 * u
            anahtar = "devlet:" + d["ad"]
            W_, H_ = ys.get_width(), ys.get_height() * 0.75
            if self._ofset.get(anahtar, "yok") in ("yok", None) and self._cakisma((x - W_ / 2, y - H_ / 2, x + W_ / 2, y + H_ / 2)) > 1:
                # dolu: devletin görünen toprağında boş, eski yere en yakın aday nokta
                bos = [q for q in d.get("adaylar") or []
                       if (lambda px, py: self._cakisma((px - W_ / 2, py - H_ / 2, px + W_ / 2, py + H_ / 2)) <= W_ * H_ * 0.04
                           and W_ / 2 < px < self.w - W_ / 2 and 0.12 * self.h < py < 0.85 * self.h)(*iz.p(*q))]
                if bos:
                    d["etiket_konum"] = min(bos, key=lambda q: math.hypot(*(a_ - b_ for a_, b_ in zip(iz.p(*q), (x, y)))))
                    x, y = iz.p(*d["etiket_konum"])
            yer = self._yer_sec(anahtar, x, y, W_, H_, a, yakin=True)   # devlet adı kendi toprağından çıkmaz
            if yer is None:   # Faz-90: boş yer yok → yazı hiç çizilmez (üst üste binmekten iyidir)
                continue
            x, y = x + yer[0], y + yer[1]
            self._yazi_sil(ctx, ys, x, y, z.aralik(a, 0.5, 0.45))
            self._kutu_ekle(x, y, ys.get_width(), ys.get_height() * 0.75, yazi=True)
            if self.alan_goster and d.get("alan"):
                self._etiket(ctx, ek.alan_metni(d["alan"]), x, y + 62 * u, z.aralik(a, 0.85, 0.15), kutu=True)

    def _yer_sec(self, anahtar, x, y, ww, hh, alfa, yakin=False):
        """Faz-90: yazı kutusu için (dx, dy) — önce yerinde, sonra yukarı/aşağı, sonra sağa/sola ve çaprazlara bakılır;
        ekran dışına taşmaz. Hiçbir aday boş değilse None (yazı çizilmez). Karar ilk net görünüşte verilir ve kamera
        kayıp çakışma doğana kadar sabit kalır (titreme olmaz)."""
        u = self.u
        if len(self._yazi_kutulari) >= (6 if self.dikey else 8) and not anahtar.startswith("devlet:"):
            return None   # Faz-92: aynı anda en çok 6 (yatayda 8) yazı — kalabalık harita okunmaz
        def maliyet(dx, dy):
            k = (x + dx - ww / 2, y + dy - hh / 2, x + dx + ww / 2, y + dy + hh / 2)
            if k[0] < 8 * u or k[2] > self.w - 8 * u or k[1] < 8 * u or k[3] > self.h - 8 * u:
                return float("inf")
            return self._cakisma(k)
        if anahtar in self._ofset:
            eski = self._ofset[anahtar]
            if eski is not None and maliyet(*eski) <= ww * hh * 0.04:
                return eski
        sy, sx = hh + 10 * u, ww * 0.5 + 14 * u
        ii, jj = ((0, 0.5, -0.5), (0, -0.6, 0.6)) if yakin else ((0, 1, -1, 2, -2), (0, -1, 1, -2, 2, -3, 3))
        adaylar = sorted(((i * sx, j * sy) for i in ii for j in jj),
                         key=lambda d: math.hypot(d[0] / sx * 1.3, d[1] / sy))   # yakından uzağa
        en_iyi, en_az = None, float("inf")
        for d in adaylar:
            c_ = maliyet(*d)
            if c_ < en_az - 1:
                en_iyi, en_az = d, c_
            if c_ <= 1:
                break
        if en_az > ww * hh * 0.04:   # %4'ten fazla binme → gizle
            en_iyi = None
        if alfa >= 0.5:
            self._ofset[anahtar] = en_iyi
            if en_iyi is None and anahtar not in self.denetim["gizlenen"]:
                self.denetim["gizlenen"].append(anahtar)
        return en_iyi

    def _isaret_gizli(self, m, iz):
        """Faz-90: savaş/kuşatma alanının içine ya da başka bir rozetin dibine düşen işaret çizilmez
        (orada zaten ordular, surlar ve savaş rozeti var — üst üste binmez)."""
        x, y = iz.p(*m["konum"])
        for alan, r in ((self.savas, 260), (self.kusatma, 190)):
            if alan and math.hypot(*(q - r_ for q, r_ in zip(iz.p(*alan["konum"]), (x, y)))) < r * self.u:
                return True
        for o in self.isaretler:
            if o is m:
                return False
            if math.hypot(*(q - r_ for q, r_ in zip(iz.p(*o["konum"]), (x, y)))) < 110 * self.u:
                return True
        return False

    def _engeller(self, t, iz):
        """Faz-90: yazı olmayan ama üzerine yazı binmemesi gereken her şey kutu olarak kaydedilir."""
        u, w, h = self.u, self.w, self.h
        for i, c in enumerate(self.sehirler):
            if t >= 0.4 + i * 0.25:
                x, y = iz.p(*c["konum"])
                self._kutu_ekle(x, y, 24 * u, 24 * u)
        for i, m in enumerate(self.isaretler):
            if t >= 0.8 + i * 0.4 and not self._isaret_gizli(m, iz):
                x, y = iz.p(*m["konum"])
                self._kutu_ekle(x, y - 64 * u, 96 * u, 96 * u)
                self._kutu_ekle(x, y, 30 * u, 30 * u)
        if self.sayac:
            self._kutu_ekle(w / 2, h * (0.70 if self.dikey else 0.74) + 48 * u, 560 * u, 110 * u)
        alt = h * (0.80 if self.dikey else 1.0) - (70 if not self.dikey else 0)   # altyazı bandı (uretim.altyazi)
        self._kutu_ekle(w / 2, alt - 60 * u, w * 0.9, 130 * u)
        self._kutu_ekle(*((110 * u, h * 0.68) if self.dikey else (115 * u, h - 125 * u)), 150 * u, 150 * u)   # pusula
        if not self.s.get("imzasiz"):   # kanal imzası (ust_katman)
            self._kutu_ekle(w - 190 * u, h - (300 if self.dikey else 40) * u, 330 * u, 40 * u)
        if self.kanca_yazi and t < max(2.5, self.sure * 0.5) + 0.5:
            self._kutu_ekle(w / 2, h * (0.2 if self.dikey else 0.17), w * 0.92, 300 * u)

    def _kutu_ekle(self, x, y, ww, hh, yazi=False):
        k = (x - ww / 2, y - hh / 2, x + ww / 2, y + hh / 2)
        if yazi:   # Faz-90 denetimi: çizilen yazı başka bir yazıya biniyor mu?
            for o in self._yazi_kutulari:
                ort = max(0.0, min(k[2], o[2]) - max(k[0], o[0])) * max(0.0, min(k[3], o[3]) - max(k[1], o[1]))
                if ort > 0.06 * min(ww * hh, (o[2] - o[0]) * (o[3] - o[1])):
                    self.denetim["yazi_binme"] += 1
            self._yazi_kutulari.append(k)
        self._kutular.append(k)

    def _cakisma(self, k):
        return sum(max(0.0, min(k[2], o[2]) - max(k[0], o[0])) * max(0.0, min(k[3], o[3]) - max(k[1], o[1]))
                   for o in self._kutular)

    def _ust_ogeler(self, ctx, t, iz):
        w, h, u = self.w, self.h, self.u
        # serpiştirme (köy köy…)
        if self.serpistir:
            pts = self.serpistir["noktalar"]
            bas = min(1.2, self.sure * 0.25)
            for j, p in enumerate(pts):
                a = z.zipla(z.aralik(t, bas + j / max(1, len(pts)) * self.sure * 0.45, 0.35))
                if a <= 0:
                    continue
                x, y = iz.p(*p)
                if self.serpistir["ikon"]:
                    z.yuzey_ciz(ctx, z.ikon(z.ikon_dosyasi(self.serpistir["ikon"]), int(30 * u), (1, 0.97, 0.9)), x, y, 0.95, a)
                else:
                    ctx.arc(x, y, 4.5 * u * a, 0, 2 * math.pi)
                    ctx.set_source_rgba(1, 0.97, 0.9, 0.95)
                    ctx.fill()
        # rotalar ve oklar
        for i, r in enumerate(self.rotalar):
            bas, sure_ = self.rota_zaman[i] if i < len(self.rota_zaman) else (min(0.8 + i * 0.6, self.sure * 0.4),
                                                                              max(1.5, self.sure * 0.55))
            a = z.yumusak(z.aralik(t, bas, sure_))
            if a <= 0:
                continue
            pts = z.egri_noktalari([iz.p(*p) for p in r["yol"]])
            boy = sum(math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1]) for k in range(len(pts) - 1))
            if boy < 120 * u:   # Faz-84: ölçekte görünmeyecek kadar kısa rota → tek işaret + üstte etiket (üst üste binmez)
                x, y = pts[-1]
                z.yuzey_ciz(ctx, z.rozet(r["ikon"], int(84 * u), z.RENK["vurgu"]), x, y - 58 * u, 1.0, z.zipla(min(1, a * 3)))
                if r.get("etiket"):
                    self._etiket(ctx, r["etiket"], x, y - 128 * u, z.kis(a * 3), kutu=True)
                continue
            kes, uc, aci = z.yol_kesiti(pts, a)
            ctx.save()
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            if r["tur"] == "ok":   # saldırı oku: kalın, dolu (Faz-86: altta ışıma)
                ctx.set_source_rgba(*r["renk"], 0.18)
                ctx.set_line_width(36 * u)
                self._cizgi(ctx, kes)
                ctx.set_source_rgba(*z.koyu(r["renk"], 0.4), 0.6)
                ctx.set_line_width(27 * u)
                self._cizgi(ctx, kes)
                ctx.set_source_rgba(*r["renk"], 0.95)
                ctx.set_line_width(18 * u)
                self._cizgi(ctx, kes)
                self._ok_ucu(ctx, uc, aci, 40 * u, r["renk"])
                if a < 1:   # Faz-90: ilerleyen okun ucunda renkli ışıma + kıvılcım
                    fx.ok_kivilcim(ctx, uc[0], uc[1], u, t, r["renk"])
                else:   # Faz-95: tamamlanan okun üstünden ışık akar (ok durgun kalmaz)
                    fx.akis(ctx, pts, u, t + i * 0.7, r["renk"])
            else:   # rota: kesikli, uçta yürüyen simge — Faz-86: altta yumuşak ışıma, kesikler akarak ilerler
                ctx.set_source_rgba(*r["renk"], 0.30)   # Faz-90: daha renkli ışıma
                ctx.set_line_width(24 * u)
                self._cizgi(ctx, kes)
                ctx.set_source_rgba(0.1, 0.07, 0.05, 0.50)
                ctx.set_line_width(13 * u)
                self._cizgi(ctx, kes)
                ctx.set_dash([20 * u, 13 * u], -t * 46 * u)
                ctx.set_source_rgba(*(z.RENK["altin"] if r["tur"] == "ticaret" else r["renk"]), 0.98)
                ctx.set_line_width(7.5 * u)
                self._cizgi(ctx, kes)
                if a >= 1:   # Faz-95: tamamlanan rotada akan ışık
                    fx.akis(ctx, pts, u, t + i * 0.7, z.RENK["altin"] if r["tur"] == "ticaret" else r["renk"])
            ctx.restore()
            if r["tur"] == "ticaret":   # Faz-87: ticaret yolu — rota boyunca sürekli gidip gelen kervanlar
                ek.ticaret_ciz(ctx, kes, r["ikon"], u, t)
            elif r["tur"] != "ok":   # yürüyen simge rotanın ucunun biraz üstünde (varış şehrinin adını örtmesin)
                z.yuzey_ciz(ctx, z.rozet(r["ikon"], int(78 * u), z.RENK["vurgu"]), uc[0], uc[1] - 46 * u, 1.0,
                            0.85 + 0.15 * z.zipla(min(1, a * 4)))
            if r.get("etiket") and a > 0.25:
                # Faz-86b: rota etiketi işaret/şehir noktalarından en uzak ara noktaya (üst üste binmesin)
                engel = [iz.p(*m["konum"]) for m in self.isaretler + self.sehirler]
                engel += [(ex, ey - k * u) for ex, ey in (iz.p(*m["konum"]) for m in self.isaretler) for k in (64, 140)]
                engel += [iz.p(*d["etiket_konum"]) for d in self.devletler if d.get("etiket_konum")]
                adaylar = [pts[int(len(pts) * f)] for f in (0.5, 0.35, 0.65, 0.25, 0.75)]
                mx, my = max(adaylar, key=lambda q: min([math.hypot(q[0] - ex, q[1] - 40 * u - ey)
                                                          for ex, ey in engel] or [1e9]))
                self._etiket(ctx, r["etiket"], mx, my - 40 * u, z.aralik(a, 0.25, 0.3), kutu=True)
        # Faz-87: savaş ve kuşatma sahneleri
        if self.savas:
            ek.savas_ciz(ctx, self.savas, iz, u, t, self.sure)
            if self.savas.get("etiket"):
                x, y = iz.p(*self.savas["konum"])
                self._etiket(ctx, self.savas["etiket"], x, y - 200 * u, z.kis(z.aralik(t, 0.3, 0.5)), kutu=True)
        if self.kusatma:
            ek.kusatma_ciz(ctx, self.kusatma, iz, u, t, self.sure)
            if self.kusatma.get("etiket"):
                x, y = iz.p(*self.kusatma["konum"])
                self._etiket(ctx, self.kusatma["etiket"], x, y - 185 * u, z.kis(z.aralik(t, 0.3, 0.5)), kutu=True)
        if self.buyume:
            self._buyume_ust(ctx, t, iz)
        # şehirler (Faz-84: ekranda birbirine çok yakın olanlardan yalnız ilki / vurgulusu çizilir)
        cizilen = []
        for i, c in sorted(enumerate(self.sehirler), key=lambda ic: (not ic[1]["vurgu"], ic[0])):
            a = z.zipla(z.aralik(t, 0.4 + i * 0.25, 0.45))
            if a <= 0:
                continue
            x, y = iz.p(*c["konum"])
            if any(math.hypot(x - px, y - py) < 60 * u for px, py in cizilen):
                continue
            if self.savas and math.hypot(*(q - r_ for q, r_ in zip(iz.p(*self.savas["konum"]), (x, y)))) < 150 * u:
                continue   # Faz-87: savaş alanının içindeki şehir — ordular ve savaş etiketi zaten orada
            cizilen.append((x, y))
            nab = (t * 1.2 + i * 0.3) % 1.0
            ctx.arc(x, y, (10 + 26 * nab) * u, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 1, 1, 0.45 * (1 - nab))
            ctx.set_line_width(2.5 * u)
            ctx.stroke()
            if c["vurgu"]:   # Faz-95: vurgulu şehirde renkli, büyük radar dalgası
                for k_ in (0.0, 0.5):
                    n2 = (t * 0.7 + k_) % 1.0
                    ctx.arc(x, y, (14 + 70 * n2) * u, 0, 2 * math.pi)
                    ctx.set_source_rgba(*z.RENK["vurgu"], 0.55 * (1 - n2) ** 1.5)
                    ctx.set_line_width((5 - 3 * n2) * u)
                    ctx.stroke()
            ctx.arc(x, y, 12 * u * a, 0, 2 * math.pi)
            ctx.set_source_rgb(1, 1, 1)
            ctx.fill()
            ctx.arc(x, y, 7.5 * u * a, 0, 2 * math.pi)
            ctx.set_source_rgb(*(z.RENK["vurgu"] if c["vurgu"] else z.RENK["murekkep"]))
            ctx.fill()
            kus = self.kusatma and math.hypot(*(q - r_ for q, r_ in zip(iz.p(*self.kusatma["konum"]), (x, y)))) < 30 * u
            if kus:
                self._ofset.setdefault(c["ad"], (0, 0))   # kuşatılan şehrin adı surların hemen altında sabit
            self._etiket(ctx, c["ad"], x, y + (110 if kus else 40) * u, min(1, a), buyuk=bool(c["vurgu"]))
        # işaretler (simge rozetleri)
        for i, m in enumerate(self.isaretler):
            a = z.zipla(z.aralik(t, 0.8 + i * 0.4, 0.5))
            if a <= 0:
                continue
            if self._isaret_gizli(m, iz):
                continue
            x, y = iz.p(*m["konum"])
            # Faz-84: rozet noktanın ÜSTÜNDE, etiket kutusu rozetin de üstünde — alttaki şehir adıyla çakışmaz
            z.yuzey_ciz(ctx, z.rozet(m["ikon"], int(96 * u), m["renk"]), x, y - 64 * u, 1.0, a)
            if m.get("etiket"):
                self._etiket(ctx, m["etiket"], x, y - 140 * u, z.kis(a), kutu=True)
        ctx.set_source_surface(self.vinyet, 0, 0)
        ctx.paint()
        self._madalyonlar(ctx, t, iz)
        if self.sayac:
            self._sayac(ctx, t)
        self.ust_katman(ctx, t)

    def _buyume_ust(self, ctx, t, iz):
        """Sınır büyümesinde büyük, akan yıl sayacı + güncel sınırın ortasında devlet adı."""
        u, B = self.u, self.buyume
        ad = B["adimlar"]
        BS, AC = B["baslar"], B["acilis"]
        yil, simdiki = float(ad[0]["yil"]), ad[0]
        for k in range(1, len(ad)):
            a = z.yumusak(z.aralik(t, BS[k - 1], AC[k - 1]))
            if a <= 0:
                break
            yil = ad[k - 1]["yil"] + (ad[k]["yil"] - ad[k - 1]["yil"]) * a
            if a >= 1:
                simdiki = ad[k]
        al = z.kis(z.aralik(t, 0.1, 0.5))
        metin = str(int(round(yil)))
        ys = z.yazi(metin, int(132 * u), "donem", (1, 0.96, 0.86), kontur=int(7 * u), kontur_renk=(0.18, 0.12, 0.07),
                    golge=int(9 * u), harf_araligi=int(6 * u))
        x, y = self.w / 2, self.h * (0.19 if self.dikey else 0.15)
        z.yuzey_ciz(ctx, ys, x, y, al)
        self._kutu_ekle(x, y, ys.get_width(), ys.get_height(), yazi=True)
        if "etiket_n" not in simdiki:   # görünen kısmın ortası (ekran dışına düşmesin)
            simdiki["etiket_n"] = self._gorunur_etiket_noktasi(simdiki) or \
                (lambda q: (q.x, q.y))(simdiki["geo"].representative_point())
        ex, ey = iz.p(*simdiki["etiket_n"])
        es = z.yazi(z.buyuk(B["ad"]), int(58 * u), "donem", (1, 0.97, 0.9), kontur=int(5 * u),
                    kontur_renk=z.koyu(B["renk"], 0.40), harf_araligi=int(6 * u), golge=int(6 * u))
        if 0 < ex < self.w and 0 < ey < self.h:
            self._yazi_sil(ctx, es, ex, ey, z.aralik(t, 0.4, 0.8))
            self._kutu_ekle(ex, ey, es.get_width(), es.get_height() * 0.75)

    def _madalyon_yeri(self, x, y, cap, dolu):
        """Madalyon merkezi: iğne noktasından uzağa, güvenli alanda ve diğer madalyonlarla çakışmayan ilk aday."""
        u, w, h = self.u, self.w, self.h
        ust = (330 if self.dikey else 150) * u
        alt = h - ((0.33 * h) if self.dikey else 150 * u)
        r = cap / 2 + 14 * u
        d = cap * 1.05
        adaylar = [(-0.7, -1), (0.7, -1), (-1, 0.2), (1, 0.2), (-0.7, 1), (0.7, 1), (0, -1.2), (0, 1.2)]
        # ekran merkezine doğru olan adaylar önce (madalyon kenarda kesilmesin)
        adaylar.sort(key=lambda v: -(v[0] * (w / 2 - x) + v[1] * (h / 2 - y)))
        en_iyi, puan = None, -1.0
        for vx, vy, kat in [(vx, vy, kat) for kat in (1.0, 1.5) for vx, vy in adaylar]:
            cx, cy = x + vx * d * kat, y + vy * d * kat
            if not (r <= cx <= w - r and ust + r <= cy <= alt - r):
                continue
            yakin = min([math.hypot(cx - a, cy - b) for a, b in dolu] or [1e9])
            if yakin > r + 90 * u:
                return cx, cy
            if yakin > puan:   # hiçbiri tam uymazsa engellerden en uzak aday
                en_iyi, puan = (cx, cy), yakin
        if en_iyi:
            return en_iyi
        return min(max(x, r), w - r), min(max(y - d, ust + r), alt - r)

    def _madalyonlar(self, ctx, t, iz):
        if not self.madalyonlar:
            return
        u = self.u
        n = len(self.madalyonlar)
        aralik_ = max(1.2, (self.sure - 1.5) / n)
        dolu = []
        for i, m in enumerate(self.madalyonlar):
            bas = 0.7 + i * aralik_
            a = z.zipla(z.aralik(t, bas, 0.55))
            if a <= 0:
                continue
            x, y = iz.p(*m["konum"])
            cap = m["yuzey"].get_width()
            engel = dolu + [iz.p(*o["konum"]) for o in self.isaretler + self.sehirler] + \
                [iz.p(*d["etiket_konum"]) for d in self.devletler if d.get("etiket_konum")]
            cx, cy = self._madalyon_yeri(x, y, cap * 1.0, engel)
            dolu.append((cx, cy))
            # iğne çizgisi + nokta
            k = z.cikis(z.aralik(t, bas, 0.4))
            ctx.save()
            ctx.set_line_width(4 * u)
            ctx.set_source_rgba(1, 1, 1, 0.95)
            ctx.move_to(x, y)
            ctx.line_to(x + (cx - x) * k, y + (cy - y) * k)
            ctx.stroke()
            ctx.arc(x, y, 9 * u, 0, 2 * math.pi)
            ctx.set_source_rgb(1, 1, 1)
            ctx.fill()
            ctx.arc(x, y, 5.5 * u, 0, 2 * math.pi)
            ctx.set_source_rgb(*m["renk"])
            ctx.fill()
            ctx.restore()
            # gölge + renkli halka + beyaz halka + içte yavaş yakınlaşan resim
            r = cap / 2 * a
            ctx.save()
            ctx.arc(cx + 6 * u, cy + 10 * u, r + 14 * u, 0, 2 * math.pi)
            ctx.set_source_rgba(0, 0, 0, 0.35)
            ctx.fill()
            ctx.arc(cx, cy, r + 14 * u, 0, 2 * math.pi)
            ctx.set_source_rgb(*m["renk"])
            ctx.fill()
            ctx.arc(cx, cy, r + 7 * u, 0, 2 * math.pi)
            ctx.set_source_rgb(1, 0.98, 0.94)
            ctx.fill()
            ctx.arc(cx, cy, r, 0, 2 * math.pi)
            ctx.clip()
            yak = 1.0 + 0.10 * z.kis((t - bas) / max(1.0, self.sure - bas))
            z.yuzey_ciz(ctx, m["yuzey"], cx, cy, 1.0, a * yak)
            ctx.restore()
            if m.get("etiket"):
                self._etiket(ctx, m["etiket"], cx, cy + r + 40 * u, z.kis(a), kutu=True)

    @staticmethod
    def _cizgi(ctx, pts):
        if len(pts) < 2:
            return
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.stroke()

    def _ok_ucu(self, ctx, uc, aci, boy, renk):
        ctx.save()
        ctx.translate(*uc)
        ctx.rotate(aci)
        ctx.move_to(boy * 0.6, 0)
        ctx.line_to(-boy * 0.6, boy * 0.75)
        ctx.line_to(-boy * 0.6, -boy * 0.75)
        ctx.close_path()
        ctx.set_source_rgb(*renk)
        ctx.fill_preserve()
        ctx.set_source_rgba(*z.koyu(renk, 0.4), 0.9)
        ctx.set_line_width(2 * self.u)
        ctx.stroke()
        ctx.restore()

    def _etiket(self, ctx, metin, x, y, alfa, kutu=False, buyuk=False):
        u = self.u
        ys = z.yazi(metin, int((44 if buyuk else 37) * u), "kalin", (0.12, 0.08, 0.05) if kutu else (1, 1, 1),
                    kontur=0 if kutu else int(5 * u), kontur_renk=(0.1, 0.07, 0.05))
        # Faz-87: otomatik etiket düzeni — başka yazıya binecekse yukarı/aşağı kaydır (karar sahne boyunca sabit)
        ww, hh = ys.get_width() + 24 * u, ys.get_height() + 6 * u
        yer = self._yer_sec(metin, x, y, ww, hh, alfa)
        if yer is None:
            return
        x, y = x + yer[0], y + yer[1]
        self._kutu_ekle(x, y, ww, hh, yazi=True)
        if kutu:
            ww, hh = ys.get_width() + 24 * u, ys.get_height() + 6 * u
            ctx.save()
            z.yuvarlak_dikdortgen(ctx, x - ww / 2, y - hh / 2, ww, hh, 10 * u)
            ctx.set_source_rgba(0.98, 0.95, 0.88, 0.95 * alfa)
            ctx.fill()
            ctx.restore()
        z.yuzey_ciz(ctx, ys, x, y, alfa)

    def _sayac(self, ctx, t):
        u = self.u
        s = self.sayac
        a = z.cikis(z.aralik(t, 0.5, 0.5))
        deger = str(s.get("deger", ""))
        m = __import__("re").search(r"\d[\d.]*", deger)
        yil_mi = bool(m) and "." not in m.group() and len(m.group()) == 4 and 1000 <= int(m.group()) <= 2100 \
            and deger.strip() == m.group()
        if yil_mi:   # Faz-160: tek başına 4 haneli sayı bir YILDIR — '1.365' diye ayrılmaz, 124'ten saymaz
            deger = m.group()
        elif m:   # sayı akarak gelir
            hedef = float(m.group().replace(".", ""))
            simdi = hedef * z.yumusak(z.aralik(t, 0.6, min(2.5, self.sure * 0.5)))
            yaz = f"{int(simdi):,}".replace(",", ".")
            deger = deger[:m.start()] + yaz + deger[m.end():]
        metin = z.buyuk(deger + (" " + s["etiket"] if s.get("etiket") else ""))
        ys = z.yazi(metin, int(40 * u), "kalin", (0.18, 0.12, 0.06))
        ww, hh = ys.get_width() + 130 * u, 96 * u
        x = (self.w - ww) / 2
        y = self.h * (0.70 if self.dikey else 0.74) + (1 - a) * 40 * u
        ctx.save()
        z.yuvarlak_dikdortgen(ctx, x, y, ww, hh, hh / 2)
        ctx.set_source_rgba(0.99, 0.96, 0.88, 0.97 * a)
        ctx.fill_preserve()
        ctx.set_source_rgba(*z.RENK["altin"], a)
        ctx.set_line_width(4 * u)
        ctx.stroke()
        ctx.restore()
        z.yuzey_ciz(ctx, z.rozet(s.get("ikon") or "altin", int(70 * u), z.RENK["altin"]), x + 52 * u, y + hh / 2, a)
        z.yuzey_ciz(ctx, ys, x + 100 * u + ys.get_width() / 2, y + hh / 2, a)


DENIZ_TR = {"Mediterranean Sea": "Akdeniz", "Black Sea": "Karadeniz", "Aegean Sea": "Ege Denizi", "Red Sea": "Kızıldeniz",
            "Caspian Sea": "Hazar Denizi", "Persian Gulf": "Basra Körfezi", "Adriatic Sea": "Adriyatik",
            "Ionian Sea": "İyon Denizi", "Tyrrhenian Sea": "Tiren Denizi", "Sea of Azov": "Azak Denizi",
            "Arabian Sea": "Umman Denizi", "Baltic Sea": "Baltık Denizi", "North Sea": "Kuzey Denizi",
            "Atlantic Ocean": "Atlas Okyanusu", "Indian Ocean": "Hint Okyanusu", "Gulf of Aden": "Aden Körfezi",
            "Sea of Marmara": "Marmara Denizi", "Levantine Sea": "Doğu Akdeniz"}


# ====================================================================== KART

class Kart(Sahne):
    """Parşömen kart: başlık + sırayla açılan simgeli kalemler (ör. 'Köy defteri: buğday, koyun, kovan')."""

    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.doku = z.kagit_dokusu(w, h, 11)
        self.vinyet = z.vinyet(w, h, 0.6)

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        g = cairo.RadialGradient(w / 2, h * 0.45, 0, w / 2, h * 0.45, max(w, h) * 0.8)
        g.add_color_stop_rgb(0, 0.96, 0.92, 0.83)
        g.add_color_stop_rgb(1, 0.82, 0.74, 0.60)
        ctx.set_source(g)
        ctx.paint()
        ctx.set_source_surface(self.doku, 0, 0)
        ctx.paint_with_alpha(0.18)
        # süslü çerçeve
        pay = 46 * u
        for k, al in ((0, 0.55), (14 * u, 0.3)):
            z.yuvarlak_dikdortgen(ctx, pay + k, pay + k, w - 2 * (pay + k), h - 2 * (pay + k), 18 * u)
            ctx.set_source_rgba(0.45, 0.32, 0.18, al)
            ctx.set_line_width(4 * u if k == 0 else 2 * u)
            ctx.stroke()
        baslik = self.s.get("kart_basligi") or ""
        a = z.cikis(z.aralik(t, 0.1, 0.5))
        if baslik:
            ys = z.yazi(z.buyuk(baslik), int(70 * u), "baslik", (0.25, 0.15, 0.08), harf_araligi=int(4 * u),
                        en_genis=int(w - 200 * u))
            z.yuzey_ciz(ctx, ys, w / 2, h * (0.22 if self.dikey else 0.2) + (1 - a) * 30 * u, a)
        ogeler = self.s.get("ogeler") or []
        n = max(1, len(ogeler))
        sutun = 2 if (self.dikey and n > 3) else min(n, 4 if not self.dikey else 3)
        satir = math.ceil(n / sutun)
        hucre_w = (w - 2 * 110 * u) / sutun
        hucre_h = min(440 * u, (h * (0.52 if self.dikey else 0.5)) / satir)
        y0 = h * (0.36 if self.dikey else 0.40) + (h * 0.52 - hucre_h * satir) / 2 * (1 if self.dikey else 0)
        cap = int(min(230 * u, hucre_w * 0.62, hucre_h * 0.58))
        for i, o in enumerate(ogeler):
            o = o if isinstance(o, dict) else {"etiket": str(o)}
            bas = 0.5 + i * min(0.7, (self.sure * 0.6) / n)
            a = z.zipla(z.aralik(t, bas, 0.5))
            if a <= 0:
                continue
            cx = 120 * u + hucre_w * (i % sutun + 0.5)
            cy = y0 + hucre_h * (i // sutun + 0.4)
            sayi, etiket = z.sayi_ayir(str(o.get("etiket", "")))   # Faz-87b: sayılı kalemde simge yerine sayı
            if o.get("deger_metni"):
                sayi = str(o["deger_metni"])
            z.yuzey_ciz(ctx, z.rozet(o.get("ikon") or "belge", cap, z.hex_renk(o["renk"]) if o.get("renk")
                                     else z.DEVLET_RENKLERI[i % 8], metin=sayi), cx, cy, 1.0, a)
            ys = z.yazi(z.buyuk(etiket), int(42 * u), "kalin", (0.25, 0.15, 0.08), en_genis=int(hucre_w - 20 * u))
            z.yuzey_ciz(ctx, ys, cx, cy + cap * 0.78 + 20 * u, z.kis(a))
        ctx.set_source_surface(self.vinyet, 0, 0)
        ctx.paint()
        self.ust_katman(ctx, t)


# ====================================================================== ZAMAN ÇİZELGESİ

class Zaman(Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.olaylar = sorted([o for o in spec.get("olaylar") or [] if "yil" in o], key=lambda o: o["yil"])
        self.doku = z.kagit_dokusu(w, h, 3)

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        g = cairo.LinearGradient(0, 0, 0, h)
        _u, _a = z.zemin_renkleri((0.13, 0.11, 0.10), (0.22, 0.16, 0.12), 0.0)   # Faz-139: videonun paleti
        g.add_color_stop_rgb(0, *_u)
        g.add_color_stop_rgb(1, *_a)
        ctx.set_source(g)
        ctx.paint()
        ctx.set_source_surface(self.doku, 0, 0)
        ctx.paint_with_alpha(0.08)
        if not self.olaylar:
            self.ust_katman(ctx, t)
            return
        y0, y1 = min(o["yil"] for o in self.olaylar), max(o["yil"] for o in self.olaylar)
        aralik_ = max(1, y1 - y0)
        n = len(self.olaylar)
        ilerleme = z.yumusak(z.aralik(t, 0.3, self.sure * 0.75))
        if self.dikey:   # dikey çizelge
            x = w * 0.22
            ust, alt = h * 0.24, h * 0.66   # alt bölge altyazıya ayrılır
            ctx.set_source_rgba(0.85, 0.72, 0.45, 0.35)
            ctx.set_line_width(6 * u)
            ctx.move_to(x, ust)
            ctx.line_to(x, alt)
            ctx.stroke()
            ctx.set_source_rgb(*z.RENK["altin"])
            ctx.move_to(x, ust)
            ctx.line_to(x, ust + (alt - ust) * ilerleme)
            ctx.stroke()
            for i, o in enumerate(self.olaylar):
                pos = (o["yil"] - y0) / aralik_ if n > 1 else 0.5
                pos = 0.5 * pos + 0.5 * (i / max(1, n - 1))   # çok yakın yıllar üst üste binmesin
                y = ust + (alt - ust) * pos
                a = z.zipla(z.aralik(ilerleme, pos - 0.02, 0.12))
                if a <= 0:
                    continue
                z.yuzey_ciz(ctx, z.rozet(o.get("ikon") or "bayrak", int(120 * u), z.RENK["vurgu"]), x, y, 1, a)
                ys = z.yazi(str(o["yil"]), int(64 * u), "baslik", z.RENK["altin"])
                z.yuzey_ciz(ctx, ys, x + 90 * u, y - 52 * u, z.kis(a), merkez=False)
                et = z.yazi(str(o.get("etiket", "")), int(44 * u), "orta", (0.95, 0.92, 0.86), en_genis=int(w * 0.55))
                z.yuzey_ciz(ctx, et, x + 90 * u, y + 14 * u, z.kis(a), merkez=False)
        else:
            y = h * 0.55
            sol, sag = w * 0.08, w * 0.92
            ctx.set_source_rgba(0.85, 0.72, 0.45, 0.35)
            ctx.set_line_width(6 * u)
            ctx.move_to(sol, y)
            ctx.line_to(sag, y)
            ctx.stroke()
            ctx.set_source_rgb(*z.RENK["altin"])
            ctx.move_to(sol, y)
            ctx.line_to(sol + (sag - sol) * ilerleme, y)
            ctx.stroke()
            for i, o in enumerate(self.olaylar):
                pos = 0.5 * ((o["yil"] - y0) / aralik_) + 0.5 * (i / max(1, n - 1)) if n > 1 else 0.5
                x = sol + (sag - sol) * pos
                a = z.zipla(z.aralik(ilerleme, pos - 0.02, 0.12))
                if a <= 0:
                    continue
                yy = y - (110 if i % 2 == 0 else -110) * u
                z.yuzey_ciz(ctx, z.rozet(o.get("ikon") or "bayrak", int(80 * u), z.RENK["vurgu"]), x, y, 1, a)
                ys = z.yazi(str(o["yil"]), int(40 * u), "baslik", z.RENK["altin"])
                z.yuzey_ciz(ctx, ys, x, yy, z.kis(a))
                et = z.yazi(str(o.get("etiket", "")), int(28 * u), "orta", (0.95, 0.92, 0.86), en_genis=int(260 * u))
                z.yuzey_ciz(ctx, et, x, yy + (50 if i % 2 == 0 else 50) * u, z.kis(a))
        self.ust_katman(ctx, t)


# ====================================================================== KARŞILAŞTIRMA

class Karsilastirma(Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.ogeler = [o for o in spec.get("ogeler") or [] if isinstance(o, dict) and o.get("deger") is not None]
        self.doku = z.kagit_dokusu(w, h, 5)

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        g = cairo.LinearGradient(0, 0, 0, h)
        _u, _a = z.zemin_renkleri((0.12, 0.16, 0.20), (0.08, 0.10, 0.13), 0.05)   # Faz-139: videonun paleti
        g.add_color_stop_rgb(0, *_u)
        g.add_color_stop_rgb(1, *_a)
        ctx.set_source(g)
        ctx.paint()
        ctx.set_source_surface(self.doku, 0, 0)
        ctx.paint_with_alpha(0.07)
        if not self.ogeler:
            self.ust_katman(ctx, t)
            return
        enbuyuk = max(float(o["deger"]) for o in self.ogeler) or 1
        n = len(self.ogeler)
        bosluk = min(330 * u, (h * 0.6) / n)
        ust = h * (0.5 if self.dikey else 0.56) - bosluk * n / 2
        sol = 70 * u
        tam = w - 2 * sol
        for i, o in enumerate(self.ogeler):
            a = z.yumusak(z.aralik(t, 0.4 + i * 0.35, min(1.8, self.sure * 0.4)))
            renk = z.hex_renk(o["renk"]) if o.get("renk") else z.DEVLET_RENKLERI[i % 8]
            y = ust + i * bosluk
            et = z.yazi(z.buyuk(str(o.get("etiket", ""))), int(46 * u), "kalin", (0.95, 0.92, 0.86))
            z.yuzey_ciz(ctx, et, sol + 130 * u, y, z.kis(a * 3), merkez=False)
            z.yuzey_ciz(ctx, z.rozet(o.get("ikon") or "asker", int(110 * u), renk), sol + 50 * u, y + 30 * u, 1, z.zipla(z.kis(a * 2)))
            by = y + 85 * u
            bh = min(80 * u, bosluk * 0.32)
            uzun = (tam - 130 * u - 240 * u) * float(o["deger"]) / enbuyuk * a
            z.yuvarlak_dikdortgen(ctx, sol + 130 * u, by, max(bh, uzun), bh, bh / 2)
            gg = cairo.LinearGradient(sol, 0, sol + tam, 0)
            gg.add_color_stop_rgb(0, *renk)
            gg.add_color_stop_rgb(1, *z.acik(renk, 0.3))
            ctx.set_source(gg)
            ctx.fill()
            deger = float(o["deger"]) * a
            yazi_ = o.get("deger_metni") or f"{int(deger):,}".replace(",", ".")
            if o.get("deger_metni") and a < 1:
                yazi_ = f"{int(deger):,}".replace(",", ".")
            dy = z.yazi(str(yazi_), int(48 * u), "kalin", (1, 1, 1))
            z.yuzey_ciz(ctx, dy, sol + 130 * u + max(bh, uzun) + 20 * u, by + bh / 2 - dy.get_height() / 2, z.kis(a * 2), merkez=False)
        self.ust_katman(ctx, t)


# ====================================================================== GÖRSEL

class Gorsel(Sahne):
    """Tarihî/AI görsel: yavaş yakınlaşma + kayma (Ken Burns), sıcak renk, toz parçacıkları, vinyet."""

    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        from PIL import Image, ImageEnhance, ImageFilter
        yol = spec.get("dosya")
        img = Image.open(yol).convert("RGB")
        # kapla (cover) + %18 pay (hareket için)
        olcek = max(w / img.width, h / img.height) * 1.18
        img = img.resize((int(img.width * olcek), int(img.height * olcek)), Image.LANCZOS)
        img = ImageEnhance.Color(img).enhance(0.92)
        self.zemin = None
        if img.width < w * 1.05 or img.height < h * 1.05:   # oran çok farklıysa bulanık zemin
            bg = img.resize((int(w * 1.1), int(h * 1.1))).filter(ImageFilter.GaussianBlur(30))
            self.zemin = z.pil_yuzey(bg)
        self.img = z.pil_yuzey(img)
        rng = random.Random(hash(str(yol)) & 0xFFFF)
        self.yon = rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1)])
        self.yakin = rng.choice([True, False])
        self.toz = [(rng.random(), rng.random(), rng.uniform(1, 3.5), rng.uniform(0.15, 0.5)) for _ in range(70)]
        self.vinyet = z.vinyet(w, h, 0.65)

    def _cekimler(self):
        """Faz-115: uzun görsel sahnesi tek Ken Burns ile 10 sn donuk kalıyordu — resim içinde birkaç 'çekim'
        (geniş → detay → başka detay): her cümlede ya da ~3 sn'de bir kamera yumuşak ama belirgin şekilde yeni
        kadraja kayar ve hafifçe 'vurur'."""
        if hasattr(self, "_cek"):
            return self._cek
        rng = random.Random(hash(str(self.s.get("dosya"))) & 0xFFFF)
        anlar = [a for a in (self.s.get("_cumle_anlari") or []) if 0 < a < self.sure - 1.0]
        sinirlar = anlar if anlar else [k * 3.0 for k in range(1, int(self.sure / 3.0) + 1) if k * 3.0 < self.sure - 1.0]
        cek = [(0.0, 1.0, 0.5, 0.5)]
        for b in sinirlar:
            cek.append((b, rng.uniform(1.12, 1.32), rng.uniform(0.3, 0.7), rng.uniform(0.3, 0.7)))
        self._cek = cek
        return cek

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        o = z.yumusak(t / self.sure) * 0.6 + (t / self.sure) * 0.4
        ctx.set_source_rgb(0, 0, 0)
        ctx.paint()
        if self.zemin:
            z.yuzey_ciz(ctx, self.zemin, w / 2, h / 2)
        cek = self._cekimler()
        s = (1.0 + 0.10 * o) if self.yakin else (1.10 - 0.10 * o)
        fx_, fy_ = 0.5 + 0.4 * self.yon[0] * (o - 0.5), 0.5 + 0.4 * self.yon[1] * (o - 0.5)
        if len(cek) > 1:   # çekimler arası yumuşak geçiş + vuruş
            i = max(k for k, c in enumerate(cek) if c[0] <= t)
            onc = cek[i - 1] if i else cek[0]
            f = z.yumusak(min(1.0, (t - cek[i][0]) / 0.7)) if i else 1.0
            zoom = onc[1] + (cek[i][1] - onc[1]) * f
            fx_ = onc[2] + (cek[i][2] - onc[2]) * f
            fy_ = onc[3] + (cek[i][3] - onc[3]) * f
            vur = 0.03 * math.exp(-max(0.0, t - cek[i][0]) / 0.5) if i else 0.0
            s = zoom * (1 + 0.04 * (t - cek[i][0]) / 3.0) + vur   # her çekimde de yavaş yaklaşma
        iw, ih = self.img.get_width() * s, self.img.get_height() * s
        dx = (iw - w) / 2 * 0.9 * (0.5 - fx_) * 2
        dy = (ih - h) / 2 * 0.9 * (0.5 - fy_) * 2
        z.yuzey_ciz(ctx, self.img, w / 2 + dx, h / 2 + dy, 1.0, s)
        fx.isik_supurme(ctx, w, h, u, t, periyot=3.6, alfa=0.16)   # Faz-115: resmin üstünden geçen ışık
        # sıcak renk perdesi
        ctx.set_source_rgba(0.55, 0.35, 0.12, 0.10)
        ctx.paint()
        # toz parçacıkları
        for x0, y0, r, hiz in self.toz:
            x = (x0 * w + t * hiz * 40 * u) % w
            y = (y0 * h - t * hiz * 25 * u) % h
            ctx.arc(x, y, r * u, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 0.92, 0.75, 0.35 * hiz)
            ctx.fill()
        ctx.set_source_surface(self.vinyet, 0, 0)
        ctx.paint()
        self.bilgi_hapi(ctx, t, self.s.get("etiket"))
        self.ust_katman(ctx, t)


def _yuvarlak_resim(yol: str, cap: int) -> cairo.ImageSurface:
    """Kare merkez kırpma → çap boyutunda yüzey (kırpma çizimde daire ile yapılır)."""
    from PIL import Image
    img = Image.open(yol).convert("RGB")
    k = min(img.width, img.height)
    img = img.crop(((img.width - k) // 2, (img.height - k) // 2, (img.width + k) // 2, (img.height + k) // 2))
    return z.pil_yuzey(img.resize((cap, cap), Image.LANCZOS))


class Kanca(Gorsel):
    """Açılış kancası (ilk 1-3 sn): sert yakınlaşma, beyaz flaş, hafif sarsıntı ve ekrana çarpan büyük vurgu metni.
    Görsel yoksa (üretilemediyse) koyu kâğıt zemin üstünde yalnız metin."""

    def __init__(self, spec, w, h, sure):
        if spec.get("dosya") and os.path.exists(spec["dosya"]):
            super().__init__(spec, w, h, sure)
        else:
            Sahne.__init__(self, spec, w, h, sure)
            self.img = None
            self.doku = z.kagit_dokusu(w, h, 5)
            self.vinyet = z.vinyet(w, h, 0.75)

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        ctx.save()
        if t < 0.45:   # sarsıntı
            ctx.translate(math.sin(t * 90) * 9 * u * (1 - t / 0.45), math.cos(t * 70) * 7 * u * (1 - t / 0.45))
        if self.img is not None:
            vurus = z.cikis(z.aralik(t, 0, 0.6))
            s = 1.30 - 0.22 * vurus + 0.05 * z.kis(t / self.sure)
            ctx.set_source_rgb(0, 0, 0)
            ctx.paint()
            z.yuzey_ciz(ctx, self.img, w / 2, h / 2, 1.0, s)
            ctx.set_source_rgba(0.05, 0.03, 0.02, 0.30)
            ctx.paint()
        else:
            ctx.set_source_rgb(0.13, 0.10, 0.08)
            ctx.paint()
            ctx.set_source_surface(self.doku, 0, 0)
            ctx.paint_with_alpha(0.15)
        ctx.set_source_surface(self.vinyet, 0, 0)
        ctx.paint()
        ctx.restore()
        metin = self.s.get("vurgu_metni") or ""
        if metin:
            a = z.zipla(z.aralik(t, 0.25, 0.45))
            ys = z.yazi(z.buyuk(metin), int((96 if self.dikey else 84) * u), "kalin", (1, 0.86, 0.25),
                        kontur=int(7 * u), kontur_renk=(0.08, 0.05, 0.02), golge=int(10 * u), en_genis=int(w * 0.86))
            z.yuzey_ciz(ctx, ys, w / 2, self.kanca_y(), z.kis(a * 1.5), 0.6 + 0.4 * a)
        flas = 1 - z.aralik(t, 0, 0.18)
        if flas > 0:
            ctx.set_source_rgba(1, 1, 1, 0.85 * flas)
            ctx.paint()
        self.ust_katman(ctx, t)


# ====================================================================== ALINTI

class Alinti(Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.kelimeler = str(spec.get("metin", "")).split()
        self.doku = z.kagit_dokusu(w, h, 9)
        self.vinyet = z.vinyet(w, h, 0.7)

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        ctx.set_source_rgb(*z.zemin_renkleri((0.16, 0.12, 0.09), (0.16, 0.12, 0.09), -0.04)[0])   # Faz-139
        ctx.paint()
        ctx.set_source_surface(self.doku, 0, 0)
        ctx.paint_with_alpha(0.12)
        tirnak = z.yazi("“", int(260 * u), "baslik", z.RENK["altin"])
        z.yuzey_ciz(ctx, tirnak, w * 0.18, h * (0.28 if self.dikey else 0.22), 0.6)
        n = len(self.kelimeler)
        k = int(n * z.kis(t / max(0.1, self.sure * 0.75))) + 1
        metin = " ".join(self.kelimeler[:k])
        ys = z.yazi(metin, int(76 * u if self.dikey else 58 * u), "italik", (0.97, 0.93, 0.85), en_genis=int(w * 0.8))
        z.yuzey_ciz(ctx, ys, w / 2, h * 0.47)
        kim = self.s.get("kaynak")
        if kim and k >= n:
            a = z.cikis(z.aralik(t, self.sure * 0.75, 0.5))
            ky = z.yazi("— " + kim, int(34 * u), "orta", z.RENK["altin"])
            z.yuzey_ciz(ctx, ky, w / 2, h * 0.47 + ys.get_height() / 2 + 60 * u, a)
        ctx.set_source_surface(self.vinyet, 0, 0)
        ctx.paint()
        self.ust_katman(ctx, t)


class KlipSahnesi(Sahne):
    """Faz-84: gerçek hareketli klip (hazırlanmış, w×h, 30 fps mp4) — kareler ffmpeg borusundan sırayla okunur.
    Klip sahneden kısaysa son kare çok yavaş yakınlaşmayla sürer. Kanca ise vurgu metni + flaş; değilse etiket."""

    def __init__(self, spec, w, h, sure, fps: int = 30):
        super().__init__(spec, w, h, sure)
        self.fps = fps
        self.boru = None   # ilk karede açılır (uzun videoda onlarca sahne önceden kurulur)
        self.kare_bayt = w * h * 4
        self.kare = None
        self.no = -1
        self.bitti = False
        self.vinyet = z.vinyet(w, h, 0.55)

    def _kareye_git(self, i):
        if self.boru is None:
            import subprocess
            self.boru = subprocess.Popen(["ffmpeg", "-v", "error", "-i", self.s["klip"], "-f", "rawvideo", "-pix_fmt",
                                          "bgra", "-s", f"{self.w}x{self.h}", "-"], stdout=subprocess.PIPE)
        while self.no < i and not self.bitti:
            b = self.boru.stdout.read(self.kare_bayt)
            if len(b) < self.kare_bayt:
                self.bitti = True
                self.boru.stdout.close()
                break
            self.kare = bytearray(b)
            self.no += 1

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        self._kareye_git(int(max(0.0, t) * self.fps))
        ctx.set_source_rgb(0, 0, 0)
        ctx.paint()
        if self.kare is not None:
            srf = cairo.ImageSurface.create_for_data(self.kare, cairo.FORMAT_ARGB32, w, h, w * 4)
            fazla = max(0.0, t - self.no / self.fps) if self.bitti else 0.0
            z.yuzey_ciz(ctx, srf, w / 2, h / 2, 1.0, 1.0 + 0.012 * fazla)
        ctx.set_source_surface(self.vinyet, 0, 0)
        ctx.paint()
        if self.s.get("tur") == "kanca" and self.s.get("vurgu_metni"):
            a = z.zipla(z.aralik(t, 0.25, 0.45))
            ys = z.yazi(z.buyuk(self.s["vurgu_metni"]), int((96 if self.dikey else 84) * u), "kalin", (1, 0.86, 0.25),
                        kontur=int(7 * u), kontur_renk=(0.08, 0.05, 0.02), golge=int(10 * u), en_genis=int(w * 0.86))
            z.yuzey_ciz(ctx, ys, w / 2, self.kanca_y(), z.kis(a * 1.5), 0.6 + 0.4 * a)
            flas = 1 - z.aralik(t, 0, 0.18)
            if flas > 0:
                ctx.set_source_rgba(1, 1, 1, 0.85 * flas)
                ctx.paint()
        else:
            self.bilgi_hapi(ctx, t, self.s.get("etiket"))
        self.ust_katman(ctx, t)

    def __del__(self):
        try:
            if self.boru is not None:
                self.boru.kill()
        except Exception:   # noqa: BLE001
            pass


TURLER = {"harita": Harita, "kart": Kart, "zaman": Zaman, "karsilastirma": Karsilastirma, "gorsel": Gorsel,
          "alinti": Alinti, "kanca": Kanca}


def sahne(spec: dict, w: int, h: int, sure: float) -> Sahne:
    tur = spec.get("tur")
    if tur in ("kanca", "gorsel") and spec.get("klip") and os.path.exists(spec["klip"]):   # Faz-84: gerçek hareket
        return KlipSahnesi(spec, w, h, sure)
    if tur not in TURLER:
        raise ValueError(f"bilinmeyen sahne türü: {tur!r} (geçerli: {', '.join(TURLER)})")
    return TURLER[tur](spec, w, h, sure)
