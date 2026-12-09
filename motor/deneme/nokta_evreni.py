"""Örnek Shorts — "Nokta Evreni" görsel dili: her şey canlı noktalarla anlatılır (harita/ikon yok), vurucu anlarda
dev tipografi. Konu: "Dünya 100 kişi olsaydı?" (UN WPP 2024 2025 tahminleri, ITU Facts and Figures 2025).

    python3 -m motor.deneme.nokta_evreni --cikti /tmp/nokta          # Gemini seslendirmesiyle (GEMINI_API_KEY)
    python3 -m motor.deneme.nokta_evreni --cikti /tmp/nokta --sessiz # seslendirme yerine tahmini süre (önizleme)
"""
from __future__ import annotations

import argparse
import math
import subprocess
from pathlib import Path

import cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from motor.anlatim import cizim as z

W, H, FPS = 1080, 1920, 30
FONT = Path(__file__).resolve().parents[2] / "assets/fonts/anlatim/Poppins-Bold.ttf"
ZEMIN = (0.03, 0.03, 0.06)

# Kaynak: UN World Population Prospects 2024 (2025 tahmini: dünya 8,23 milyar; Asya %58,8, Afrika %18,8, Amerika
# %12,8, Avrupa %9,0, Okyanusya %0,6; 15 yaş altı %25, 65 yaş üstü %10; Türkiye ≈ %1,04), ITU 2025 (internet %74).
METIN = [
    "Dünyada sekiz milyardan fazla insan yaşıyor.",
    "Peki bütün dünya sadece yüz kişi olsaydı?",
    "Bu yüz kişinin elli dokuzu Asya'da yaşardı.",
    "On dokuzu Afrika'da, on üçü Amerika kıtasında, dokuzu Avrupa'da.",
    "Okyanusya'ya ise bir kişi bile düşmezdi. Sadece yarım kişi!",
    "Peki Türkiye? Yüz kişiden yalnızca biri Türkiye'de yaşardı.",
    "Yirmi beşi on beş yaşından küçük, sadece onu altmış beş yaşından büyük olurdu.",
    "Yüz kişiden yetmiş dördü internete bağlı olurdu.",
    "Geri kalan yirmi altı kişi ise bu videoyu hiç göremezdi.",
    "Sence yüz kişilik dünyada en çok neye şaşırırdın? Yorumlara yaz.",
]
TURUNCU, SARI, YESIL, MAVI, MOR, KIRMIZI, GRI = ((1, 0.45, 0.25), (1, 0.8, 0.2), (0.4, 0.9, 0.55), (0.35, 0.7, 1.0),
                                                   (0.85, 0.5, 1.0), (0.93, 0.16, 0.2), (0.35, 0.37, 0.45))
KITA = [("ASYA", 59, TURUNCU, (300, 620)), ("AFRİKA", 19, SARI, (790, 580)), ("AMERİKA", 13, YESIL, (790, 1040)),
        ("AVRUPA", 9, MAVI, (300, 1170))]
N_TOZ = 1500   # ilk sahnede '8' rakamını oluşturan küçük noktalar (sonra 100 kişiye akar)


# --------------------------------------------------------------------------------------------- yerleşimler
def _ayciçegi(n, mx, my, ara=46.0):
    out = []
    rr = math.sqrt(n) * ara * 0.52
    for j in range(n):
        a = j * 2.39996
        d = rr * math.sqrt((j + 0.5) / n)
        out.append((mx + d * math.cos(a), my + d * math.sin(a)))
    return out


