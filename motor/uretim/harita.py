"""Taktik harita anlatımı (konudan bağımsız; kendi yazımımız). Konu verisindeki 'harita' bloğundan (arazi, birlikler,
evreler) senaryonun 'harita' niyetli cümlesine animasyonlu harita çekimi üretir.

- Görünüm: eski el yazması harita dokusu (prosedürel kâğıt, tepe gölgelemesi, dere/yol çizgileri, yer adları).
- Birlikler: askerî harita simgeleri (piyade ×, süvari ⟋, top ●), taraf rengiyle; önceki evredeki yerinden bu evredeki
  yerine kayar; 'durum: dagildi' birlik solar ve üstü çizilir.
- Oklar: saldırı (dolu), geri çekilme/kaçış (kesikli); çekim boyunca uçtan uca çizilerek ilerler.
- Kamera: evrenin odak noktasına yavaş yaklaşma (çekim sonunda sinematik sahneye geçişe hazır).
- Etiketler (Faz-73): birlik ve tepe adları evrenin son dizilişine göre bir kez yerleştirilir (aday konumlar: kutunun
  altı/üstü/yanları, artan boşlukla); başka bir kutunun, okun, etiketin, sabit yer adının ya da görünür alan dışının
  üstüne binmeyen ilk/en iyi aday seçilir. Etiket birlikle birlikte kayar (titreşmez), oklardan sonra çizilir.
- Ölçek temsilîdir (km ızgarası şematik): kaynakta verilen diziliş ve hareket yönleri gösterilir, uydurulmaz.

Çıktı: plan çözünürlüğünde (1080x1920, 30 fps) H.264 mp4. CPU; ~0,1 sn/kare.
"""
from __future__ import annotations

import colorsys
import math
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
FONT_I = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"
FONT_N = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
YATAY_TUVAL = 1.5   # Faz-62c: 16:9 haritanın çizim tuvali çarpanı
S = 2   # iç çizim çarpanı (kenar yumuşatma için 2x çizilip küçültülür)
ETIKET_BOY = 24
ETIKET_BOSLUK = 12   # kutu kenarı ile etiket arasındaki en az boşluk (1x piksel)
FONT_UI = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_UI_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_OLCUM = ImageDraw.Draw(Image.new("RGBA", (8, 8)))


# Faz-74: başlıkta ham sistem/kaynak doğrulama notu gösterilmez ("(tarih tartışmalı)", "(yaklaşık)", "(kaynak: …)")
_SISTEM_NOTU = re.compile(r"\s*[\(\[][^\)\]]*(tart[ıi][sş]mal|yakla[sş][ıi]k|belirsiz|kaynak|do[gğ]rula|kesin de[gğ]il|"
                          r"tahmin|approx|uncertain|disputed|verify|ca\.)[^\)\]]*[\)\]]", re.IGNORECASE)


# Faz-75: taktik yayları (hilal / kıskaç / kuşatma) yalnız harita verisinde DOĞRULANMIŞ taktik varsa çizilir
TAKTIK_TURLERI = ("hilal", "kiskac", "kusatma")
PULSE_PERIYOT_SN = 1.2


def taktik_dogrulandi(veri: dict, tur: str | None = None) -> bool:
    t = veri.get("taktik") if isinstance(veri, dict) else None
    if not isinstance(t, dict) or t.get("dogrulandi") is not True or t.get("tur") not in TAKTIK_TURLERI:
        return False
    if not str(t.get("kaynak") or "").strip():
        return False
    return tur is None or tur == t["tur"]


def cizilecek_oklar(veri: dict, evre: dict) -> list[dict]:
    """Evre okları; doğrulanmamış taktik yayı UYDURULMAZ: yalnız genel ilerleme yönüne (ilk → son nokta, düz
    saldırı oku) indirilir. Doğrulanmış taktikte bile türü farklı yay (ör. veri 'hilal' doğrularken 'kusatma') düzleşir."""
    out = []
    for o in evre.get("oklar") or []:
        t = o.get("tur", "saldiri")
        if t in TAKTIK_TURLERI and not taktik_dogrulandi(veri, t):
            out.append({"taraf": o["taraf"], "tur": "saldiri", "yol": [o["yol"][0], o["yol"][-1]], "duzlestirildi": True})
        else:
            out.append(o)
    return out


def carpisma_noktasi(evre: dict) -> list[float] | None:
    """Faz-75: çarpışma noktası (km) — yalnız evre verisinden: açık 'carpisma_km' alanı ya da (evrede saldırı oku
    varsa) karşı tarafların birbirine en yakın iki birliğinin orta noktası. Uydurulmaz: veri yetmezse None."""
    c = evre.get("carpisma_km")
    if isinstance(c, list) and len(c) == 2 and all(isinstance(x, (int, float)) for x in c):
        return [float(c[0]), float(c[1])]
    if not any(o.get("tur", "saldiri") in ("saldiri",) + TAKTIK_TURLERI for o in evre.get("oklar") or []):
        return None
    bs = [b for b in evre.get("birlikler") or [] if b.get("tur") != "karargah" and not b.get("dagildi")]
    uclar = [o["yol"][-1] for o in evre.get("oklar") or [] if o.get("tur", "saldiri") in ("saldiri",) + TAKTIK_TURLERI
             and o.get("yol")]
    hedef = (sum(p[0] for p in uclar) / len(uclar), sum(p[1] for p in uclar) / len(uclar))
    en, en_d = None, None
    for i, a in enumerate(bs):
        for b in bs[i + 1:]:
            if a["taraf"] == b["taraf"]:
                continue
            m = ((a["konum"][0] + b["konum"][0]) / 2, (a["konum"][1] + b["konum"][1]) / 2)
            d = math.dist(a["konum"], b["konum"]) + 0.5 * math.dist(m, hedef)   # okların buluştuğu yere yakın çift
            if en_d is None or d < en_d:
                en, en_d = m, d
    return [round(en[0], 3), round(en[1], 3)] if en else None


def taktik_evresi(veri: dict) -> str | None:
    """Doğrulanmış taktiğin (ör. hilal) yaylarının çizildiği ilk evre; doğrulanmış taktik yoksa None."""
    if not taktik_dogrulandi(veri):
        return None
    t = veri["taktik"]["tur"]
    return next((e["id"] for e in veri.get("evreler") or [] if any(o.get("tur") == t for o in e.get("oklar") or [])), None)


def evre_dizisi(veri: dict, evre: str) -> list[str]:
    """Faz-75b: tek harita çekiminde gösterilecek evre dizisi. Doğrulanmış çok evreli taktikte (çarpışma → kuşatma)
    harita tek kareyle yetinmez: istenen evre taktik evresinden önceyse dizi [evre, taktik evresi]; istenen evre taktik
    evresiyse önüne son çarpışma evresi eklenir. Doğrulanmış taktik yoksa yalnız [evre]."""
    ids = [e["id"] for e in veri.get("evreler") or []]
    t = taktik_evresi(veri)
    if not t or evre not in ids:
        return [evre]
    if ids.index(evre) < ids.index(t):
        dizi = [evre, t]
        if carpisma_noktasi(evre_bul(veri, evre)[0]) is None:   # istenen evrede çarpışma yoksa araya çarpışma evresi
            c = next((i for i in ids[ids.index(evre) + 1: ids.index(t)]
                      if carpisma_noktasi(evre_bul(veri, i)[0]) is not None), None)
            dizi = [evre, c, t] if c else dizi
        return dizi
    if evre == t:
        c = next((i for i in reversed(ids[: ids.index(t)]) if carpisma_noktasi(evre_bul(veri, i)[0]) is not None), None)
        return [c, t] if c else [t]
    return [evre]


