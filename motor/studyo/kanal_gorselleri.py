"""Faz-82 — kanal görselleri: profil resmi (800×800), kapak/banner (2560×1440; güvenli alan 1546×423 ortada),
video filigranı (150×150). Ad/slogan config.yaml 'kanal' bölümünden; harita anlatım motoruyla çizilir.

  python3 -m motor.studyo.kanal_gorselleri --cikti kanal/
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import cairo

from motor.anlatim import cizim as z
from motor.anlatim import sahneler as sh


def profil(yol: Path, boy: int = 800) -> None:
    """Küçük boyda da okunur: kırmızı zemin, altın halka, beyaz rota + iğne (harita simgesi), alt yayda kısa ad yok."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, boy, boy)
    c = cairo.Context(s)
    m = boy / 2
    c.arc(m, m, m, 0, 2 * math.pi)
    c.set_source_rgb(*z.RENK["deniz_alt"])
    c.fill()
    c.arc(m, m, m * 0.93, 0, 2 * math.pi)
    c.set_source_rgb(*z.RENK["altin"])
    c.fill()
    c.arc(m, m, m * 0.86, 0, 2 * math.pi)
    c.set_source_rgb(*z.RENK["vurgu"])
    c.fill()
    # kesikli rota (sol alttan sağ üste kavis) + ok ucu + iğne
    noktalar = z.egri_noktalari([(boy * 0.24, boy * 0.72), (boy * 0.44, boy * 0.48), (boy * 0.60, boy * 0.64),
                                 (boy * 0.70, boy * 0.46)], 80)
    c.set_line_width(boy * 0.035)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_dash([boy * 0.05, boy * 0.045])
    c.set_source_rgb(1, 0.97, 0.9)
    c.move_to(*noktalar[0])
    for p in noktalar[1:]:
        c.line_to(*p)
    c.stroke()
    c.set_dash([])
    # başlangıç noktası
    c.arc(*noktalar[0], boy * 0.045, 0, 2 * math.pi)
    c.set_source_rgb(1, 0.97, 0.9)
    c.fill()
    # varış iğnesi: ucu rota sonunda, başı yukarıda (damla)
    x, y = noktalar[-1]
    r = boy * 0.085
    hx, hy = x, y - r * 2.1
    c.move_to(x, y)
    c.line_to(hx - r * 0.92, hy + r * 0.40)
    c.arc(hx, hy, r, math.pi - 0.41, 0.41)
    c.close_path()
    c.set_source_rgb(*z.RENK["altin"])
    c.fill_preserve()
    c.set_source_rgb(1, 0.97, 0.9)
    c.set_line_width(boy * 0.016)
    c.stroke()
    c.arc(hx, hy, r * 0.40, 0, 2 * math.pi)
    c.set_source_rgb(1, 0.97, 0.9)
    c.fill()
    s.write_to_png(str(yol))


def banner(yol: Path, w: int = 2560, h: int = 1440) -> None:
    """Gerçek harita (anlatım motoru) + ortadaki güvenli alanda ad, slogan ve yayın takvimi."""
    k = z.kanal()
    spec = {"tur": "harita", "kamera": {"merkez": [32, 37], "genislik_km": 4200}, "imzasiz": True,
            "rotalar": [{"yol": ["İstanbul", "Konya", "Halep", "Şam", "Kahire"], "ikon": "ordu", "tur": "rota"},
                        {"yol": ["Edirne", "Belgrad", "Buda"], "ikon": "atli", "tur": "ok"},
                        {"yol": ["Bursa", "Tebriz"], "ikon": "kervan", "tur": "rota"}],
            "sehirler": [{"ad": "İstanbul", "vurgu": True}, {"ad": "Kahire"}, {"ad": "Tebriz"}]}
    harita = sh.sahne(spec, w, h, 6.0)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    harita.ciz(c, 5.9)
    # güvenli alan şeridi (1546×423, ortada): yumuşak koyu bant
    gw, gh = 1546, 423
    y0 = (h - gh) / 2
    bant = cairo.LinearGradient(0, y0 - 40, 0, y0 + gh + 40)
    bant.add_color_stop_rgba(0, 0.06, 0.04, 0.03, 0.0)
    bant.add_color_stop_rgba(0.18, 0.06, 0.04, 0.03, 0.86)
    bant.add_color_stop_rgba(0.82, 0.06, 0.04, 0.03, 0.86)
    bant.add_color_stop_rgba(1, 0.06, 0.04, 0.03, 0.0)
    c.rectangle(0, y0 - 40, w, gh + 80)
    c.set_source(bant)
    c.fill()
    ad = z.yazi(z.buyuk(k["ad"]), 150, "baslik", (1, 0.97, 0.9), kontur=6, kontur_renk=(0.1, 0.06, 0.03), golge=10,
                harf_araligi=10, en_genis=gw - 40)
    z.yuzey_ciz(c, ad, w / 2, h / 2 - 45)
    alt = " · ".join(x for x in (k["slogan"], k["takvim_metni"]) if x)
    if alt:
        sy = z.yazi(alt, 38, "orta", z.RENK["altin"], golge=4, en_genis=gw + 200)
        z.yuzey_ciz(c, sy, w / 2, h / 2 + 95)
    # ince altın çizgiler
    c.set_source_rgba(*z.RENK["altin"], 0.9)
    c.set_line_width(3)
    for yy in (h / 2 + 50,):
        c.move_to(w / 2 - 330, yy)
        c.line_to(w / 2 - 60, yy)
        c.move_to(w / 2 + 60, yy)
        c.line_to(w / 2 + 330, yy)
    c.stroke()
    gecici = yol.with_suffix(".tmp.png")
    s.write_to_png(str(gecici))
    from PIL import Image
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
