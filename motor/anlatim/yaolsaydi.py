"""Faz-96 — "Ya Olsaydı?" kanalı görsel motoru: uydu görüntüsü zemini, modern ülke sınırları (Natural Earth),
bayraklar (lipis/flag-icons, MIT), countryball'lar (bayraktan, kod ile çizilir), yol okları + birlik simgeleri,
istatistik rozetleri, gün sayacı, ülke taşıma (yer değiştirme), çarpışma efektleri, konu etiketi ve büyük başlık.

Sahne tanımı (tur: "dunya"):
  kamera / kamera_son: {"merkez": [boylam, enlem], "genislik_km": 3000}
  etiket: "TAKAS | TÜRK – İNGİLİZ"            (üst konu çipi; '|' sonrası kırmızı)
  baslik: "TÜRKLER İLE İNGİLİZLER YER DEĞİŞTİRSE?"   (büyük kanca yazısı; ilk sahnede)
  ulkeler: [{"iso": "TR", "renk": "#d62828"}]  (boyanır, beyaz sınır; renk yoksa bayrağın baskın rengi)
  toplar:  [{"iso": "TR", "konum": [lon, lat], "ifade": "mutlu|kizgin|saskin|uzgun|kararli", "sapka": "asker|yok"}]
  oklar:   [{"yol": [[lon, lat], ...], "ikon": "tank|ucak|gemi|asker", "renk": "#..."}]
  tasi:    {"iso": "TR", "hedef": [lon, lat]}  (ülke şekli haritada kayarak hedefe gider)
  rozetler:[{"ikon": "tank", "deger": "2.700", "konum": [lon, lat], "renk": "#..."}]
  takvim:  {"bas": 1, "son": 70, "etiket": "GÜN"}
  carpisma:[lon, lat]
Hepsi anlatım cümlelerine (s["_anlar"]) yayılarak sırayla oynar; sahne boyunca kamera, ışık ve toplar hiç durmaz.
"""
from __future__ import annotations

import io
import math
import os
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

import cairo
from PIL import Image

from motor.anlatim import cizim as z
from motor.anlatim import cografya as cg
from motor.anlatim import gorsel_paket as gp
from motor.anlatim import harita_fx as fx
from motor.anlatim.sahneler import Sahne

ONBELLEK = Path(os.environ.get("MOTOR_ONBELLEK", "/tmp/motor_onbellek")) / "yaolsaydi"
# NASA Blue Marble (kamu malı). Üretimde 21600 px; yoksa düşük çözünürlüklü yedek.
DOKU_URL = os.environ.get("UYDU_DOKU_URL",
                          "https://eoimages.gsfc.nasa.gov/images/imagerecords/74000/74218/"
                          "world.200412.3x21600x10800.jpg")
DOKU_8K = "https://www.solarsystemscope.com/textures/download/8k_earth_daymap.jpg"   # CC BY 4.0, 8192 px
DOKU_YEDEK = "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/textures/planets/earth_atmos_2048.jpg"
DOKU_KAYNAK = {"ad": None, "genislik": 0}   # Faz-101: üretim raporuna hangi dokunun kullanıldığı yazılır
BAYRAK_URL = "https://raw.githubusercontent.com/lipis/flag-icons/main/flags/1x1/{iso}.svg"
BAYRAK_URL_GENIS = "https://raw.githubusercontent.com/lipis/flag-icons/main/flags/4x3/{iso}.svg"
Image.MAX_IMAGE_PIXELS = None


def _indir(url: str, yol: Path, deneme: int = 3) -> Path | None:
    """Faz-101: 3 deneme, uzun zaman aşımı, yarım dosya kontrolü (Content-Length) — eskiden NASA indirmesi bir kez
    zaman aşımına uğrayınca 2048 px yedek önbelleğe girip bütün videolar bulanık çıkıyordu."""
    if yol.exists() and yol.stat().st_size > 1000:
        return yol
    yol.parent.mkdir(parents=True, exist_ok=True)
    for i in range(deneme):
        try:
            istek = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (mini-dunya)"})
            with urllib.request.urlopen(istek, timeout=600) as r, open(str(yol) + ".tmp", "wb") as f:
                beklenen = int(r.headers.get("Content-Length") or 0)
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
            if beklenen and os.path.getsize(str(yol) + ".tmp") < beklenen:
                raise OSError("yarım indirme")
            if yol.suffix.lower() in (".jpg", ".jpeg", ".png"):   # Faz-102: HTML sayfası resim diye kaydedilmesin
                with Image.open(str(yol) + ".tmp") as dene:
                    dene.verify()
            elif b"<svg" not in open(str(yol) + ".tmp", "rb").read(4096):   # bayrak SVG'si gerçekten SVG mi
                raise OSError("SVG değil")
            os.replace(str(yol) + ".tmp", yol)
            return yol
        except Exception:   # noqa: BLE001
            time.sleep(5 * (i + 1))
    return None


@lru_cache(maxsize=1)
def doku_yolu() -> Path:
    yerel = os.environ.get("UYDU_DOKU")
    if yerel and Path(yerel).exists():
        return Path(yerel)
    for ad, url, dosya in (("nasa_21600", DOKU_URL, "bluemarble_21600.jpg"), ("ssc_8k", DOKU_8K, "earth_8k.jpg"),
                           ("yedek_2048", DOKU_YEDEK, "bluemarble_2048.jpg")):
        yol = _indir(url, ONBELLEK / dosya)
        if yol:
            DOKU_KAYNAK["ad"] = ad
            return yol
    return None


@lru_cache(maxsize=1)
def _doku() -> Image.Image:
    im = Image.open(doku_yolu()).convert("RGB")
    DOKU_KAYNAK["genislik"] = im.width
    if os.environ.get("UYDU_ZORUNLU") and im.width < 8000:   # üretimde bulanık video yayınlanmasın
        raise RuntimeError(f"uydu dokusu düşük çözünürlüklü ({im.width} px) — net görüntü indirilemedi")
    return im


@lru_cache(maxsize=1)
def bulut_dokusu(n: int = 1024) -> cairo.ImageSurface:
    """Döşenebilir (kenarları birleşen) bulut alfa dokusu: 1/f² filtreli gürültü (FFT) → yumuşak eşik. Tohum sabit."""
    import numpy as np
    r = np.random.default_rng(7)
    f = np.fft.fftfreq(n)
    fx, fy = np.meshgrid(f, f)
    k = np.sqrt(fx ** 2 + fy ** 2)
    k[0, 0] = 1
    g = np.real(np.fft.ifft2(np.fft.fft2(r.normal(size=(n, n))) / k ** 1.8))
    g = (g - g.mean()) / g.std()
    a = np.clip((g - 1.0) / 1.1, 0, 1) ** 0.9           # seyrek, parlak, yumuşak kenarlı bulut kümeleri
    rgba = np.zeros((n, n, 4), np.uint8)
    rgba[..., 0:3] = 255
    rgba[..., 3] = (a * 255).astype(np.uint8)
    return z.pil_yuzey(Image.fromarray(rgba, "RGBA"))


