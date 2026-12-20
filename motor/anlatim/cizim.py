"""Faz-81 — anlatım videolarının çizim katmanı (cairo + PIL metin): renkler, yazı, simge rozetleri, kâğıt dokusu,
yumuşatma fonksiyonları. Sahne türleri sahneler.py'de; burası yalnız ortak araçlar."""
from __future__ import annotations

import io
import math
import re
from functools import lru_cache
from pathlib import Path

import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

KOK = Path(__file__).resolve().parents[2]
FONT = KOK / "assets" / "fonts" / "anlatim"
IKON = KOK / "assets" / "ikonlar"
YAZI = {"baslik": FONT / "Cardo-Bold.ttf", "serif": FONT / "Cardo-Regular.ttf", "italik": FONT / "Cardo-Italic.ttf",
        "donem": FONT / "Cinzel.ttf",
        "kalin": FONT / "Poppins-Bold.ttf", "orta": FONT / "Poppins-Medium.ttf", "duz": FONT / "Poppins-Regular.ttf", "formul": FONT / "EBGaramond-VF.ttf", "formul_kalin": FONT / "EBGaramond-VF.ttf"}

# Palet: sıcak parşömen kara, derin petrol mavisi deniz; devletler için doygun ama uyumlu tonlar
RENK = {
    "deniz_ust": (0.141, 0.290, 0.369), "deniz_alt": (0.098, 0.208, 0.278), "deniz_kiyi": (0.62, 0.78, 0.80),
    "kara": (0.914, 0.863, 0.757), "kara_golge": (0.80, 0.72, 0.58), "kiyi": (0.42, 0.34, 0.24),
    "nehir": (0.42, 0.62, 0.70), "murekkep": (0.16, 0.12, 0.09), "kagit": (0.95, 0.91, 0.82), "beyaz": (1, 1, 1),
    "vurgu": (0.74, 0.16, 0.15), "altin": (0.86, 0.66, 0.22),
}
# Faz-134: video başına harita teması (her video aynı parşömen-petrol görünmesin). Sıra kanal kayıt sayısına göre
# döner → art arda iki video asla aynı temada olmaz. Devlet renkleri her temada kara tonundan ayrışır.
TEMALAR = {
    "parsomen": dict(RENK),
    "gece": {"deniz_ust": (0.055, 0.085, 0.150), "deniz_alt": (0.025, 0.040, 0.085), "deniz_kiyi": (0.25, 0.42, 0.58),
             "kara": (0.235, 0.255, 0.300), "kara_golge": (0.165, 0.180, 0.215), "kiyi": (0.62, 0.74, 0.86),
             "nehir": (0.34, 0.56, 0.78)},
    "murekkep": {"deniz_ust": (0.835, 0.865, 0.860), "deniz_alt": (0.770, 0.810, 0.810), "deniz_kiyi": (0.62, 0.68, 0.70),
                 "kara": (0.975, 0.960, 0.915), "kara_golge": (0.880, 0.850, 0.780), "kiyi": (0.14, 0.12, 0.11),
                 "nehir": (0.40, 0.52, 0.62)},
    "zumrut": {"deniz_ust": (0.070, 0.230, 0.360), "deniz_alt": (0.035, 0.145, 0.250), "deniz_kiyi": (0.45, 0.70, 0.76),
               "kara": (0.600, 0.690, 0.500), "kara_golge": (0.460, 0.550, 0.370), "kiyi": (0.20, 0.27, 0.17),
               "nehir": (0.36, 0.62, 0.78)},
    "bozkir": {"deniz_ust": (0.200, 0.290, 0.320), "deniz_alt": (0.135, 0.205, 0.235), "deniz_kiyi": (0.55, 0.66, 0.64),
               "kara": (0.830, 0.700, 0.500), "kara_golge": (0.690, 0.555, 0.360), "kiyi": (0.40, 0.27, 0.15),
               "nehir": (0.40, 0.58, 0.64)},
}
TEMA_SIRASI = ("parsomen", "gece", "bozkir", "murekkep", "zumrut")