def harita_zorunlulugu(plan: dict, konu: dict) -> list[str]:
    """Faz-75b Hard QA (sinematik Shorts): savaş konusunda en az bir taktik harita çekimi şart; konu haritasında
    doğrulanmış çok evreli taktik varsa bir harita çekimi hem çarpışma evresini hem taktik (ör. hilal) evresini içermeli."""
    from motor.uretim import kunye
    if not kunye.savas_konusu_mu(konu):
        return []
    v = konu.get("harita")
    if not v or not v.get("evreler"):
        return ["savaş konusu: taktik harita verisi yok — harita sahnesi üretilemez (harita zorunlu)"]
    hc = [c for c in plan.get("cekimler") or [] if c.get("tur") == "harita" and c.get("harita")]
    if not hc:
        return ["savaş konusu: planda taktik harita sahnesi yok (harita zorunlu)"]
    t = taktik_evresi(v)
    if t:
        ok = False
        for c in hc:
            dizi = c["harita"].get("evreler") or [c["harita"]["evre"]]
            if t in dizi and any(carpisma_noktasi(evre_bul(v, e)[0]) is not None for e in dizi):
                ok = True
        if not ok:
            return [f"doğrulanmış {v['taktik']['tur']} taktiği: harita çekimi çarpışma + taktik evresini ({t}) birlikte "
                    "göstermiyor (tek kare yetmez)"]
    return []


def temiz_baslik(metin: str | None) -> str:
    """Harita başlığı yalnız temiz yer ve tarih gösterir: parantez içi sistem/kaynak notları atılır."""
    if not metin:
        return ""
    return re.sub(r"\s{2,}", " ", _SISTEM_NOTU.sub("", metin)).strip(" ·-—")


def _kesisim(a, b) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0


def _nokta_kutu_uzaklik(p, r) -> float:
    dx = max(r[0] - p[0], 0, p[0] - r[2])
    dy = max(r[1] - p[1], 0, p[1] - r[3])
    return math.hypot(dx, dy)


def _goruntu(a: np.ndarray) -> Image.Image:
    """uint8 dizisinden PIL görüntüsü (gri ya da RGB)."""
    a = np.ascontiguousarray(a)
    return Image.frombytes("L" if a.ndim == 2 else "RGB", (a.shape[1], a.shape[0]), a.tobytes())


