"""Faz-128 — görsel paket (rakip analizi: Haritalogy): dünya sahnesine yeni katmanlar.

  - "yakin":  uydudan yere iniş — Sentinel-2 bulutsuz mozaiği (EOX s2maps 2016, CC BY 4.0) üç ölçekte; kamera
              ~15 km'ye kadar iner (taban doku 1300 km altında pikselleşirdi).
  - "foto":   haritaya iğnelenmiş gerçek fotoğraf (Wikimedia Commons; yalnız serbest lisans, kişi fotoğrafı yok);
              polaroid kart, eğik, gölgeli, kaynak açıklamaya yazılır.
  - "belge":  eski kâğıt belge kartı (başlık + alt yazı + GİZLİ damgası; metin satırları soyut çizgi).
  - "damga":  kırmızı lastik damga ('HEPSİ ÇÖKTÜ') — vurgu darbesiyle ekrana basılır.
  - "efekt":  {"tur": "yangin", "ulkeler": [...]} — ülkeler koyu kırmızı, üstünde titreyen alevler.
  - "gorunum": "eski" — sepya/bej eski harita görünümü; "yil": köşede yıl çipi.

İndirmeler üretimde render'dan ÖNCE (on_hazirlik) yapılır; başarısız olan öğe sessizce atlanır (video düşmez).
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import os
import random
import re
import urllib.parse
import urllib.request
from pathlib import Path

import cairo

ONBELLEK = Path(os.environ.get("MOTOR_ONBELLEK", "/tmp/motor_onbellek")) / "gorsel_paket"
UA = "mini-dunya/1.0 (https://github.com/camkertenberkay53-cyber/mini-dunya; egitim videosu uretimi)"
S2_URL = os.environ.get("S2_KARO_URL",
                        "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg")
S2_ATIF = ("EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data "
           "2016 & 2017), CC BY 4.0")   # 2016 katmanı CC BY 4.0 (sonraki yıllar NC — kullanılmaz)
S2_EKRAN = "Sentinel-2 cloudless 2016 © EOX · CC BY 4.0"   # lisans: atıf kullanımın yakınında okunur olmalı
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
SERBEST = re.compile(r"^(cc0|public domain|pd|cc by(-sa)?( \d(\.\d)?)?|cc-by(-sa)?-\d)", re.I)
YASAK = re.compile(r"(nc|nd|non-?commercial|no ?deriv)", re.I)
KISI = re.compile(r"(portrait|portre|selfie|headshot|\bpeople\b|\bperson\b|\bman\b|\bwoman\b|\bboy\b|\bgirl\b)", re.I)
# Yakınlaşma katmanları: (yakınlık seviyesi, karo sayısı n×n). Görünme eşiği kapsadığı alandan hesaplanır
# (dikey ekranda yükseklik belirleyici) — katmanın kenarı hiçbir zaman ekrana girmez.
YAKIN_KATMAN = ((9, 8), (11, 8), (13, 8))
YAKIN_SON_KM = 11.0


def yakin_esik(sinir: tuple, en_boy: float) -> tuple[float, float]:
    """Katman (lon0, lat0, lon1, lat1) kadrajı tam kaplıyorsa görünür: (belirmeye başladığı, tam göründüğü) kadraj
    genişliği km. en_boy = ekran genişlik/yükseklik."""
    lon0, lat0, lon1, lat1 = sinir
    k = math.cos(math.radians((lat0 + lat1) / 2))
    kap_w = (lon1 - lon0) * 111.32 * k
    kap_h = (lat1 - lat0) * 111.32
    izin = min(kap_w, kap_h * en_boy) * 0.92
    return izin, izin * 0.78


def _get(url: str, yol: Path, zaman: float = 25.0) -> Path | None:
    if yol.exists() and yol.stat().st_size > 0:
        return yol
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=zaman) as r:
            veri = r.read()
        if len(veri) < 200:
            return None
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_bytes(veri)
        return yol
    except Exception:   # noqa: BLE001 — ağ/servis yoksa öğe atlanır
        return None


# ---------------------------------------------------------------------------------------------------- Sentinel-2
def karo_xy(lon: float, lat: float, z: int) -> tuple[float, float]:
    n = 2 ** z
    lat = max(-85.0, min(85.0, lat))
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def karo_lonlat(x: float, y: float, z: int) -> tuple[float, float]:
    n = 2 ** z
    lon = x / n * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lon, lat


def s2_mozaik(lon: float, lat: float, z: int, n: int, getir=_get) -> tuple[Path, tuple] | None:
    """(lon, lat) merkezli n×n karo mozaiği → (jpg yolu, (lon0, lat0, lon1, lat1)). Eksik karo varsa None."""
    from PIL import Image
    cx, cy = karo_xy(lon, lat, z)
    x0, y0 = int(cx - n / 2), int(cy - n / 2)
    anahtar = f"s2_{z}_{x0}_{y0}_{n}"
    hedef = ONBELLEK / f"{anahtar}.jpg"
    if not hedef.exists():
        im = Image.new("RGB", (256 * n, 256 * n))
        for i in range(n):
            for j in range(n):
                p = getir(S2_URL.format(z=z, x=(x0 + i) % 2 ** z, y=y0 + j), ONBELLEK / "karo" / f"{z}_{x0 + i}_{y0 + j}.jpg")
                if p is None:
                    return None
                try:
                    im.paste(Image.open(p).convert("RGB").resize((256, 256)), (256 * i, 256 * j))
                except Exception:   # noqa: BLE001
                    return None
        hedef.parent.mkdir(parents=True, exist_ok=True)
        im.save(hedef, quality=90)
    lon0, lat1 = karo_lonlat(x0, y0, z)
    lon1, lat0 = karo_lonlat(x0 + n, y0 + n, z)
    return hedef, (lon0, lat0, lon1, lat1)


# ---------------------------------------------------------------------------------------------------- Commons
def _temiz(m: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", str(m or "")))).strip()


def commons_foto(sorgu: str, getir=_get, api=None) -> tuple[Path, str] | None:
    """Commons'ta sorguya uyan ilk serbest lisanslı (CC0/PD/CC BY/BY-SA) fotoğraf → (yol, atıf). Kişi fotoğrafı
    (portre vb.) atlanır. api(url) → dict (testte sahte)."""
    q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                                "gsrsearch": f"{sorgu} filetype:bitmap", "gsrlimit": 12, "prop": "imageinfo",
                                "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 720})
    try:
        if api:
            d = api(f"{COMMONS_API}?{q}")
        else:
            req = urllib.request.Request(f"{COMMONS_API}?{q}", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.loads(r.read().decode())
    except Exception:   # noqa: BLE001
        return None
    sayfalar = sorted((d.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    for p in sayfalar:
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lis = _temiz((md.get("LicenseShortName") or {}).get("value"))
        baslik = p.get("title", "")
        aciklama = _temiz((md.get("ImageDescription") or {}).get("value"))[:200]
        if not lis or not SERBEST.match(lis) or YASAK.search(lis):
            continue
        if KISI.search(baslik) or KISI.search(aciklama):
            continue
        if ii.get("mime") not in ("image/jpeg", "image/png") or int(ii.get("width") or 0) < 500:
            continue
        url = ii.get("thumburl") or ii.get("url")
        yol = getir(url, ONBELLEK / "foto" / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".jpg"))
        if yol is None:
            continue
        sanatci = _temiz((md.get("Artist") or {}).get("value"))[:80] or "bilinmiyor"
        return yol, f"{baslik.replace('File:', '')} — {sanatci}, {lis} (Wikimedia Commons)"
    return None


ESER_SERBEST = re.compile(r"^(cc0|public domain|pd\b|pd-)", re.I)   # Faz-137: arşiv eseri yalnız kamu malı
ESER_FOTO = re.compile(r"(selfie|\b(19[5-9]\d|20\d\d)\b)", re.I)   # 1950 sonrası görünen eser atlanır


def commons_eser(sorgu: str, getir=_get, api=None) -> tuple[Path, str] | None:
    """Faz-137: arşiv eseri (tarihî portre, minyatür, ferman, gravür, eski harita) — YALNIZ kamu malı (PD/CC0).
    Kişi tasviri serbest (tarihî tablo/eski fotoğraf), ama başlığında/açıklamasında 1950 sonrası yıl geçenler atlanır."""
    q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                                "gsrsearch": f"{sorgu} filetype:bitmap", "gsrlimit": 15, "prop": "imageinfo",
                                "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1400})
    try:
        if api:
            d = api(f"{COMMONS_API}?{q}")
        else:
            req = urllib.request.Request(f"{COMMONS_API}?{q}", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.loads(r.read().decode())
    except Exception:   # noqa: BLE001
        return None
    for p in sorted((d.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        lis = _temiz((md.get("LicenseShortName") or {}).get("value"))
        baslik = p.get("title", "")
        aciklama = _temiz((md.get("ImageDescription") or {}).get("value"))[:300]
        if not lis or not ESER_SERBEST.match(lis):
            continue
        if ESER_FOTO.search(baslik) or ESER_FOTO.search(aciklama):
            continue
        if ii.get("mime") not in ("image/jpeg", "image/png") or int(ii.get("width") or 0) < 600:
            continue
        url = ii.get("thumburl") or ii.get("url")
        yol = getir(url, ONBELLEK / "eser" / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".jpg"))
        if yol is None:
            continue
        sanatci = _temiz((md.get("Artist") or {}).get("value"))[:80] or "bilinmiyor"
        return yol, f"{baslik.replace('File:', '')} — {sanatci}, {lis} (Wikimedia Commons)"
    return None


def on_hazirlik(sen: dict, getir=_get, api=None) -> list[str]:
    """Render'dan önce: 'foto' ve 'yakin' öğelerinin dosyalarını indirir (spec'e '_dosya' / '_katmanlar' yazar).
    Dönüş: açıklamaya eklenecek atıflar."""
    atif = []
    foto_hak, yakin_hak = 4, 2   # videoda en çok 4 fotoğraf, 2 yere iniş
    eser_hak = 10                 # Faz-137: arşiv eseri sahnesi (video başına)
    for s in sen.get("sahneler") or []:
        if s.get("tur") == "arsiv":   # Faz-137: tarihî portre / minyatür / ferman (kamu malı)
            if eser_hak > 0 and s.get("ara"):
                eser_hak -= 1
                r = commons_eser(str(s["ara"]), getir, api)
                if r:
                    s["_dosya"], a = str(r[0]), r[1]
                    if a not in atif:
                        atif.append(a)
            continue
        if s.get("tur") != "dunya":
            continue
        if s.get("belge") and (s.get("bilgi_karti") or s.get("buyuk_yazi")):   # aynı alan: belge çıkar
            s.pop("belge")
        s["foto"] = list(s.get("foto") or [])[:min(2, foto_hak)]
        foto_hak -= len(s["foto"])
        if s.get("yakin"):
            if yakin_hak <= 0:
                s.pop("yakin")
            else:
                yakin_hak -= 1
        for f in s["foto"]:
            r = commons_foto(str(f.get("ara") or ""), getir, api) if f.get("ara") else None
            if r:
                f["_dosya"], a = str(r[0]), r[1]
                if a not in atif:
                    atif.append(a)
        y = s.get("yakin") or {}
        if y.get("konum"):
            kat = []
            for z, n, *_ in YAKIN_KATMAN:
                m = s2_mozaik(float(y["konum"][0]), float(y["konum"][1]), z, n, getir)
                if m:
                    kat.append({"z": z, "dosya": str(m[0]), "sinir": list(m[1])})
            if kat:
                y["_katmanlar"] = kat
                if S2_ATIF not in atif:
                    atif.append(S2_ATIF)
    return atif


# ---------------------------------------------------------------------------------------------------- çizim
def eski_gorunum(ctx, w, h):
    """Sepya/bej eski harita: doygunluğu al, bej ile çarp, kâğıt tonu."""
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_HSL_SATURATION)
    ctx.set_source_rgba(0.5, 0.5, 0.5, 0.9)
    ctx.paint()
    ctx.set_operator(cairo.OPERATOR_MULTIPLY)
    ctx.set_source_rgb(0.97, 0.86, 0.66)
    ctx.paint()
    ctx.set_operator(cairo.OPERATOR_OVER)
    ctx.set_source_rgba(0.80, 0.66, 0.44, 0.16)
    ctx.paint()
    ctx.restore()


def yil_cipi(ctx, x, y, u, metin, a):
    """Beyaz kutu, üstte kırmızı şerit, kalın siyah yıl (rakip: '2020')."""
    if a <= 0:
        return (x, y, x, y)
    ctx.save()
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(64 * u)
    e = ctx.text_extents(metin)
    bw, bh = e.width + 56 * u, 98 * u
    s = 0.6 + 0.4 * min(1.0, a * 1.4)
    ctx.translate(x + bw / 2, y + bh / 2)
    ctx.scale(s, s)
    ctx.translate(-bw / 2, -bh / 2)
    ctx.set_source_rgba(0, 0, 0, 0.35 * a)
    ctx.rectangle(6 * u, 8 * u, bw, bh)
    ctx.fill()
    ctx.set_source_rgba(1, 1, 1, a)
    ctx.rectangle(0, 0, bw, bh)
    ctx.fill()
    ctx.set_source_rgba(0.86, 0.10, 0.14, a)
    ctx.rectangle(0, 0, bw, 12 * u)
    ctx.fill()
    ctx.set_source_rgba(0.05, 0.05, 0.05, a)
    ctx.move_to(28 * u - e.x_bearing, bh / 2 + 6 * u - e.y_bearing - e.height / 2)
    ctx.show_text(metin)
    ctx.restore()
    return (x, y, x + bw, y + bh)


def alevler(ctx, noktalar, u, t, a):
    """Titreyen alevler (yangın efekti) — her nokta ayrı fazda."""
    for i, (x, y) in enumerate(noktalar):
        f = 1 + 0.18 * math.sin(t * 9 + i * 1.7) + 0.08 * math.sin(t * 23 + i)
        hh, ww = 34 * u * f * a, 15 * u * (2 - f) * a
        if hh <= 1:
            continue
        g = cairo.RadialGradient(x, y - hh * 0.25, 1, x, y - hh * 0.25, hh)
        g.add_color_stop_rgba(0, 1.0, 0.95, 0.55, 0.95 * a)
        g.add_color_stop_rgba(0.45, 1.0, 0.55, 0.10, 0.85 * a)
        g.add_color_stop_rgba(1, 0.85, 0.12, 0.02, 0.0)
        sal = math.sin(t * 5 + i) * 4 * u
        ctx.move_to(x + sal, y - hh)
        ctx.curve_to(x + ww, y - hh * 0.45, x + ww * 0.9, y, x, y + 4 * u)
        ctx.curve_to(x - ww * 0.9, y, x - ww, y - hh * 0.45, x + sal, y - hh)
        ctx.set_source(g)
        ctx.fill()


def alev_noktalari(geolar, adet: int, tohum: int = 7) -> list[tuple[float, float]]:
    """Ülke geometrilerinin İÇİNDE rastgele (sabit tohumlu) noktalar (lon, lat)."""
    from shapely.geometry import Point
    rnd = random.Random(tohum)
    out = []
    for g in geolar:
        x0, y0, x1, y1 = g.bounds
        if x1 - x0 > 45:   # denizaşırı topraklar: en büyük parça
            g = max(getattr(g, "geoms", [g]), key=lambda p: p.area)
            x0, y0, x1, y1 = g.bounds
        k = 0
        for _ in range(adet * 30):
            p = (rnd.uniform(x0, x1), rnd.uniform(y0, y1))
            if g.contains(Point(p)):
                out.append(p)
                k += 1
                if k >= adet:
                    break
    return out


def damga(ctx, x, y, u, metin, a, aci=-0.12):
    """Kırmızı lastik damga: çift çerçeve, büyük harf; basılırken büyükten küçüğe 'çarpar'."""
    if a <= 0:
        return None
    ctx.save()
    ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(92 * u)
    e = ctx.text_extents(metin)
    bw, bh = e.width + 80 * u, 150 * u
    s = 1.0 + 0.7 * max(0.0, 1 - a * 2.5)
    ctx.translate(x, y)
    ctx.rotate(aci)
    ctx.scale(s, s)
    kir = (0.88, 0.10, 0.12, 0.92 * min(1.0, a * 2.5))
    ctx.set_source_rgba(*kir)
    for pay, lw in ((0, 9), (16, 4)):
        ctx.rectangle(-bw / 2 + pay * u, -bh / 2 + pay * u, bw - 2 * pay * u, bh - 2 * pay * u)
        ctx.set_line_width(lw * u)
        ctx.stroke()
    ctx.move_to(-e.width / 2 - e.x_bearing, -e.y_bearing - e.height / 2)
    ctx.show_text(metin)
    ctx.restore()
    yar = max(bw, bh) * 0.62
    return (x - yar, y - bh * 0.7, x + yar, y + bh * 0.7)


def _gorsel_yuzey(dosya: str, en: int):
    from PIL import Image
    from motor.anlatim import cizim as z
    im = Image.open(dosya).convert("RGB")
    o = en / im.width
    im = im.resize((en, max(2, int(im.height * o))))
    if im.height > en * 1.1:   # dikey fotoğraf: ortası kırpılır
        ust = (im.height - int(en * 1.1)) // 2
        im = im.crop((0, ust, en, ust + int(en * 1.1)))
    return z.pil_yuzey(im.convert("RGBA"))


def polaroid(ctx, yuzey, x, y, u, a, aci, alt=""):
    """İğnelenmiş fotoğraf kartı (beyaz çerçeve, gölge, kırmızı raptiye, alt yazı). (x, y) kart merkezi."""
    if a <= 0 or yuzey is None:
        return None
    fw, fh = yuzey.get_width(), yuzey.get_height()
    pay = 16 * u
    alt_h = 54 * u if alt else 22 * u
    bw, bh = fw + 2 * pay, fh + pay + alt_h
    ctx.save()
    gel = min(1.0, a * 1.6)
    ctx.translate(x, y - (1 - gel) * 80 * u)
    ctx.rotate(aci)
    ctx.set_source_rgba(0, 0, 0, 0.38 * gel)
    ctx.rectangle(-bw / 2 + 10 * u, -bh / 2 + 14 * u, bw, bh)
    ctx.fill()
    ctx.set_source_rgba(0.98, 0.97, 0.94, gel)
    ctx.rectangle(-bw / 2, -bh / 2, bw, bh)
    ctx.fill()
    ctx.save()
    ctx.translate(-fw / 2, -bh / 2 + pay)
    ctx.set_source_surface(yuzey, 0, 0)
    ctx.paint_with_alpha(gel)
    ctx.restore()
    if alt:
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(30 * u)
        e = ctx.text_extents(alt)
        ctx.set_source_rgba(0.15, 0.15, 0.15, gel)
        ctx.move_to(-e.width / 2 - e.x_bearing, bh / 2 - alt_h / 2 + e.height / 2)
        ctx.show_text(alt)
    ctx.new_path()
    ctx.arc(0, -bh / 2 + 4 * u, 11 * u, 0, 2 * math.pi)   # raptiye
    ctx.set_source_rgba(0.85, 0.12, 0.15, gel)
    ctx.fill_preserve()
    ctx.set_source_rgba(0.4, 0.0, 0.0, gel)
    ctx.set_line_width(2 * u)
    ctx.stroke()
    ctx.restore()
    yar = math.hypot(bw, bh) / 2 * 0.86
    return (x - yar, y - yar * (bh / math.hypot(bw, bh)) * 1.2, x + yar, y + yar * (bh / math.hypot(bw, bh)) * 1.2)


def belge(ctx, x, y, u, w_kart, baslik, alt, a, aci=0.03):
    """Eski kâğıt belge: sararmış kâğıt, daktilo başlık, soyut metin çizgileri, köşede kırmızı GİZLİ damgası."""
    if a <= 0:
        return None
    gel = min(1.0, a * 1.5)
    bw, bh = w_kart, w_kart * 0.62
    ctx.save()
    ctx.translate(x + (1 - gel) * 140 * u, y)
    ctx.rotate(aci * gel)
    ctx.set_source_rgba(0, 0, 0, 0.35 * gel)
    ctx.rectangle(-bw / 2 + 12 * u, -bh / 2 + 16 * u, bw, bh)
    ctx.fill()
    g = cairo.LinearGradient(0, -bh / 2, 0, bh / 2)
    g.add_color_stop_rgba(0, 0.95, 0.90, 0.78, gel)
    g.add_color_stop_rgba(1, 0.88, 0.80, 0.64, gel)
    ctx.set_source(g)
    ctx.rectangle(-bw / 2, -bh / 2, bw, bh)
    ctx.fill()
    ctx.select_font_face("DejaVu Sans Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(46 * u)
    ctx.set_source_rgba(0.12, 0.10, 0.08, gel)
    ctx.move_to(-bw / 2 + 40 * u, -bh / 2 + 80 * u)
    ctx.show_text(str(baslik)[:24])
    ctx.set_line_width(3 * u)
    ctx.move_to(-bw / 2 + 40 * u, -bh / 2 + 98 * u)
    ctx.line_to(bw / 2 - 40 * u, -bh / 2 + 98 * u)
    ctx.stroke()
    if alt:
        ctx.select_font_face("DejaVu Sans Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        ctx.set_font_size(28 * u)
        ctx.move_to(-bw / 2 + 40 * u, -bh / 2 + 140 * u)
        ctx.show_text(str(alt)[:40])
    rnd = random.Random(len(str(baslik)))
    for i in range(6):   # soyut metin satırları (gerçek metin uydurulmaz)
        yy = -bh / 2 + 185 * u + i * 34 * u
        if yy > bh / 2 - 30 * u:
            break
        uz = (bw - 80 * u) * rnd.uniform(0.55, 0.98)
        ctx.set_source_rgba(0.25, 0.22, 0.18, 0.45 * gel)
        ctx.rectangle(-bw / 2 + 40 * u, yy, uz, 10 * u)
        ctx.fill()
    ctx.restore()
    damga(ctx, x + bw * 0.27, y + bh * 0.22, u * 0.45, "GİZLİ", a, aci=-0.25)
    return (x - bw / 2 - 20 * u, y - bh / 2 - 20 * u, x + bw / 2 + 20 * u, y + bh / 2 + 30 * u)