def palet_uret(tohum: int) -> dict:
    """Faz-139: tohumdan harita paleti (5 sabit temanın ötesi). İki aile: açık kara (kum/okr/zeytin/gri) + koyu-orta
    deniz ya da koyu kara + çok koyu deniz. Devlet renkleri (doygun, orta açıklık) her iki ailede kara tonundan ayrışır."""
    import colorsys
    import random
    r = random.Random(tohum)
    hls = lambda h, l, s: tuple(round(x, 3) for x in colorsys.hls_to_rgb(h % 1, l, s))
    # deniz tonu mora kaymaz (rakip devlet rengi mor; karışmasın): camgöbeği…lacivert
    deniz_h = r.choice([r.uniform(0.50, 0.57), r.uniform(0.57, 0.63), r.uniform(0.44, 0.50)])
    kara_h = r.choice([r.uniform(0.05, 0.10), r.uniform(0.10, 0.16), r.uniform(0.18, 0.30), r.uniform(0.55, 0.62),
                       r.uniform(0.02, 0.05)])   # kiremit…okr…zeytin…arduvaz
    if r.random() < 0.6:   # açık kara
        kl, ks = r.uniform(0.74, 0.90), r.uniform(0.18, 0.55)
        dl, ds = r.uniform(0.18, 0.40), r.uniform(0.25, 0.65)
        kiyi = hls(kara_h, 0.28, 0.35)
        mod = "acik"
    else:   # koyu kara
        kl, ks = r.uniform(0.20, 0.28), r.uniform(0.08, 0.25)
        dl, ds = r.uniform(0.05, 0.10), r.uniform(0.30, 0.55)
        kiyi = hls(deniz_h, 0.72, 0.45)
        mod = "koyu"
    return {"deniz_ust": hls(deniz_h, dl, ds), "deniz_alt": hls(deniz_h, max(0.03, dl - 0.07), ds),
            "deniz_kiyi": hls(deniz_h, min(0.85, dl + 0.35), ds * 0.6), "kara": hls(kara_h, kl, ks),
            "kara_golge": hls(kara_h, kl - 0.12, ks), "kiyi": kiyi, "nehir": hls(deniz_h, 0.55, 0.45),
            "_ad": f"{mod}-{int(deniz_h * 100)}-{int(kara_h * 100)}"}


def zemin_renkleri(ust, alt, kayma: float = 0.0):
    """Faz-139: harita dışı sahnelerin (zaman, karşılaştırma, alıntı) koyu zemini videonun paletinden türer; varsayılan
    temada eski renkler aynen kalır. Hep koyu (açık yazı okunur)."""
    if all(RENK[k] == TEMALAR["parsomen"][k] for k in ("deniz_ust", "kara")):
        return ust, alt
    import colorsys
    h, _, s_ = colorsys.rgb_to_hls(*RENK["deniz_alt"])
    h2, _, s2 = colorsys.rgb_to_hls(*RENK["kara"])
    hh = (h if s_ >= s2 else h2) + kayma
    return colorsys.hls_to_rgb(hh % 1, 0.15, min(0.45, s_ + 0.1)), colorsys.hls_to_rgb(hh % 1, 0.07, min(0.5, s_ + 0.1))


def tema_uygula(ad: str) -> str:
    RENK.update(TEMALAR["parsomen"])
    if ad.startswith("uret:"):   # Faz-139: üretilmiş palet ('uret:<tohum>')
        p = palet_uret(int(ad[5:]))
        RENK.update({k: v for k, v in p.items() if not k.startswith("_")})
        return ad
    ad = ad if ad in TEMALAR else "parsomen"
    RENK.update(TEMALAR[ad])
    return ad


# Faz-92: renk körlüğüne uygun — kırmızının rakibi yeşil değil mavi (kırmızı-yeşil karışmaz)
DEVLET_RENKLERI = [(0.70, 0.16, 0.15), (0.14, 0.40, 0.66), (0.80, 0.56, 0.16), (0.36, 0.25, 0.55), (0.15, 0.42, 0.58),
                   (0.55, 0.30, 0.18), (0.48, 0.52, 0.20), (0.62, 0.22, 0.42)]
