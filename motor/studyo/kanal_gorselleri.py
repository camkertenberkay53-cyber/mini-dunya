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
    alt = " · ".join(x for x in (k["slogan"], k["takvim_metni"]) if x)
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