def _izgara(n, cx, cy, sutun=10, ara=78.0):
    sat = math.ceil(n / sutun)
    return [(cx + (i % sutun - (sutun - 1) / 2) * ara, cy + (i // sutun - (sat - 1) / 2) * ara) for i in range(n)]


def _sekiz_noktalari(n):
    im = Image.new("L", (W, H), 0)
    ImageDraw.Draw(im).text((W / 2, H * 0.33), "8", font=ImageFont.truetype(str(FONT), 780), anchor="mm", fill=255)
    a = np.array(im)
    ys, xs = np.nonzero(a > 128)
    r = np.random.default_rng(8)
    i = r.choice(len(xs), n, replace=False)
    return list(zip(xs[i].astype(float), ys[i].astype(float)))


def durumlar():
    """Cümle başına 100 kişinin hedef yeri, rengi, boyu + etiketler + vurgu yazısı."""
    izg = _izgara(100, W / 2, H * 0.40)
    kita_yer, kita_renk, etiket = [], [], []
    for ad, k, renk, (mx, my) in KITA:
        kita_yer += _ayciçegi(k, mx, my)
        kita_renk += [renk] * k
        etiket.append((ad, f"{k}", renk, mx, my + math.sqrt(k) * 24 + 70))
    tr_i = 4   # Asya kümesinin kenarındaki bir kişi Türkiye (Türkiye kıtalar arası; nüfusun çoğu Asya'da)
    yas = [GRI] * 100
    yas_yer = []
    yas_yer += _ayciçegi(25, 250, 620)
    yas_yer += _ayciçegi(65, 560, 1000)
    yas_yer += _ayciçegi(10, 840, 620)
    yas_renk = [SARI] * 25 + [MAVI] * 65 + [MOR] * 10
    net_renk = [MAVI] * 74 + [GRI] * 26
    D = []
    D.append(dict(yer=izg, renk=[SARI] * 100, r=0, toz=True, vurgu=("8 MİLYAR", "İNSAN"), et=[]))
    D.append(dict(yer=izg, renk=[(0.92, 0.92, 0.96)] * 100, r=22, vurgu=None,
                  et=[("100 KİŞİ", "", (1, 1, 1), W / 2, H * 0.40 + 440)]))
    D.append(dict(yer=kita_yer, renk=[TURUNCU] * 59 + [GRI] * 41, r=21, vurgu=None, et=etiket[:1], soluk=range(59, 100)))
    D.append(dict(yer=kita_yer, renk=kita_renk, r=21, vurgu=None, et=etiket))
    okya = dict(yer=kita_yer, renk=kita_renk, r=21, vurgu=("YARIM", "KİŞİ!"), et=etiket, yarim=(W / 2, 1320))
    D.append(okya)
    tr = dict(yer=kita_yer, renk=[c if i != tr_i else KIRMIZI for i, c in enumerate(kita_renk)], r=21, vurgu=None,
              et=etiket, isaret=tr_i, soluk=[i for i in range(100) if i != tr_i])
    D.append(tr)
    D.append(dict(yer=yas_yer, renk=yas_renk, r=20, vurgu=None,
                  et=[("15 YAŞ ALTI", "25", SARI, 250, 620 + 190), ("15–64", "65", MAVI, 560, 1000 + 250),
                      ("65 ÜSTÜ", "10", MOR, 840, 620 + 150)]))
    D.append(dict(yer=izg, renk=net_renk, r=22, vurgu=None, et=[("İNTERNETTE", "74", MAVI, W / 2, H * 0.40 + 420)]))
    D.append(dict(yer=izg, renk=[MAVI] * 74 + [(0.97, 0.97, 1.0)] * 26, r=22, vurgu=("26 KİŞİ", "BU VİDEOYU GÖREMEZDİ"),
                  et=[], soluk=range(0, 74)))
    D.append(dict(yer=_izgara(100, W / 2, H * 0.42, ara=66), renk=kita_renk, r=18, vurgu=("SENCE?", "YORUMA YAZ 👇".replace(" 👇", "")),
                  et=[]))
    return D


# --------------------------------------------------------------------------------------------- çizim
def _kolay(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _yazi(c, metin, boy, x, y, renk, orta=True, kontur=0):
    s = z.yazi(metin, int(boy), "kalin", renk, kontur=kontur)
    c.set_source_surface(s, x - (s.get_width() / 2 if orta else 0), y)
    c.paint()
    return s.get_width(), s.get_height()


def kare(c, t, cs, D, toz0):
    c.set_source_rgb(*ZEMIN)
    c.paint()
    g = cairo.RadialGradient(W / 2, H * 0.45, 50, W / 2, H * 0.45, H * 0.7)
    g.add_color_stop_rgba(0, 0.12, 0.14, 0.30, 0.55)
    g.add_color_stop_rgba(1, 0, 0, 0, 0)
    c.set_source(g)
    c.paint()
    k = max([i for i, x in enumerate(cs) if x["bas"] - 0.25 <= t] or [0])
    onceki, simdi = D[max(0, k - 1)], D[k]
    gec = (t - (cs[k]["bas"] - 0.25)) if k else 1.0
    # 100 kişi
    for i in range(100):
        a = _kolay((gec - i * 0.006) / 0.9)
        x0, y0 = onceki["yer"][i]
        x1, y1 = simdi["yer"][i]
        x, y = x0 + (x1 - x0) * a, y0 + (y1 - y0) * a
        x += math.sin(t * 1.7 + i * 1.3) * 2.2
        y += math.cos(t * 1.3 + i * 0.7) * 2.2
        r0, r1 = onceki["r"], simdi["r"]
        if k == 1:   # toz '8'den 100 kişiye akarken büyür
            r0 = 0
        r = r0 + (r1 - r0) * a
        renk = tuple(p + (q - p) * a for p, q in zip(onceki["renk"][i], simdi["renk"][i]))
        soluk = 0.22 if i in (simdi.get("soluk") or ()) else 1.0
        if r > 0.5:
            c.arc(x, y, r, 0, 2 * math.pi)
            c.set_source_rgba(*renk, soluk)
            c.fill()
            c.arc(x - r * 0.3, y - r * 0.3, r * 0.3, 0, 2 * math.pi)
            c.set_source_rgba(1, 1, 1, 0.3 * soluk)
            c.fill()
        if simdi.get("isaret") == i and a > 0.5:   # Türkiye: nabız halkası + etiket
            p = (t * 1.6) % 1
            c.arc(x, y, r + 10 + 60 * p, 0, 2 * math.pi)
            c.set_source_rgba(*KIRMIZI, 0.8 * (1 - p))
            c.set_line_width(5)
            c.stroke()
            _yazi(c, "TÜRKİYE", 52, x + 40, y - 120, KIRMIZI, orta=False, kontur=4)
    # '8'i oluşturan toz
    if k <= 1:
        for j, (sx, sy) in enumerate(toz0):
            hedef = simdi["yer"][j % 100] if k == 1 else (sx, sy)
            a = _kolay((gec - (j % 50) * 0.01) / 0.8) if k == 1 else 0.0
            x = sx + (hedef[0] - sx) * a + math.sin(t * 2 + j) * 1.5
            y = sy + (hedef[1] - sy) * a + math.cos(t * 2 + j) * 1.5
            gir = _kolay(t / 1.2) if k == 0 else 1.0
            x = x * gir + (W / 2 + math.cos(j) * W) * (1 - gir)
            y = y * gir + (H / 2 + math.sin(j * 1.7) * H) * (1 - gir)
            c.arc(x, y, 4.6, 0, 2 * math.pi)
            c.set_source_rgba(*SARI, 1 - a * 0.9)
            c.fill()
    # yarım kişi
    if simdi.get("yarim"):
        a = _kolay(gec / 0.6)
        x, y = simdi["yarim"]
        c.save()
        c.rectangle(x - 40, y - 40, 40, 80)
        c.clip()
        c.arc(x, y, 30 * a, 0, 2 * math.pi)
        c.set_source_rgb(*MOR)
        c.fill()
        c.restore()
        _yazi(c, "OKYANUSYA  0,6", 42, x, y + 55, MOR)
    # etiketler
    for ad, sayi, renk, x, y in simdi["et"]:
        a = _kolay((gec - 0.3) / 0.4)
        if a <= 0:
            continue
        if sayi:
            _yazi(c, sayi, 78 * a + 1, x, y - 10, renk)
            _yazi(c, ad, 38, x, y + 78, renk)
        else:
            _yazi(c, ad, 64, x, y, renk)
    # vurgu (dev tipografi) — cümlenin ilk 1,6 sn'sinde ekrana çarpar
    if simdi.get("vurgu"):
        b = gec - 0.15
        if 0 <= b <= 2.2 or k in (0, len(D) - 1):
            s = 1 + 0.6 * max(0.0, 1 - b * 4)
            al = min(1.0, b * 5) if b < 1.9 or k in (0, len(D) - 1) else max(0.0, (2.2 - b) / 0.3)
            ust, alt_ = simdi["vurgu"]
            yy = H * 0.585 if k == 0 else H * 0.11
            c.save()
            c.translate(W / 2, yy)
            c.scale(s, s)
            c.push_group()
            bw = 960
            c.set_source_rgb(*KIRMIZI)
            c.rectangle(-bw / 2, -10, bw, 150)
            c.fill()
            _yazi(c, ust, 112, 0, 0, (1, 1, 1))
            if alt_:
                c.set_source_rgb(1, 1, 1)
                c.rectangle(-bw / 2, 150, bw, 90)
                c.fill()
                _yazi(c, alt_, 54, 0, 165, (0.06, 0.06, 0.1))
            c.pop_group_to_source()
            c.paint_with_alpha(al)
            c.restore()


def render(cs, toplam, ses: Path | None, cikti: Path):
    from motor.anlatim import uretim as ur
    D = durumlar()
    toz0 = _sekiz_noktalari(N_TOZ)
    ham = cikti.with_suffix(".ham.mp4")
    ass = cikti.with_suffix(".ass")
    ur.altyazi(cs, W, H, ass, cikti.with_suffix(".srt"))
    n = int(math.ceil(toplam * FPS))
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    c = cairo.Context(s)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-vf", f"ass={ass}", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "19", "-pix_fmt", "yuv420p", str(ham)], stdin=subprocess.PIPE)
    for f in range(n):
        kare(c, f / FPS, cs, D, toz0)
        s.flush()
        p.stdin.write(bytes(s.get_data()))
    p.stdin.close()
    p.wait()
    if ses:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ham), "-i", str(ses), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(cikti)], check=True)
        ham.unlink()
    else:
        ham.rename(cikti)


def efektler(cs):
    out = [(cs[0]["bas"], "darbe"), (cs[1]["bas"], "vuus")]
    for i in (2, 3, 6):
        out += [(cs[i]["bas"] + 0.1 + j * 0.25, "pop") for j in range(3)]
    out += [(cs[4]["bas"] + 0.3, "darbe"), (cs[5]["bas"] + 0.4, "pop"), (cs[7]["bas"], "vuus"),
            (cs[8]["bas"] + 0.2, "darbe"), (cs[9]["bas"], "darbe")]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default="/tmp/nokta")
    ap.add_argument("--sessiz", action="store_true")
    a = ap.parse_args(argv)
    d = Path(a.cikti)
    d.mkdir(parents=True, exist_ok=True)
    cs = [{"id": f"S{i + 1}", "metin": m, "sahne": i} for i, m in enumerate(METIN)]
    from motor.anlatim import uretim as ur
    if a.sessiz:
        sureler = {c["id"]: {"sure_sn": len(c["metin"]) / 14.0} for c in cs}
    else:
        from motor.anlatim import seslendir
        sureler = seslendir.seslendir(cs, d)
    cs, _ = ur.zamanla(cs, sureler, len(cs))
    toplam = cs[-1]["bas"] + cs[-1]["sure"] + 1.6
    ses = None
    if not a.sessiz:
        ses = d / "karisim.wav"
        ur.ses_karisimi(cs, sureler, toplam, ses, efektler(cs))
    render(cs, toplam, ses, d / "nokta_evreni.mp4")
    print(d / "nokta_evreni.mp4", round(toplam, 1), "sn")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