ADLI_RENK = {"osmanli": (0.70, 0.16, 0.15), "safevi": (0.05, 0.50, 0.55), "memluk": (0.80, 0.56, 0.16),
             "bizans": (0.36, 0.25, 0.55), "venedik": (0.15, 0.42, 0.58), "akkoyunlu": (0.85, 0.82, 0.74),
             "habsburg": (0.80, 0.68, 0.18), "macaristan": (0.16, 0.36, 0.64), "timurlu": (0.25, 0.35, 0.60),
             "selcuklu": (0.20, 0.40, 0.55), "anadolu selcuklu": (0.20, 0.40, 0.55), "roma": (0.55, 0.12, 0.20),
             "rusya": (0.30, 0.36, 0.56), "mogol": (0.45, 0.30, 0.20), "turkiye": (0.80, 0.10, 0.12)}


def hex_renk(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def koyu(c, k=0.6):
    return tuple(x * k for x in c[:3])


def acik(c, k=0.35):
    return tuple(x + (1 - x) * k for x in c[:3])


# ------------------------------------------------------------------ zaman eğrileri

def kis(x: float) -> float:
    return 0.0 if x <= 0 else 1.0 if x >= 1 else x


def yumusak(x: float) -> float:   # ease-in-out (kübik)
    x = kis(x)
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


def sinus(x: float) -> float:     # Faz-86: sinüs ease-in-out — kamera için en akıcı (yumuşak hızlanma/yavaşlama)
    return 0.5 - 0.5 * math.cos(math.pi * kis(x))


def cikis(x: float) -> float:     # ease-out
    x = kis(x)
    return 1 - (1 - x) ** 3


def zipla(x: float) -> float:     # ease-out-back (küçük taşma: "pop")
    x = kis(x)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def aralik(t: float, bas: float, sure: float) -> float:
    return kis((t - bas) / max(1e-6, sure))


# ------------------------------------------------------------------ yüzeyler

def pil_yuzey(img: Image.Image) -> cairo.ImageSurface:
    """RGBA PIL görüntüsü → önceden çarpılmış ARGB32 cairo yüzeyi."""
    a = np.asarray(img.convert("RGBA"), dtype=np.float32)
    al = a[..., 3:4] / 255.0
    bgra = np.empty(a.shape, dtype=np.uint8)
    bgra[..., 0] = (a[..., 2] * al[..., 0]).astype(np.uint8)
    bgra[..., 1] = (a[..., 1] * al[..., 0]).astype(np.uint8)
    bgra[..., 2] = (a[..., 0] * al[..., 0]).astype(np.uint8)
    bgra[..., 3] = a[..., 3].astype(np.uint8)
    h, w = bgra.shape[:2]
    stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, w)
    buf = np.zeros((h, stride // 4, 4), dtype=np.uint8)
    buf[:, :w] = bgra
    return cairo.ImageSurface.create_for_data(bytearray(buf.tobytes()), cairo.FORMAT_ARGB32, w, h, stride)


def dil() -> str:
    """Faz-89: anlatım dili (ANLATIM_DIL: tr | en). İkinci (İngilizce) kanal aynı motoru kullanır."""
    import os
    return (os.environ.get("ANLATIM_DIL") or "tr").lower()


def kanal() -> dict:
    """config.yaml 'kanal' bölümü (ad, slogan, takvim_metni, aciklama_altbilgi). Faz-82. Faz-89: KANAL_AYAR ile
    başka bir ayar dosyası (ör. İngilizce kanal: kanallar/en/config.yaml)."""
    import os
    import yaml
    try:
        yol = os.environ.get("KANAL_AYAR") or str(Path(__file__).resolve().parents[2] / "config.yaml")
        k = yaml.safe_load(Path(yol).read_text()).get("kanal") or {}
    except (OSError, ValueError):
        k = {}
    return {"ad": k.get("ad") or "TARİH SAHNESİ", "slogan": k.get("slogan") or "", "takvim_metni": k.get("takvim_metni") or "",
            "aciklama_altbilgi": k.get("aciklama_altbilgi") or ""}


def buyuk(metin: str) -> str:
    """Türkçe büyük harf: i → İ, ı → I (str.upper() 'i'yi 'I' yapar). İngilizcede düz upper()."""
    if dil() == "en":
        return str(metin).upper()
    return str(metin).replace("i", "İ").replace("ı", "I").upper()


def yuzey_ciz(ctx: cairo.Context, s: cairo.ImageSurface, x: float, y: float, alfa: float = 1.0,
              olcek: float = 1.0, merkez: bool = True) -> None:
    if alfa <= 0.003 or abs(olcek) < 0.01:   # görünmez; sıfır ölçek cairo matrisini tekilleştirir
        return
    w, h = s.get_width(), s.get_height()
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(olcek, olcek)
    if merkez:
        ctx.translate(-w / 2, -h / 2)
    ctx.set_source_surface(s, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_GOOD)
    ctx.paint_with_alpha(max(0.0, min(1.0, alfa)))
    ctx.restore()


@lru_cache(maxsize=32)
def _cmap(yol: str) -> frozenset:
    try:
        from fontTools.ttLib import TTFont
        return frozenset(TTFont(yol).getBestCmap())
    except Exception:   # noqa: BLE001 — fontTools yoksa denetim atlanır
        return frozenset()


def _kapsar(yol: str, metin: str) -> bool:
    c = _cmap(yol)
    return not c or all(ord(k) in c for k in metin if not k.isspace())


@lru_cache(maxsize=64)
def _font(tur: str, boy: int) -> ImageFont.FreeTypeFont:
    yol = YAZI[tur]
    agirlik = YAZI_AGIRLIK.get(tur) or {"formul": 500, "formul_kalin": 700}.get(tur)
    f = ImageFont.truetype(str(yol), boy)
    if tur == "donem" and agirlik is None and str(yol).endswith("Cinzel.ttf"):
        agirlik = 700   # Faz-87: Cinzel değişken font — kalın kesit (dönem harita yazıları)
    if agirlik is not None:
        try:
            f.set_variation_by_axes([agirlik])
        except Exception:   # noqa: BLE001 — eski FreeType / sabit font: varsayılan kalınlık
            pass
    return f


# Faz-139: video başına YAZI TİPİ KİTİ (görsel kimlik üreteci). Hepsi OFL (assets/fonts/anlatim/OFL-*.txt), Türkçe
# harflerin tamamı var. (dosya, değişken font ağırlığı)
_VF = lambda ad, w=None: (FONT / ad, w)
YAZI_KITLERI = {
    "klasik": {},   # Cardo + Cinzel + Poppins (varsayılan)
    "belgesel": {"baslik": _VF("PlayfairDisplay-VF.ttf", 700), "serif": _VF("Lora-VF.ttf", 400),
                 "italik": _VF("Lora-Italic-VF.ttf", 400), "donem": _VF("PlayfairDisplay-VF.ttf", 800),
                 "kalin": _VF("Montserrat-VF.ttf", 700), "orta": _VF("Montserrat-VF.ttf", 500),
                 "duz": _VF("Montserrat-VF.ttf", 400)},
    "garamond": {"baslik": _VF("EBGaramond-VF.ttf", 700), "serif": _VF("EBGaramond-VF.ttf", 400),
                 "italik": _VF("EBGaramond-Italic-VF.ttf", 400), "donem": _VF("EBGaramond-VF.ttf", 800),
                 "kalin": _VF("Oswald-VF.ttf", 600), "orta": _VF("Oswald-VF.ttf", 500),
                 "duz": _VF("Montserrat-VF.ttf", 400)},
    "modern": {"baslik": _VF("SpaceGrotesk-VF.ttf", 700), "kalin": _VF("SpaceGrotesk-VF.ttf", 700),
               "orta": _VF("SpaceGrotesk-VF.ttf", 500), "duz": _VF("SpaceGrotesk-VF.ttf", 400)},
    "manset": {"baslik": _VF("BebasNeue-Regular.ttf"), "kalin": _VF("Oswald-VF.ttf", 700),
               "orta": _VF("Oswald-VF.ttf", 500), "duz": _VF("Montserrat-VF.ttf", 400)},
}
_YAZI_VARSAYILAN = dict(YAZI)
YAZI_AGIRLIK: dict = {"formul": 500, "formul_kalin": 700}


def yazi_kiti_uygula(ad: str) -> str:
    ad = ad if ad in YAZI_KITLERI else "klasik"
    YAZI.clear()
    YAZI.update(_YAZI_VARSAYILAN)
    YAZI_AGIRLIK.clear()
    for tur, (yol, w) in YAZI_KITLERI[ad].items():
        YAZI[tur] = yol
        if w is not None:
            YAZI_AGIRLIK[tur] = w
    _font.cache_clear()
    yazi.cache_clear()
    return ad


@lru_cache(maxsize=512)
def yazi(metin: str, boy: int, tur: str = "kalin", renk=(1, 1, 1), kontur: int = 0, kontur_renk=(0, 0, 0),
         golge: int = 0, harf_araligi: int = 0, en_genis: int = 0) -> cairo.ImageSurface:
    """Metin → yüzey (kenar çizgisi, yumuşak gölge, harf aralığı, en_genis piksele satır kırma)."""
    if tur in YAZI and not _kapsar(str(YAZI[tur]), metin):   # Faz-148: eksik glif (φ, δ, ₀, →…) → kare kutu çıkmasın
        tur = "formul_kalin" if tur in ("kalin", "baslik", "manset") else "formul"
    f = _font(tur, boy)
    satirlar = [metin]
    if en_genis:
        satirlar, sat = [], ""
        for k in metin.split():
            aday = (sat + " " + k).strip()
            if f.getlength(aday) + harf_araligi * len(aday) > en_genis and sat:
                satirlar.append(sat)
                sat = k
            else:
                sat = aday
        satirlar.append(sat)

    def gen(s):
        return f.getlength(s) + harf_araligi * max(0, len(s) - 1)
    pay = kontur + golge * 2 + 4
    asc, desc = f.getmetrics()
    sat_h = int((asc + desc) * 1.08)
    W = int(max(gen(s) for s in satirlar)) + pay * 2
    H = sat_h * len(satirlar) + pay * 2
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    def yaz(d, renk_, kontur_=0, kontur_renk_=(0, 0, 0), dx=0, dy=0):
        for i, s in enumerate(satirlar):
            x = (W - gen(s)) / 2 + dx
            y = pay + i * sat_h + dy
            if harf_araligi:
                for ch in s:
                    d.text((x, y), ch, font=f, fill=renk_, stroke_width=kontur_, stroke_fill=kontur_renk_)
                    x += f.getlength(ch) + harf_araligi
            else:
                d.text((x, y), s, font=f, fill=renk_, stroke_width=kontur_, stroke_fill=kontur_renk_)
    rgb = lambda c, a=255: tuple(int(v * 255) for v in c[:3]) + (a,)
    if golge:
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        yaz(ImageDraw.Draw(g), (0, 0, 0, 170), kontur, (0, 0, 0, 170), dx=golge // 2, dy=golge // 2)
        img = Image.alpha_composite(img, g.filter(ImageFilter.GaussianBlur(golge)))
    yaz(ImageDraw.Draw(img), rgb(renk), kontur, rgb(kontur_renk))
    return pil_yuzey(img)


@lru_cache(maxsize=128)
def ikon(ad: str, boy: int, renk=(1, 1, 1)) -> cairo.ImageSurface:
    """game-icons SVG (siyah zemin yolu atılır) → renkli simge yüzeyi."""
    import cairosvg
    yol = IKON / f"{ad}.svg"
    if not yol.exists():
        yol = IKON / "flag-objective.svg"
    svg = yol.read_text()
    svg = re.sub(r'<path d="M0 0h512v512H0z"\s*/>', "", svg)
    hexr = "#%02x%02x%02x" % tuple(int(v * 255) for v in renk[:3])
    svg = svg.replace('fill="#fff"', f'fill="{hexr}"')
    png = cairosvg.svg2png(bytestring=svg.encode(), output_width=boy, output_height=boy)
    return pil_yuzey(Image.open(io.BytesIO(png)))


IKON_ADLARI = {   # senaryodaki Türkçe simge adları → dosya
    "ordu": "crossed-swords", "savas": "crossed-swords", "kilic": "sword-brandish", "suvari": "cavalry",
    "atli": "mounted-knight", "sipahi": "mounted-knight", "piyade": "pikeman", "okcu": "archer", "top": "cannon",
    "gemi": "galleon", "donanma": "galleon", "kadirga": "trireme", "yelkenli": "sailboat", "liman": "anchor",
    "kervan": "caravan", "deve": "camel", "kale": "castle", "kule": "stone-tower", "bayrak": "flag-objective",
    "sancak": "tower-flag", "tac": "crown", "sultan": "king", "hukumdar": "king", "kral": "king", "miğfer": "visored-helm",
    "migfer": "visored-helm", "asker": "spartan-helmet", "altin": "coins", "para": "two-coins", "hazine": "open-treasure-chest",
    "sandik": "chest", "vergi": "money-stack", "kulce": "gold-bar", "defter": "open-book", "kitap": "open-book",
    "ferman": "scroll-unfurled", "belge": "scroll-unfurled", "yazi": "quill-ink", "harita": "treasure-map",
    "bugday": "wheat", "tarim": "wheat", "koyun": "sheep", "hayvan": "sheep", "kovan": "beehive", "bal": "beehive",
    "kilise": "church", "tapinak": "greek-temple", "yuruyus": "walking-boot", "at": "horse-head", "mal": "wooden-crate",
}


def ikon_dosyasi(ad: str) -> str:
    from motor.anlatim.cografya import sade
    s = sade(ad or "").replace(" ", "")
    for k, v in IKON_ADLARI.items():
        if sade(k).replace(" ", "") == s:
            return v
    return ad if (IKON / f"{ad}.svg").exists() else "flag-objective"


@lru_cache(maxsize=128)
def rozet(ad: str, cap: int, zemin=(0.70, 0.16, 0.15), simge=(1, 1, 1), metin: str | None = None) -> cairo.ImageSurface:
    """Yuvarlak simge rozeti: renkli zemin, beyaz halka, yumuşak gölge, ortada simge."""
    pay = int(cap * 0.25)
    W = cap + 2 * pay
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, W)
    c = cairo.Context(s)
    # gölge
    g = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse([pay, pay + cap * 0.08, pay + cap, pay + cap * 1.08], fill=(0, 0, 0, 120))
    c.set_source_surface(pil_yuzey(g.filter(ImageFilter.GaussianBlur(cap * 0.08))), 0, 0)
    c.paint()
    r = cap / 2
    c.arc(W / 2, W / 2, r, 0, 2 * math.pi)
    c.set_source_rgb(1, 1, 1)
    c.fill()
    grad = cairo.LinearGradient(0, pay, 0, pay + cap)
    grad.add_color_stop_rgb(0, *acik(zemin, 0.12))
    grad.add_color_stop_rgb(1, *koyu(zemin, 0.85))
    c.arc(W / 2, W / 2, r * 0.88, 0, 2 * math.pi)
    c.set_source(grad)
    c.fill()
    if metin is not None:   # Faz-87b: sayı/yüzde rozeti — anlamsız simge yerine sayının kendisi
        boy = int(cap * (0.34 if len(metin) <= 3 else 0.27 if len(metin) <= 5 else 0.21))
        ys = yazi(metin, boy, "donem", simge, golge=int(cap * 0.02), en_genis=int(cap * 0.8))
        yuzey_ciz(c, ys, W / 2, W / 2)
        return s
    ic = ikon(ikon_dosyasi(ad), int(cap * 0.58), simge)
    yuzey_ciz(c, ic, W / 2, W / 2)
    return s


SAYI_DESENLERI = [re.compile(r"%\s?\d+(?:[.,]\d+)?"), re.compile(r"\b\d+(?:[.,]\d+)?\s?%"),
                  re.compile(r"\b\d+(?:[.,]\d+)?\s(?:bin|milyon|milyar)\b"), re.compile(r"\b\d{1,3}(?:\.\d{3})+\b")]


def sayi_ayir(etiket: str) -> tuple[str | None, str]:
    """Kart kalemindeki ilk sayı/yüzde → (rozette gösterilecek sayı, sayısız etiket). Sayı yoksa (None, etiket)."""
    for desen in SAYI_DESENLERI:   # önce yüzde (%60), sonra 60%, "3,8 milyon", 1.000.000 — yıllar simgeli kalır
        m = desen.search(etiket or "")
        if m:
            kalan = (etiket[:m.start()] + etiket[m.end():]).strip(" :-–,")
            sayi = m.group(0)
            return (sayi.replace(" ", "") if "%" in sayi else sayi), " ".join(kalan.split()) or etiket
    return None, etiket


@lru_cache(maxsize=8)
def kagit_dokusu(w: int, h: int, tohum: int = 7) -> cairo.ImageSurface:
    """İnce kâğıt/grenli doku (çarpma ile değil düşük opaklıkla üstüne boyanır)."""
    rng = np.random.default_rng(tohum)
    kucuk = rng.normal(0, 1, (h // 6 + 2, w // 6 + 2)).astype(np.float32)
    img = Image.fromarray(((kucuk - kucuk.min()) / (np.ptp(kucuk) + 1e-6) * 255).astype(np.uint8)).resize(
        (w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(3))
    ince = rng.normal(0, 1, (h, w)).astype(np.float32)
    a = np.asarray(img, dtype=np.float32) * 0.7 + (ince - ince.min()) / (np.ptp(ince) + 1e-6) * 255 * 0.3
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(a, 0, 255).astype(np.uint8)[..., None]
    rgba[..., 3] = 255
    return pil_yuzey(Image.fromarray(rgba, "RGBA"))


@lru_cache(maxsize=4)
def vinyet(w: int, h: int, guc: float = 0.55) -> cairo.ImageSurface:
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    g = cairo.RadialGradient(w / 2, h / 2, min(w, h) * 0.35, w / 2, h / 2, max(w, h) * 0.75)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0.05, 0.03, 0.02, guc)
    c.set_source(g)
    c.paint()
    return s


def yuvarlak_dikdortgen(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def egri_noktalari(noktalar: list[tuple[float, float]], adim: int = 16) -> list[tuple[float, float]]:
    """Catmull-Rom ile yumuşatılmış çoklu çizgi (rotalar düz kırık çizgi gibi görünmesin)."""
    if len(noktalar) < 3:
        if len(noktalar) == 2:   # iki nokta: hafif kavis
            (x0, y0), (x1, y1) = noktalar
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            dx, dy = x1 - x0, y1 - y0
            kx, ky = mx - dy * 0.12, my + dx * 0.12
            return [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * kx + t * t * x1,
                     (1 - t) ** 2 * y0 + 2 * (1 - t) * t * ky + t * t * y1) for t in np.linspace(0, 1, adim * 2)]
        return noktalar
    p = [noktalar[0]] + noktalar + [noktalar[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for t in np.linspace(0, 1, adim, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in (0, 1)))
    out.append(noktalar[-1])
    return out


def yol_kesiti(noktalar, oran: float):
    """Çoklu çizginin baştan 'oran' kadarı ve uçtaki konum/yön."""
    if len(noktalar) < 2:
        return noktalar, (noktalar[0] if noktalar else (0, 0)), 0.0
    d = [0.0]
    for (x0, y0), (x1, y1) in zip(noktalar, noktalar[1:]):
        d.append(d[-1] + math.hypot(x1 - x0, y1 - y0))
    hedef = d[-1] * kis(oran)
    out = [noktalar[0]]
    for i in range(1, len(noktalar)):
        if d[i] >= hedef:
            f = (hedef - d[i - 1]) / max(1e-6, d[i] - d[i - 1])
            x = noktalar[i - 1][0] + (noktalar[i][0] - noktalar[i - 1][0]) * f
            y = noktalar[i - 1][1] + (noktalar[i][1] - noktalar[i - 1][1]) * f
            out.append((x, y))
            aci = math.atan2(noktalar[i][1] - noktalar[i - 1][1], noktalar[i][0] - noktalar[i - 1][0])
            return out, (x, y), aci
        out.append(noktalar[i])
    aci = math.atan2(noktalar[-1][1] - noktalar[-2][1], noktalar[-1][0] - noktalar[-2][0])
    return out, noktalar[-1], aci