def _okyanus_canlandir(k: Image.Image) -> Image.Image:
    """Faz-102: Blue Marble okyanusu neredeyse siyah lacivert — koyu ve mavimsi pikseller canlı deniz mavisine çekilir
    (kara/kar etkilenmez)."""
    import numpy as np
    a = np.asarray(k).astype(np.float32)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    from PIL import ImageFilter
    w = np.clip((70 - lum) / 50, 0, 1) * np.clip((b - r + 8) / 25, 0, 1)   # koyu + mavi baskın = deniz
    wm = Image.fromarray((w * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2))
    w = np.asarray(wm).astype(np.float32) / 255
    yumusak = np.asarray(k.filter(ImageFilter.GaussianBlur(6))).astype(np.float32)   # JPEG blokları büyümesin
    d = lum[..., None] - 0.3 * yumusak[..., :1] - 0.59 * yumusak[..., 1:2] - 0.11 * yumusak[..., 2:3]
    hedef = np.array([18.0, 82.0, 156.0]) + yumusak * 0.15 + d * 0.08
    a = a * (1 - w[..., None]) + hedef * w[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def _ort(a, b) -> float:
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


@lru_cache(maxsize=256)
def _ad_yazisi(metin: str, boy: int) -> cairo.ImageSurface:
    return z.yazi(metin, boy, "kalin", (1, 1, 1), kontur=max(2, boy // 8), kontur_renk=(0.05, 0.08, 0.15),
                  golge=max(2, boy // 8), harf_araligi=max(1, boy // 10))


@lru_cache(maxsize=512)
def _mini_kure(lon: float, lat: float, n: int) -> cairo.ImageSurface:
    """Küçük ortografik Dünya küresi (düşük çözünürlüklü doku yeter; önbellekli)."""
    import numpy as np
    doku = _doku()
    kucuk = doku.resize((2048, 1024)) if doku.width > 2048 else doku
    a = np.asarray(kucuk)
    H, W = a.shape[:2]
    yy, xx = np.mgrid[0:n, 0:n]
    uu, vv = (xx + 0.5) / n * 2 - 1, 1 - (yy + 0.5) / n * 2
    rho = np.sqrt(uu * uu + vv * vv)
    ic = rho <= 1
    zz = np.sqrt(np.clip(1 - rho * rho, 0, 1))
    l0, f0 = math.radians(lon), math.radians(lat)
    la = np.arcsin(np.clip(vv * math.cos(f0) + zz * math.sin(f0), -1, 1))
    lo = l0 + np.arctan2(uu, zz * math.cos(f0) - vv * math.sin(f0))
    px = ((np.degrees(lo) + 180) % 360 / 360 * W).astype(int) % W
    py = np.clip(((90 - np.degrees(la)) / 180 * H).astype(int), 0, H - 1)
    rgb = a[py, px].astype(float) * np.clip(0.55 + 0.6 * zz, 0, 1.15)[..., None]
    rgba = np.dstack([np.clip(rgb * 1.2 + 10, 0, 255), np.where(ic, 255, 0)]).astype(np.uint8)
    return z.pil_yuzey(Image.fromarray(rgba, "RGBA"))


def uydu_kesiti(sinir: tuple, en_cok_px: int) -> tuple[cairo.ImageSurface, tuple]:
    """(lon0, lat0, lon1, lat1) bölgesinin uydu kesiti (renk/kontrast canlandırılmış) + gerçek sınır."""
    from PIL import ImageEnhance
    im = _doku()
    W, H = im.size
    # boylam 180. meridyeni aşabilir (Alaska, Fiji, Çukotka): doku dünya etrafında sarmalanır
    lon0, lat0, lon1, lat1 = sinir[0], max(-90, sinir[1]), sinir[2], min(90, sinir[3])
    if lon1 - lon0 > 360:   # tüm dünya: merkezi koru (yoksa geniş kadrajda sağ/sol kenar boş kalır)
        orta = (lon0 + lon1) / 2
        lon0, lon1 = orta - 180, orta + 180
    x0, x1 = int(math.floor((lon0 + 180) / 360 * W)), int(math.ceil((lon1 + 180) / 360 * W))
    y0, y1 = int((90 - lat1) / 180 * H), int(math.ceil((90 - lat0) / 180 * H))
    x1, y1 = max(x0 + 2, x1), max(y0 + 2, y1)
    k = Image.new("RGB", (x1 - x0, y1 - y0))
    bas = x0
    while bas < x1:
        sx = bas % W
        parca = min(x1 - bas, W - sx)
        k.paste(im.crop((sx, y0, sx + parca, y1)), (bas - x0, 0))
        bas += parca
    o = min(1.0, en_cok_px / max(k.size))
    if o < 1:
        k = k.resize((max(2, int(k.width * o)), max(2, int(k.height * o))), Image.LANCZOS)
    k = _okyanus_canlandir(k)
    k = k.point([int(255 * (v / 255) ** 0.78) for v in range(256)] * 3)   # Faz-102: gölgeleri/okyanusu aç
    k = ImageEnhance.Color(k).enhance(1.30)
    k = ImageEnhance.Contrast(k).enhance(1.08)
    k = ImageEnhance.Brightness(k).enhance(1.10)
    gercek = (x0 / W * 360 - 180, 90 - y1 / H * 180, x1 / W * 360 - 180, 90 - y0 / H * 180)
    return z.pil_yuzey(k.convert("RGBA")), gercek


@lru_cache(maxsize=1)
def ulke_verisi() -> dict:
    from shapely.geometry import shape
    out = {}
    for f in cg.ne("ne_50m_admin_0_countries")["features"]:
        p = f["properties"]
        iso = (p.get("ISO_A2_EH") or p.get("ISO_A2") or "").upper()
        if len(iso) == 2 and iso != "-9" and iso not in out:
            out[iso] = {"geo": shape(f["geometry"]).buffer(0), "ad": p.get("NAME_TR") or p.get("NAME"),
                        "ad_en": p.get("NAME")}
    return out


def ulke(iso: str) -> dict:
    v = ulke_verisi().get(iso.upper())
    if not v:
        raise ValueError(f"bilinmeyen ülke kodu: {iso}")
    return v


@lru_cache(maxsize=64)
def bayrak(iso: str, boy: int) -> cairo.ImageSurface:
    """Kare bayrak yüzeyi (flag-icons 1x1, MIT)."""
    import cairosvg
    yol = _indir(BAYRAK_URL.format(iso=iso.lower()), ONBELLEK / "bayrak" / f"{iso.lower()}.svg")
    if not yol:
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, boy, boy)
        c = cairo.Context(s)
        c.set_source_rgb(0.6, 0.6, 0.6)
        c.paint()
        return s
    png = cairosvg.svg2png(url=str(yol), output_width=boy, output_height=boy)
    return z.pil_yuzey(Image.open(io.BytesIO(png)).convert("RGBA"))


@lru_cache(maxsize=48)
def bayrak_genis(iso: str, gen: int) -> cairo.ImageSurface | None:
    """Faz-108: 4:3 bayrak (ülke şeklini bayrakla doldurmak için). Yoksa None."""
    import cairosvg
    yol = _indir(BAYRAK_URL_GENIS.format(iso=iso.lower()), ONBELLEK / "bayrak43" / f"{iso.lower()}.svg")
    if not yol:
        return None
    png = cairosvg.svg2png(url=str(yol), output_width=gen, output_height=int(gen * 3 / 4))
    return z.pil_yuzey(Image.open(io.BytesIO(png)).convert("RGBA"))


@lru_cache(maxsize=64)
def bayrak_rengi(iso: str) -> tuple:
    """Bayrağın en baskın canlı rengi (beyaz/siyah dışı) — ülke boyası için."""
    import cairosvg
    yol = _indir(BAYRAK_URL.format(iso=iso.lower()), ONBELLEK / "bayrak" / f"{iso.lower()}.svg")
    if not yol:
        return (0.8, 0.2, 0.2)
    im = Image.open(io.BytesIO(cairosvg.svg2png(url=str(yol), output_width=48, output_height=48))).convert("RGB")
    renkler = sorted(im.getcolors(48 * 48), reverse=True)
    for n, (r, g, b) in renkler:
        if max(r, g, b) - min(r, g, b) > 60:
            return (r / 255, g / 255, b / 255)
    return (0.85, 0.85, 0.85)


# ----------------------------------------------------------------------------------------------------- countryball
def countryball(ctx, iso: str, x: float, y: float, r: float, t: float, ifade: str = "mutlu", sapka: str = "yok",
                bak: float = 0.0, agiz: float | None = None):
    """Bayraklı top: gölge, bayrak dokusu, parlama, kalın kontur, ifadeye göre gözler, isteğe bağlı asker kaskı.
    bak: göz bebeklerinin yatay bakış yönü (-1 sol … 1 sağ). agiz: None → ağızsız (küçük ordu topları);
    0 → ifadeye göre kapalı ağız; 0..1 → konuşan ağız açıklığı (Faz-120 dudak senkronu)."""
    ctx.save()
    # zemin gölgesi
    ctx.save()
    ctx.translate(x, y + r * 0.95)
    ctx.scale(1, 0.25)
    ctx.arc(0, 0, r * 0.85, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.fill()
    # bayrak dokusu (daire içine)
    ctx.save()
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.clip()
    b = bayrak(iso, 256)
    ctx.translate(x - r, y - r)
    ctx.scale(2 * r / 256, 2 * r / 256)
    ctx.set_source_surface(b, 0, 0)
    ctx.paint()
    ctx.restore()
    # hacim: üstte parlama, altta gölge
    g = cairo.RadialGradient(x - r * 0.35, y - r * 0.45, r * 0.05, x, y, r * 1.05)
    g.add_color_stop_rgba(0, 1, 1, 1, 0.45)
    g.add_color_stop_rgba(0.45, 1, 1, 1, 0.0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.35)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.set_source(g)
    ctx.fill()
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.set_source_rgb(0.08, 0.08, 0.08)
    ctx.set_line_width(max(2.0, r * 0.07))
    ctx.stroke()
    # gözler
    kirp = (t * 0.9) % 3.7 < 0.12   # ara sıra göz kırpma
    for sx in (-1, 1):
        ex, ey = x + sx * r * 0.32, y - r * 0.08
        ew, eh = r * 0.24, r * (0.30 if ifade == "saskin" else 0.26)
        ctx.save()
        ctx.translate(ex, ey)
        ctx.scale(ew, eh * (0.12 if kirp else 1.0))
        ctx.arc(0, 0, 1, 0, 2 * math.pi)
        ctx.restore()
        ctx.set_source_rgb(1, 1, 1)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.05, 0.05, 0.05)
        ctx.set_line_width(max(1.5, r * 0.045))
        ctx.stroke()
        if not kirp:
            pr = r * (0.06 if ifade == "saskin" else 0.085)
            ctx.arc(ex + bak * ew * 0.45, ey + eh * 0.15, pr, 0, 2 * math.pi)
            ctx.set_source_rgb(0.05, 0.05, 0.05)
            ctx.fill()
        ctx.set_line_width(max(2.0, r * 0.07))
        ctx.set_source_rgb(0.05, 0.05, 0.05)
        if ifade == "kizgin" or ifade == "kararli":   # çatık kaş
            ctx.move_to(ex - ew * 1.1 * sx * -1, ey - eh * (1.25 if ifade == "kizgin" else 1.15))
            ctx.line_to(ex + ew * 1.1 * sx * -1, ey - eh * (0.75 if ifade == "kizgin" else 0.95))
            ctx.stroke()
        elif ifade == "uzgun":
            ctx.move_to(ex - ew * 1.1 * sx * -1, ey - eh * 0.85)
            ctx.line_to(ex + ew * 1.1 * sx * -1, ey - eh * 1.3)
            ctx.stroke()
    if agiz is not None:
        _agiz_ciz(ctx, x, y, r, ifade, agiz)
    if sapka == "asker":   # yeşil-gri kask
        ctx.save()
        ctx.arc(x, y - r * 0.05, r * 1.04, math.pi * 1.08, math.pi * 1.92)
        ctx.close_path()
        kg = cairo.LinearGradient(x, y - r, x, y - r * 0.2)
        kg.add_color_stop_rgb(0, 0.42, 0.46, 0.33)
        kg.add_color_stop_rgb(1, 0.27, 0.30, 0.21)
        ctx.set_source(kg)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.08, 0.08, 0.08)
        ctx.set_line_width(max(2.0, r * 0.06))
        ctx.stroke()
        ctx.move_to(x - r * 1.12, y - r * 0.33)
        ctx.line_to(x + r * 1.12, y - r * 0.33)
        ctx.set_line_width(max(3.0, r * 0.12))
        ctx.set_source_rgb(0.22, 0.24, 0.17)
        ctx.stroke()
        ctx.restore()
    ctx.restore()


def _agiz_ciz(ctx, x, y, r, ifade, acik):
    """Faz-120: countryball ağzı. Kapalıyken ifadeye göre çizgi (gülümseme/somurtma/düz/şaşkın 'o'), açıkken içi
    koyu, dilli oval; açıklık ses zarfına göre."""
    ax, ay = x, y + r * 0.40
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    lw = max(1.8, r * 0.06)
    if acik < 0.08 and ifade != "saskin":
        egri = {"mutlu": 0.10, "uzgun": -0.08, "kizgin": -0.03, "kararli": 0.0}.get(ifade, 0.06)
        ctx.move_to(ax - r * 0.2, ay)
        ctx.curve_to(ax - r * 0.06, ay + r * egri, ax + r * 0.06, ay + r * egri, ax + r * 0.2, ay)
        ctx.set_source_rgb(0.05, 0.05, 0.05)
        ctx.set_line_width(lw)
        ctx.stroke()
        ctx.restore()
        return
    a = max(acik, 0.35 if ifade == "saskin" else 0.0)
    aw, ah = r * (0.16 + 0.08 * a), r * (0.05 + 0.24 * a)
    ctx.save()
    ctx.translate(ax, ay + ah * 0.35)
    ctx.scale(aw, ah)
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(0.32, 0.04, 0.06)
    ctx.fill_preserve()
    ctx.save()
    ctx.clip_preserve()
    ctx.new_path()
    ctx.save()
    ctx.translate(ax, ay + ah * 1.05)
    ctx.scale(aw * 0.75, ah * 0.55)
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(0.92, 0.38, 0.42)   # dil
    ctx.fill()
    ctx.restore()
    ctx.save()
    ctx.translate(ax, ay + ah * 0.35)
    ctx.scale(aw, ah)
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()
    ctx.set_source_rgb(0.05, 0.05, 0.05)
    ctx.set_line_width(lw)
    ctx.stroke()
    ctx.restore()


# ------------------------------------------------------------------------------------------------------- sahne
IKONLAR = {"tank": "tank", "ucak": "jet-fighter", "gemi": "galleon", "asker": "spartan-helmet", "takvim": "calendar",
           "insan": "person", "nufus": "person", "para": "two-coins", "bugday": "wheat", "kale": "castle",
           "kilic": "crossed-swords", "kar": "snowflake-1", "soguk": "thermometer-cold", "sicak": "thermometer-hot",
           "gunes": "sun", "sehir": "modern-city", "firtina": "lightning-storm", "deprem": "lightning-storm",
           "liman": "ship-bow", "kupa": "trophy", "rekor": "trophy", "kalp": "heart-organ", "bitki": "tree-branch",
           "agac": "tree-branch", "hayvan": "paw", "fil": "elephant", "olum": "crowned-skull", "ev": "family-house",
           "ulasim": "bus", "altin": "coins", "dunya": "earth-africa-europe"}
SARI = (1.0, 0.82, 0.16)


def _renk(r, varsayilan):
    if isinstance(r, str) and r.startswith("#"):
        return z.hex_renk(r)
    return varsayilan


class Dunya(Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        s = spec
        oto = self._otomatik_kadraj(s, w, h)
        k0 = s.get("kamera") or oto
        if s.get("kamera") and not self._kadrajda_mi(s, k0, w, h):   # Gemini'nin kamerası öğeleri göstermiyorsa
            k0 = oto
            s = dict(s, kamera_son=None)
        # Faz-101: en dar kadraj 1300 km (daha yakında uydu dokusu pikselleşir)
        self.k_bas = {"merkez": tuple(k0.get("merkez") or (30, 40)),
                      "genislik_km": max(1300.0, float(k0.get("genislik_km") or 3000))}
        k1 = s.get("kamera_son") or {}
        self.k_son = {"merkez": tuple(k1.get("merkez") or self.k_bas["merkez"]),
                      "genislik_km": max(1300.0, float(k1.get("genislik_km") or self.k_bas["genislik_km"] * 0.72))}
        # Faz-128: 'yakin' — Sentinel-2 katmanları indirildiyse kamera hedefe ~14 km'ye iner (uydudan yere)
        yk = s.get("yakin") or {}
        self.yakin = None
        if yk.get("konum") and yk.get("_katmanlar"):
            try:
                self.yakin = {"konum": (float(yk["konum"][0]), float(yk["konum"][1])), "katman": [
                    dict(k, yuzey=z.pil_yuzey(Image.open(k["dosya"]).convert("RGBA")),
                         esik=gp.yakin_esik(tuple(k["sinir"]), w / h)) for k in yk["_katmanlar"]]}
                son = min([gp.YAKIN_SON_KM] + [k["esik"][1] * 0.95 for k in self.yakin["katman"]])
                self.k_son = {"merkez": self.yakin["konum"], "genislik_km": son}
            except Exception:   # noqa: BLE001 — bozuk mozaik: normal kamera
                self.yakin = None
        self.k = math.cos(math.radians((self.k_bas["merkez"][1] + self.k_son["merkez"][1]) / 2))
        for kam in (self.k_bas, self.k_son):   # Faz-97: kutbun ötesi (boş/siyah bant) kadraja girmesin
            sn = cg.Izdusum(kam["merkez"], kam["genislik_km"], w, h, self.k).sinir(0.0)
            yarim = (sn[3] - sn[1]) / 2
            if yarim > 80:   # Faz-102: dikey ekranda çok geniş kadraj — genişlik daraltılır (üst/alt siyah bant yok)
                kam["genislik_km"] *= 80 / yarim
                yarim = 80
            lon, lat = kam["merkez"]
            # Faz-160: kutup bandı kadraja girecekse önce YAKLAŞ (odak ekranın ortasında kalır); merkezi kaydırmak
            # konuyu ekranın altına/üstüne itiyordu (Tristan da Cunha açılışı 0,65h'deydi)
            if abs(lat) + yarim > 84 and yarim > 0:
                hedef = max(84 - abs(lat), 8.0)
                yeni = max(1300.0, kam["genislik_km"] * hedef / yarim)
                yarim *= yeni / kam["genislik_km"]
                kam["genislik_km"] = yeni
            kam["merkez"] = (lon, 0.0 if yarim >= 84 else max(-84 + yarim, min(84 - yarim, lat)))
        a = cg.Izdusum(self.k_bas["merkez"], self.k_bas["genislik_km"] * 1.25, w, h, self.k).sinir(0.6)
        b = cg.Izdusum(self.k_son["merkez"], self.k_son["genislik_km"] * 1.25, w, h, self.k).sinir(0.6)
        tasi = s.get("tasi") or {}
        ek = [tasi["hedef"]] if tasi.get("hedef") else []
        lon0 = min([a[0], b[0]] + [p[0] - 15 for p in ek])
        lon1 = max([a[2], b[2]] + [p[0] + 15 for p in ek])
        lat0 = min([a[1], b[1]] + [p[1] - 10 for p in ek])
        lat1 = max([a[3], b[3]] + [p[1] + 10 for p in ek])
        self.zemin, self.zemin_sinir = uydu_kesiti((lon0, lat0, lon1, lat1), 3600)
        self.anlar = list(s.get("_cumle_anlari") or s.get("_anlar") or [])
        self.stil = s.get("_stil") or os.environ.get("DUNYA_STIL") or "canli"
        self.ulkeler = []
        for i, d in enumerate(s.get("ulkeler") or []):
            u_ = ulke(d["iso"])
            self.ulkeler.append({"iso": d["iso"].upper(), "geo": u_["geo"], "ad": d.get("etiket") or u_["ad"],
                                 "renk": _renk(d.get("renk"), bayrak_rengi(d["iso"])), "bas": self._an(i, 0.2),
                                 "bayrak": d.get("bayrak", not d.get("renk"))})   # Faz-108: varsayılan bayrak dolgusu
        isg = s.get("isgal") or {}
        self.isgal = None
        if isg.get("saldiran") and isg.get("hedef"):
            self.isgal = {"saldiran": isg["saldiran"].upper(), "hedef": isg["hedef"].upper(),
                          "saldiran_geo": ulke(isg["saldiran"])["geo"], "hedef_geo": ulke(isg["hedef"])["geo"],
                          "bas": self._an(1, 1.0)}
        self.toplar = [dict(d, bas=self._an(i, 0.5) + 0.35) for i, d in enumerate(s.get("toplar") or [])]
        self.oklar = [dict(d, bas=self._an(i, 1.0) + 0.5) for i, d in enumerate(s.get("oklar") or [])]
        self.rozetler = [dict(d, bas=self._an(i + 1, 1.4) + 0.6) for i, d in enumerate(s.get("rozetler") or [])]
        self.tasi = dict(tasi, bas=self._an(1, 1.0)) if tasi.get("iso") else None
        if self.tasi:
            self.tasi["geo"] = ulke(self.tasi["iso"])["geo"]
            c = self.tasi["geo"].representative_point()
            self.tasi["kaynak"] = (c.x, c.y)
        self.carpisma = s.get("carpisma")
        self.c_bas = self._an(2, self.sure * 0.5)
        self.takvim = s.get("takvim")
        self.noktalar = [dict(d, bas=self._an(i, 0.6 + i * 0.7) + 0.2) for i, d in enumerate(s.get("noktalar") or [])]
        self.sira = s.get("sira")
        self.ordular = [dict(o, iso=str(o["iso"]).upper(), bas=self._an(i, 0.6) + 0.2)
                        for i, o in enumerate(s.get("ordular") or []) if o.get("iso") and o.get("konum")]
        # Faz-128: görsel paket öğeleri
        self.gorunum = s.get("gorunum")
        self.yil = str(s.get("yil") or "").strip()
        ef = s.get("efekt") or {}
        self.yangin = None
        if ef.get("tur") == "yangin" and ef.get("ulkeler"):
            geolar = []
            for iso in ef["ulkeler"][:12]:
                try:
                    geolar.append(ulke(iso)["geo"])
                except (ValueError, KeyError):
                    pass
            if geolar:
                self.yangin = {"geolar": geolar, "noktalar": gp.alev_noktalari(geolar, 4),
                               "bas": self._an(int(ef.get("cumle", 0)), 0.3)}
        dm = s.get("damga") or {}
        self.damga = dict(dm, bas=self._an(int(dm.get("cumle", 1)), 1.0)) if dm.get("yazi") else None
        bl = s.get("belge") or {}
        self.belge = dict(bl, bas=self._an(int(bl.get("cumle", 0)), 0.5)) if bl.get("baslik") else None
        self.fotolar = []
        for i, f in enumerate(list(s.get("foto") or [])[:3]):
            if f.get("_dosya") and f.get("konum"):
                try:
                    self.fotolar.append(dict(f, bas=self._an(int(f.get("cumle", i)), 0.6 + i),
                                             yuzey=gp._gorsel_yuzey(f["_dosya"], int(330 * self.u)),
                                             aci=(-0.07, 0.06, -0.04)[i]))
                except Exception:   # noqa: BLE001
                    pass
        self._zamanla()
        # Faz-120: konuşan countryball — anlatım sesinin zarfı (30/sn, sahne zamanı) ve cümle konuşmacıları
        self.ses_zarfi = list(s.get("_ses_zarfi") or [])
        self.konusma = list(s.get("_konusma") or [])
        self.diyalog = bool(s.get("_diyalog"))
        self.sesler = self._ses_olaylari()

    def _ses_olaylari(self):
        """Faz-120: sahnenin efekt sesleri (sahne başına göre sn) — geçiş vuuşu, öğe pop'u, kart/yazı darbesi,
        işgal gürlemesi, ordu davulu, çarpışma. efekt.yerlestir aynı türden sık olanları seyreltir."""
        out = [(0.0, "vuus")]
        if not self.s.get("_ciddi"):   # Faz-121: ciddi tarih kanalında oyuncaklı 'pop' yok
            for e in self.toplar + self.noktalar + self.rozetler:
                out.append((e["bas"], "pop"))
        for e in self.oklar:
            out.append((e["bas"], "vuus"))
        if self.isgal:
            out.append((self.isgal["bas"], "gumbur"))
        if self.ordular:
            out.append((min(o["bas"] for o in self.ordular), "davul"))
        if self.tasi:
            out.append((self.tasi["bas"], "vuus"))
        if self.carpisma:
            out.append((self.c_bas, "carpisma"))
        yangin, damga_, belge_ = getattr(self, "yangin", None), getattr(self, "damga", None), getattr(self, "belge", None)
        if yangin:
            out.append((yangin["bas"], "gumbur"))
        if damga_:
            out.append((damga_["bas"], "darbe"))
        for f in getattr(self, "fotolar", []) + ([belge_] if belge_ else []):
            out.append((f["bas"], "vuus"))
        if getattr(self, "yakin", None):
            out.append((self.sure * 0.45, "vuus"))
        k = self.s.get("bilgi_karti")
        if k:
            out.append((self._an(int(k.get("cumle", 0)), 0.4), "darbe"))
        b = self.s.get("buyuk_yazi")
        if b and b.get("yazi"):
            out.append((self._an(int(b.get("cumle", 0)), 0.3), "darbe"))
        return [(max(0.0, t), tur) for t, tur in out if t < self.sure]

    def _agiz(self, top, t, gorunen):
        """Faz-120: topun ağız açıklığı 0..1 (konuşmuyorsa 0). Diyalog cümlesinde yalnız 'konusan' ülkenin topu;
        diyalogsuz videoda anlatımı en son beliren top 'söyler'. Açıklık = o anki ses zarfı (dudak senkronu)."""
        if not self.ses_zarfi or not self.konusma:
            return 0.0
        c = next((c for c in self.konusma if c["bas"] <= t < c["son"]), None)
        if c is None:
            return 0.0
        kim = c.get("konusan")
        if kim:
            if str(kim).upper() != top["iso"].upper():
                return 0.0
        elif self.diyalog or not gorunen or top is not max(gorunen, key=lambda b: b["bas"]):
            return 0.0
        i = int(t * 30)
        if not 0 <= i < len(self.ses_zarfi):
            return 0.0
        return max(0.0, min(1.0, float(self.ses_zarfi[i])))

    def _zamanla(self):
        """Faz-107: öğeler sahnenin cümlelerine YAYILIR (hepsi başta gelip sonra 6-7 sn donuk kalmasın) ve her öğenin
        ekrandaki odak noktası kamera takibi + periyodik 'ping' vurgusu için kaydedilir."""
        ogeler = self.ulkeler + self.noktalar + self.toplar + self.oklar + self.rozetler
        n = len(self.anlar)
        if n >= 2 and ogeler:
            sayac = {}
            for k, e in enumerate(ogeler):
                c = min(n - 1, k * n // len(ogeler))
                e["bas"] = self.anlar[c] + 0.3 + 0.35 * sayac.get(c, 0)
                sayac[c] = sayac.get(c, 0) + 1
        self.olaylar = []   # (bas, lon, lat)
        for e in ogeler:
            if e.get("konum"):
                self.olaylar.append((e["bas"], float(e["konum"][0]), float(e["konum"][1])))
            elif e.get("yol"):   # ok: varış ucu
                self.olaylar.append((e["bas"] + 1.2, float(e["yol"][-1][0]), float(e["yol"][-1][1])))
            elif e.get("geo") is not None:
                c = e["geo"].representative_point()
                self.olaylar.append((e["bas"], c.x, c.y))
        self.olaylar.sort()

    @staticmethod
    def _kadrajda_mi(s, k0, w, h) -> bool:
        """Sahnedeki nokta/top/rozet/ülke merkezlerinin en az yarısı kameranın görünür alanında mı?"""
        noktalar = [d["konum"] for a in ("toplar", "noktalar", "rozetler") for d in (s.get(a) or []) if d.get("konum")]
        for d in s.get("ulkeler") or []:
            try:
                c = ulke(d["iso"])["geo"].representative_point()
                noktalar.append((c.x, c.y))
            except ValueError:
                pass
        if not noktalar or not k0.get("merkez"):
            return True
        iz = cg.Izdusum(tuple(k0["merkez"]), float(k0.get("genislik_km") or 3000), w, h)
        ic = sum(1 for p in noktalar if 0.04 * w <= iz.p(*p)[0] <= 0.96 * w and 0.08 * h <= iz.p(*p)[1] <= 0.80 * h)
        return ic >= max(1, len(noktalar) / 2)

    @staticmethod
    def _otomatik_kadraj(s, w, h) -> dict:
        """Faz-96: kamera verilmemişse sahnedeki ülke/nokta/top/rozet/ok konumlarını rahatça içine alan kadraj."""
        xs, ys = [], []
        for d in s.get("ulkeler") or []:
            try:
                b = ulke(d["iso"])["geo"]
                x0, y0, x1, y1 = b.bounds
                if x1 - x0 > 45 or y1 - y0 > 35:   # denizaşırı topraklar (Fransa/Guyana, ABD/Alaska) kadrajı büyütmesin
                    x0, y0, x1, y1 = max(getattr(b, "geoms", [b]), key=lambda g: g.area).bounds
                xs += [x0, x1]
                ys += [y0, y1]
            except ValueError:
                pass
        for anahtar in ("toplar", "noktalar", "rozetler"):
            for d in s.get(anahtar) or []:
                if d.get("konum"):
                    xs.append(d["konum"][0])
                    ys.append(d["konum"][1])
        for o in s.get("oklar") or []:
            for p in o.get("yol") or []:
                xs.append(p[0])
                ys.append(p[1])
        if (s.get("tasi") or {}).get("hedef"):   # taşınan ülkenin hem kaynağı hem hedefi kadrajda
            try:
                c = ulke(s["tasi"]["iso"])["geo"].representative_point()
                xs += [c.x, s["tasi"]["hedef"][0]]
                ys += [c.y, s["tasi"]["hedef"][1]]
            except ValueError:
                pass
        if not xs:
            return {"merkez": (30, 40), "genislik_km": 4000}
        mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        k = math.cos(math.radians(my))
        gen = (max(xs) - min(xs)) * 111.32 * k * 1.45
        yuk = (max(ys) - min(ys)) * 111.32 * 1.45 * (w / h)
        return {"merkez": (mx, my - (max(ys) - min(ys)) * 0.05), "genislik_km": max(700.0, gen, yuk)}

    def _an(self, i, varsayilan):
        """i. cümlenin başlangıcı (anlatıma eşzamanlı); yoksa varsayılan zaman. Faz-101d: ilk öğe 0. cümleyle gelir
        (eskiden 2. cümleyi bekliyordu; çok cümleli sahnede ilk cümle boyunca harita bomboş kalıyordu)."""
        if self.anlar and i < len(self.anlar):
            return max(0.0, self.anlar[i] - 0.15)
        return min(varsayilan, self.sure * 0.8)

    def _iz(self, t):
        a = z.sinus(min(1.0, t / self.sure))
        iz = cg.ara_izdusum(self.k_bas, self.k_son, a, self.w, self.h, self.k)
        if getattr(self, "yakin", None):   # Faz-128: merkez hedefe genişlikten ÖNCE varır (katman kenarı görünmez)
            fc = z.yumusak(min(1.0, 3.0 * a))
            (l0, b0), (l1, b1) = self.k_bas["merkez"], self.k_son["merkez"]
            gk = iz.w / iz.olcek * 111.32
            return cg.Izdusum((l0 + (l1 - l0) * fc, b0 + (b1 - b0) * fc), gk, self.w, self.h, self.k)
        gk = iz.w / iz.olcek * 111.32   # sürekli el kamerası nefesi
        d = gk * 0.008 / 111.32
        lon, lat = iz.lon0 + math.sin(t * 0.9) * d / max(0.3, self.k), iz.lat0 + math.cos(t * 0.7) * d * 0.7
        # Faz-107: kamera takibi — yeni beliren öğeye doğru yumuşak kayış + hafif yaklaşma (her öğe bir 'kamera vuruşu')
        yak = 0.0
        for bas, elon, elat in ([] if getattr(self, "yakin", None) else getattr(self, "olaylar", [])):
            if t < bas:
                break
            f = z.yumusak(min(1.0, (t - bas) / 1.2))
            lon += (elon - lon) * 0.22 * f
            lat += (elat - lat) * 0.22 * f
            yak = 0.06 * math.exp(-max(0.0, t - bas - 1.2) / 2.5) * f
        return cg.Izdusum((lon, lat), gk * (1 - 0.015 * math.sin(t * 0.5) - yak), self.w, self.h, self.k)

    def _ping(self, ctx, iz, t):
        """Faz-107: her 2,2 sn'de bir görünen öğelerden birinde (sırayla) parlayan halka + ışık — ekran hiç donmasın."""
        gorunen = [o for o in getattr(self, "olaylar", []) if o[0] + 0.8 <= t]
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
        fx.parilti(ctx, x, y, 110 * u * (0.6 + f), (1.0, 0.95, 0.6), 0.45 * (1 - f))
        for j in (0.0, 0.25):
            g = min(1.0, max(0.0, f - j) / (1 - j))
            ctx.arc(x, y, (20 + 120 * g) * u, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 1, 1, 0.85 * (1 - g))
            ctx.set_line_width(4 * u * (1 - g) + 1)
            ctx.stroke()

    def _geo_yol(self, ctx, iz, geo, dx=0.0, dy=0.0):
        for p in getattr(geo, "geoms", [geo]):
            if p.geom_type != "Polygon":
                continue
            for halka in [p.exterior] + list(p.interiors):
                pts = list(halka.coords)
                x0, y0 = iz.p(pts[0][0] + dx, pts[0][1] + dy)
                ctx.move_to(x0, y0)
                for q in pts[1:]:
                    ctx.line_to(*iz.p(q[0] + dx, q[1] + dy))
                ctx.close_path()

    def _zemin_ciz(self, ctx, iz):
        lon0, lat0, lon1, lat1 = self.zemin_sinir
        zw, zh = self.zemin.get_width(), self.zemin.get_height()
        x0, y0 = iz.p(lon0, lat1)
        x1, y1 = iz.p(lon1, lat0)
        ctx.save()
        ctx.rectangle(0, 0, self.w, self.h)
        ctx.set_source_rgb(0.03, 0.08, 0.16)
        ctx.fill()
        ctx.translate(x0, y0)
        ctx.scale((x1 - x0) / zw, (y1 - y0) / zh)
        ctx.set_source_surface(self.zemin, 0, 0)
        ctx.get_source().set_filter(cairo.FILTER_GOOD)
        ctx.paint()
        ctx.restore()

    def _yakin_ciz(self, ctx, iz):
        """Faz-128: Sentinel-2 katmanları kadraj daraldıkça sırayla belirir (uydudan yere iniş)."""
        if not self.yakin:
            return
        gk = iz.w / iz.olcek * 111.32
        for k in self.yakin["katman"]:
            bas_km, tam_km = k["esik"]
            a = max(0.0, min(1.0, (bas_km - gk) / max(1e-6, bas_km - tam_km)))
            if a <= 0:
                continue
            lon0, lat0, lon1, lat1 = k["sinir"]
            x0, y0 = iz.p(lon0, lat1)
            x1, y1 = iz.p(lon1, lat0)
            sw, sh = k["yuzey"].get_width(), k["yuzey"].get_height()
            ctx.save()
            ctx.translate(x0, y0)
            ctx.scale((x1 - x0) / sw, (y1 - y0) / sh)
            ctx.set_source_surface(k["yuzey"], 0, 0)
            ctx.get_source().set_filter(cairo.FILTER_GOOD)
            ctx.paint_with_alpha(z.yumusak(a))
            ctx.restore()
            self._yakin_gorunur = max(getattr(self, "_yakin_gorunur", 0.0), a)
        if getattr(self, "_yakin_gorunur", 0.0) > 0.05:   # lisans atfı görüntünün üstünde, okunur
            ys = z.yazi(gp.S2_EKRAN, int(22 * self.u), "orta", (1, 1, 1))
            x, y = self.w - ys.get_width() - 24 * self.u, self.h * 0.855
            ctx.set_source_rgba(0, 0, 0, 0.45)
            ctx.rectangle(x - 10 * self.u, y - 6 * self.u, ys.get_width() + 20 * self.u, ys.get_height() + 12 * self.u)
            ctx.fill()
            ctx.set_source_surface(ys, x, y)
            ctx.paint()
        self._yakin_gorunur = 0.0

    def _yangin_ciz(self, ctx, iz, t):
        """Faz-128: 'efekt: yangin' — ülkeler koyu kırmızıya boğulur, üstünde titreyen alevler (savaşın sardığı bölge)."""
        if not self.yangin:
            return
        a = z.aralik(t, self.yangin["bas"], 1.2)
        if a <= 0:
            return
        ctx.save()
        for g in self.yangin["geolar"]:
            self._geo_yol(ctx, iz, g)
        ctx.set_source_rgba(0.40, 0.02, 0.02, 0.72 * a)
        ctx.fill()
        ctx.restore()
        pts = [iz.p(*p) for p in self.yangin["noktalar"]]
        for x, y in pts:
            fx.parilti(ctx, x, y, 60 * self.u, (1.0, 0.45, 0.1), 0.35 * a)
        gp.alevler(ctx, pts, self.u, t, a)

    def _bulut_ciz(self, ctx, iz, t):
        """Faz-101: haritanın üstünde süzülen bulutlar + yere düşen gölgeleri (harita hiç donuk durmasın). Bulutlar
        haritaya bağlı (kamerayla kayar) ve kendi hızıyla doğuya akar; iki katman farklı ölçek/hızla paralaks verir."""
        bulut = bulut_dokusu()
        px_km = iz.olcek / 111.32          # 1 km kaç piksel
        x0, y0 = iz.p(0.0, 0.0)
        gorus_km = self.w / max(px_km, 1e-9)
        for katman, (km, hiz, alfa) in enumerate(((2600.0, 38.0, 0.50), (1500.0, 75.0, 0.28))):
            km = max(km, gorus_km * (1.6 if katman == 0 else 1.1))   # geniş kadrajda döşeme tekrarı görünmesin
            olc = km * px_km / bulut.get_width()
            kx = x0 + t * hiz * px_km + katman * 333
            for dx, dy, renk, a in ((14, 10, (0, 0, 0), alfa * 0.30), (0, 0, (1, 1, 1), alfa)):   # önce gölge
                ctx.save()
                ctx.translate(kx + dx, y0 + dy)
                ctx.scale(olc, olc)
                desen = cairo.SurfacePattern(bulut)
                desen.set_extend(cairo.EXTEND_REPEAT)
                desen.set_filter(cairo.FILTER_GOOD)
                ctx.set_source_rgba(*renk, a)
                ctx.mask(desen)
                ctx.restore()

    def _harita_katmani(self, ctx, iz, t):
        """Faz-103: uydu fotoğrafı 'harita' gibi görünsün — enlem/boylam ağı, bütün ülke sınırları (ince, parlayan)
        ve görünen büyük ülkelerin adları (çakışmasız, yumuşak giriş)."""
        u = self.u
        lon0, lat0, lon1, lat1 = iz.sinir(0.05)
        adim = 10 if (lon1 - lon0) < 60 else (20 if (lon1 - lon0) < 140 else 30)
        ctx.save()   # enlem/boylam ağı
        ctx.set_source_rgba(1, 1, 1, 0.10)
        ctx.set_line_width(1.2 * u)
        ctx.set_dash([6 * u, 6 * u], -t * 12 * u)
        for lo in range(int(lon0 // adim) * adim, int(lon1) + adim, adim):
            ctx.move_to(*iz.p(lo, max(-85, lat0)))
            ctx.line_to(*iz.p(lo, min(85, lat1)))
        for la in range(int(lat0 // adim) * adim, int(lat1) + adim, adim):
            if -85 < la < 85:
                ctx.move_to(*iz.p(lon0, la))
                ctx.line_to(*iz.p(lon1, la))
        ctx.stroke()
        ctx.restore()
        from shapely.geometry import box
        gorus = box(lon0, max(-89, lat0), lon1, min(89, lat1))
        gorunen = [(iso, d) for iso, d in ulke_verisi().items() if d["geo"].intersects(gorus)]
        ctx.save()   # sınırlar
        for _, d in gorunen:
            self._geo_yol(ctx, iz, d["geo"])
        ctx.set_source_rgba(1, 1, 1, 0.42)
        ctx.set_line_width(1.6 * u)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.stroke()
        ctx.restore()
        a = z.yumusak(min(1.0, t / 0.8))
        secili = {d["iso"] for d in self.ulkeler} if self.ulkeler else set()
        adlar = []
        for iso, d in sorted(gorunen, key=lambda x: -x[1]["geo"].area):
            if iso in secili:
                continue
            c = d["geo"].representative_point()
            x, y = iz.p(c.x, c.y)
            if not (0.06 * self.w < x < 0.94 * self.w and 0.12 * self.h < y < 0.72 * self.h):
                continue
            mb = d["geo"].bounds
            if abs(iz.p(mb[2], 0)[0] - iz.p(mb[0], 0)[0]) < 140 * u:   # ekranda küçük ülkeye ad yazılmaz
                continue
            ys = _ad_yazisi(z.buyuk(str(d["ad"])), int(24 * u))
            kut = (x - ys.get_width() / 2, y - ys.get_height() / 2, x + ys.get_width() / 2, y + ys.get_height() / 2)
            if any(_ort(kut, o) > 0 for o in adlar + self._dolu):
                continue
            adlar.append(kut)
            z.yuzey_ciz(ctx, ys, x, y, 0.85 * a)
            if len(adlar) >= 7:
                break

    def _konum_kuresi(self, ctx, t):
        """Faz-103: köşede dönen küçük Dünya küresi — sahnenin dünyadaki yerini kırmızı nabızla gösterir."""
        u = self.u
        r = 62 * u
        x, y = self.w - r - 22 * u, self.h * 0.13 + r
        lon, lat = self.k_bas["merkez"]
        kl, kf = float(round(lon) - 20 + round(t * 4)), float(max(-60, min(60, round(lat / 5) * 5)))   # yavaş döner
        kure = _mini_kure(kl, kf, int(2 * r))
        a = z.yumusak(min(1.0, t / 0.5))
        fx.parilti(ctx, x, y, r * 1.6, (0.4, 0.7, 1.0), 0.35 * a)
        z.yuzey_ciz(ctx, kure, x, y, a)
        ctx.arc(x, y, r, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, 0.9 * a)
        ctx.set_line_width(3 * u)
        ctx.stroke()
        # nabız: sahnenin konumu ortografik izdüşümle kürede
        l0, f0 = math.radians(kl), math.radians(kf)
        la, lo = math.radians(lat), math.radians(lon)
        cosc = math.sin(f0) * math.sin(la) + math.cos(f0) * math.cos(la) * math.cos(lo - l0)
        if cosc > 0:
            px = x + r * math.cos(la) * math.sin(lo - l0)
            py = y - r * (math.cos(f0) * math.sin(la) - math.sin(f0) * math.cos(la) * math.cos(lo - l0))
            f = (t * 1.2) % 1.0
            ctx.arc(px, py, (4 + 16 * f) * u, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 0.2, 0.2, (1 - f) * a)
            ctx.set_line_width(2.5 * u)
            ctx.stroke()
            ctx.arc(px, py, 5 * u, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 0.25, 0.25, a)
            ctx.fill()

    def _odak(self, iz):
        """Sahnenin odak noktası (ekran): ilk işaret → ilk top → ilk rozet → ilk ülke → kamera merkezi (işaret sabit
        durur; top/rozet çakışma önleyiciyle kayabilir). Faz-128: yakınlaşmada odak yere inilen hedeftir."""
        if getattr(self, "yakin", None):
            return iz.p(*self.yakin["konum"])
        for liste in (self.noktalar, self.toplar, self.rozetler):
            for d in liste:
                if d.get("konum"):
                    return iz.p(*d["konum"])
        for d in self.ulkeler:
            c = d["geo"].representative_point()
            return iz.p(c.x, c.y)
        return self.w / 2, self.h * 0.45

    def _odak_isigi(self, ctx, iz, t):
        """Faz-102: ekranda HER AN dikkat çeken ışık — odak dışı hafif karartma (spot), odak arkasında dönen ışık
        huzmeleri, nabız gibi atan parıltı ve dışa yayılan altın halkalar."""
        u = self.u
        x, y = self._odak(iz)
        x = min(max(x, 0.1 * self.w), 0.9 * self.w)
        y = min(max(y, 0.15 * self.h), 0.75 * self.h)
        giris = z.yumusak(min(1.0, t / 0.6))
        fx.spot(ctx, self.w, self.h, x, y, 260 * u, 0.24 * giris)
        ctx.save()   # dönen ışık huzmeleri
        ctx.translate(x, y)
        ctx.rotate(t * 0.35)
        ctx.set_operator(cairo.OPERATOR_SCREEN)
        R = 420 * u
        for i in range(12):
            a0 = i * 2 * math.pi / 12
            g = cairo.RadialGradient(0, 0, 20 * u, 0, 0, R)
            g.add_color_stop_rgba(0, 1, 0.92, 0.6, 0.13 * giris)
            g.add_color_stop_rgba(1, 1, 0.92, 0.6, 0)
            ctx.move_to(0, 0)
            ctx.arc(0, 0, R, a0, a0 + math.pi / 24)
            ctx.close_path()
            ctx.set_source(g)
            ctx.fill()
        ctx.restore()
        nb = 0.5 + 0.5 * math.sin(t * 3.0)
        fx.parilti(ctx, x, y, (90 + 35 * nb) * u, (1.0, 0.85, 0.35), (0.22 + 0.16 * nb) * giris)
        for k in range(3):   # yayılan halkalar
            f = ((t * 0.8) + k / 3) % 1.0
            ctx.arc(x, y, (40 + 260 * f) * u, 0, 2 * math.pi)
            ctx.set_source_rgba(1, 0.85, 0.3, 0.55 * (1 - f) * giris)
            ctx.set_line_width((5 - 3 * f) * u)
            ctx.stroke()

    def _pirilti(self, ctx, t):
        renk = {"gece": (0.6, 0.8, 1.0), "altin": (1.0, 0.75, 0.4)}.get(self.stil, (1.0, 0.9, 0.55))
        fx.zerreler(ctx, self.w, self.h, self.u, t, renk)

    def _stil_ortu(self, ctx):
        """Faz-109: video başına görünüm (tek tip olmasın) — 'canli' (parlak uydu), 'gece' (koyu, dramatik; bayraklar
        parlar — çok izlenen 'ya olsaydı' kanallarının görünümü), 'altin' (sıcak gün batımı tonu)."""
        if self.stil == "gece":
            ctx.set_source_rgba(0.02, 0.03, 0.08, 0.50)
            ctx.paint()
        elif self.stil == "altin":
            ctx.set_source_rgba(1.0, 0.55, 0.15, 0.13)
            ctx.paint()
            ctx.set_source_rgba(0.08, 0.02, 0.0, 0.18)
            ctx.paint()
        elif self.stil == "sepya":   # Faz-139: soluk, sıcak arşiv tonu
            ctx.set_operator(getattr(cairo, "OPERATOR_HSL_SATURATION", cairo.OPERATOR_OVER))   # Faz-156: OPERATOR_SATURATION yok
            ctx.set_source_rgba(0.5, 0.5, 0.5, 0.55)
            ctx.paint()
            ctx.set_operator(cairo.OPERATOR_OVER)
            ctx.set_source_rgba(0.55, 0.38, 0.18, 0.18)
            ctx.paint()
        elif self.stil == "buz":   # Faz-139: soğuk, parlak kutup tonu
            ctx.set_operator(cairo.OPERATOR_SOFT_LIGHT)
            ctx.set_source_rgba(0.55, 0.80, 1.0, 0.55)
            ctx.paint()
            ctx.set_operator(cairo.OPERATOR_OVER)

    def _yakin_soluklugu(self, iz, geo, dx=0.0, dy=0.0) -> float:
        """Faz-134: ülke ekrandan çok büyükse (kamera ülkenin içine yakınlaşmış) dolgu soluklaşır. Bayrak dolgusu
        yakın planda ekranı düz renk/yıldızla kaplıyor, şehir noktası boşlukta duruyor gibi görünüyordu (Uçak
        videosu: ABD bayrağının içinde 'Millville')."""
        b0 = geo.bounds
        x0, y0 = iz.p(b0[0] + dx, b0[3] + dy)
        x1, y1 = iz.p(b0[2] + dx, b0[1] + dy)
        oran = max(abs(x1 - x0) / max(1.0, self.w), abs(y1 - y0) / max(1.0, self.h))
        return min(1.0, max(0.15, 1.0 - (oran - 1.1) * 0.85))   # ekranın 1,1 katına kadar tam; ~2 katta %15

    def _ulke_ciz(self, ctx, iz, d, t, dx=0.0, dy=0.0, alfa=1.0):
        a = z.cikis(z.aralik(t, d["bas"], 0.6)) * alfa
        if a <= 0:
            return
        a *= self._yakin_soluklugu(iz, d["geo"], dx, dy)
        c = d["geo"].representative_point()
        cx, cy = iz.p(c.x + dx, c.y + dy)
        sc = 0.92 + 0.08 * z.zipla(min(1.0, a))   # hafif büyüyerek oturma
        ctx.save()
        ctx.translate(cx, cy)
        ctx.scale(max(0.03, sc), max(0.03, sc))
        ctx.translate(-cx, -cy)
        self._geo_yol(ctx, iz, d["geo"], dx, dy)
        nab = 0.08 * math.sin(t * 2.4)
        if d.get("bayrak") and self._bayrak_doldur(ctx, iz, d["iso"], d["geo"], t, a, dx, dy):
            self._geo_yol(ctx, iz, d["geo"], dx, dy)
        else:
            ctx.set_source_rgba(*d["renk"], (0.62 + nab) * a)
            ctx.fill_preserve()
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_source_rgba(*d["renk"], 0.45 * a)
        ctx.set_line_width(10 * self.u)
        ctx.stroke_preserve()
        ctx.set_source_rgba(1, 1, 1, 0.95 * a)
        ctx.set_line_width(3.2 * self.u)
        ctx.stroke_preserve()
        ctx.set_dash([18 * self.u, 14 * self.u], -t * 60 * self.u)   # sınırda akan ışık
        ctx.set_source_rgba(1, 0.95, 0.6, 0.7 * a)
        ctx.set_line_width(2.2 * self.u)
        ctx.stroke()
        ctx.restore()

    def _bayrak_doldur(self, ctx, iz, iso, geo, t, a, dx=0.0, dy=0.0) -> bool:
        """Faz-108: ülke şekli bayrağıyla dolar (çok izlenen harita kanallarının imzası) + kayan kumaş parlaması ve
        kenarlara doğru gölge. Mevcut yol (path) klip olarak kullanılır."""
        b0 = geo.bounds
        x0, y0 = iz.p(b0[0] + dx, b0[3] + dy)
        x1, y1 = iz.p(b0[2] + dx, b0[1] + dy)
        gw, gh = max(8.0, x1 - x0), max(8.0, y1 - y0)
        hedef = min(1400, max(64, int(max(gw, gh * 4 / 3))))
        b = bayrak_genis(iso, (hedef // 64 + 1) * 64)
        if b is None:
            return False
        olc = max(gw / b.get_width(), gh / b.get_height())
        ctx.save()
        ctx.clip()
        ctx.translate((x0 + x1) / 2, (y0 + y1) / 2)
        ctx.scale(olc, olc)
        ctx.translate(-b.get_width() / 2, -b.get_height() / 2)
        ctx.set_source_surface(b, 0, 0)
        ctx.paint_with_alpha(0.93 * a)
        ctx.identity_matrix()
        # kumaş parlaması (soldan sağa kayan ışık bandı) + kenar gölgesi
        px = x0 + ((t * 0.35) % 1.6 - 0.3) * gw
        g = cairo.LinearGradient(px - gw * 0.25, y0, px + gw * 0.25, y1)
        g.add_color_stop_rgba(0, 1, 1, 1, 0)
        g.add_color_stop_rgba(0.5, 1, 1, 1, 0.22 * a)
        g.add_color_stop_rgba(1, 1, 1, 1, 0)
        ctx.set_source(g)
        ctx.paint()
        r = cairo.RadialGradient((x0 + x1) / 2, (y0 + y1) / 2, min(gw, gh) * 0.2, (x0 + x1) / 2, (y0 + y1) / 2,
                                 max(gw, gh) * 0.75)
        r.add_color_stop_rgba(0, 0, 0, 0, 0)
        r.add_color_stop_rgba(1, 0, 0, 0, 0.35 * a)
        ctx.set_source(r)
        ctx.paint()
        ctx.restore()
        return True

    def _isgal_ciz(self, ctx, iz, t):
        """Faz-108: 'isgal' — saldıranın bayrağı hedef ülkeye sınırdan yayılır; ilerleyen cephede ateş parıltısı."""
        o = self.isgal
        if not o:
            return
        a = z.yumusak(z.aralik(t, o["bas"], 2.8))
        if a <= 0:
            return
        hg, sg = o["hedef_geo"], o["saldiran_geo"]
        from shapely.ops import nearest_points
        p0 = nearest_points(hg, sg.representative_point())[0]
        cx, cy = iz.p(p0.x, p0.y)
        b0 = hg.bounds
        k1, k2 = iz.p(b0[0], b0[3]), iz.p(b0[2], b0[1])
        R = math.hypot(k2[0] - k1[0], k2[1] - k1[1]) * 1.05 * a + 2
        ctx.save()
        self._geo_yol(ctx, iz, hg)
        ctx.clip()
        ctx.new_path()
        n = 48   # tırtıklı (ateşli) cephe hattı
        for i in range(n + 1):
            aci = i * 2 * math.pi / n
            rr = R * (1 + 0.05 * math.sin(aci * 7 + t * 9))
            ctx.line_to(cx + rr * math.cos(aci), cy + rr * math.sin(aci))
        ctx.close_path()
        ctx.save()
        ctx.clip_preserve()
        if not self._bayrak_doldur(ctx, iz, o["saldiran"], hg, t, 1.0):
            ctx.set_source_rgba(*bayrak_rengi(o["saldiran"]), 0.85)
            ctx.fill()
        ctx.restore()
        if a < 1:
            ctx.set_source_rgba(1, 0.55, 0.1, 0.9)
            ctx.set_line_width(7 * self.u)
            ctx.stroke_preserve()
            ctx.set_source_rgba(1, 0.9, 0.5, 0.9)
            ctx.set_line_width(2.5 * self.u)
            ctx.stroke()
        ctx.restore()

    def _ok_ciz(self, ctx, iz, o, t):
        a = z.yumusak(z.aralik(t, o["bas"], 1.6))
        if a <= 0:
            return
        u = self.u
        pts = z.egri_noktalari([iz.p(*p) for p in o["yol"]])
        kes, uc, aci = z.yol_kesiti(pts, a)
        renk = _renk(o.get("renk"), (0.95, 0.95, 0.95))
        ctx.save()
        ctx.set_line_cap(cairo.LINE_CAP_BUTT)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        for lw, col in ((44, (0, 0, 0, 0.35)), (38, (1, 1, 1, 1)), (30, (0.22, 0.23, 0.26, 1))):   # yol görünümü
            ctx.set_line_width(lw * u)
            ctx.set_source_rgba(*col)
            self._cizgi(ctx, kes)
        ctx.set_dash([18 * u, 14 * u], -t * 50 * u)
        ctx.set_line_width(4 * u)
        ctx.set_source_rgba(1, 1, 1, 0.95)
        self._cizgi(ctx, kes)
        ctx.restore()
        # ok ucu
        ctx.save()
        ctx.translate(*uc)
        ctx.rotate(aci)
        ctx.move_to(34 * u, 0)
        ctx.line_to(-12 * u, -30 * u)
        ctx.line_to(-12 * u, 30 * u)
        ctx.close_path()
        ctx.set_source_rgba(*renk, 1)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.1, 0.1, 0.1)
        ctx.set_line_width(3 * u)
        ctx.stroke()
        ctx.restore()
        # birlik simgesi (ucun biraz gerisinde, beyaz kutuda)
        if o.get("ikon"):
            kx, ky = uc[0] - math.cos(aci) * 70 * u, uc[1] - math.sin(aci) * 70 * u - 50 * u
            self._simge_kutusu(ctx, o["ikon"], kx, ky, 58 * u, z.zipla(min(1, a * 3)))
            self._dolu.append((kx - 32 * u, ky - 32 * u, kx + 32 * u, ky + 32 * u))   # Faz-101: etiketler araca binmesin
        if a < 1:
            fx.ok_kivilcim(ctx, uc[0], uc[1], u, t, renk)
        else:
            fx.akis(ctx, pts, u, t, renk)

    @staticmethod
    def _cizgi(ctx, pts):
        if len(pts) < 2:
            return
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.stroke()

    def _simge_kutusu(self, ctx, ikon, x, y, boy, a):
        if a <= 0:
            return
        u = self.u
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(max(0.03, a), max(0.03, a))
        z.yuvarlak_dikdortgen(ctx, -boy / 2 - 6 * u, -boy / 2 - 6 * u, boy + 12 * u, boy + 12 * u, 10 * u) \
            if hasattr(z, "yuvarlak_dikdortgen") else ctx.rectangle(-boy / 2 - 6 * u, -boy / 2 - 6 * u, boy + 12 * u,
                                                                    boy + 12 * u)
        ctx.set_source_rgba(1, 1, 1, 0.96)
        ctx.fill_preserve()
        ctx.set_source_rgb(0.1, 0.1, 0.1)
        ctx.set_line_width(3 * u)
        ctx.stroke()
        s = z.ikon(IKONLAR.get(ikon, ikon), int(boy), (0.1, 0.1, 0.1))
        ctx.set_source_surface(s, -boy / 2, -boy / 2)
        ctx.paint()
        ctx.restore()

    def _hap_boyut(self, metin, ikon=None, boy=40):
        u = self.u
        ys = z.yazi(metin, int(boy * u), "kalin", (1, 1, 1))
        ib = int(boy * 1.1 * u) if ikon else 0
        return ys.get_width() + ib + (34 if ikon else 30) * u, max(ys.get_height(), ib) + 22 * u

    def _yerlestir(self, x, y, ww, hh, kenar=True):
        """Faz-96: çakışmasız yer — yerinde, sonra yukarı/aşağı/sağ/sol/çaprazlar; ekran içinde kalır."""
        u = self.u

        def bin_(k):
            t_ = 0.0
            for o in self._dolu:
                t_ += max(0.0, min(k[2], o[2]) - max(k[0], o[0])) * max(0.0, min(k[3], o[3]) - max(k[1], o[1]))
            if kenar and (k[0] < 10 * u or k[2] > self.w - 10 * u or k[1] < self.h * 0.10 or k[3] > self.h * 0.76):
                t_ += ww * hh
            return t_
        sx, sy = ww * 0.6 + 8 * u, hh + 8 * u
        en_iyi, en_az = (x, y), float("inf")
        for i, j in ((0, 0), (0, -1), (0, 1), (1, 0), (-1, 0), (1, -1), (-1, -1), (1, 1), (-1, 1), (0, -2), (0, 2),
                     (2, 0), (-2, 0), (1, 2), (-1, 2), (1, -2), (-1, -2), (2, 1), (-2, 1), (2, -1), (-2, -1),
                     (0, 3), (0, -3), (1, 3), (-1, 3), (2, 2), (-2, 2), (2, -2), (-2, -2)):   # Faz-99: daha geniş arama
            k = (x + i * sx - ww / 2, y + j * sy - hh / 2, x + i * sx + ww / 2, y + j * sy + hh / 2)
            b = bin_(k)
            if b < en_az - 1:
                en_iyi, en_az = (x + i * sx, y + j * sy), b
            if b <= 1:
                break
        self._dolu.append((en_iyi[0] - ww / 2, en_iyi[1] - hh / 2, en_iyi[0] + ww / 2, en_iyi[1] + hh / 2))
        return en_iyi

    def _hap(self, ctx, x, y, metin, ikon=None, renk=SARI, boy=40, a=1.0, koyu=True):
        """Yuvarlak köşeli rozet: [simge] DEĞER — koyu zemin, renkli çerçeve."""
        if a <= 0.03:
            return
        u = self.u
        ys = z.yazi(metin, int(boy * u), "kalin", (1, 1, 1))
        ib = int(boy * 1.1 * u) if ikon else 0
        ww = ys.get_width() + ib + (34 if ikon else 30) * u
        hh = max(ys.get_height(), ib) + 22 * u
        ctx.save()
        ctx.translate(x, y)
        sc = z.zipla(min(1.0, a))
        ctx.scale(max(0.03, sc), max(0.03, sc))
        r = hh / 2
        ctx.new_sub_path()
        ctx.arc(-ww / 2 + r, 0, r, math.pi / 2, 3 * math.pi / 2)
        ctx.arc(ww / 2 - r, 0, r, -math.pi / 2, math.pi / 2)
        ctx.close_path()
        ctx.set_source_rgba(0.13, 0.14, 0.17, 0.92) if koyu else ctx.set_source_rgba(1, 1, 1, 0.95)
        ctx.fill_preserve()
        ctx.set_source_rgba(*renk, 1)
        ctx.set_line_width(4 * u)
        ctx.stroke()
        xx = -ww / 2 + 16 * u
        if ikon:
            s = z.ikon(IKONLAR.get(ikon, ikon), ib, renk)
            ctx.set_source_surface(s, xx, -ib / 2)
            ctx.paint()
            xx += ib + 8 * u
        ctx.set_source_surface(ys, xx, -ys.get_height() / 2)
        ctx.paint()
        ctx.restore()

    def _kart_kutulari(self, iz, t):
        """Faz-113: bilgi kartı ve büyük yazı ekranda iken kapladıkları alan (etiket/top/rozet buraya yerleşmez).
        Kart, sahnenin odağı üst yarıdaysa alta (altyazının üstüne), değilse üste konur — odak kapanmasın."""
        u, w, h = self.u, self.w, self.h
        out = []
        k = self.s.get("bilgi_karti")
        if k:
            bas = self._an(int(k.get("cumle", 0)), 0.4)
            if bas - 0.2 <= t <= self.sure:
                _, oy = self._odak(iz)
                kh = 230 * u
                self._kart_y = h * 0.74 - kh - 20 * u if oy < h * 0.45 else h * 0.25
                out.append((w * 0.08, self._kart_y - 8 * u, w * 0.92, self._kart_y + kh + 12 * u))
        b = self.s.get("buyuk_yazi")
        if b and b.get("yazi"):
            bas = self._an(int(b.get("cumle", 0)), 0.3)
            if bas - 0.2 <= t <= bas + 3.2:
                out.append((w * 0.04, h * 0.36 - 110 * u, w * 0.96, h * 0.36 + 90 * u))
        out += [k_ for k_ in self._paket_kutulari(t) if k_]
        return out

    def _paket_kutulari(self, t):
        """Faz-128: yıl çipi, belge, damga ve fotoğrafların ekran alanı (etiketler bunlardan kaçar). Yerleri sabit:
        yıl sol üst; belge üst orta; damga orta; fotoğraflar sağ/sol üst köşelerde sırayla."""
        u, w, h = self.u, self.w, self.h
        out = []
        if self.yil:
            out.append((w * 0.05, h * 0.105, w * 0.05 + (len(self.yil) * 40 + 56) * u, h * 0.105 + 98 * u))
        if self.belge and t >= self.belge["bas"] - 0.2:
            kw = w * 0.66
            out.append((w / 2 - kw / 2 - 20 * u, h * 0.30 - kw * 0.31 - 20 * u, w / 2 + kw / 2 + 20 * u,
                        h * 0.30 + kw * 0.31 + 30 * u))
        if self.damga and t >= self.damga["bas"] - 0.2:
            out.append((w * 0.1, h * 0.29 - 110 * u, w * 0.9, h * 0.29 + 110 * u))
        for i, f in enumerate(self.fotolar):
            if t >= f["bas"] - 0.2:
                fw, fh = f["yuzey"].get_width() + 32 * u, f["yuzey"].get_height() + 90 * u
                cx, cy = self._foto_yeri(i, fw, fh)
                out.append((cx - fw / 2 - 20 * u, cy - fh / 2 - 20 * u, cx + fw / 2 + 20 * u, cy + fh / 2 + 24 * u))
        return out

    def _foto_yeri(self, i, fw, fh):
        """Belge yoksa fotoğraflar üst köşelerde; belge varsa altyazı bandının hemen üstünde (üst üste binmesin)."""
        u, w, h = self.u, self.w, self.h
        x = (w - fw / 2 - 40 * u) if i % 2 == 0 else (fw / 2 + 40 * u)
        if self.belge:
            y = h * 0.735 - fh / 2 - 26 * u - (i // 2) * (fh * 0.5)
        else:
            y = h * 0.14 + fh / 2 + 70 * u + (i // 2) * (fh * 0.5)
        return x, y

    def _paket_ciz(self, ctx, iz, t):
        """Faz-128: fotoğraf, belge, damga, yıl çipi (yer ayrıldıktan sonra, üst katmanda)."""
        u, w, h = self.u, self.w, self.h
        for i, f in enumerate(self.fotolar):
            a = z.aralik(t, f["bas"], 0.5)
            if a <= 0:
                continue
            fw, fh = f["yuzey"].get_width() + 32 * u, f["yuzey"].get_height() + 90 * u
            cx, cy = self._foto_yeri(i, fw, fh)
            px, py = iz.p(*f["konum"])   # iğne ipi: fotoğrafın yere bakan kenarından yerine
            ctx.new_path()
            ctx.move_to(cx, cy - fh / 2 + 10 * u if py < cy else cy + fh / 2 - 10 * u)
            ctx.line_to(px, py)
            ctx.set_source_rgba(1, 1, 1, 0.8 * a)
            ctx.set_line_width(2.5 * u)
            ctx.set_dash([8 * u, 6 * u], 0)
            ctx.stroke()
            ctx.set_dash([], 0)
            ctx.arc(px, py, 9 * u, 0, 2 * math.pi)
            ctx.set_source_rgba(0.9, 0.15, 0.15, a)
            ctx.fill()
            gp.polaroid(ctx, f["yuzey"], cx, cy, u, a, f["aci"], str(f.get("alt") or "")[:26])
        if self.belge:
            a = z.aralik(t, self.belge["bas"], 0.5)
            gp.belge(ctx, w / 2, h * 0.30, u, w * 0.66, self.belge["baslik"], self.belge.get("alt", ""), a)
        if self.damga:
            gp.damga(ctx, w / 2, h * 0.29, u, z.buyuk(str(self.damga["yazi"]))[:18], z.aralik(t, self.damga["bas"], 0.5))
        if self.yil:
            gp.yil_cipi(ctx, w * 0.05, h * 0.105, u, self.yil, z.aralik(t, 0.15, 0.4))

    def _bilgi_karti(self, ctx, t):
        """Faz-110: koyu bilgi kartı (çok izlenen kanalların imzası) — solda simge, üstte bölge, kırmızı başlık bandı,
        küçük açıklama, büyük yıl/sayı. Kayarak girer, sahne sonunda çıkar."""
        k = self.s.get("bilgi_karti")
        if not k:
            return
        u, w, h = self.u, self.w, self.h
        bas = self._an(int(k.get("cumle", 0)), 0.4)
        g = z.cikis(z.aralik(t, bas, 0.45)) * (1 - z.yumusak(z.aralik(t, self.sure - 0.4, 0.4)))
        if g <= 0.01:
            return
        kw, kh = w * 0.80, 230 * u
        x, y = (w - kw) / 2 + (1 - g) * w * 0.6, getattr(self, "_kart_y", h * 0.25)
        ctx.save()
        ctx.set_source_rgba(0, 0, 0, 0.45 * g)
        z.yuvarlak_dikdortgen(ctx, x + 8 * u, y + 10 * u, kw, kh, 10 * u)
        ctx.fill()
        z.yuvarlak_dikdortgen(ctx, x, y, kw, kh, 10 * u)
        ctx.set_source_rgba(0.09, 0.09, 0.11, 0.94 * g)
        ctx.fill_preserve()
        ctx.set_source_rgba(1, 1, 1, 0.18 * g)
        ctx.set_line_width(2 * u)
        ctx.stroke()
        kare = kh - 36 * u   # sol: simge karesi (fotoğraf yerine; maliyet yok)
        ctx.rectangle(x + 18 * u, y + 18 * u, kare, kare)
        ctx.set_source_rgba(0.93, 0.90, 0.84, g)
        ctx.fill()
        self._simge_kutusu(ctx, k.get("ikon") or "rekor", x + 18 * u + kare / 2, y + 18 * u + kare / 2, kare * 0.55, g)
        tx = x + 36 * u + kare
        if k.get("ust"):
            ys = _ad_yazisi(z.buyuk(str(k["ust"])), int(20 * u))
            z.yuzey_ciz(ctx, ys, tx + ys.get_width() / 2, y + 30 * u, g)
        if k.get("baslik"):
            ys = z.yazi(z.buyuk(str(k["baslik"])), int(34 * u), "kalin", (1, 1, 1), en_genis=int(kw - kare - 70 * u))
            ctx.rectangle(tx, y + 48 * u, ys.get_width() + 24 * u, ys.get_height() + 12 * u)
            ctx.set_source_rgba(0.62, 0.12, 0.12, g)
            ctx.fill()
            z.yuzey_ciz(ctx, ys, tx + 12 * u + ys.get_width() / 2, y + 54 * u + ys.get_height() / 2, g)
        if k.get("alt"):
            ys = z.yazi(str(k["alt"]), int(20 * u), "orta", (0.85, 0.85, 0.85), en_genis=int(kw - kare - 70 * u))
            z.yuzey_ciz(ctx, ys, tx + ys.get_width() / 2, y + 128 * u, g)
        if k.get("deger"):
            ys = z.yazi(str(k["deger"]), int(64 * u), "kalin", (1, 1, 1), golge=int(4 * u))
            z.yuzey_ciz(ctx, ys, tx + ys.get_width() / 2, y + kh - 46 * u, g)
        ctx.restore()

    def _buyuk_yazi(self, ctx, t):
        """Faz-110: ekranın ortasında büyük vurgu yazısı ("NİSAN 1940", "İŞGAL") + harf aralıklı üst satır + çizgi;
        büyüyerek gelir, hafifçe yaklaşır, söner."""
        b = self.s.get("buyuk_yazi")
        if not b or not b.get("yazi"):
            return
        u, w, h = self.u, self.w, self.h
        bas = self._an(int(b.get("cumle", 0)), 0.3)
        g = z.zipla(z.aralik(t, bas, 0.45)) * (1 - z.yumusak(z.aralik(t, bas + 2.6, 0.5)))
        if g <= 0.02:
            return
        yak = 1 + 0.05 * z.aralik(t, bas, 3.0)
        ctx.save()
        ctx.translate(w / 2, h * 0.36)
        ctx.scale(max(0.03, g * yak), max(0.03, g * yak))
        ys = z.yazi(z.buyuk(str(b["yazi"])), int(96 * u), "kalin", (1, 1, 1), kontur=int(5 * u),
                    kontur_renk=(0.05, 0.05, 0.08), golge=int(12 * u), en_genis=int(w * 0.9))
        z.yuzey_ciz(ctx, ys, 0, 0, min(1.0, g))
        if b.get("ust"):
            us = _ad_yazisi(z.buyuk(str(b["ust"])), int(22 * u))
            z.yuzey_ciz(ctx, us, 0, -ys.get_height() / 2 - 18 * u, min(1.0, g))
        ctx.rectangle(-ys.get_width() * 0.3, ys.get_height() / 2 + 6 * u, ys.get_width() * 0.6, 3 * u)
        ctx.set_source_rgba(1, 0.82, 0.25, min(1.0, g))
        ctx.fill()
        ctx.restore()

    def _ordu_ciz(self, ctx, iz, t):
        """Faz-110: 'ordular' — bayraklı küçük asker topları kümesi konumdan hedefe yürür (sıra sıra, hafif sarsıntıyla);
        hedefe varınca cephe boyunca yayılır."""
        u = self.u
        for o in self.ordular:
            a = z.aralik(t, o["bas"], 0.5)
            if a <= 0:
                continue
            f = z.sinus(z.aralik(t, o["bas"] + 0.4, max(1.5, self.sure - o["bas"] - 1.0)))
            k0, k1 = o["konum"], o.get("hedef") or o["konum"]
            lon, lat = k0[0] + (k1[0] - k0[0]) * f, k0[1] + (k1[1] - k0[1]) * f
            cx, cy = iz.p(lon, lat)
            n = max(3, min(24, int(o.get("sayi", 10))))
            r = 14 * u
            gen_ = r * 2.3 * 2.4 * (1 + 0.8 * f * (1 if o.get("hedef") else 0))
            self._dolu.append((cx - gen_, cy - (n // 4 + 1) * r * 1.1, cx + gen_, cy + (n // 4 + 1) * r * 1.1))
            self._qa_dis.add(len(self._dolu) - 1)   # ordu hedef şehre varır (kasıtlı) — etiketler yine kaçınır
            yuz = bayrak(o["iso"], 64)
            for i in range(n):
                sira, kol = divmod(i, 4)
                ox = (kol - 1.5) * r * 2.3 + (sira % 2) * r * 0.6
                oy = sira * r * 2.1 - (n // 4) * r
                ox *= 1 + 0.8 * f * (1 if o.get("hedef") else 0)   # vardıkça cephe hattına açılır
                x = cx + ox + math.sin(t * 6 + i) * 1.5 * u
                y = cy + oy + abs(math.sin(t * 7 + i * 1.7)) * -2.5 * u
                sc = z.zipla(min(1.0, max(0.0, a * 1.5 - i * 0.03)))
                if sc <= 0.02:
                    continue
                ctx.save()
                ctx.translate(x, y)
                ctx.scale(max(0.03, sc), max(0.03, sc))
                ctx.arc(0, 0, r, 0, 2 * math.pi)
                ctx.save()
                ctx.clip_preserve()
                ctx.translate(-r, -r)
                ctx.scale(2 * r / 64, 2 * r / 64)
                ctx.set_source_surface(yuz, 0, 0)
                ctx.paint()
                ctx.restore()
                ctx.set_source_rgba(0.05, 0.05, 0.08, 1)
                ctx.set_line_width(2 * u)
                ctx.stroke()
                ctx.restore()

    def _ust(self, ctx, t):
        u, w, h = self.u, self.w, self.h
        if self.s.get("etiket"):   # konu çipi: SOL | SAĞ (sağı kırmızı)
            sol, _, sag = str(self.s["etiket"]).partition("|")
            a = z.cikis(z.aralik(t, 0.1, 0.4))
            ys1 = z.yazi(z.buyuk(sol.strip()), int(28 * u), "kalin", (0.1, 0.1, 0.1))
            ys2 = z.yazi(z.buyuk(sag.strip()), int(28 * u), "kalin", (0.85, 0.12, 0.12)) if sag else None
            ww = ys1.get_width() + (ys2.get_width() + 30 * u if ys2 else 0) + 40 * u
            hh = ys1.get_height() + 16 * u
            x, y = w / 2 - ww / 2, h * 0.055
            ctx.save()
            ctx.translate(0, (1 - a) * -40 * u)
            z_r = hh / 2
            ctx.new_sub_path()
            ctx.arc(x + z_r, y + z_r, z_r, math.pi / 2, 3 * math.pi / 2)
            ctx.arc(x + ww - z_r, y + z_r, z_r, -math.pi / 2, math.pi / 2)
            ctx.close_path()
            ctx.set_source_rgba(1, 1, 1, 0.96 * a)
            ctx.fill()
            ctx.set_source_surface(ys1, x + 20 * u, y + 8 * u)
            ctx.paint_with_alpha(a)
            if ys2:
                xx = x + 20 * u + ys1.get_width() + 15 * u
                ctx.set_source_rgba(0.6, 0.6, 0.6, a)
                ctx.rectangle(xx - 2 * u, y + 8 * u, 3 * u, hh - 16 * u)
                ctx.fill()
                ctx.set_source_surface(ys2, xx + 13 * u, y + 8 * u)
                ctx.paint_with_alpha(a)
            ctx.restore()
        if self.s.get("baslik"):   # büyük kanca yazısı (sarı/beyaz, kontur), ilk anlarda
            g = z.zipla(z.aralik(t, 0.15, 0.5)) * (1 - z.yumusak(z.aralik(t, max(2.6, self.sure * 0.45), 0.5)))
            if g > 0.03:
                ys = z.yazi(z.buyuk(str(self.s["baslik"])), int(74 * u), "kalin", (1, 1, 1), kontur=int(7 * u),
                            kontur_renk=(0.05, 0.05, 0.08), golge=int(10 * u), en_genis=int(w * 0.86))
                ctx.save()
                ctx.translate(w / 2, h * 0.19)
                ctx.scale(max(0.03, g), max(0.03, g))
                ctx.rotate(-0.02)
                ctx.set_source_surface(ys, -ys.get_width() / 2, -ys.get_height() / 2)
                ctx.paint()
                ctx.restore()
        self._bilgi_karti(ctx, t)
        self._buyuk_yazi(ctx, t)
        if self.sira:   # geri sayım: halka içinde büyük sıra numarası + ad + değer (ör. 3 · FİLİPİNLER · 1.471)
            sr = self.sira
            a = z.aralik(t, 0.1, 0.5)
            cx, cy, R = w / 2, h * 0.30, 82 * u
            ctx.save()
            ctx.translate(cx, cy)
            sc = z.zipla(a)
            ctx.scale(max(0.03, sc), max(0.03, sc))
            ctx.arc(0, 0, R, 0, 2 * math.pi)
            ctx.set_source_rgba(0.08, 0.09, 0.12, 0.75)
            ctx.fill()
            ilerle = z.yumusak(z.aralik(t, 0.3, max(1.0, self.sure * 0.8)))
            ctx.arc(0, 0, R - 6 * u, -math.pi / 2, -math.pi / 2 + 2 * math.pi * ilerle)
            ctx.set_source_rgb(*SARI)
            ctx.set_line_width(9 * u)
            ctx.stroke()
            ys = z.yazi(str(sr.get("no", "")), int(96 * u), "kalin", (1, 1, 1), golge=int(6 * u))
            ctx.set_source_surface(ys, -ys.get_width() / 2, -ys.get_height() / 2)
            ctx.paint()
            ctx.restore()
            if sr.get("baslik"):
                ys = z.yazi(z.buyuk(str(sr["baslik"])), int(64 * u), "kalin", _renk(sr.get("renk"), (1, 0.45, 0.55)),
                            kontur=int(6 * u), kontur_renk=(0.05, 0.05, 0.08), golge=int(8 * u), en_genis=int(w * 0.9))
                g = z.zipla(z.aralik(t, 0.35, 0.45))
                ctx.save()
                ctx.translate(cx, cy + R + 60 * u)
                ctx.scale(max(0.03, g), max(0.03, g))
                ctx.set_source_surface(ys, -ys.get_width() / 2, -ys.get_height() / 2)
                ctx.paint()
                ctx.restore()
            if sr.get("deger"):
                alt = z.yazi(z.buyuk(str(sr.get("alt", ""))), int(26 * u), "kalin", (1, 1, 1), kontur=int(4 * u),
                             kontur_renk=(0.05, 0.05, 0.08)) if sr.get("alt") else None
                yv = cy + R + 135 * u
                if alt:
                    ctx.set_source_surface(alt, cx - alt.get_width() / 2, yv - alt.get_height() / 2)
                    ctx.paint_with_alpha(z.aralik(t, 0.6, 0.3))
                    yv += 55 * u
                f = z.yumusak(z.aralik(t, 0.6, 1.2))   # değer sayarak gelir (sayıysa)
                ham = str(sr["deger"])
                rakam = "".join(ch for ch in ham if ch.isdigit())
                metin = ham
                if rakam and len(rakam) <= 9 and ham.replace(".", "").replace(",", "").isdigit():
                    n_ = int(int(rakam) * f)
                    metin = f"{n_:,}".replace(",", ".")
                ys = z.yazi(metin, int(58 * u), "kalin", SARI, kontur=int(6 * u), kontur_renk=(0.05, 0.05, 0.08),
                            golge=int(6 * u))
                ctx.set_source_surface(ys, cx - ys.get_width() / 2, yv - ys.get_height() / 2)
                ctx.paint_with_alpha(min(1.0, z.aralik(t, 0.6, 0.3)))
        if self.takvim:   # gün sayacı (sol üst, sayarak artar)
            tk = self.takvim
            bas_t = self._an(1, 0.6)
            f = z.yumusak(z.aralik(t, bas_t, max(1.0, self.sure - bas_t - 1.0)))
            n = int(round(float(tk.get("bas", 1)) + (float(tk.get("son", 1)) - float(tk.get("bas", 1))) * f))
            metin = f"{n}{tk.get('ek', '')}" + (f" {tk['etiket']}" if tk.get("etiket") else "")
            self._hap(ctx, w * 0.27, h * 0.135, metin, "takvim", SARI, 40, z.aralik(t, bas_t - 0.3, 0.4))

    def ciz(self, ctx, t):
        u = self.u
        iz = self._iz(t)
        w_, h_ = self.w, self.h   # sabit alanlar: üst çip/başlık/sıra, altyazı bandı
        r_k = 62 * u   # Faz-103: sağ üstteki konum küresi de sabit alan (etiketler üstüne binmesin)
        self._dolu = [(0, 0, w_, h_ * 0.09), (w_ * 0.05, h_ * 0.74, w_ * 0.95, h_ * 0.84),
                      (w_ - 2 * r_k - 22 * u, h_ * 0.13, w_ - 22 * u, h_ * 0.13 + 2 * r_k)]
        if self.sira:
            self._dolu.append((w_ * 0.1, h_ * 0.22, w_ * 0.9, h_ * 0.30 + 230 * u))
        self._dolu += self._kart_kutulari(iz, t)   # Faz-113: kart/büyük yazı alanı etiketlerden önce ayrılır
        self._sabit = len(self._dolu)
        self._qa_dis = set()
        sars = 0.0
        if self.carpisma and self.c_bas <= t < self.c_bas + 0.6:   # çarpışmada ekran sarsıntısı
            sars = (1 - (t - self.c_bas) / 0.6) * 14 * u
        ctx.save()
        if sars:
            ctx.translate(math.sin(t * 90) * sars, math.cos(t * 77) * sars)
        self._zemin_ciz(ctx, iz)
        self._yakin_ciz(ctx, iz)
        self._stil_ortu(ctx)
        if self.gorunum == "eski":
            gp.eski_gorunum(ctx, self.w, self.h)
        self._harita_katmani(ctx, iz, t)
        self._bulut_ciz(ctx, iz, t)
        self._odak_isigi(ctx, iz, t)
        soluk = 1.0
        if self.yakin:   # Faz-128: yere inerken ülke dolguları çekilir, uydu görüntüsü görünür (sınır çizgisi kalır)
            gk = iz.w / iz.olcek * 111.32
            soluk = max(0.0, min(1.0, (gk - 120.0) / 380.0))
        for d in self.ulkeler:
            if self.tasi and d["iso"] == self.tasi["iso"]:
                continue
            if soluk > 0.02:
                self._ulke_ciz(ctx, iz, d, t, alfa=soluk)
        self._yangin_ciz(ctx, iz, t)
        self._isgal_ciz(ctx, iz, t)
        self._ordu_ciz(ctx, iz, t)
        if self.tasi:   # ülke şekli kayarak hedefe gider (başta yerinde parlar, iz bırakır)
            T = self.tasi
            f = z.sinus(z.aralik(t, T["bas"], 2.2))
            dx = (T["hedef"][0] - T["kaynak"][0]) * f
            dy = (T["hedef"][1] - T["kaynak"][1]) * f
            d = next((x for x in self.ulkeler if x["iso"] == T["iso"]),
                     {"iso": T["iso"], "geo": T["geo"], "renk": bayrak_rengi(T["iso"]), "bas": 0.0})
            if f > 0:   # eski yerinde soluk iz
                ctx.save()
                self._geo_yol(ctx, iz, d["geo"])
                ctx.set_dash([10 * u, 8 * u], 0)
                ctx.set_source_rgba(1, 1, 1, 0.6 * f)
                ctx.set_line_width(2.5 * u)
                ctx.stroke()
                ctx.restore()
            self._ulke_ciz(ctx, iz, d, t, dx, dy)
        for o in self.oklar:
            self._ok_ciz(ctx, iz, o, t)
        if self.carpisma:
            cx, cy = iz.p(*self.carpisma)
            fx.carpisma(ctx, cx, cy, u, t, self.c_bas, self.c_bas + 2.0, 90)
        for i, n in enumerate(self.noktalar):   # yer işareti: radar dalgası + iğne + ad + değer
            a = z.aralik(t, n["bas"], 0.5)
            if a <= 0:
                continue
            x, y = iz.p(*n["konum"])
            renk = _renk(n.get("renk"), (1.0, 0.3, 0.25))
            for k_ in (0.0, 0.33, 0.66):
                q = (t * 0.6 + k_) % 1.0
                ctx.arc(x, y, (10 + 90 * q) * u, 0, 2 * math.pi)
                ctx.set_source_rgba(*renk, 0.7 * (1 - q) ** 1.4 * min(1, a * 2))
                ctx.set_line_width((5 - 3 * q) * u)
                ctx.stroke()
            fx.parilti(ctx, x, y, 60 * u, renk, 0.5 * min(1, a * 2))
            ctx.arc(x, y, 11 * u * z.zipla(a), 0, 2 * math.pi)
            ctx.set_source_rgb(1, 1, 1)
            ctx.fill_preserve()
            ctx.set_source_rgba(*renk, 1)
            ctx.set_line_width(5 * u)
            ctx.stroke()
            self._dolu.append((x - 22 * u, y - 22 * u, x + 22 * u, y + 22 * u))
            for anahtar, dy, ikon, rk, boy, gec in (("etiket", -62, n.get("ikon"), renk, 34, 0.2),
                                                     ("deger", 64, None, SARI, 44, 0.5)):
                if not n.get(anahtar):
                    continue
                ww, hh = self._hap_boyut(str(n[anahtar]), ikon, boy)
                px, py = self._yerlestir(x, y + dy * u, ww, hh)
                a_ = z.aralik(t, n["bas"] + gec, 0.4)
                if math.hypot(px - x, py - (y + dy * u)) > 40 * u and a_ > 0:   # Faz-113: kaydıysa noktaya bağ çizgisi
                    ctx.move_to(x, y)
                    ctx.line_to(px, py)
                    ctx.set_source_rgba(1, 1, 1, 0.75 * a_)
                    ctx.set_line_width(2.2 * u)
                    ctx.stroke()
                self._hap(ctx, px, py, str(n[anahtar]), ikon, rk, boy, a_)
        gorunen = [b for b in self.toplar if t >= b["bas"]]
        for i, b in enumerate(self.toplar):   # countryball'lar: zıplayarak gelir, hafif sallanır
            a = z.zipla(z.aralik(t, b["bas"], 0.5))
            if a <= 0:
                continue
            agiz = self._agiz(b, t, gorunen)
            x, y = iz.p(*b["konum"])
            r0 = float(b.get("boy", 62)) * u
            x, y = self._yerlestir(x, y, r0 * 2.3, r0 * 2.3)   # top, işaret/etiket/rozetin üstüne oturmaz
            r = r0 * a * (1 + 0.05 * agiz)   # Faz-120: konuşurken hafifçe şişer
            y += math.sin(t * 3.1 + i) * 5 * u - abs(math.sin(t * 2.2 + i * 1.3)) * 12 * u   # Faz-101: canlı zıplama
            fx.parilti(ctx, x, y, r * 2.2, (1, 0.9, 0.5), 0.25 * a + 0.2 * agiz)
            countryball(ctx, b["iso"], x, y, r, t + i, b.get("ifade", "mutlu"), b.get("sapka", "yok"),
                        bak=math.sin(t * 0.8 + i) * 0.8, agiz=agiz)
        for rz in self.rozetler:
            a = z.aralik(t, rz["bas"], 0.45)
            x, y = iz.p(*rz["konum"])
            if a > 0.03:
                ww, hh = self._hap_boyut(str(rz.get("deger", "")), rz.get("ikon"), 38)
                x, y = self._yerlestir(x, y, ww, hh)
            self._hap(ctx, x, y, str(rz.get("deger", "")), rz.get("ikon"), _renk(rz.get("renk"), SARI), 38, a)
        self._ping(ctx, iz, t)
        self._paket_ciz(ctx, iz, t)
        self._konum_kuresi(ctx, t)
        self._pirilti(ctx, t)
        fx.isik_supurme(ctx, self.w, self.h, u, t, periyot=3.2, alfa=0.22)
        ctx.set_source_surface(z.vinyet(self.w, self.h, 0.45), 0, 0)
        ctx.paint()
        ctx.restore()
        self._ust(ctx, t)
        self._cakisma_denetle(t)

    def _cakisma_denetle(self, t):
        """Faz-99: canlı yazı-çakışma denetimi — yerleştirilen kutular küçüğünün %15'inden fazla örtüşürse kaydedilir
        (uretim rapora 'yazi_cakismasi' olarak yazar; haftalık denetimde izlenir)."""
        sabit = getattr(self, "_sabit", 4 if self.sira else 3)
        d = self._dolu
        dis = getattr(self, "_qa_dis", set())
        for i in range(sabit, len(d)):
            if i in dis:
                continue
            for j in range(i):
                if j in dis:
                    continue
                a, b = d[i], d[j]
                o = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
                kucuk = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) or 1
                if o > 0.15 * kucuk:
                    CAKISMA.add((id(self), round(t)))
                    return


CAKISMA: set = set()   # (sahne, saniye) — üretim sonunda sayılır


class _Katman:
    """Faz-112: bilgi kartı / büyük yazı katmanlarını başka sahne türlerinde (Tarih Sahnesi çizimli haritası) çizmek
    için Dunya'nın ilgili metotlarını kullanan hafif adaptör."""
    _bilgi_karti = Dunya._bilgi_karti
    _buyuk_yazi = Dunya._buyuk_yazi
    _simge_kutusu = Dunya._simge_kutusu
    _an = Dunya._an

    def __init__(self, s, w, h, sure, anlar):
        self.s, self.w, self.h, self.sure, self.anlar = s, w, h, sure, list(anlar or [])
        self.u = min(w, h) / 1080
        self._dolu = []


def ortak_katmanlar(ctx, spec, w, h, sure, anlar, t, kart_y=None):
    """Harita gibi başka sahnelerde 'bilgi_karti' ve 'buyuk_yazi' çizer (yoksa hiçbir şey yapmaz)."""
    if not (spec.get("bilgi_karti") or spec.get("buyuk_yazi")):
        return
    k = _Katman(spec, w, h, sure, anlar)
    if kart_y is not None:
        k._kart_y = kart_y
    k._bilgi_karti(ctx, t)
    k._buyuk_yazi(ctx, t)


def kaydet():
    """sahneler.TURLER'e 'dunya' türünü ekler (uretim ve sahne() fabrikası tanısın)."""
    from motor.anlatim import sahneler
    sahneler.TURLER.setdefault("dunya", Dunya)


kaydet()