def _fbm(w: int, h: int, tohum: int, oktav: int = 5) -> np.ndarray:
    g = np.random.default_rng(tohum)
    out = np.zeros((h, w), np.float32)
    a = 1.0
    for o in range(oktav):
        n = 4 * 2 ** o
        k = g.random((n + 1, n + 1)).astype(np.float32)
        img = _goruntu((k * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += a * (np.asarray(img, np.float32) / 255.0)
        a *= 0.5
    return out / (2 - 2 ** (1 - oktav))


class Harita:
    def __init__(self, veri: dict, boyut=(1080, 1920), tema: str = "stratejik"):
        self.v = veri
        self.tema = str(tema or "stratejik").strip().lower()
        if self.tema not in ("stratejik", "parşömen", "parsome"):
            raise ValueError(f"bilinmeyen harita teması: {tema!r} (stratejik/parşömen)")
        if self.tema == "parsome":
            self.tema = "parşömen"
        self.W, self.H = boyut[0] * S, boyut[1] * S
        self.alan = veri.get("alan_km", [10.0, 10.0])
        # Tam kadraj harita: genişlik alana oturur, dikeyde alanın üstü/altı da arazi olarak sürer (9:16)
        olcek = self.W / (self.alan[0] * 1.08)
        self.olcek = olcek
        self.x0 = (self.W - self.alan[0] * olcek) / 2
        self.y0 = (self.H - self.alan[1] * olcek) / 2 + self.H * 0.02
        if self.W > self.H:   # Faz-62c yatay (16:9): alan başlık bandının (üst %17) altına sığdırılır; dikey yol değişmez
            bas, son = self.H * 0.17, self.H * 0.95
            olcek = min(self.W / (self.alan[0] * 1.08), (son - bas) / (self.alan[1] * 1.04))
            self.olcek = olcek
            self.x0 = (self.W - self.alan[0] * olcek) / 2
            self.y0 = bas + ((son - bas) - self.alan[1] * olcek) / 2
        self._sabit_engeller: list[tuple] = []   # taban üzerindeki yazı/işaretlerin kutuları (etiketler kaçınır)
        self._kayit = False
        self._yerlesim: dict = {}
        self.taban = self._taban()

    def p(self, xy) -> tuple[float, float]:
        """km (x doğu, y kuzey) → piksel (2x)."""
        return self.x0 + xy[0] * self.olcek, self.y0 + (self.alan[1] - xy[1]) * self.olcek

    def _yukseklik(self, w, h) -> np.ndarray:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        z = np.zeros((h, w), np.float32)
        for t in self.v.get("arazi", {}).get("tepeler", []):
            cx, cy = self.p(t["merkez"])
            r = t["yaricap_km"] * self.olcek
            z += t.get("yukseklik", 1.0) * np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * (r * 0.6) ** 2)))
        return z + 0.03 * _fbm(w, h, 11, 4)


    def _stratejik_takim_rengi(self, taraf: str) -> tuple[int, int, int]:
        """Verilen taraf rengini harita katmanında daha okunur, doygun bir HUD rengine taşır."""
        if taraf in getattr(self, "_stratejik_renkler", {}):
            return self._stratejik_renkler[taraf]
        ham = self.v["taraflar"][taraf]["renk"]
        rgb = tuple(max(0.0, min(1.0, float(x))) for x in ham[:3])
        hue, light, sat = colorsys.rgb_to_hls(*rgb)
        light = max(0.38, min(0.52, light * 1.22))
        sat = max(0.68, min(0.88, sat * 1.12))
        return tuple(round(255 * x) for x in colorsys.hls_to_rgb(hue, light, sat))

    def _taban_stratejik(self) -> Image.Image:
        """Koyu modern savaş haritası: iki tarafın kontrol alanı, hareket cephesi ve topoğrafik doku."""
        w, h = self.W, self.H
        self._kayit = True
        self._sabit_engeller = []

        # Büyük diziler yerine düşük çözünürlüklü fraktal doku üretilir ve kare boyutuna büyütülür.
        kucuk = _fbm(max(32, w // 10), max(32, h // 10), 91, 5)
        doku = np.asarray(
            _goruntu((kucuk * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC),
            dtype=np.float32,
        ) / 255.0

        taraflar = list(self.v.get("taraflar", {}))
        baslangic = (self.v.get("evreler") or [{}])[0]
        ortalamalar = {}
        for taraf in taraflar:
            ys = [float(b["konum"][1]) for b in baslangic.get("birlikler", []) if b.get("taraf") == taraf]
            ortalamalar[taraf] = float(np.mean(ys)) if ys else self.alan[1] / 2
        sirali = sorted(taraflar, key=lambda t: (ortalamalar[t], t), reverse=True)
        ust_takim = sirali[0] if sirali else None
        alt_takim = sirali[-1] if len(sirali) > 1 else ust_takim
        self._stratejik_renkler = {
            t: self._stratejik_takim_rengi(t) for t in taraflar
        }

        # Cephe çizgisi tarafların ilk konumlarının orta noktasından çıkarılır; tarihî olmayan sınır uydurulmaz.
        orta = (ortalamalar.get(ust_takim, self.alan[1] * 0.7) +
                ortalamalar.get(alt_takim, self.alan[1] * 0.3)) / 2
        rng = np.random.default_rng(1473)
        dalga = rng.uniform(-0.12, 0.12, 81)
        sinir = []
        for i in range(81):
            xkm = self.alan[0] * i / 80
            ykm = orta + 0.23 * math.sin(xkm * 1.15) + 0.11 * math.sin(xkm * 2.7 + 0.6) + float(dalga[i])
            sinir.append(self.p((xkm, ykm)))
        self._stratejik_sinir = sinir
        # Cephe çizgisi iki yan kenara da uzatılır; kontrol bölgeleri 9:16 kadrajın tamamını doldurur.
        sinir_x = np.asarray([p[0] for p in sinir], dtype=np.float32)
        sinir_y = np.asarray([p[1] for p in sinir], dtype=np.float32)
        ekran_x = np.arange(w, dtype=np.float32)
        ekran_sinir_y = np.interp(ekran_x, sinir_x, sinir_y,
                                  left=float(sinir_y[0]), right=float(sinir_y[-1]))
        ust = np.arange(h, dtype=np.float32)[:, None] < ekran_sinir_y[None, :]

        ust_rgb = np.asarray(self._stratejik_renkler.get(ust_takim, (27, 76, 127)), dtype=np.float32)
        alt_rgb = np.asarray(self._stratejik_renkler.get(alt_takim, (176, 48, 63)), dtype=np.float32)
        # Hafif ışık farkı haritayı düz bir renk bloğu olmaktan çıkarır.
        golge = 0.78 + 0.30 * doku
        parlak = np.clip(0.95 + (doku - 0.5) * 0.28, 0.82, 1.08)
        rgb = np.empty((h, w, 3), dtype=np.float32)
        rgb[ust] = ust_rgb[None, :] * golge[ust, None] * parlak[ust, None]
        rgb[~ust] = alt_rgb[None, :] * golge[~ust, None] * parlak[~ust, None]
        # Kıyı/cephe derinliği için çok hafif koyu kenar gölgesi.
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        kenar = np.minimum.reduce((xx / max(1, w), (w - xx) / max(1, w),
                                   yy / max(1, h), (h - yy) / max(1, h)))
        rgb *= (0.88 + 0.12 * np.clip(kenar * 5.0, 0, 1))[..., None]
        im = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
        d = ImageDraw.Draw(im, "RGBA")

        # Cephe sınırının iki ucunu da tuval kenarına uzat: iki kontrol alanı kadrajın tamamını kaplar.
        sinir_tam = [(0.0, sinir[0][1]), *sinir, (float(w - 1), sinir[-1][1])]
        ust_renk = tuple(int(x) for x in ust_rgb)
        alt_renk = tuple(int(x) for x in alt_rgb)
        d.polygon([(0, 0), (w - 1, 0), *reversed(sinir_tam)], fill=(*ust_renk, 255))
        d.polygon([*sinir_tam, (w - 1, h - 1), (0, h - 1)], fill=(*alt_renk, 255))

        # Çok düşük kontrastlı koordinat ızgarası ve topoğrafya çizgileri.
        for i in range(-2, int(self.alan[0]) + 3):
            x, _ = self.p((i, 0))
            d.line([(x, 0), (x, h)], fill=(160, 205, 233, 22), width=S)
        for j in range(-10, int(self.alan[1]) + 11):
            _, y = self.p((0, j))
            d.line([(0, y), (w, y)], fill=(160, 205, 233, 22), width=S)

        # Önce karanlık gölge, sonra ince altın cephe çizgisi.
        d.line(sinir, fill=(5, 12, 29, 235), width=13 * S, joint="curve")
        d.line(sinir, fill=(246, 205, 92, 225), width=3 * S, joint="curve")
        for i in range(len(sinir) - 1):
            if i % 3 == 0:
                d.line([sinir[i], sinir[i + 1]], fill=(255, 238, 169, 235), width=2 * S)

        # Nehirler ve yer işaretleri mevcut konu verisinden çizilir.
        for su in self.v.get("arazi", {}).get("dereler", []):
            pts = [self.p(q) for q in su.get("noktalar", [])]
            if len(pts) >= 2:
                d.line(pts, fill=(24, 111, 162, 205), width=max(3 * S, int(su.get("genislik", 5) * S)), joint="curve")
                d.line(pts, fill=(105, 210, 234, 125), width=2 * S, joint="curve")
                if su.get("ad"):
                    self._yazi(d, pts[len(pts) // 2], su["ad"], 22, (225, 240, 252, 255), FONT_UI_B,
                               ofset=(0, -18 * S))
        for yer in self.v.get("arazi", {}).get("yerler", []):
            px, py = self.p(yer["konum"])
            d.ellipse([px - 9 * S, py - 9 * S, px + 9 * S, py + 9 * S],
                      fill=(248, 205, 91, 255), outline=(12, 25, 46, 255), width=2 * S)
            self._sabit_engeller.append((px - 11 * S, py - 11 * S, px + 11 * S, py + 11 * S))
            self._yazi(d, (px, py), yer["ad"], 22, (238, 245, 255, 255), FONT_UI_B,
                       ofset=(0, 23 * S))

        # Dört köşede hafif HUD kararması; metinler ve simgeler sonradan çizilir.
        for y in range(h):
            a = int(30 * max(0.0, 1.0 - min(y, h - y) / (h * 0.24)))
            if a:
                d.line([(0, y), (w, y)], fill=(3, 10, 23, a), width=1)
        self._kayit = False
        return im

    def _taban(self) -> Image.Image:
        if self.tema == "stratejik":
            return self._taban_stratejik()
        w, h = self.W, self.H
        kagit = _fbm(w // 4, h // 4, 3, 6)
        kagit = np.asarray(_goruntu((kagit * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255.0
        renk = np.array([226, 211, 176], np.float32)[None, None, :] * (0.9 + 0.16 * kagit[..., None])
        # tepe gölgelemesi (kuzeybatıdan ışık) ve eş yükselti çizgileri
        z = self._yukseklik(w // 2, h // 2)
        gy, gx = np.gradient(z)
        isik = np.clip(0.5 - (gx * -1 + gy * -1) * 55.0, 0, 1)
        isik = np.asarray(_goruntu((isik * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255.0
        zb = np.asarray(_goruntu((np.clip(z / max(z.max(), 1e-3), 0, 1) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255.0
        renk *= (0.82 + 0.3 * isik[..., None]) * (1 - 0.08 * zb[..., None])
        es = (np.abs(np.sin(zb * 34.0)) < 0.05) & (zb > 0.22)
        renk[es] *= 0.86
        # kenar kararması (eski kâğıt)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        kk = np.minimum(np.minimum(xx, w - xx) / w, np.minimum(yy, h - yy) / h)
        renk *= np.clip(0.72 + kk[..., None] * 3.2, 0, 1)
        im = _goruntu(np.clip(renk, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im, "RGBA")
        self._kayit = True
        # dereler / nehirler, yollar
        for s in self.v.get("arazi", {}).get("dereler", []):
            pts = [self.p(q) for q in s["noktalar"]]
            d.line(pts, fill=(78, 104, 128, 230), width=int(s.get("genislik", 5) * S), joint="curve")
            if s.get("ad"):
                self._yazi(d, pts[len(pts) // 2], s["ad"], 30, (60, 82, 104, 255), FONT_I, ofset=(0, -28 * S))
        for s in self.v.get("arazi", {}).get("yollar", []):
            pts = [self.p(q) for q in s["noktalar"]]
            for i in range(len(pts) - 1):
                self._kesikli(d, pts[i], pts[i + 1], (120, 92, 60, 200), 3 * S, 14 * S)
        # tepe adları tabana çizilmez: evreye göre birlik etiketleriyle birlikte yerleştirilir (Faz-73)
        for y in self.v.get("arazi", {}).get("yerler", []):
            px, py = self.p(y["konum"])
            d.ellipse([px - 7 * S, py - 7 * S, px + 7 * S, py + 7 * S], fill=(70, 50, 34, 255))
            self._sabit_engeller.append((px - 7 * S, py - 7 * S, px + 7 * S, py + 7 * S))
            self._yazi(d, (px, py), y["ad"], 30, (60, 42, 28, 255), FONT, ofset=(0, 26 * S))
        # şematik km ızgarası (tüm tuval)
        for i in range(-3, int(self.alan[0]) + 4):
            x, _ = self.p((i, 0))
            d.line([(x, 0), (x, self.H)], fill=(120, 96, 66, 24), width=S)
        for j in range(-8, int(self.alan[1]) + 9):
            _, y = self.p((0, j))
            d.line([(0, y), (self.W, y)], fill=(120, 96, 66, 24), width=S)
        # kuzey oku
        nx, ny = self.W - 80 * S, self.H * 0.2
        d.polygon([(nx, ny - 40 * S), (nx - 16 * S, ny + 14 * S), (nx, ny + 4 * S), (nx + 16 * S, ny + 14 * S)], fill=(70, 50, 34, 230))
        self._yazi(d, (nx, ny + 34 * S), "K", 30, (70, 50, 34, 255), FONT)
        self._sabit_engeller.append((nx - 20 * S, ny - 40 * S, nx + 20 * S, ny + 50 * S))
        self._kayit = False
        return im

    # ---------------------------------------------------------------- çizim yardımcıları
    def metin_kutusu(self, xy, metin, boy, font=FONT) -> tuple:
        """Yazının (gölge kenarı dahil) piksel kutusu, merkez xy."""
        if self.tema == "stratejik" and font in (FONT, FONT_I):
            font = FONT_UI_B
        f = ImageFont.truetype(font, int(boy * S))
        return _OLCUM.textbbox(xy, metin, font=f, anchor="mm",
                               stroke_width=0 if self.tema == "stratejik" else 3 * S)

    def _yazi(self, d, xy, metin, boy, renk, font=FONT, ofset=(0, 0), golge=True):
        if self.tema == "stratejik":
            if font in (FONT, FONT_I):
                font = FONT_UI_B
            f = ImageFont.truetype(font, int(boy * S))
            x, y = xy[0] + ofset[0], xy[1] + ofset[1]
            kutu = self.metin_kutusu((x, y), metin, boy, font)
            if self._kayit:
                self._sabit_engeller.append(kutu)
            pad = 9 * S
            d.rounded_rectangle((kutu[0] - pad, kutu[1] - 5 * S, kutu[2] + pad, kutu[3] + 5 * S),
                                radius=8 * S, fill=(5, 16, 34, 190),
                                outline=(202, 218, 237, 110), width=S)
            d.text((x, y), metin, font=f, fill=(240, 247, 255, renk[3] if len(renk) > 3 else 255), anchor="mm")
            return
        f = ImageFont.truetype(font, int(boy * S))
        x, y = xy[0] + ofset[0], xy[1] + ofset[1]
        if self._kayit:
            self._sabit_engeller.append(self.metin_kutusu((x, y), metin, boy, font))
        if golge:
            d.text((x, y), metin, font=f, fill=(240, 230, 205, 170), anchor="mm", stroke_width=3 * S, stroke_fill=(240, 230, 205, 150))
        d.text((x, y), metin, font=f, fill=renk, anchor="mm")

    def _kesikli(self, d, a, b, renk, gen, adim):
        L = math.dist(a, b)
        n = max(1, int(L / adim))
        for i in range(0, n, 2):
            t0, t1 = i / n, min(1, (i + 1) / n)
            d.line([(a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0), (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)],
                   fill=renk, width=gen)

    def _renk(self, taraf, a=255):
        if self.tema == "stratejik":
            r = self._stratejik_takim_rengi(taraf)
            return (r[0], r[1], r[2], a)
        r = self.v["taraflar"][taraf]["renk"]
        return (int(r[0] * 255), int(r[1] * 255), int(r[2] * 255), a)

    def kutu_boyu(self, b) -> tuple[float, float]:
        if self.tema == "stratejik":
            boy = 76 if b.get("tur") == "karargah" else 62
            return boy * S * b.get("buyukluk", 1.0), boy * S * b.get("buyukluk", 1.0)
        return 104 * S * b.get("buyukluk", 1.0), 56 * S * b.get("buyukluk", 1.0)

    def _birlik_stratejik(self, d, b, konum, gorunur=1.0, etiket=True):
        px, py = self.p(konum)
        boy = float(b.get("buyukluk", 1.0))
        komuta = b.get("tur") == "karargah"
        r = (37 if komuta else 29) * S * boy
        alfa = max(0, min(255, int(255 * gorunur)))
        renk = self._renk(b["taraf"], alfa)
        golge = (2, 8, 20, int(160 * gorunur))
        d.ellipse((px-r-5*S, py-r-2*S, px+r+5*S, py+r+8*S), fill=golge)
        if komuta:
            d.ellipse((px-r-12*S, py-r-12*S, px+r+12*S, py+r+12*S),
                      outline=(255, 221, 121, int(210 * gorunur)), width=3*S)
        d.ellipse((px-r, py-r, px+r, py+r), fill=(8, 20, 40, alfa),
                  outline=(235, 243, 255, alfa), width=4*S)
        ic = r - 6*S
        d.ellipse((px-ic, py-ic, px+ic, py+ic), fill=renk,
                  outline=(7, 16, 32, alfa), width=2*S)
        tur = b.get("tur", "piyade")
        beyaz = (246, 249, 255, alfa)
        if tur == "karargah":
            # Komuta simgesi: taç ve yıldız, uzaktan da okunur.
            tac = [(px-r*0.58, py-r*0.10), (px-r*0.48, py-r*0.58),
                   (px-r*0.12, py-r*0.30), (px, py-r*0.68),
                   (px+r*0.16, py-r*0.30), (px+r*0.50, py-r*0.58),
                   (px+r*0.60, py-r*0.10)]
            d.polygon(tac, fill=(255, 218, 104, alfa), outline=(27, 25, 35, alfa))
            d.rectangle((px-r*0.58, py-r*0.06, px+r*0.60, py+r*0.15),
                        fill=(255, 218, 104, alfa), outline=(27, 25, 35, alfa), width=S)
            d.ellipse((px-8*S, py+4*S, px+8*S, py+20*S), fill=beyaz)
        elif tur == "suvari":
            d.polygon([(px, py-r*0.58), (px+r*0.46, py), (px, py+r*0.58), (px-r*0.46, py)],
                      fill=beyaz, outline=(17, 28, 45, alfa))
            d.line((px-r*0.28, py, px+r*0.28, py), fill=renk, width=3*S)
        elif tur == "top":
            d.ellipse((px-r*0.43, py-r*0.43, px+r*0.43, py+r*0.43),
                      outline=beyaz, width=5*S)
            d.ellipse((px-7*S, py-7*S, px+7*S, py+7*S), fill=beyaz)
        else:
            kalkan = [(px, py-r*0.55), (px+r*0.44, py-r*0.30),
                      (px+r*0.36, py+r*0.24), (px, py+r*0.58),
                      (px-r*0.36, py+r*0.24), (px-r*0.44, py-r*0.30)]
            d.polygon(kalkan, fill=beyaz, outline=(17, 28, 45, alfa))
            d.line((px-r*0.23, py-r*0.20, px+r*0.23, py+r*0.20), fill=renk, width=4*S)
            d.line((px-r*0.23, py+r*0.20, px+r*0.23, py-r*0.20), fill=renk, width=4*S)
        if b.get("dagildi") and gorunur < 1.0:
            d.line((px-r*0.75, py-r*0.75, px+r*0.75, py+r*0.75),
                   fill=(255, 90, 93, int(235 * (1 - gorunur) + 100)), width=5*S)
        if b.get("ad") and etiket:
            self._yazi(d, (px, py+r+18*S), b["ad"], ETIKET_BOY, (240, 247, 255, alfa), FONT_UI_B)

    def _ok_stratejik(self, d, o, ilerleme):
        egri, _ = self.ok_noktalari(o)
        n = max(2, int(len(egri) * max(0.0, min(1.0, ilerleme))))
        egri = egri[:n]
        if len(egri) < 2:
            return
        kesik = o.get("tur") in ("geri_cekilme", "kacis")
        gen = 20 * S if not kesik else 13 * S
        renk = self._renk(o["taraf"], 242)
        for i in range(len(egri) - 1):
            if kesik and (i // 4) % 2:
                continue
            d.line((egri[i], egri[i+1]), fill=(2, 9, 22, 225), width=gen+8*S)
        for i in range(len(egri) - 1):
            if kesik and (i // 4) % 2:
                continue
            t = i / max(1, len(egri)-1)
            d.line((egri[i], egri[i+1]), fill=renk, width=max(3*S, int(gen*(0.65+0.35*t))))
        (x1, y1), (x0, y0) = egri[-1], egri[max(0, len(egri)-4)]
        a = math.atan2(y1-y0, x1-x0)
        L, B = gen*2.7, gen*1.65
        uc = [(x1+math.cos(a)*L*.5, y1+math.sin(a)*L*.5),
              (x1-math.cos(a)*L*.5+math.cos(a+math.pi/2)*B,
               y1-math.sin(a)*L*.5+math.sin(a+math.pi/2)*B),
              (x1-math.cos(a)*L*.5-math.cos(a+math.pi/2)*B,
               y1-math.sin(a)*L*.5-math.sin(a+math.pi/2)*B)]
        d.polygon(uc, fill=renk, outline=(5, 13, 27, 245), width=3*S)

    def birlik_kutusu(self, b, konum) -> tuple:
        """Simge kutusu (karargâh bayrağı ve cephe noktası dahil)."""
        px, py = self.p(konum)
        w, h = self.kutu_boyu(b)
        ust = 24 * S if b.get("tur") == "karargah" else 8 * S
        return (px - w / 2 - 4 * S, py - h / 2 - ust, px + w / 2 + 4 * S, py + h / 2 + 8 * S)

    def birlik(self, d, b, konum, gorunur=1.0, etiket=True):
        if self.tema == "stratejik":
            self._birlik_stratejik(d, b, konum, gorunur, etiket)
            return
        px, py = self.p(konum)
        w, h = self.kutu_boyu(b)
        a = int(255 * gorunur)
        dolgu = self._renk(b["taraf"], int(215 * gorunur))
        kenar = (40, 28, 20, a)
        yon = math.radians(b.get("yon_derece", 0))
        # birlik yönü: ön kenarda kalın çizgi (cephe)
        d.rectangle([px - w / 2, py - h / 2, px + w / 2, py + h / 2], fill=dolgu, outline=kenar, width=3 * S)
        tur = b.get("tur", "piyade")
        if tur == "piyade":
            d.line([(px - w / 2, py - h / 2), (px + w / 2, py + h / 2)], fill=kenar, width=3 * S)
            d.line([(px - w / 2, py + h / 2), (px + w / 2, py - h / 2)], fill=kenar, width=3 * S)
        elif tur == "suvari":
            d.line([(px - w / 2, py + h / 2), (px + w / 2, py - h / 2)], fill=kenar, width=3 * S)
        elif tur == "top":
            d.ellipse([px - 10 * S, py - 10 * S, px + 10 * S, py + 10 * S], fill=kenar)
        elif tur == "karargah":
            d.line([(px - w / 2, py), (px + w / 2, py)], fill=kenar, width=3 * S)
            d.line([(px - w / 2 + 6 * S, py - h / 2 - 22 * S), (px - w / 2 + 6 * S, py - h / 2)], fill=kenar, width=3 * S)
            d.polygon([(px - w / 2 + 6 * S, py - h / 2 - 22 * S), (px - w / 2 + 34 * S, py - h / 2 - 15 * S), (px - w / 2 + 6 * S, py - h / 2 - 8 * S)],
                      fill=self._renk(b["taraf"], a))
        cx, cy = px + math.sin(yon) * h * 0.62, py - math.cos(yon) * h * 0.62
        d.ellipse([cx - 6 * S, cy - 6 * S, cx + 6 * S, cy + 6 * S], fill=kenar)
        if b.get("dagildi") and gorunur < 1.0:
            d.line([(px - w * 0.7, py - h * 0.9), (px + w * 0.7, py + h * 0.9)], fill=(140, 20, 16, int(255 * (1 - gorunur) + 120)), width=6 * S)
        if b.get("ad") and etiket:   # eski yerleşim (yalnız doğrudan çağrılarda); kare() etiket_yerlesimi kullanır
            self._yazi(d, (px, py + h / 2 + 24 * S), b["ad"], ETIKET_BOY, (40, 28, 20, a), FONT)

    def ok_noktalari(self, o) -> tuple[list, float]:
        """Okun tam gövdesi (piksel noktaları) ve gövde yarıçapı (kenar çizgisi dahil)."""
        gen = 22 * S if o.get("tur", "saldiri") in ("saldiri",) + TAKTIK_TURLERI else 12 * S
        return _catmull([self.p(q) for q in o["yol"]], 24), gen / 2 + 4 * S

    def gorunur_alan(self, evre) -> tuple:
        """Son karedeki görünür harita alanı (kamera yaklaşması), başlık bandı ve lejant bandı hariç."""
        z = 1.10
        odak = self.p(evre.get("odak_km", [self.alan[0] / 2, self.alan[1] / 2]))
        cx = self.W / 2 + (odak[0] - self.W / 2) * 0.35
        cy = self.H / 2 + (odak[1] - self.H / 2) * 0.35
        w, hh = self.W / z, self.H / z
        x0 = min(max(cx - w / 2, 0), self.W - w)
        y0 = min(max(cy - hh / 2, 0), self.H - hh)
        return (x0 + 8 * S, y0 + hh * 0.18, x0 + w - 8 * S, y0 + hh * 0.85)

    def etiket_yerlesimi(self, evre: dict) -> dict:
        """Evrenin son dizilişine göre etiket yerleşimi: {'birlik': {id: (dx, dy)}, 'tepe': [(xy, ad)], 'kutular': [...]}.
        Aday sırası: alt, üst, alt-uzak, üst-uzak, sağ, sol, alt-sağ, alt-sol, üst-sağ, üst-sol. Puan: başka kutu, ok
        gövdesi, yerleşmiş etiket ve sabit yazı ile çakışma + görünür alan dışı; ilk sıfır puanlı aday alınır, yoksa en
        düşük puanlı. Belirlenimci (aynı evre → aynı yerleşim)."""
        anahtar = evre.get("id")
        if anahtar in self._yerlesim:
            return self._yerlesim[anahtar]
        birlikler = [b for b in evre.get("birlikler", [])]
        kutular = {b["id"]: self.birlik_kutusu(b, b["konum"]) for b in birlikler}
        oklar = [self.ok_noktalari(o) for o in cizilecek_oklar(self.v, evre)]
        alan = self.gorunur_alan(evre)
        yerlesen: list[tuple] = []
        g = ETIKET_BOSLUK * S

        def puan(r, kendi=None):
            p = 0.0
            ra = max(1.0, (r[2] - r[0]) * (r[3] - r[1]))
            for k, kb in kutular.items():
                if k != kendi:
                    p += 10 * _kesisim(r, kb) / ra
                elif _kesisim(r, kb) > 0:
                    p += 10 * _kesisim(r, kb) / ra
            for nokta, yar in oklar:
                p += 3 * sum(1 for q in nokta if _nokta_kutu_uzaklik(q, r) < yar) / max(1, len(nokta)) * 4
                uc = nokta[-1]
                if _nokta_kutu_uzaklik(uc, r) < yar * 3.2:   # ok başı daha geniş
                    p += 3
            for e in yerlesen:
                p += 10 * _kesisim(r, e) / ra
            for e in self._sabit_engeller:
                p += 5 * _kesisim(r, e) / ra
            disari = ra - _kesisim(r, alan)
            p += 20 * disari / ra
            return p

        def yerlestir(merkez, metin, boy, font, adaylar, kendi=None):
            en, en_p = None, None
            for i, (dx, dy) in enumerate(adaylar):
                r = self.metin_kutusu((merkez[0] + dx, merkez[1] + dy), metin, boy, font)
                p = puan(r, kendi) + 0.001 * i
                if en_p is None or p < en_p:
                    en, en_p = ((dx, dy), r), p
                if p < 0.01:
                    break
            yerlesen.append(en[1])
            return en[0], en[1], en_p

        sonuc = {"birlik": {}, "tepe": [], "kutular": {}, "puan": {}}
        for b in sorted((b for b in birlikler if b.get("ad")), key=lambda b: (self.p(b["konum"])[1], b["id"])):
            px, py = self.p(b["konum"])
            kb = kutular[b["id"]]
            tw, th = (lambda r: (r[2] - r[0], r[3] - r[1]))(self.metin_kutusu((0, 0), b["ad"], ETIKET_BOY))
            alt_, ust_ = kb[3] - py + g + th / 2, py - kb[1] + g + th / 2
            yan = (kb[2] - kb[0]) / 2 + g + tw / 2
            adaylar = [(0, alt_), (0, -ust_), (0, alt_ + th + g), (0, -ust_ - th - g), (yan, 0), (-yan, 0),
                       (yan * 0.75, alt_), (-yan * 0.75, alt_), (yan * 0.75, -ust_), (-yan * 0.75, -ust_),
                       (0, alt_ + 2 * (th + g)), (0, -ust_ - 2 * (th + g))]
            ofs, r, p = yerlestir((px, py), b["ad"], ETIKET_BOY, FONT, adaylar, b["id"])
            sonuc["birlik"][b["id"]] = ofs
            sonuc["kutular"][b["id"]] = r
            sonuc["puan"][b["id"]] = round(p, 3)
        for t in self.v.get("arazi", {}).get("tepeler", []):
            if not t.get("ad"):
                continue
            c = self.p(t["merkez"])
            rr = t["yaricap_km"] * self.olcek
            adaylar = [(0, -rr * 0.35)] + [(rr * fx, rr * fy) for k in (0.45, 0.7, 0.95)
                                          for fx, fy in ((0, k), (-k, 0), (k, 0), (0, -k), (-k, -k * 0.7),
                                                         (k, -k * 0.7), (-k, k * 0.7), (k, k * 0.7))]
            ofs, r, p = yerlestir(c, t["ad"], 28, FONT_I, adaylar)
            sonuc["tepe"].append(((c[0] + ofs[0], c[1] + ofs[1]), t["ad"]))
            sonuc["kutular"]["tepe:" + t["ad"]] = r
            sonuc["puan"]["tepe:" + t["ad"]] = round(p, 3)
        self._yerlesim[anahtar] = sonuc
        return sonuc

    def ok(self, d, o, ilerleme):
        if self.tema == "stratejik":
            self._ok_stratejik(d, o, ilerleme)
            return
        pts = [self.p(q) for q in o["yol"]]
        egri = _catmull(pts, 24)
        n = max(2, int(len(egri) * ilerleme))
        egri = egri[:n]
        if len(egri) < 2:
            return
        renk = self._renk(o["taraf"], 215)
        koyu = (40, 28, 20, 220)
        gen = 22 * S if o.get("tur", "saldiri") in ("saldiri",) + TAKTIK_TURLERI else 12 * S
        kesik = o.get("tur") in ("geri_cekilme", "kacis")
        for i in range(len(egri) - 1):
            if kesik and (i // 3) % 2:
                continue
            t = i / max(1, len(egri) - 1)
            g = gen * (0.55 + 0.45 * t)   # uca doğru kalınlaşan gövde
            d.line([egri[i], egri[i + 1]], fill=koyu, width=int(g + 6 * S))
        for i in range(len(egri) - 1):
            if kesik and (i // 3) % 2:
                continue
            t = i / max(1, len(egri) - 1)
            d.line([egri[i], egri[i + 1]], fill=renk, width=int(gen * (0.55 + 0.45 * t)))
        (x1, y1), (x0, y0) = egri[-1], egri[max(0, len(egri) - 4)]
        a = math.atan2(y1 - y0, x1 - x0)
        L, B = gen * 2.6, gen * 1.6
        uc = [(x1 + math.cos(a) * L * 0.5, y1 + math.sin(a) * L * 0.5),
              (x1 - math.cos(a) * L * 0.5 + math.cos(a + math.pi / 2) * B, y1 - math.sin(a) * L * 0.5 + math.sin(a + math.pi / 2) * B),
              (x1 - math.cos(a) * L * 0.5 - math.cos(a + math.pi / 2) * B, y1 - math.sin(a) * L * 0.5 - math.sin(a + math.pi / 2) * B)]
        d.polygon(uc, fill=renk, outline=koyu, width=3 * S)


    def _ust_bilgi_stratejik(self, im: Image.Image, ust: str, alt: str | None, gorunur: float) -> None:
        """Modern savaş haritası HUD'u ve sağ üstte küçük konum haritası."""
        W, H = im.size
        kat = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(kat, "RGBA")
        alfa = int(255 * max(0.0, min(1.0, gorunur)))
        d.rounded_rectangle((26, 22, W - 270, 142), radius=18,
                            fill=(4, 14, 31, int(218 * gorunur)),
                            outline=(218, 190, 120, int(180 * gorunur)), width=2)
        f1 = ImageFont.truetype(FONT_UI_B, 35)
        f2 = ImageFont.truetype(FONT_UI, 21)
        d.text(((W - 270) / 2, 65), ust, font=f1, fill=(246, 249, 255, alfa), anchor="mm")
        if alt:
            d.text(((W - 270) / 2, 111), alt, font=f2, fill=(185, 207, 231, alfa), anchor="mm")

        # Sağ üst mini harita: tüm cepheyi ve son odak alanını tek bakışta gösterir.
        mw, mh = 218, 132
        mx, my = W - mw - 28, 24
        mini = self.taban.resize((mw, mh), Image.Resampling.LANCZOS).convert("RGBA")
        maske = Image.new("L", (mw, mh), 0)
        ImageDraw.Draw(maske).rounded_rectangle((0, 0, mw-1, mh-1), radius=10, fill=255)
        kat.paste(mini, (mx, my), maske)
        d.rounded_rectangle((mx, my, mx+mw, my+mh), radius=10,
                            outline=(246, 211, 120, alfa), width=3)
        # Görüş alanı çerçevesi.
        vx0, vy0, vx1, vy1 = int(mx+mw*.24), int(my+mh*.25), int(mx+mw*.76), int(my+mh*.76)
        d.rectangle((vx0, vy0, vx1, vy1), outline=(255, 245, 197, alfa), width=2)
        d.ellipse((mx+mw//2-4, my+mh//2-4, mx+mw//2+4, my+mh//2+4),
                  fill=(255, 231, 142, alfa))

        # Taraf renkleri alt HUD'da; isim ve renk doğrudan konu verisinden gelir.
        y0 = H - 76
        d.rounded_rectangle((28, y0-17, W-28, H-20), radius=16,
                            fill=(4, 14, 31, int(220 * gorunur)),
                            outline=(135, 164, 196, int(100 * gorunur)), width=2)
        x = 54
        for taraf, bilgi in self.v.get("taraflar", {}).items():
            col = self._renk(taraf, alfa)
            d.rounded_rectangle((x, y0-2, x+30, y0+26), radius=6, fill=col,
                                outline=(243, 247, 255, alfa), width=2)
            d.text((x+43, y0+12), bilgi.get("ad", taraf), font=f2,
                   fill=(235, 242, 251, alfa), anchor="lm")
            x += 200
        d.text((W-54, y0+12), "TAKTİK HARİTA  •  ŞEMATİK ÖLÇEK", font=ImageFont.truetype(FONT_UI_B, 15),
               fill=(156, 184, 211, alfa), anchor="rm")
        im.alpha_composite(kat)

    def ust_bilgi(self, im: Image.Image, ust: str, alt: str | None, gorunur: float) -> None:
        if self.tema == "stratejik":
            self._ust_bilgi_stratejik(im, ust, alt, gorunur)
            return
        """Başlık bandı ve lejant (çıktı çözünürlüğünde; harita yakınlaşmasından etkilenmez)."""
        W, H = im.size
        kat = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(kat)
        a = int(255 * gorunur)
        for y in range(int(H * 0.17)):   # üstte kâğıt rengi yumuşak bant
            d.line([(0, y), (W, y)], fill=(232, 219, 186, int(225 * (1 - y / (H * 0.17)) ** 0.7 * gorunur)))
        f = ImageFont.truetype(FONT, 50)
        d.text((W / 2, H * 0.06), ust, font=f, fill=(48, 32, 20, a), anchor="mm")
        if alt:
            d.text((W / 2, H * 0.105), alt, font=ImageFont.truetype(FONT_I, 31), fill=(80, 58, 36, a), anchor="mm")
        for y in range(int(H * 0.86), H):
            d.line([(0, y), (W, y)], fill=(232, 219, 186, int(210 * max(0.0, (y - H * 0.86) / (H * 0.14)) ** 0.8)))
        x, y0 = W * 0.08, H * 0.915
        for i, (ad, t) in enumerate(self.v["taraflar"].items()):
            yy = y0 + i * 46
            d.rectangle([x, yy - 14, x + 46, yy + 14], fill=self._renk(ad, 230), outline=(40, 28, 20, 255), width=2)
            d.text((x + 62, yy), t["ad"], font=ImageFont.truetype(FONT_N, 28), fill=(40, 28, 20, 255), anchor="lm")
        d.text((W * 0.92, H * 0.95), "temsilî ölçek", font=ImageFont.truetype(FONT_I, 22), fill=(90, 70, 50, 255), anchor="rm")
        im.alpha_composite(kat)


def _catmull(p: list, adim: int) -> list:
    if len(p) == 2:
        return [(p[0][0] + (p[1][0] - p[0][0]) * t / adim, p[0][1] + (p[1][1] - p[0][1]) * t / adim) for t in range(adim + 1)]
    q = [p[0]] + p + [p[-1]]
    out = []
    for i in range(1, len(q) - 2):
        p0, p1, p2, p3 = (np.array(x) for x in q[i - 1: i + 3])
        for t in np.linspace(0, 1, adim, endpoint=False):
            out.append(tuple(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)))
    out.append(tuple(p[-1]))
    return out


def _yumusak(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def evre_bul(veri: dict, evre: str) -> tuple[dict, dict | None]:
    ev = veri["evreler"]
    i = next(i for i, e in enumerate(ev) if e["id"] == evre)
    return ev[i], (ev[i - 1] if i > 0 else None)


def pulse_cemberleri(t_sn: float, bas_sn: float, r0: float, r1: float, adet: int = 2) -> list[tuple[float, int]]:
    """Titreşimli halka: (yarıçap, alfa) listesi. bas_sn'den önce yok; her halka PULSE_PERIYOT_SN'de büyüyüp söner."""
    if t_sn < bas_sn:
        return []
    out = []
    for k in range(adet):
        f = ((t_sn - bas_sn) / PULSE_PERIYOT_SN - k / adet) % 1.0
        if t_sn - bas_sn < k * PULSE_PERIYOT_SN / adet:
            continue
        out.append((r0 + (r1 - r0) * f, int(220 * (1 - f) ** 1.3)))
    return out


def kare(h: Harita, evre: dict, onceki: dict | None, u: float, baslik: str | None, sure_sn: float | None = None,
         kamera: tuple[float, dict] | None = None) -> Image.Image:
    """u ∈ [0,1]: çekim içindeki ilerleme. Faz-75: sure_sn verilirse çarpışma noktasında titreşimli halka.
    Faz-75b: kamera=(çekim geneli ilerleme, odak evresi) verilirse kamera evre değişiminde sıçramaz (çok evreli çekim)."""
    im = h.taban.copy()
    d = ImageDraw.Draw(im, "RGBA")
    eski = {b["id"]: b for b in (onceki or {}).get("birlikler", [])}
    hareket = _yumusak((u - 0.05) / 0.55)
    yer = h.etiket_yerlesimi(evre)
    etiketler = []
    komuta_noktalari = []
    for b in evre["birlikler"]:
        e = eski.get(b["id"])
        k0 = e["konum"] if e else b["konum"]
        konum = [k0[0] + (b["konum"][0] - k0[0]) * hareket, k0[1] + (b["konum"][1] - k0[1]) * hareket]
        gor = 1.0
        if b.get("dagildi"):
            gor = 1.0 - 0.65 * _yumusak((u - 0.45) / 0.4)
        elif not e and onceki is not None:
            gor = _yumusak(u / 0.25)
        h.birlik(d, b, konum, gor, etiket=False)
        if b.get("tur") == "karargah":
            komuta_noktalari.append((konum, b.get("taraf")))
        if b.get("ad") and b["id"] in yer["birlik"]:
            px, py = h.p(konum)
            dx, dy = yer["birlik"][b["id"]]
            etiketler.append(((px + dx, py + dy), b["ad"], int(255 * gor)))
    if h.tema == "stratejik" and sure_sn:
        for i, (konum, taraf) in enumerate(komuta_noktalari):
            px, py = h.p(konum)
            for r, a in pulse_cemberleri(u * sure_sn, 0.08 + i * 0.16, 22 * S,
                                          min(0.58 * h.olcek, 78 * S), adet=2):
                d.ellipse((px-r, py-r, px+r, py+r),
                          outline=(255, 221, 126, int(a * 0.85)), width=3*S)
    for i, o in enumerate(cizilecek_oklar(h.v, evre)):
        bas = 0.12 + 0.1 * i
        h.ok(d, o, _yumusak((u - bas) / 0.55))
    cp = carpisma_noktasi(evre) if sure_sn else None
    if cp is not None:   # Faz-75: sade titreşimli halka (oklar karşılaştıktan sonra)
        px, py = h.p(cp)
        for r, a in pulse_cemberleri(u * sure_sn, 0.4 * sure_sn, 10 * S, min(0.55 * h.olcek, 70 * S)):
            if h.tema == "stratejik":
                d.ellipse([px-r-2*S, py-r-2*S, px+r+2*S, py+r+2*S],
                          outline=(255, 238, 172, a // 2), width=7*S)
                d.ellipse([px-r, py-r, px+r, py+r],
                          outline=(255, 190, 74, a), width=4*S)
            else:
                d.ellipse([px - r - S, py - r - S, px + r + S, py + r + S], outline=(244, 232, 205, a // 2), width=7 * S)
                d.ellipse([px - r, py - r, px + r, py + r], outline=(150, 34, 22, a), width=4 * S)
        merkez_renk = (255, 224, 130) if h.tema == "stratejik" else (150, 34, 22)
        d.ellipse([px - 7 * S, py - 7 * S, px + 7 * S, py + 7 * S],
                  fill=(*merkez_renk, int(220 * _yumusak((u - 0.38) / 0.1))))
    for xy, ad in yer["tepe"]:   # Faz-73: tepe ve birlik adları oklardan sonra, çakışmasız konumlarında
        h._yazi(d, xy, ad, 28, (92, 68, 44, 255), FONT_I)
    for xy, ad, a in etiketler:
        h._yazi(d, xy, ad, ETIKET_BOY, (40, 28, 20, a), FONT)
    # kamera: evre odağına yavaş yaklaşma
    ku, kev = kamera if kamera else (u, evre)
    z = 1.0 + 0.10 * _yumusak(ku)
    odak = h.p(kev.get("odak_km", [h.alan[0] / 2, h.alan[1] / 2]))
    cx = h.W / 2 + (odak[0] - h.W / 2) * 0.35 * _yumusak(ku)
    cy = h.H / 2 + (odak[1] - h.H / 2) * 0.35 * _yumusak(ku)
    w, hh = h.W / z, h.H / z
    x0 = min(max(cx - w / 2, 0), h.W - w)
    y0 = min(max(cy - hh / 2, 0), h.H - hh)
    cikis = im.crop((int(x0), int(y0), int(x0 + w), int(y0 + hh))).resize((h.W // S, h.H // S), Image.LANCZOS).convert("RGBA")
    h.ust_bilgi(cikis, temiz_baslik(baslik or evre.get("baslik", "")), temiz_baslik(evre.get("alt_baslik")) or None,
                _yumusak(u / 0.15))
    return cikis


def render(veri: dict, evre_id: str, sure_sn: float, cikti: Path, fps: int = 30, boyut=(1080, 1920),
           baslik: str | None = None, vf: str = "", tema: str = "stratejik") -> dict:
    cizim = boyut
    if boyut[0] > boyut[1]:   # Faz-62c yatay: geniş tuvalde çizilip küçültülür (simge/yazı yoğunluğu dikeydekine yakın)
        cizim = (round(boyut[0] * YATAY_TUVAL) // 2 * 2, round(boyut[1] * YATAY_TUVAL) // 2 * 2)
        vf = ",".join(x for x in (f"scale={boyut[0]}:{boyut[1]}:flags=lanczos", vf) if x)
    h = Harita(veri, cizim, tema=tema)
    dizi = [evre_id] if isinstance(evre_id, str) else [e for e in evre_id if e]
    n = round(sure_sn * fps)
    # Faz-75b çok evreli çekim: kare payları (ilk evre %45, kalan eşit); sonraki evre birlikleri öncekinin yerinden kayar
    paylar = [1.0] if len(dizi) == 1 else [0.45] + [0.55 / (len(dizi) - 1)] * (len(dizi) - 1)
    sinir = [round(n * sum(paylar[:i])) for i in range(len(dizi) + 1)]
    sinir[-1] = n
    ilk_evre = evre_bul(veri, dizi[0])[0]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{cizim[0]}x{cizim[1]}",
                          "-r", str(fps), "-i", "-", *(["-vf", vf] if vf else []), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                          "-an", str(cikti)], stdin=subprocess.PIPE)
    for k_, eid in enumerate(dizi):
        evre, onceki = evre_bul(veri, eid)
        if k_ > 0:
            onceki = evre_bul(veri, dizi[k_ - 1])[0]
        m = sinir[k_ + 1] - sinir[k_]
        for j in range(m):
            i = sinir[k_] + j
            kam = (i / max(1, n - 1), ilk_evre) if len(dizi) > 1 else None
            im = kare(h, evre, onceki, j / max(1, m - 1), baslik if k_ == 0 else None, m / fps, kam)
            p.stdin.write(np.asarray(im.convert("RGB")).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("harita kodlama hatası")
    return {"kare": n, "evre": dizi[0] if len(dizi) == 1 else dizi}
