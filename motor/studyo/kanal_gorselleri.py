"""Faz-82 — kanal görselleri: profil resmi (800×800 monogram), kapak/banner (2560×1440; güvenli alan 1546×423
ortada; kanal/kaynak_*.jpg dönem sahnelerinden kolaj), video filigranı (150×150). Ad/slogan config.yaml 'kanal'.

  python3 -m motor.studyo.kanal_gorselleri --cikti kanal/
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import cairo

from motor.anlatim import cizim as z


def profil(yol: Path, boy: int = 800) -> None:
    """Küçük boyda da okunur monogram: koyu zemin, altın halka, kanal adının baş harfleri (Cardo)."""
    k = z.kanal()
    bas = "".join(w[0] for w in z.buyuk(k["ad"]).split()[:2])
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, boy, boy)
    c = cairo.Context(s)
    m = boy / 2
    c.arc(m, m, m, 0, 2 * math.pi)
    g = cairo.RadialGradient(m, m * 0.8, 0, m, m, m)
    g.add_color_stop_rgb(0, 0.36, 0.10, 0.09)
    g.add_color_stop_rgb(1, 0.16, 0.05, 0.05)
    c.set_source(g)
    c.fill()
    for r_, w_ in ((0.90, 0.022), (0.84, 0.008)):
        c.arc(m, m, m * r_, 0, 2 * math.pi)
        c.set_source_rgb(*z.RENK["altin"])
        c.set_line_width(boy * w_)
        c.stroke()
    ys = z.yazi(bas, int(boy * 0.40), "baslik", z.RENK["altin"], golge=int(boy * 0.012), harf_araligi=int(boy * 0.01))
    z.yuzey_ciz(c, ys, m, m + boy * 0.01)
    s.write_to_png(str(yol))


def _kapla(yol: Path, w: int, h: int):
    from PIL import Image
    im = Image.open(yol).convert("RGB")
    o = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * o) + 1, int(im.height * o) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, int((im.height - h) * 0.35)
    return im.crop((x, y, x + w, y + h))


def banner(yol: Path, w: int = 2560, h: int = 1440) -> None:
    """Dönem sahneleri kolajı (kanal/kaynak_*.jpg; 3 dikey pano) + ortadaki güvenli alanda ad ve slogan."""
    from PIL import Image, ImageDraw, ImageEnhance
    k = z.kanal()
    kaynaklar = sorted((Path(yol).parent).glob("kaynak_*.jpg"))
    tuval = Image.new("RGB", (w, h), (20, 14, 10))
    if kaynaklar:
        n = len(kaynaklar)
        pw = w // n
        for i, kp in enumerate(kaynaklar):
            tuval.paste(_kapla(kp, pw + 2, h), (i * pw, 0))
        tuval = ImageEnhance.Brightness(tuval).enhance(0.72)
        d = ImageDraw.Draw(tuval)
        for i in range(1, n):   # altın ayırıcı çizgiler
            d.rectangle([i * pw - 3, 0, i * pw + 3, h], fill=(214, 170, 60))
    s = z.pil_yuzey(tuval)
    c = cairo.Context(s)
    c.set_source_surface(z.vinyet(w, h, 0.6), 0, 0)
    c.paint()
    gh = 423
    y0 = (h - gh) / 2
    bant = cairo.LinearGradient(0, y0 - 60, 0, y0 + gh + 60)
    bant.add_color_stop_rgba(0, 0.05, 0.03, 0.02, 0.0)
    bant.add_color_stop_rgba(0.2, 0.05, 0.03, 0.02, 0.88)
    bant.add_color_stop_rgba(0.8, 0.05, 0.03, 0.02, 0.88)
    bant.add_color_stop_rgba(1, 0.05, 0.03, 0.02, 0.0)
    c.rectangle(0, y0 - 60, w, gh + 120)
    c.set_source(bant)
    c.fill()
    ad = z.yazi(z.buyuk(k["ad"]), 150, "baslik", (1, 0.97, 0.9), kontur=6, kontur_renk=(0.1, 0.06, 0.03), golge=10,
                harf_araligi=10, en_genis=1500)
    z.yuzey_ciz(c, ad, w / 2, h / 2 - 45)
    alt = k["slogan"]   # yalnız slogan (yayın takvimi yazısı yok)
    if alt:
        sy = z.yazi(alt, 38, "orta", z.RENK["altin"], golge=4, en_genis=1750)
        z.yuzey_ciz(c, sy, w / 2, h / 2 + 95)
    c.set_source_rgba(*z.RENK["altin"], 0.9)
    c.set_line_width(3)
    c.move_to(w / 2 - 330, h / 2 + 50)
    c.line_to(w / 2 - 60, h / 2 + 50)
    c.move_to(w / 2 + 60, h / 2 + 50)
    c.line_to(w / 2 + 330, h / 2 + 50)
    c.stroke()
    gecici = yol.with_suffix(".tmp.png")
    s.write_to_png(str(gecici))
    Image.open(gecici).convert("RGB").save(yol, quality=92)
    gecici.unlink()


def filigran(yol: Path) -> None:
    gecici = yol.with_name("_p.png")
    profil(gecici, 150)
    gecici.rename(yol)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default="kanal")
    a = ap.parse_args(argv)
    d = Path(a.cikti)
    d.mkdir(parents=True, exist_ok=True)
    profil(d / "profil.png")
    banner(d / "banner.jpg")
    filigran(d / "filigran.png")
    print("yazıldı:", ", ".join(str(p) for p in sorted(d.iterdir())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


# Faz-93 — harita kanalı (İngilizce) görselleri: kanal ADINDAN BAĞIMSIZ (kullanıcı adı sonradan değiştirir).
HARITA_BANNER = {"tur": "harita", "yil": 117, "kamera": {"merkez": [22, 40], "genislik_km": 6600},
                 "devletler": [{"ad": "Roma"}, {"ad": "Part", "rakip": True}],
                 "imzasiz": True, "anlatim": [{"metin": "a"}]}


def harita_banner(yol: Path, baslik: str, alt: str, w: int = 2560, h: int = 1440) -> None:
    """Hareketli harita karesi (2560×1440) + ortadaki güvenli alanda (1546×423) başlık ve alt satır."""
    from PIL import Image
    from motor.anlatim import sahneler as sh
    mw, mh = 1920, 1080   # harita 1920×1080 çizilip ölçeklenir (tuval kenarında boşluk kalmaz)
    ms = cairo.ImageSurface(cairo.FORMAT_ARGB32, mw, mh)
    sh.sahne(dict(HARITA_BANNER), mw, mh, 8.0).ciz(cairo.Context(ms), 7.9)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    c.save()
    c.scale(w / mw, h / mh)
    c.set_source_surface(ms, 0, 0)
    c.paint()
    c.restore()
    c.set_source_surface(z.vinyet(w, h, 0.55), 0, 0)
    c.paint()
    gh = 423
    y0 = (h - gh) / 2
    bant = cairo.LinearGradient(0, y0 - 40, 0, y0 + gh + 40)
    for p, a in ((0, 0.0), (0.22, 0.80), (0.78, 0.80), (1, 0.0)):
        bant.add_color_stop_rgba(p, 0.04, 0.05, 0.07, a)
    c.rectangle(0, y0 - 40, w, gh + 80)
    c.set_source(bant)
    c.fill()
    ys = z.yazi(z.buyuk(baslik), 112, "baslik", (1, 0.97, 0.9), kontur=6, kontur_renk=(0.05, 0.05, 0.08), golge=10,
                harf_araligi=8, en_genis=2200)
    z.yuzey_ciz(c, ys, w / 2, h / 2 - 40)
    sy = z.yazi(alt, 40, "orta", z.RENK["altin"], golge=4, en_genis=1500)
    z.yuzey_ciz(c, sy, w / 2, h / 2 + 100)
    c.set_source_rgba(*z.RENK["altin"], 0.9)
    c.set_line_width(3)
    for x0, x1 in ((w / 2 - 360, w / 2 - 70), (w / 2 + 70, w / 2 + 360)):
        c.move_to(x0, h / 2 + 52)
        c.line_to(x1, h / 2 + 52)
    c.stroke()
    gecici = yol.with_suffix(".tmp.png")
    s.write_to_png(str(gecici))
    Image.open(gecici).convert("RGB").save(yol, quality=90)
    gecici.unlink()


def kure_profil(yol: Path, boy: int = 800) -> None:
    """Harfsiz profil: lacivert zemin üzerinde dünya küresi + altın halka (her ad için uygun, küçükte okunur)."""
    from motor.anlatim import harita_ek as ek
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, boy, boy)
    c = cairo.Context(s)
    m = boy / 2
    c.arc(m, m, m, 0, 2 * math.pi)
    g = cairo.RadialGradient(m, m * 0.8, 0, m, m, m)
    g.add_color_stop_rgb(0, 0.10, 0.20, 0.34)
    g.add_color_stop_rgb(1, 0.03, 0.07, 0.14)
    c.set_source(g)
    c.fill_preserve()
    c.clip()
    c.save()
    c.translate(m, m)
    c.scale(0.98, 0.98)
    c.translate(-m, -m)
    ek.kure_ciz(c, boy, boy, boy / 1080, 0.0, (95, 38), 5000)
    c.restore()
    c.reset_clip()
    for r_, w_ in ((0.93, 0.03), (0.86, 0.01)):
        c.arc(m, m, m * r_, 0, 2 * math.pi)
        c.set_source_rgb(*z.RENK["altin"])
        c.set_line_width(boy * w_)
        c.stroke()
    s.write_to_png(str(yol))


def harita_kanali(cikti: Path, baslik: str = "History on the Map",
                  alt: str = "Animated map documentaries · New Shorts every day") -> None:
    import os
    os.environ["ANLATIM_DIL"] = "en"   # haritadaki deniz/dağ/devlet adları İngilizce
    cikti.mkdir(parents=True, exist_ok=True)
    harita_banner(cikti / "banner.jpg", baslik, alt)
    kure_profil(cikti / "profil.png")
    kure_profil(cikti / "filigran.png", 150)


# Faz-97 — "Ya Olsaydı? / Dünyanın En…" kanalı görselleri (uydu haritası + countryball; kanal ADINDAN BAĞIMSIZ).
# Üretimde kanal_hazirla.yml (kanal=yo) çalıştırırken NASA 21600 px dokusuyla yeniden çizilir.
DUNYA_BANNER = {"tur": "dunya", "kamera": {"merkez": [40, 25], "genislik_km": 30000},
                "ulkeler": [{"iso": "TR", "renk": "#e63946"}, {"iso": "JP", "renk": "#ffb703"},
                            {"iso": "BR", "renk": "#2a9d8f"}, {"iso": "IN", "renk": "#f4a261"}],
                "_cumle_anlari": [0.0]}
# Faz-98: başlık + konu hapları yalnız YouTube güvenli alanında (2560×1440'ta ortadaki 1546×423 her cihazda görünür);
# countryball'lar güvenli bandın içinde, başlığın iki yanında. Yayın takvimi yazılmaz (kullanıcı isteği).
BANNER_TOPLAR = [("TR", 430, 715, 125, "mutlu", 0.6), ("BR", 175, 790, 82, "saskin", 0.8),
                 ("JP", 2130, 715, 125, "mutlu", -0.6), ("IN", 2385, 790, 82, "kararli", -0.8)]
BANNER_HAPLAR = [("EN SOĞUK", (0.31, 0.76, 0.97)), ("EN SICAK", (1.0, 0.40, 0.20)),
                 ("EN KALABALIK", (1.0, 0.72, 0.01)), ("YA OLSAYDI?", (0.66, 0.45, 1.0))]


def dunya_banner(yol: Path, baslik: str, alt: str = "", w: int = 2560, h: int = 1440) -> None:
    from PIL import Image
    from motor.anlatim import yaolsaydi as yo
    mw, mh = 1920, 1080
    ms = cairo.ImageSurface(cairo.FORMAT_ARGB32, mw, mh)
    yo.Dunya(dict(DUNYA_BANNER), mw, mh, 6.0).ciz(cairo.Context(ms), 5.5)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    c.save()
    c.scale(w / mw, h / mh)
    c.set_source_surface(ms, 0, 0)
    c.paint()
    c.restore()
    # harita bir ton koyu; ortada yumuşak koyu bant (yazı okunurluğu)
    c.rectangle(0, 0, w, h)
    c.set_source_rgba(0.02, 0.04, 0.09, 0.30)
    c.fill()
    y0, gh = (h - 423) / 2, 423
    bant = cairo.LinearGradient(0, y0 - 60, 0, y0 + gh + 60)
    for p, a in ((0, 0.0), (0.25, 0.72), (0.75, 0.72), (1, 0.0)):
        bant.add_color_stop_rgba(p, 0.02, 0.04, 0.09, a)
    c.rectangle(0, y0 - 60, w, gh + 120)
    c.set_source(bant)
    c.fill()
    for iso, x, y, r, ifade, bak in BANNER_TOPLAR:
        yo.countryball(c, iso, x, y, r, 0.5, ifade, bak=bak)
    ys = z.yazi(z.buyuk(baslik), 80, "kalin", (1, 1, 1), kontur=6, kontur_renk=(0.03, 0.03, 0.06), golge=10,
                en_genis=1420)
    z.yuzey_ciz(c, ys, w / 2, h / 2 - 48)
    # konu hapları (takvim yerine kanalın ne anlattığı)
    yuz = [z.yazi(m, 34, "kalin", (0.05, 0.05, 0.08)) for m, _ in BANNER_HAPLAR]
    pad, ara = 30, 22
    gen = [y.get_width() + 2 * pad for y in yuz]
    x = w / 2 - (sum(gen) + ara * (len(gen) - 1)) / 2
    hy, hh = h / 2 + 78, 62
    for (m, renk), y_, g_ in zip(BANNER_HAPLAR, yuz, gen):
        z.yuvarlak_dikdortgen(c, x, hy - hh / 2, g_, hh, hh / 2)
        c.set_source_rgb(*renk)
        c.fill_preserve()
        c.set_source_rgba(0, 0, 0, 0.55)
        c.set_line_width(3)
        c.stroke()
        z.yuzey_ciz(c, y_, x + g_ / 2, hy)
        x += g_ + ara
    gecici = yol.with_suffix(".tmp.png")
    s.write_to_png(str(gecici))
    Image.open(gecici).convert("RGB").save(yol, quality=90)
    gecici.unlink()


def dunya_topu(c, x: float, y: float, r: float, merkez=(32.0, 30.0), bak: float = 0.35) -> None:
    """Faz-98: uydu dokulu Dünya 'countryball'u — ortografik küre (merkez boylam/enlem), hacim, kontur, iri gözler."""
    import numpy as np
    from PIL import Image
    from motor.anlatim import yaolsaydi as yo
    n = max(64, int(2 * r))
    doku = yo._doku()
    W, H = doku.size
    a = np.asarray(doku)
    yy, xx = np.mgrid[0:n, 0:n]
    u, v = (xx + 0.5) / n * 2 - 1, 1 - (yy + 0.5) / n * 2
    rho = np.sqrt(u * u + v * v)
    ic = rho <= 1
    zz = np.sqrt(np.clip(1 - rho * rho, 0, 1))
    l0, f0 = np.radians(merkez[0]), np.radians(merkez[1])
    lat = np.arcsin(np.clip(v * np.cos(f0) + zz * np.sin(f0), -1, 1))
    lon = l0 + np.arctan2(u, zz * np.cos(f0) - v * np.sin(f0))
    px = ((np.degrees(lon) + 180) % 360 / 360 * W).astype(int) % W
    py = np.clip(((90 - np.degrees(lat)) / 180 * H).astype(int), 0, H - 1)
    rgb = a[py, px].astype(float)
    rgb = np.clip((rgb - 128) * 1.15 + 140, 0, 255)          # canlı renk/kontrast
    isik = np.clip(0.55 + 0.6 * (zz * 0.8 - u * 0.25 + v * 0.3), 0.35, 1.25)[..., None]
    rgba = np.dstack([np.clip(rgb * isik, 0, 255), np.where(ic, 255, 0)]).astype(np.uint8)
    yuz = z.pil_yuzey(Image.fromarray(rgba, "RGBA"))
    c.save()
    c.translate(x, y + r * 0.97)   # zemin gölgesi
    c.scale(1, 0.22)
    c.arc(0, 0, r * 0.85, 0, 2 * math.pi)
    c.restore()
    c.set_source_rgba(0, 0, 0, 0.35)
    c.fill()
    c.save()
    c.translate(x - r, y - r)
    c.scale(2 * r / n, 2 * r / n)
    c.set_source_surface(yuz, 0, 0)
    c.paint()
    c.restore()
    g = cairo.RadialGradient(x - r * 0.35, y - r * 0.45, r * 0.05, x, y, r * 1.02)   # parlama
    g.add_color_stop_rgba(0, 1, 1, 1, 0.40)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.0)
    g.add_color_stop_rgba(1, 0, 0, 0, 0.25)
    c.arc(x, y, r, 0, 2 * math.pi)
    c.set_source(g)
    c.fill()
    c.arc(x, y, r, 0, 2 * math.pi)
    c.set_source_rgb(0.06, 0.06, 0.08)
    c.set_line_width(r * 0.06)
    c.stroke()
    for sx in (-1, 1):   # gözler (countryball üslubu: beyaz, kalın kontur, bakan göz bebeği)
        ex, ey = x + sx * r * 0.30, y - r * 0.10
        c.save()
        c.translate(ex, ey)
        c.scale(r * 0.22, r * 0.27)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgb(1, 1, 1)
        c.fill_preserve()
        c.set_source_rgb(0.06, 0.06, 0.08)
        c.set_line_width(r * 0.045)
        c.stroke()
        c.arc(ex + bak * r * 0.09, ey + r * 0.04, r * 0.10, 0, 2 * math.pi)
        c.set_source_rgb(0.06, 0.06, 0.08)
        c.fill()
        c.arc(ex + bak * r * 0.09 - r * 0.035, ey - r * 0.005, r * 0.032, 0, 2 * math.pi)
        c.set_source_rgb(1, 1, 1)
        c.fill()


def dunya_profil(yol: Path, boy: int = 800) -> None:
    """Faz-98: sıcak turuncu-sarı zemin + ışık halkası + iri gözlü uydu 'Dünya topu' (kanal adından bağımsız;
    98 px'te de okunur, YouTube'un koyu/açık arayüzünde öne çıkar)."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, boy, boy)
    c = cairo.Context(s)
    m = boy / 2
    c.arc(m, m, m, 0, 2 * math.pi)
    c.clip()
    g = cairo.LinearGradient(0, 0, boy, boy)
    g.add_color_stop_rgb(0, 1.0, 0.80, 0.20)
    g.add_color_stop_rgb(1, 1.0, 0.42, 0.13)
    c.rectangle(0, 0, boy, boy)
    c.set_source(g)
    c.fill()
    for i in range(16):   # güneş ışınları
        a0 = i * 2 * math.pi / 16
        c.move_to(m, m)
        c.arc(m, m, boy, a0, a0 + math.pi / 16)
        c.close_path()
    c.set_source_rgba(1, 1, 1, 0.13)
    c.fill()
    halo = cairo.RadialGradient(m, m * 0.98, boy * 0.30, m, m * 0.98, boy * 0.46)
    halo.add_color_stop_rgba(0, 1, 1, 1, 0.55)
    halo.add_color_stop_rgba(1, 1, 1, 1, 0.0)
    c.arc(m, m, boy * 0.46, 0, 2 * math.pi)
    c.set_source(halo)
    c.fill()
    dunya_topu(c, m, m * 0.97, boy * 0.33)
    s.write_to_png(str(yol))


def dunya_kanali(cikti: Path, baslik: str = "Dünyanın en şaşırtıcı bilgileri", alt: str = "") -> None:
    import os
    os.environ["ANLATIM_DIL"] = "tr"
    cikti.mkdir(parents=True, exist_ok=True)
    dunya_banner(cikti / "banner.jpg", baslik, alt)
    dunya_profil(cikti / "profil.png")
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 150, 150)   # filigran: yalnız Dünya topu
    dunya_topu(cairo.Context(s), 75, 72, 62)
    s.write_to_png(str(cikti / "filigran.png"))