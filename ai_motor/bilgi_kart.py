"""BİLGİ KARTLARI (hareketli görüntünün üstünde; haritalarla aynı kimlik: Cinzel + EB Garamond, ince altın çizgi).
Kart hiçbir zaman donmuş kare üstüne gelmez: arka klip oynamaya devam eder, yalnızca kararır/buğulanır.
Türler: isim · tarih · sayi (iki ordu) · liste (sebepler) · durum (kanatların hâli) · cizelge (yıllar) · tek (tek büyük sayı) · canli (sahne sürerken ince şerit) · duzen (halkalar)
python bilgi_kart.py SPEC.json AD ARKA.mp4 CIKTI.mp4 SURE [--bas SN] [--kare u]   (u: 0-1, yalnız o anın jpg'si)"""
import json, os, subprocess, sys
import cairo, cv2
import numpy as np
BUR = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BUR)
from bilgi_ekrani import metin, buyuk, sar, yazitiplerini_kur, BASLIK_FONT as B, METIN_FONT as M, KREM, ALTIN
W, H, FPS = 1920, 1080, 24
KIRMIZI, MAVI, SOLUK = (.86, .20, .14), (.33, .55, .86), (.92, .89, .82)
TARAF = {0: KIRMIZI, 1: MAVI, 2: ALTIN}
yum = lambda x: (lambda q: q * q * (3 - 2 * q))(min(1., max(0., x)))
cik = lambda x: 1 - (1 - min(1., max(0., x))) ** 3
gir = lambda t, a, s=.7: yum((t - a) / s)
SAYDAM, KUCUK = .62, .80                   # kutu koyuluğu ve boyu çarpanı (kullanıcı kararı 29 Aralık: kutu kalsın ama arkadaki klibi kapatmasın)


def perde(cr, x0, y0, x1, y1, duraklar):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    for p, a in duraklar: g.add_color_stop_rgba(p, .035, .03, .025, a * .5)
    cr.set_source(g); cr.paint()


def cizgi(cr, x0, y0, x1, y1, q, renk=ALTIN, en=2.5, a=1.):
    if q <= 0: return
    cr.set_source_rgba(*renk, a); cr.set_line_width(en); cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.move_to(x0, y0); cr.line_to(x0 + (x1 - x0) * q, y0 + (y1 - y0) * q); cr.stroke()


def golge_metin(cr, s, x, y, boy, **k):
    a = k.get('alfa', 1.); g = dict(k, renk=(0, 0, 0), alfa=a * .55)
    for dx, dy, f in ((0, 0, .30), (-2, 0, .30), (2, 0, .30), (0, 2, .45), (2, 3, .55)): metin(cr, s, x + dx, y + dy, boy, **dict(g, alfa=a * f))      # kutu saydam: okunurluğu yazının kendi gölgesi taşır
    metin(cr, s, x, y, boy, **k)


def ust(cr, t, S, q):
    cr.translate(0, 60)                         # blok ekranın ortasına otursun
    golge_metin(cr, buyuk(S['baslik']), W / 2, 178, 60, font=B, renk=KREM, alfa=q * gir(t, .15), hiza="orta", kalin=True, aralik=5)
    if S.get('alt'): golge_metin(cr, S['alt'], W / 2, 234, 34, font=M, renk=ALTIN, alfa=q * gir(t, .45), hiza="orta")
    c = 268 if S.get('alt') else 226; e = cik((t - .3) / .9); cizgi(cr, W / 2, c, W / 2 - 250, c, e, a=q * .9, en=2); cizgi(cr, W / 2, c, W / 2 + 250, c, e, a=q * .9, en=2)


def k_isim(cr, t, S, q):
    """Alt bant: ad, unvan. Görüntü açık kalır."""
    r = TARAF[S.get('taraf', 2)]; x, y = 150, 838
    if S.get('sag'): perde(cr, W, 0, W * .35, 0, [(0, .78 * q), (1, 0)]); h, x, d = "sag", W - 150, -1
    else: perde(cr, 0, 0, W * .65, 0, [(0, .78 * q), (1, 0)]); h, d = "sol", 1
    cizgi(cr, x - 30 * d, y - 62, x - 30 * d, y + 118, cik(t / .7), r, 6, q)
    golge_metin(cr, buyuk(S['ad']), x, y, 74, font=B, renk=KREM, alfa=q * gir(t, .2), hiza=h, kalin=True, aralik=4)
    for i, s in enumerate(S.get('satir', [])):
        golge_metin(cr, s, x, y + 54 + i * 46, 38, font=M, renk=ALTIN if i == 0 else KREM, alfa=q * gir(t, .6 + .35 * i), hiza=h)


def k_tarih(cr, t, S, q):
    """Yer ve tarih: sol altta küçük, sade."""
    perde(cr, 0, H, 0, H * .6, [(0, .75 * q), (1, 0)])
    golge_metin(cr, buyuk(S['ad']), 150, 912, 58, font=B, renk=KREM, alfa=q * gir(t, .1), kalin=True, aralik=4)
    cizgi(cr, 152, 936, 152 + 360, 936, cik((t - .3) / .9), a=q, en=2.5)
    golge_metin(cr, S['alt'], 150, 984, 38, font=M, renk=ALTIN, alfa=q * gir(t, .5))


def k_sayi(cr, t, S, q):
    ust(cr, t, S, q)
    for i, o in enumerate(S['ordular']):
        x = W * (.27 if i == 0 else .73); r = TARAF[o['taraf']]; a = q * gir(t, .7 + i * .5); s = cik((t - .8 - i * .5) / 1.8)
        n = int(round(o['sayi'] * s / 1000.) * 1000)
        golge_metin(cr, buyuk(o['ad']), x, 420, 46, font=B, renk=KREM, alfa=a, hiza="orta", kalin=True, aralik=5)
        golge_metin(cr, o.get('aralik') or f"{n:,}".replace(",", "."), x, 560, 76 if o.get('aralik') else 128, font=B, renk=r, alfa=a, hiza="orta", kalin=True)
        en = 560; oran = o['sayi'] / max(z['sayi'] for z in S['ordular'])
        cizgi(cr, x - en / 2, 622, x + en / 2, 622, 1, SOLUK, 10, a * .22); cizgi(cr, x - en / 2, 622, x + en / 2, 622, oran * s, r, 10, a)
        for j, y in enumerate(o['satir']): golge_metin(cr, y, x, 694 + j * 50, 38, font=M, renk=KREM, alfa=q * gir(t, 1.8 + i * .5 + j * .35), hiza="orta")
    cizgi(cr, W / 2, 380, W / 2, 780, cik((t - .6) / 1), a=q * .55, en=1.5)
    if S.get('not'): golge_metin(cr, S['not'], W / 2, 900, 32, font=M, renk=SOLUK, alfa=q * gir(t, 2.6), hiza="orta")


def k_liste(cr, t, S, q):
    ust(cr, t, S, q); n = len(S['madde']); sut = 1500 / n
    for i, m in enumerate(S['madde']):
        z = m.get('ac', 1. + i * 1.4); x = W / 2 - 750 + sut * (i + .5); a = q * gir(t, z)
        golge_metin(cr, str(i + 1), x, 470, 120, font=B, renk=ALTIN, alfa=a, hiza="orta")
        cizgi(cr, x - 60, 506, x + 60, 506, cik((t - z) / .8), a=a, en=2)
        golge_metin(cr, buyuk(m['ad']), x, 580, 40, font=B, renk=KREM, alfa=a, hiza="orta", kalin=True, aralik=2, en_cok=sut - 40)
        for j, y in enumerate(m['satir']): golge_metin(cr, y, x, 640 + j * 46, 36, font=M, renk=KREM, alfa=q * gir(t, z + .35 + j * .2), hiza="orta")
        if i: cizgi(cr, x - sut / 2, 400, x - sut / 2, 740, cik((t - z) / .9), a=q * .4, en=1.5)


def k_durum(cr, t, S, q):
    ust(cr, t, S, q); n = len(S['kanat']); en = 440; bos = 60; x0 = W / 2 - (n * en + (n - 1) * bos) / 2
    for i, k in enumerate(S['kanat']):
        z = k.get('ac', .8 + i * .8); x = x0 + i * (en + bos); a = q * gir(t, z); s = cik((t - z - .2) / 1.3)
        r = {'iyi': (.55, .74, .42), 'orta': ALTIN, 'kotu': KIRMIZI}[k['hal']]
        golge_metin(cr, buyuk(k['ad']), x, 470, 44, font=B, renk=KREM, alfa=a, kalin=True, aralik=3)
        cizgi(cr, x, 506, x + en, 506, 1, SOLUK, 12, a * .22); cizgi(cr, x, 506, x + en, 506, k['oran'] * s, r, 12, a)
        golge_metin(cr, k['durum'], x, 566, 40, font=M, renk=r, alfa=q * gir(t, z + .5))
        for j, y in enumerate(k.get('satir', [])): golge_metin(cr, y, x, 616 + j * 44, 34, font=M, renk=KREM, alfa=q * gir(t, z + .8 + j * .2))


def k_cizelge(cr, t, S, q):
    ust(cr, t, S, q); x0, x1, y = 300, W - 300, 560; yil = S['yillar']; bas, son = S['aralik']
    cizgi(cr, x0 - 90, y, x1 + 90, y, cik((t - .5) / S.get('sur', 4.5)), a=q * .9, en=3)
    for i, m in enumerate(yil):
        z = m['ac']; x = x0 + (x1 - x0) * (m['yil'] - bas) / (son - bas); a = q * gir(t, z); r = TARAF[m.get('taraf', 2)]; cr.new_path()
        cr.set_source_rgba(.05, .04, .03, a); cr.arc(x, y, 17, 0, 7); cr.fill(); cr.new_path(); cr.set_source_rgba(*r, a); cr.arc(x, y, 11 * cik((t - z) / .6), 0, 7); cr.fill()
        golge_metin(cr, str(m.get('yazi', m['yil'])), x, y - 50, 74, font=B, renk=KREM, alfa=a, hiza="orta", kalin=True)
        for j, s in enumerate(m['satir']): golge_metin(cr, s, x, y + 72 + j * 46, 40 if j == 0 else 34, font=M, renk=ALTIN if j == 0 else KREM, alfa=q * gir(t, z + .3 + j * .2), hiza="orta")


def k_tek(cr, t, S, q):
    """Bir yanda tek büyük bilgi; görüntünün öbür yarısı açık kalır."""
    sag = S.get('sag'); perde(cr, W if sag else 0, 0, W * (.38 if sag else .62), 0, [(0, .86 * q), (.55, .6 * q), (1, 0)])
    x = W - 150 if sag else 150; h = "sag" if sag else "sol"; d = -1 if sag else 1
    y = 450
    if S.get('buyuk'): golge_metin(cr, S['buyuk'], x, y + 30, 190, font=B, renk=ALTIN, alfa=q * gir(t, .15), hiza=h, kalin=True); y += 120
    golge_metin(cr, buyuk(S['ad']), x, y, 54, font=B, renk=KREM, alfa=q * gir(t, .4), hiza=h, kalin=True, aralik=3)
    cizgi(cr, x, y + 30, x + 420 * d, y + 30, cik((t - .5) / .9), a=q, en=2.5)
    for j, s in enumerate(S['satir']): golge_metin(cr, s, x, y + 90 + j * 52, 40, font=M, renk=KREM, alfa=q * gir(t, .9 + j * .4), hiza=h)


def k_canli(cr, t, S, q):
    """Sahne oynarken görüntüyü kapatmayan ince şerit (sol alt): altın çizgi, küçük başlık, tek satır bilgi."""
    if S.get('ek'):                                # iki satırlı cam panel: ad, bilgi, detay
        cr.select_font_face(M, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); cr.set_font_size(38); en = cr.text_extents(S['alt']).width; cr.set_font_size(32); en = max(en, cr.text_extents(S['ek']).width); cr.select_font_face(B, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(31); en = max(en, cr.text_extents(buyuk(S['ad'])).width + 3 * len(S['ad'])) + 68
        x, y = panel(cr, S, q, t, en, 186); golge_metin(cr, S['alt'], x, y + 112, 38, font=M, renk=KREM, alfa=q * gir(t, .45, .5)); golge_metin(cr, S['ek'], x, y + 158, 32, font=M, renk=SOLUK, alfa=q * gir(t, .95, .5)); return
    x, y, a = 120, 958, q; en = 0
    for m, boy, f, k in ((buyuk(S['ad']), 32, B, True), (S['alt'], 36, M, False)):
        cr.select_font_face(f, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if k else cairo.FONT_WEIGHT_NORMAL); cr.set_font_size(boy); en = max(en, cr.text_extents(m).width + (2.2 * len(m) if k else 0))
    en += 76; s = cik(t / .6); cr.save(); cr.rectangle(x - 24, y - 58, en * s, 116); cr.clip()
    g = cairo.LinearGradient(x - 24, 0, x - 24 + en, 0)
    for p, u in ((0, .66), (.75, .5), (1, 0)): g.add_color_stop_rgba(p, .035, .03, .025, u * a * .55)
    cr.set_source(g); cr.paint(); cr.restore()
    cizgi(cr, x - 24, y - 58, x - 24, y + 58, s, TARAF[S.get('taraf', 2)], 5, a)
    golge_metin(cr, buyuk(S['ad']), x, y - 12, 32, font=B, renk=ALTIN, alfa=a * gir(t, .25, .5), kalin=True, aralik=2)
    golge_metin(cr, S['alt'], x, y + 34, 36, font=M, renk=KREM, alfa=a * gir(t, .45, .5))


def k_duzen(cr, t, S, q):
    """İç içe halkalar: dıştan içe tek tek açılır (ordugâh düzeni)."""
    ust(cr, t, S, q); n = len(S['halka']); X, Y = W * .36, 590
    for i, h in enumerate(S['halka']):
        z = .8 + i * 1.1; a = q * gir(t, z); r = 290 * (n - i) / n; ic = i == n - 1; renk = KIRMIZI if ic else ALTIN; cr.new_path()
        cr.set_source_rgba(*renk, a * (.55 if ic else .07)); cr.arc(X, Y, r, 0, 7); cr.fill(); cr.new_path(); cr.set_source_rgba(*renk, a * .95); cr.set_line_width(3)
        cr.arc(X, Y, r, -1.5708, -1.5708 + 6.2832 * cik((t - z) / 1.)); cr.stroke(); yy = Y - 210 + i * 420 / (n - 1); xx = W * .60
        cx = (max(r * r - (yy - Y) ** 2, 0)) ** .5 if abs(yy - Y) < r else 0; cizgi(cr, X + cx, yy if cx else Y, xx - 24, yy, cik((t - z - .3) / .7), renk, 1.8, a * .7)
        golge_metin(cr, h, xx, yy + 13, 42, font=M, renk=KREM, alfa=q * gir(t, z + .4))


def _uclar(cr, x0, y, x1, renk, a, en=1.6):
    """İki ucu eriyen ince çizgi."""
    g = cairo.LinearGradient(x0, y, x1, y); g.add_color_stop_rgba(0, *renk, a); g.add_color_stop_rgba(.55, *renk, a * .7); g.add_color_stop_rgba(1, *renk, 0); cr.set_source(g); cr.set_line_width(en); cr.new_path(); cr.move_to(x0, y); cr.line_to(x1, y); cr.stroke()


def panel(cr, S, q, t, en, boy):
    """Sinematik cam: sol kenarı altın ışıklı, sağa doğru eriyen saydam levha; üstte altta ince çizgiler. Arkadaki sahne net görünür. İç köşesini verir."""
    sag = S.get('sag'); x = W - 110 - en if sag else 110; y = H - 90 - boy; s = cik(t / .8); D = 150; dol = S['tur'] in ('taktik', 'kesit')      # dol: levhanın tamamı eşit (harita)
    cr.save(); cr.rectangle(x - 2, y - 2, (en + D) * s, boy + 4); cr.clip(); g = cairo.LinearGradient(x, 0, x + en + (0 if dol else D * .6), 0)
    for p, u in (((0, .62), (1, .62)) if dol else ((0, .78), (.45, .62), (.8, .36), (1, 0))): g.add_color_stop_rgba(p, .035, .040, .052, u * q * SAYDAM)
    cr.set_source(g); cr.rectangle(x, y, en + (0 if dol else D), boy); cr.fill(); g = cairo.LinearGradient(0, y, 0, y + boy); g.add_color_stop_rgba(0, 1, .97, .9, .075 * q); g.add_color_stop_rgba(.3, 1, 1, 1, 0); cr.set_source(g); cr.rectangle(x, y, en * .8, boy); cr.fill()
    v = (t - .3) / 1.2
    if 0 < v < 1: m = x - 200 + (en + 400) * yum(v); g = cairo.LinearGradient(m - 170, y, m + 170, y + 60); g.add_color_stop_rgba(0, 1, .9, .7, 0); g.add_color_stop_rgba(.5, 1, .92, .74, .13 * q); g.add_color_stop_rgba(1, 1, .9, .7, 0); cr.set_source(g); cr.rectangle(x, y, en, boy); cr.fill()
    _uclar(cr, x, y, x + en + D * .5, ALTIN, q * .85); _uclar(cr, x, y + boy, x + en + D * .5, ALTIN, q * .55); cr.restore()
    h = boy * cik(t / .55); g = cairo.LinearGradient(x - 16, 0, x + 30, 0); g.add_color_stop_rgba(0, 1, .80, .42, 0); g.add_color_stop_rgba(.35, 1, .80, .42, .30 * q); g.add_color_stop_rgba(1, 1, .80, .42, 0); cr.set_source(g); cr.rectangle(x - 16, y + (boy - h) / 2, 46, h); cr.fill()
    cr.set_source_rgba(*ALTIN, q); cr.rectangle(x - 2, y + (boy - h) / 2, 4.5, h); cr.fill()
    a = q * gir(t, .25, .5); cr.save(); cr.translate(x + 40, y + 40); cr.rotate(.7854); cr.rectangle(-6, -6, 12, 12); cr.restore(); cr.set_source_rgba(*ALTIN, a); cr.fill()
    golge_metin(cr, buyuk(S['ad']), x + 62, y + 51, 32, font=B, renk=ALTIN, alfa=a, kalin=True, aralik=3); _uclar(cr, x + 32, y + 68, x + 32 + (en - 64) * cik((t - .3) / 1.1), KREM, q * .35, 1.2)
    return x + 32, y


def nokta(cr, x, y, r, renk, a):
    cr.new_path(); cr.set_source_rgba(*renk, a); cr.arc(x, y, max(r, .01), 0, 7); cr.fill()


def isik(cr, x, y, r, renk, a):
    """Yumuşak parıltı (ekran ışığı)."""
    g = cairo.RadialGradient(x, y, 0, x, y, r); g.add_color_stop_rgba(0, *renk, a); g.add_color_stop_rgba(.35, *renk, a * .32); g.add_color_stop_rgba(1, *renk, 0); cr.set_source(g); cr.new_path(); cr.arc(x, y, r, 0, 7); cr.fill()


def k_zincir(cr, t, S, q):
    """Birbirine bağlanan adımlar: çizgi ilerler, her durakta bilgi açılır. adim: [[ad, açıklama], ...]"""
    n = len(S['adim']); ad = S.get('en', 1420) / n; x, y = panel(cr, S, q, t, S.get('en', 1420) + 40, 212); T = max(1.6, min(S.get('hiz', 3.2), 1. * n))
    u = min(1., max(0., (t - .4) / T)); X = lambda i: x + 14 + ad * i; cizgi(cr, X(0), y + 92, X(n - 1), y + 92, 1, SOLUK, 2, q * .25); cizgi(cr, X(0), y + 92, X(n - 1), y + 92, u, ALTIN, 3, q)
    if 0 < u < 1: nokta(cr, X((n - 1) * u), y + 92, 15, ALTIN, q * .25); nokta(cr, X((n - 1) * u), y + 92, 6, KREM, q)
    for i, m in enumerate(S['adim']):
        z = .4 + T * i / max(1, n - 1); a = q * gir(t, z, .45); r = KIRMIZI if i == S.get('vurgu', -1) else ALTIN; nokta(cr, X(i), y + 92, 11 * cik((t - z) / .4), r, a)
        golge_metin(cr, buyuk(m[0]), X(i) - 12, y + 144, 31, font=B, renk=KREM, alfa=a, kalin=True, en_cok=ad - 24)
        if len(m) > 1: golge_metin(cr, m[1], X(i) - 12, y + 188, 32, font=M, renk=SOLUK, alfa=q * gir(t, z + .2, .45), en_cok=ad - 24)


def k_saat(cr, t, S, q):
    """Gece kadranı: gün batımından şafağa ilerleyen ışık. an: 0-1 (gecenin neresi), bas: ibrenin başladığı yer"""
    import math
    x, y = panel(cr, S, q, t, 760, 250); cx, cy, R = x + 158, y + 206, 112; u = S.get('bas', 0.) + (S['an'] - S.get('bas', 0.)) * cik((t - .4) / 2.); aci = lambda v: math.pi * (1 + v)
    cr.new_path(); cr.set_source_rgba(*SOLUK, q * .3); cr.set_line_width(3); cr.arc(cx, cy, R, aci(0), aci(1)); cr.stroke(); cr.new_path(); cr.set_source_rgba(*ALTIN, q); cr.set_line_width(5); cr.arc(cx, cy, R, aci(0), aci(max(u, .001))); cr.stroke()
    for i in range(9): v = aci(i / 8); cizgi(cr, cx + math.cos(v) * (R - 14), cy + math.sin(v) * (R - 14), cx + math.cos(v) * (R - 4), cy + math.sin(v) * (R - 4), 1, SOLUK, 2, q * .6 * gir(t, .2 + i * .05, .3))
    v = aci(u); nokta(cr, cx + math.cos(v) * R, cy + math.sin(v) * R, 20, KREM, q * .22); nokta(cr, cx + math.cos(v) * R, cy + math.sin(v) * R, 11, KREM, q); cizgi(cr, cx - R - 16, cy, cx + R + 16, cy, 1, SOLUK, 2, q * .5)
    g0, g1 = S.get('uc', ["gün batımı", "şafak"]); golge_metin(cr, g0, cx - R, cy + 32, 24, font=M, renk=SOLUK, alfa=q * gir(t, .5), hiza="orta"); golge_metin(cr, g1, cx + R, cy + 32, 24, font=M, renk=SOLUK, alfa=q * gir(t, .5), hiza="orta")
    for j, s in enumerate(S['satir']): golge_metin(cr, s, x + 326, y + 124 + j * 50, 42 if j == 0 else 34, font=M, renk=KREM if j == 0 else SOLUK, alfa=q * gir(t, .8 + .35 * j), en_cok=390)


def k_ordu(cr, t, S, q):
    """Nokta nokta ordu karşılaştırması (bir nokta = 1.000 kişi). ordular: [[ad, aralık, en az, en çok, taraf], ...] (bin kişi)"""
    x, y = panel(cr, S, q, t, 1180, 330); yy = y + 82
    for i, (ad, ar, az, cok, tr) in enumerate(S['ordular']):
        r = TARAF[tr]; z = .5 + i * .7; a = q * gir(t, z); golge_metin(cr, buyuk(ad), x, yy + 26, 28, font=B, renk=KREM, alfa=a, kalin=True); golge_metin(cr, ar, x, yy + 66, 34, font=M, renk=tuple(.55 * k + .45 for k in r), alfa=a)
        for j in range(cok): b = q * gir(t, z + .1 + j * 1.5 / cok, .3); nokta(cr, x + 330 + (j % 50) * 16, yy + 16 + (j // 50) * 20, 5.6, r, b * (1 if j < az else .6))
        yy += 100
    golge_metin(cr, S.get('not', "Bir nokta 1.000 kişi · soluk noktalar: üst tahmin"), x, y + 306, 27, font=M, renk=SOLUK, alfa=q * gir(t, 1.6))


def k_sayac(cr, t, S, q):
    """Sıfırdan akan büyük sayı + açıklama (yan panel)."""
    u = cik((t - .3) / 1.6); s = f"{int(round(S['say'] * u)):,}".replace(",", "" if S.get('yil') else "."); g = 150 + 62 * len(str(S['say'])); x, y = panel(cr, S, q, t, g + 620, 212)
    golge_metin(cr, s, x, y + 172, 112, font=B, renk=KREM, alfa=q * gir(t, .25), kalin=True); cizgi(cr, x + g - 46, y + 82, x + g - 46, y + 186, cik((t - .5) / .7), ALTIN, 2.5, q)
    for j, m in enumerate(S['satir']): golge_metin(cr, m, x + g - 14, y + 122 + j * 48, 38 if j == 0 else 33, font=M, renk=KREM if j == 0 else SOLUK, alfa=q * gir(t, .6 + .35 * j), en_cok=570)


def k_kesit(cr, t, S, q):
    """Alp geçişinin yükseklik kesiti: arka arkaya sırtlar, yükseklik çizgileri, ilerleyen kol. bas/son: yolun neresi (0-1)."""
    x, y = panel(cr, S, q, t, 1240, 380); X, Y, G, B_ = x, y + 326, 1176, 196; N_ = 392; U = np.linspace(0, 1, N_ + 1); r_ = np.random.default_rng(218); pu = [0, .1, .18, .28, .35, .46, .5, .55, .63, .7, .8, 1]; pv = [.03, .12, .10, .36, .33, .90, 1., .88, .52, .55, .20, .05]
    def sirt(tohum, guc, us):
        g_ = np.random.default_rng(tohum); return sum(np.interp(U * f + g_.random() * 9, np.arange(0, f + 12), g_.random(f + 12) - .5) * guc / (i + 1) ** us for i, f in enumerate((7, 15, 31, 63, 110)))
    yol = np.interp(U, pu, pv); yol = yol + sirt(5, .10, 1.0) * np.clip(yol * 1.6, .1, 1); ark = [np.clip(yol * .55 + .42 * np.exp(-((U - m) / w) ** 2) + .16 + sirt(h, .24, .9), 0, 1.25) for m, w, h in ((.40, .22, 11), (.62, .25, 23))]
    ac = cik((t - .2) / 1.3); cr.save(); cr.rectangle(X, y + 68, G * ac, 262); cr.clip()
    for i in range(4): yy = Y - B_ * (i + 1) / 4; cizgi(cr, X, yy, X + G, yy, 1, KREM, 1, q * .11)
    for k, (d, ren) in enumerate(((ark[0], (.38, .45, .54)), (ark[1], (.27, .33, .41)), (yol, (.80, .85, .90)))):
        cr.new_path(); cr.move_to(X, Y)
        for u, v in zip(U, d): cr.line_to(X + G * u, Y - B_ * v)
        cr.line_to(X + G, Y); cr.close_path(); g = cairo.LinearGradient(0, Y - B_, 0, Y); ust_ = (.34, .42, .74)[k]; g.add_color_stop_rgba(0, *ren, ust_ * q); g.add_color_stop_rgba(.42 if k == 2 else .6, *[c * (.42 if k == 2 else .6) for c in ren], ust_ * .8 * q); g.add_color_stop_rgba(1, .07, .08, .10, .55 * q); cr.set_source(g); cr.fill()
    cr.restore(); u = S['bas'] + (S['son'] - S['bas']) * yum((t - .9) / 3.); k = max(1, int(u * N_)); P = [(X + G * a, Y - B_ * b) for a, b in zip(U, yol)]
    for en_, a_ in ((11, .16), (3, 1.)):
        cr.new_path(); cr.move_to(*P[0]); [cr.line_to(*p) for p in P[1:k + 1]]; cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.set_source_rgba(*ALTIN, q * a_); cr.set_line_width(en_); cr.stroke()
    p = P[k]; isik(cr, *p, 46, (1., .86, .55), q * .8); nokta(cr, *p, 6, KREM, q); cizgi(cr, p[0], p[1] + 8, p[0], Y, 1, ALTIN, 1.2, q * .55)
    golge_metin(cr, "Rhône", X, Y + 36, 27, font=M, renk=SOLUK, alfa=q * gir(t, .6)); golge_metin(cr, "İtalya ovası", X + G, Y + 36, 27, font=M, renk=SOLUK, alfa=q * gir(t, .6), hiza="sag"); golge_metin(cr, "2.000 metrenin üstü", X, Y - B_ * .96, 25, font=M, renk=SOLUK, alfa=q * gir(t, 1.))
    for j, m in enumerate(S['satir']): golge_metin(cr, m, X + G, y + 50 + j * 40, 36, font=M, renk=KREM, alfa=q * gir(t, .9), hiza="sag")


def k_kalan(cr, t, S, q):
    """Eriyen ordu: her ışık bin kişi; geçiş ilerledikçe söner, büyük sayı onlarla birlikte düşer."""
    x, y = panel(cr, S, q, t, 1160, 300); u = yum((t - 1.) / 2.4); kal = S['bas'] - (S['bas'] - S['son']) * u; r = TARAF[S['taraf']]; sira = np.random.default_rng(7).permutation(S['bas'])
    golge_metin(cr, f"{int(round(kal * 10) * 100):,}".replace(",", "."), x, y + 176, 104, font=B, renk=KREM, alfa=q * gir(t, .3), kalin=True); golge_metin(cr, S['satir'][0], x, y + 226, 36, font=M, renk=KREM, alfa=q * gir(t, .7)); golge_metin(cr, S['satir'][1], x, y + 268, 28, font=M, renk=SOLUK, alfa=q * gir(t, 1.))
    for j in range(S['bas']):
        v = min(1., max(0., kal - sira[j])); X, Y = x + 508 + (j % 12) * 50, y + 104 + (j // 12) * 50; a = q * gir(t, .3 + j * .012, .3); nokta(cr, X, Y, 5, SOLUK, a * .22)
        if v > 0: isik(cr, X, Y, 24, r, a * v * .65); nokta(cr, X, Y, 6.5, tuple(.55 * c + .45 for c in r), a * v)


# Savaş krokisi evreleri: birlik -> (x, y, en, boy, açı) ; 0-1 alan, Kartaca üstte, Roma altta, nehir solda. Son değer: görünürlük.
def _evre():
    R = dict(rm=(.5, .70, .30, .20, 0, 1), rs=(.17, .70, .13, .07, 0, 1), rl=(.84, .70, .15, .07, 0, 1)); f = lambda dy, w=.13, d=.115: {f"g{i}": (.5 + (i - 2) * d, .40 + dy[i], w, .055, (i - 2) * dy[5], 1) for i in range(5)}
    K = lambda ac, x=.17, y=.36: dict(a0=(.5 - x - .08, y, .07, .13, ac, 1), a1=(.5 + x + .08, y, .07, .13, -ac, 1)); at = dict(h=(.09, .40, .13, .06, 0, 1), n=(.92, .40, .13, .06, 0, 1)); D = {}
    D['roma'] = {**R}; D['duz'] = {**R, **f([0, 0, 0, 0, 0, 0]), **K(0, .24, .22), **at}; D['kavis'] = {**R, **f([-.03, .05, .09, .05, -.03, .42]), **K(0, .24, .22), **at}
    D['nehir'] = {**D['kavis'], 'h': (.17, .62, .14, .06, 0, 1), 'rs': (.13, .93, .10, .05, .5, 0)}; D['cokus'] = {**D['nehir'], **f([.02, -.10, -.16, -.10, .02, -.42]), 'rm': (.5, .47, .27, .26, 0, 1), **K(0, .24, .32), 'h': (.45, .88, .14, .06, 0, 1)}
    D['kanca'] = {**D['cokus'], **f([-.12, -.17, -.19, -.17, -.12, -.35], .11, .085), **K(.10, .13, .47), 'rm': (.5, .47, .23, .25, 0, 1), 'h': (.72, .84, .14, .06, -.4, 1), 'rl': (.97, .90, .10, .05, -.5, 0)}; D['cember'] = {**D['kanca'], 'rm': (.5, .46, .19, .21, 0, 1), 'h': (.5, .66, .26, .06, 0, 1), 'n': (.93, .80, .12, .05, -.6, .7), **K(0, .115, .46)}
    return D


def _dolu(ad, v, n):
    """Birliğin askerleri: bloğun içinde sıra sıra, hafif düzensiz noktalar."""
    w, h = v[2], v[3]; sut = max(2, int(round((n * w / max(h, 1e-3)) ** .5))); sat = max(1, int(np.ceil(n / sut))); g = np.random.default_rng(sum(map(ord, ad))); i = np.arange(n); px = ((i % sut + .5) / sut - .5) * w + g.normal(0, .0028, n); py = ((i // sut + .5) / sat - .5) * h + g.normal(0, .0028, n); c, s_ = np.cos(v[4]), np.sin(v[4])
    return np.stack([v[0] + px * c - py * s_, v[1] + px * s_ + py * c], 1)


def _zemin():
    """Kuş bakışı arazi: ışıklandırılmış yükselti ve nehir yatağı (bir kez hazırlanır)."""
    if not ZEM:
        g = np.random.default_rng(216); h = np.zeros((520, 1160), np.float32)
        for k, a in ((5, 1.), (10, .5), (22, .24), (48, .12), (110, .07)): h += cv2.resize(g.random((k, int(k * 2.2))).astype(np.float32), (1160, 520), interpolation=cv2.INTER_CUBIC) * a
        gx, gy = np.gradient(h)[::-1]; l = np.clip(.5 + 9 * (gx * .8 + gy * .6), 0, 1); r = np.stack([.13 + .19 * l, .135 + .17 * l, .125 + .125 * l], 2); yy = np.arange(520); xx = 272 + 20 * np.sin(yy / 62.) + 10 * np.sin(yy / 23.); d = np.abs(np.arange(1160)[None] - xx[:, None]); su = np.clip(1.6 - d / 13, 0, 1)[..., None]; kum = np.clip(1.9 - d / 19, 0, 1)[..., None] * .45
        r = r * (1 - kum) + np.array([.42, .38, .29]) * kum; r = r * (1 - su) + np.array([.10, .22, .28]) * su; f = np.zeros((520, 1160, 4), np.uint8); f[..., :3] = (np.clip(r[..., ::-1], 0, 1) * 255).astype(np.uint8); f[..., 3] = 255; ZEM.append((cairo.ImageSurface.create_for_data(memoryview(f), cairo.FORMAT_ARGB32, 1160, 520), f))
    return ZEM[0][0]


ZEM, CAM = [], [None]
ADET = dict(rm=300, rs=26, rl=44, g0=26, g1=30, g2=34, g3=30, g4=26, a0=34, a1=34, h=60, n=40)


def _masa(u, v):
    """Kuş bakışı (0-1) → hafif yatırılmış ekran (0-1): uzak kenar dar ve basık. Ölçek de döner."""
    w = .74 + .26 * v; return .5 + (u - .5) * w, v * (.80 + .20 * v), w


def k_taktik(cr, t, S, q):
    """Canlı savaş krokisi: yatırılmış gerçek arazi üstünde ışıklı birlikler bir evreden ötekine yürür."""
    e_, b_ = 820, 690; x, y = panel(cr, S, q, t, e_, b_); D = _evre(); A, Z = D[S['bas']], D[S['son']]; u = yum((t - 1.) / 2.7); x0, y0, G, boy = x, y + 78, 756, 510; a = q * gir(t, .3)
    if len(ZEM) < 2:
        _zemin(); f = ZEM[0][1]; yy, xx = np.mgrid[0:510, 0:756].astype(np.float32); V = yy / 510; v = (-.80 + np.sqrt(.64 + .8 * V)) / .4; w = .74 + .26 * v; U = .5 + (xx / 756 - .5) / w
        g = cv2.remap(f, 220 + U * 720, v * 520, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT); pus = (np.clip(1.15 - v * 2.2, 0, 1) * .42)[..., None]; g = (g * (1 - pus) + np.array([70, 62, 56, 255]) * pus).astype(np.uint8); g[..., 3] = 255; g = np.ascontiguousarray(g); ZEM.append((cairo.ImageSurface.create_for_data(memoryview(g), cairo.FORMAT_ARGB32, 756, 510), g))
    cr.save(); cr.rectangle(x0, y0, G, boy); cr.clip(); cr.set_source_surface(ZEM[1][0], x0, y0); cr.paint_with_alpha(.58 * q * gir(t, .15)); X_ = lambda uu, vv: (lambda m: (x0 + 30 + (G - 60) * m[0], y0 + 8 + (boy - 16) * m[1], m[2]))(_masa(uu, vv))
    for i in range(0, 9): p, r = X_(i / 8, 0), X_(i / 8, 1); cizgi(cr, p[0], p[1], r[0], r[1], cik((t - .3) / 1.), KREM, 1, a * .07)
    for i in range(0, 7): p, r = X_(-.1, i / 6), X_(1.1, i / 6); cizgi(cr, p[0], p[1], r[0], r[1], cik((t - .3) / 1.), KREM, 1, a * .07)
    B_ = []
    for ad in set(A) | set(Z):
        p, z = A.get(ad) or (*Z[ad][:5], 0), Z.get(ad) or (*A[ad][:5], 0); g = np.random.default_rng(len(ad) + ord(ad[-1])); gec = np.clip(u * 1.25 - g.random(ADET[ad]) * .25, 0, 1)[:, None]; N0, N1 = _dolu(ad, p, ADET[ad]), _dolu(ad, z, ADET[ad]); al = a * (p[5] + (z[5] - p[5]) * u)
        if al > .01: B_.append((ad, p, z, N0 + (N1 - N0) * gec, al, np.abs(N1.mean(0) - N0.mean(0)).sum() * u * (1 - u) * 4))
    for ad, p, z, Q, al, hiz in B_:                                                # önce yerdeki ışık ve yürüyüş izi
        r = KIRMIZI if ad[0] == 'r' else MAVI; m = X_(*Q.mean(0)); isik(cr, m[0], m[1], 40 + 210 * max(p[2], p[3]) * m[2], r, al * .38)
        if hiz > .02: b = X_(p[0], p[1]); cr.new_path(); cr.move_to(b[0], b[1]); cr.line_to(m[0], m[1]); cr.set_dash([8, 8]); cr.set_source_rgba(*KREM, al * min(.65, hiz * 2)); cr.set_line_width(2); cr.stroke(); cr.set_dash([])
    N = sorted(((X_(qx, qy), ad, al) for ad, p, z, Q, al, hiz in B_ for qx, qy in Q), key=lambda k: k[0][1])
    for (X, Y, w), ad, al in N: cr.new_path(); cr.save(); cr.translate(X + 3.4 * w, Y + 1.4); cr.scale(1, .42); cr.arc(0, 0, 4.2 * w, 0, 6.3); cr.restore(); cr.set_source_rgba(0, 0, 0, .42 * al); cr.fill()
    for (X, Y, w), ad, al in N:                                                    # her nokta küçük bir figür: gövde + parlak baş
        r = KIRMIZI if ad[0] == 'r' else MAVI; h = (6.4 if ad[0] in 'ra' or ad[0] == 'g' else 7.4) * w; cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_width(4.0 * w); cr.set_source_rgba(*[c * .92 for c in r], al); cr.new_path(); cr.move_to(X, Y); cr.line_to(X, Y - h); cr.stroke(); cr.new_path(); cr.arc(X, Y - h - .6, 1.75 * w, 0, 6.3); cr.set_source_rgba(*[.55 * c + .45 for c in r], al); cr.fill()
    v = y0 + boy * ((t * .22) % 1.25 - .1); g = cairo.LinearGradient(0, v - 60, 0, v); g.add_color_stop_rgba(0, .8, .9, 1, 0); g.add_color_stop_rgba(1, .8, .9, 1, .06 * a); cr.set_source(g); cr.rectangle(x0, v - 60, G, 60); cr.fill(); cr.restore()
    golge_metin(cr, S['satir'][0], x, y + b_ - 56, 39, font=M, renk=KREM, alfa=q * gir(t, 1.)); golge_metin(cr, S['satir'][1], x, y + b_ - 17, 33, font=M, renk=SOLUK, alfa=q * gir(t, 1.4))
    for j, (ad, r) in enumerate((("Roma", KIRMIZI), ("Kartaca", MAVI))): Y = y + b_ - 66 + j * 40; isik(cr, x + 620, Y, 18, r, q * .7 * gir(t, .8)); nokta(cr, x + 620, Y, 5, tuple(.55 * c + .45 for c in r), q * gir(t, .8)); golge_metin(cr, ad, x + 642, Y + 10, 32, font=M, renk=KREM, alfa=q * gir(t, .8))


def k_serit(cr, t, S, q):
    """Üstte ince akış şeridi: savaşın evreleri, şimdiki evre parlak. simdi: evre no, once: önceki evre (değişim canlandırılır)."""
    cr.translate(W / 2, 20); cr.scale(.78, .78); cr.translate(-W / 2, -20); n = len(S['evre']); en = 1240; x = (W - en) / 2; y = 74; u = S['once'] + (S['simdi'] - S['once']) * yum((t - S.get('an', 0) - .3) / 1.) if S.get('once') is not None else S['simdi']; X = lambda i: x + en * i / (n - 1)
    cr.save(); cr.rectangle(x - 110, 34, en + 220, 104); cr.clip()
    if CAM[0] is not None: cr.save(); cr.identity_matrix(); cr.scale(4, 4); cr.set_source_surface(CAM[0], 0, 0); cr.paint_with_alpha(q * .15); cr.restore()
    cr.set_source_rgba(.030, .036, .045, .24 * q); cr.paint(); cr.restore(); cr.new_path(); cr.rectangle(x - 109.5, 34.5, en + 219, 103); cr.set_source_rgba(1, .95, .85, .10 * q); cr.set_line_width(1); cr.stroke()
    cizgi(cr, x, y, x + en, y, 1, SOLUK, 2, q * .4); cizgi(cr, x, y, X(u), y, 1, ALTIN, 3, q); isik(cr, X(u), y, 26, (1., .86, .55), q * .75)
    for i, ad in enumerate(S['evre']): k = max(0., 1 - abs(i - u)); gecti = i <= u + .02; nokta(cr, X(i), y, 6 + 3 * k, ALTIN if gecti else SOLUK, q * (1 if gecti else .55)); golge_metin(cr, ad, X(i), y + 44, 30 + 4 * k, font=M, renk=KREM if k > .5 else SOLUK, alfa=q * (.8 + .2 * k), hiza="orta")


def k_kiyas(cr, t, S, q):
    """İki kılıcın boyu ve kullanımı alt alta. silah: [[ad, açıklama, taraf], ...]; ilki kısa, ikincisi uzun."""
    x, y = panel(cr, S, q, t, 1240, 330)
    for i, (ad, ac, tr) in enumerate(S['silah']):
        z = .5 + i * .9; a = q * gir(t, z); Y = y + 122 + i * 118; L_ = (330, 460)[i] * cik((t - z) / .9); r = TARAF[tr]; w = 13; cr.new_path(); cr.rectangle(x + 4, Y - 7, 62, 14); cr.set_source_rgba(.42, .28, .16, a); cr.fill(); nokta(cr, x + 4, Y, 12, ALTIN, a); cr.new_path(); cr.rectangle(x + 66, Y - 24, 10, 48); cr.set_source_rgba(*ALTIN, a); cr.fill()
        if L_ > 50:
            uc = 46 if i == 0 else 14; g = cairo.LinearGradient(0, Y - w, 0, Y + w); g.add_color_stop_rgba(0, .93, .94, .96, a); g.add_color_stop_rgba(.5, .62, .65, .70, a); g.add_color_stop_rgba(1, .86, .88, .9, a); cr.new_path(); cr.move_to(x + 76, Y - w); cr.line_to(x + 76 + L_ - uc, Y - w); cr.line_to(x + 76 + L_, Y); cr.line_to(x + 76 + L_ - uc, Y + w); cr.line_to(x + 76, Y + w); cr.close_path(); cr.set_source(g); cr.fill()
        golge_metin(cr, buyuk(ad), x + 600, Y - 4, 34, font=B, renk=r, alfa=a, kalin=True); golge_metin(cr, ac, x + 600, Y + 40, 34, font=M, renk=KREM, alfa=q * gir(t, z + .4), en_cok=590)


def _yol(cr, P, kapa=False):
    cr.new_path(); cr.move_to(*P[0]); [cr.line_to(*p) for p in P[1:]]; kapa and cr.close_path()


def _oval(cr, x, y, a, b):
    cr.new_path(); cr.save(); cr.translate(x, y); cr.scale(a, b); cr.arc(0, 0, 1, 0, 6.2832); cr.restore()


def _bas(cr, renk, q, dolgu=.16, en=3.2):
    cr.set_source_rgba(*renk, q * dolgu); cr.fill_preserve(); cr.set_source_rgba(0, 0, 0, q * .45); cr.set_line_width(en + 3); cr.stroke_preserve(); cr.set_source_rgba(*renk, q); cr.set_line_width(en); cr.stroke()


def _parlak(cr, x, y, w, h, koyu, acik, q, yon=0):
    """Hazır yolu ışıklı boyar (yon 0: soldan sağa bombe, 1: üstten alta)."""
    g = cairo.LinearGradient(x, y, x + (0 if yon else w), y + (h if yon else 0))
    for p, k in ((0, 0.), (.30, 1.), (.52, .45), (1, -.35)): c = [max(0, a + (b - a) * k) if k >= 0 else a * (1 + k) for a, b in zip(koyu, acik)]; g.add_color_stop_rgba(p, *c, q)
    cr.set_source(g); cr.fill_preserve(); cr.set_source_rgba(0, 0, 0, q * .5); cr.set_line_width(5); cr.stroke_preserve(); cr.set_source_rgba(*[min(1, b * 1.05) for b in acik], q); cr.set_line_width(2.2); cr.stroke()


def _insan(cr, x, y, h, renk, q):
    """Ölçek için sade insan işareti: ayak (x, y), boy h."""
    nokta(cr, x, y - h * .90, h * .095, renk, q); cr.new_path(); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_source_rgba(*renk, q); cr.set_line_width(h * .17); cr.move_to(x, y - h * .70); cr.line_to(x, y - h * .42); cr.stroke(); cr.set_line_width(h * .075)
    for d in (-1, 1): cr.move_to(x + d * h * .045, y - h * .42); cr.line_to(x + d * h * .06, y - 2); cr.stroke(); cr.move_to(x + d * h * .09, y - h * .72); cr.line_to(x + d * h * .13, y - h * .44); cr.stroke()


def _olcu(cr, x, y0, y1, yazi, q, u):
    cizgi(cr, x, y1, x, y1 + (y0 - y1) * 1., u, ALTIN, 2, q); [cizgi(cr, x - 8, y, x + 8, y, 1, ALTIN, 2, q * u) for y in (y0, y1)]; golge_metin(cr, yazi, x + 16, (y0 + y1) / 2 + 9, 28, font=M, renk=ALTIN, alfa=q * u)


def k_cizim(cr, t, S, q):
    """Tarihî çizim + iki satır bilgi. cizim: lejyon | kalkan | galya | sal | sapan | sur | zirh | yuzuk | ordek (taraf rengi ince çizgi; gerçek ölçüler yazılır)."""
    c = S['cizim']; gen = dict(lejyon=470, kalkan=350, galya=410, sal=440, sapan=320, sur=490, zirh=300, yuzuk=250)[c]; x, y = panel(cr, S, q, t, gen + 560, 330); X, Y = x, y + 80; a = q * gir(t, .35); u = cik((t - .4) / 1.3); r = TARAF[S.get('taraf', 0)]; ac = tuple(.45 * k + .55 * m for k, m in zip(r, KREM))
    if c == 'lejyon':                                   # üç hat, dama düzeni (üstten)
        for i, (ad, w, n) in enumerate((("hastati · genç", 30, 10), ("principes · usta", 30, 10), ("triarii · tecrübeli", 18, 10))):
            for j in range(n):
                z = q * gir(t, .4 + i * .45 + j * .03, .35); bx, by = X + j * 42 + (21 if i % 2 else 0), Y + i * 76; [(_oval(cr, bx + 4 + m * 7.5, by + 5 + k_ * 9.5 + 2, 3.6, 2), cr.set_source_rgba(0, 0, 0, z * .5), cr.fill(), nokta(cr, bx + 4 + m * 7.5, by + 3 + k_ * 9.5, 3., ((.97, .56, .42), (.93, .33, .25), (.98, .80, .52))[i], z)) for k_ in range(3 if w > 20 else 2) for m in range(4)]
            golge_metin(cr, ad, X, Y + i * 76 + 58, 25, font=M, renk=KREM, alfa=q * gir(t, .7 + i * .45))
    elif c == 'kalkan':                                 # scutum
        cr.new_path(); w, h = 118, 214; x0, y0 = X + 60, Y + 4; cr.move_to(x0 + 22, y0); cr.curve_to(x0 + 45, y0 - 12, x0 + w - 45, y0 - 12, x0 + w - 22, y0); cr.curve_to(x0 + w + 8, y0 + 50, x0 + w + 8, y0 + h - 50, x0 + w - 22, y0 + h); cr.curve_to(x0 + w - 45, y0 + h + 12, x0 + 45, y0 + h + 12, x0 + 22, y0 + h); cr.curve_to(x0 - 8, y0 + h - 50, x0 - 8, y0 + 50, x0 + 22, y0); cr.close_path(); _parlak(cr, x0 - 8, y0, w + 16, h, (.42, .07, .06), (.86, .24, .17), a * .92)
        cizgi(cr, x0 + w / 2, y0 + 8, x0 + w / 2, y0 + h - 8, u, KREM, 5, a); _oval(cr, x0 + w / 2, y0 + h / 2, 17, 36); _parlak(cr, x0 + w / 2 - 17, y0, 34, h, (.38, .33, .24), (.98, .88, .62), a); _olcu(cr, x0 + w + 34, y0 - 6, y0 + h + 6, "1,2 m", a, u)
    elif c == 'galya':                                  # uzun Galya kalkanı + yuvarlak İber kalkanı
        _oval(cr, X + 70, Y + 108, 54, 112); _parlak(cr, X + 16, Y, 108, 224, (.27, .17, .09), (.74, .53, .32), a * .92); cizgi(cr, X + 70, Y + 6, X + 70, Y + 210, u, KREM, 4, a); _oval(cr, X + 70, Y + 108, 14, 32); _parlak(cr, X + 56, Y, 28, 200, (.32, .33, .35), (.92, .93, .95), a); golge_metin(cr, "Galya", X + 136, Y + 40, 28, font=M, renk=ALTIN, alfa=a * u)
        z = q * gir(t, .9); _oval(cr, X + 262, Y + 142, 56, 56); _parlak(cr, X + 206, Y + 86, 112, 112, (.30, .24, .16), (.80, .68, .48), z * .92); _oval(cr, X + 262, Y + 142, 18, 18); _parlak(cr, X + 244, Y, 36, 36, (.32, .33, .35), (.92, .93, .95), z); golge_metin(cr, "İber", X + 330, Y + 190, 28, font=M, renk=ALTIN, alfa=z)
    elif c == 'sal':                                    # üstten: yan yana kütükler, toprak, kıyı
        for i in range(9): cr.new_path(); cr.rectangle(X + 40, Y + 6 + i * 15, 330 * cik((t - .4 - i * .06) / .7), 12.5); g = cairo.LinearGradient(0, Y + 6 + i * 15, 0, Y + 19 + i * 15); g.add_color_stop_rgba(0, .40, .26, .14, a); g.add_color_stop_rgba(.35, .82, .60, .38, a); g.add_color_stop_rgba(1, .30, .19, .10, a); cr.set_source(g); cr.fill()
        z = q * gir(t, 1.2); cr.new_path(); cr.rectangle(X + 40, Y + 22, 330, 104); cr.set_source_rgba(.52, .43, .28, z * .82); cr.fill(); rr = np.random.default_rng(4); [nokta(cr, X + 44 + rr.random() * 322, Y + 26 + rr.random() * 96, 1.6 + rr.random() * 2, (.36, .30, .18) if k_ % 2 else (.70, .62, .42), z * .7) for k_ in range(90)]; golge_metin(cr, "toprak örtü", X + 205, Y + 84, 28, font=M, renk=KREM, alfa=z, hiza="orta"); cizgi(cr, X + 12, Y - 6, X + 12, Y + 150, u, ALTIN, 4, a); golge_metin(cr, "kıyı", X - 4, Y + 178, 24, font=M, renk=SOLUK, alfa=a)
        cizgi(cr, X + 40, Y + 164, X + 370, Y + 164, u, ALTIN, 2, a); golge_metin(cr, "iskele boyu 60 m kadar", X + 205, Y + 204, 28, font=M, renk=ALTIN, alfa=a * u, hiza="orta")
    elif c == 'sapan':                                  # dönen sapan ve kurşun mermi
        w = t * 7.; cx, cy = X + 130, Y + 96; ux, uy = cx + 112 * np.cos(w), cy + 112 * np.sin(w) * .78; cr.new_path(); cr.save(); cr.translate(cx, cy); cr.scale(112, 87); cr.arc(0, 0, 1, w - 2.4, w); cr.restore(); cr.set_source_rgba(1, .86, .55, a * .28); cr.set_line_width(9); cr.stroke_preserve(); cr.set_source_rgba(*KREM, a * .55); cr.set_line_width(2.4); cr.stroke(); isik(cr, ux, uy, 34, (1., .86, .55), a * .8); cizgi(cr, cx - 3, cy, ux, uy, 1, KREM, 2.4, a); cizgi(cr, cx + 3, cy, ux, uy, 1, KREM, 2.4, a); _oval(cr, ux, uy, 12, 8); _bas(cr, ALTIN, a, .9, 2); nokta(cr, cx, cy, 6, ac, a)
        golge_metin(cr, "taş ya da kurşun", cx, Y + 226, 26, font=M, renk=ALTIN, alfa=a * u, hiza="orta")
    elif c == 'sur':                                    # Servius Suru kesiti + insan ölçeği
        for i in range(7):
            for j in range(4): k = q * gir(t, .35 + (6 - i) * .12, .3); cr.new_path(); cr.rectangle(X + 20 + j * 56 + (28 if i % 2 else 0), Y + i * 29, 53, 26); yy_ = Y + i * 29; f_ = .82 + .18 * ((i * 7 + j * 13) % 5) / 4; g = cairo.LinearGradient(0, yy_, 0, yy_ + 26); g.add_color_stop_rgba(0, .93 * f_, .84 * f_, .64 * f_, k * .92); g.add_color_stop_rgba(1, .52 * f_, .45 * f_, .32 * f_, k * .92); cr.set_source(g); cr.fill_preserve(); cr.set_source_rgba(.16, .12, .08, k * .8); cr.set_line_width(2); cr.stroke()
        _insan(cr, X + 306, Y + 203, 36, KREM, a); _olcu(cr, X + 344, Y, Y + 203, "10 m", a, u); cizgi(cr, X, Y + 205, X + 380, Y + 205, 1, SOLUK, 2, a)
    elif c == 'zirh':                                   # halka zırh örgüsü
        cr.save(); cr.rectangle(X + 10, Y, 240, 210); cr.clip()
        for i in range(8):
            for j in range(10): _oval(cr, X + 10 + j * 28 + (14 if i % 2 else 0), Y + 12 + i * 27, 16, 16); cr.set_source_rgba(0, 0, 0, a * .4); cr.set_line_width(6); cr.stroke_preserve(); l_ = .62 + .38 * np.exp(-((j * 28 - 300 * ((t * .32) % 1.4) + i * 14) / 60.) ** 2); cr.set_source_rgba(.88 * l_, .91 * l_, .97 * l_, q * gir(t, .35 + i * .08, .3)); cr.set_line_width(3.4); cr.stroke()
        cr.restore()
    else:                                               # yuzuk: altın mühür yüzüğü
        cx, cy = X + 110, Y + 130; _oval(cr, cx, cy, 78, 78); cr.set_source_rgba(0, 0, 0, a * .45); cr.set_line_width(21); cr.stroke_preserve(); g = cairo.LinearGradient(cx - 85, cy - 60, cx + 85, cy + 60); [g.add_color_stop_rgba(p, *c, a) for p, c in ((0, (.62, .40, .10)), (.25, (1., .88, .52)), (.5, (.80, .56, .18)), (.78, (1., .84, .44)), (1, (.50, .31, .08)))]; cr.set_source(g); cr.set_line_width(16); cr.stroke(); _oval(cr, cx, cy - 84, 44, 25); _parlak(cr, cx - 44, cy - 109, 88, 50, (.56, .35, .08), (1., .90, .58), a); isik(cr, cx - 18 + 40 * ((t * .5) % 1), cy - 90, 34, (1., .95, .8), a * .55)
    tx = x + gen; [golge_metin(cr, m, tx, y + 128 + j * 52, 38 if j == 0 else 32, font=M, renk=KREM if j == 0 else SOLUK, alfa=q * gir(t, .6 + .3 * j), en_cok=520) for j, m in enumerate(S['satir'])]


def k_isaret(cr, t, S, q):
    """Sahnenin içini gösteren işaretler: noktadan çıkan ince çizgi ve etiket. nokta: [[x, y, dx, dy, ad, açıklama, taraf], ...] (x, y 0-1 ekran). iz verilirse nokta kareyle birlikte kayar."""
    for i, (nx, ny, dx, dy, ad, ac, tr) in enumerate(S['nokta']):
        z = .4 + i * .9; a = q * gir(t, z, .35); r = tuple(.4 * c + .6 * k for c, k in zip(TARAF[tr], KREM))
        if a <= 0: continue
        kx, ky = S['iz'](nx, ny, t) if callable(S.get('iz')) else (nx, ny); X, Y = kx * W, ky * H; EX, EY = X + dx, Y + dy; d = 1 if dx >= 0 else -1; u = cik((t - z) / .55); v = cik((t - z - .35) / .6)
        nb = 26 + 16 * ((t * .8) % 1); cr.new_path(); cr.arc(X, Y, nb, 0, 7); cr.set_source_rgba(*KREM, a * .5 * (1 - (t * .8) % 1)); cr.set_line_width(2); cr.stroke(); cr.new_path(); cr.arc(X, Y, 15, 0, 7); cr.set_source_rgba(*KREM, a); cr.set_line_width(2.4); cr.stroke(); nokta(cr, X, Y, 5, r, a)
        cr.select_font_face(B, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(36); en = cr.text_extents(buyuk(ad)).width + 2 * len(ad); cr.select_font_face(M, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); cr.set_font_size(35); en = max(en, cr.text_extents(ac).width) + 44; EX = min(EX, W - 70 - en) if d > 0 else max(EX, 70 + en); EY = min(max(EY, 120), H - 130); x0 = EX if d > 0 else EX - en; boyu = max(1., ((EX - X) ** 2 + (EY - Y) ** 2) ** .5); cizgi(cr, X + (EX - X) * 15 / boyu, Y + (EY - Y) * 15 / boyu, EX, EY, u, KREM, 2.2, a)
        if v > 0:
            cr.save(); cr.rectangle(x0 if d > 0 else EX - en * v, EY - 54, en * v, 112); cr.clip()
            if CAM[0] is not None: cr.save(); cr.identity_matrix(); cr.scale(4, 4); cr.set_source_surface(CAM[0], 0, 0); cr.paint_with_alpha(a * .2); cr.restore()
            cr.set_source_rgba(.030, .036, .045, .30 * a); cr.paint(); cr.restore(); cizgi(cr, EX, EY - 54, EX, EY + 58, v, TARAF[tr], 5, a)
            golge_metin(cr, buyuk(ad), x0 + 22, EY - 8, 36, font=B, renk=KREM, alfa=a * gir(t, z + .5, .4), kalin=True, aralik=2); golge_metin(cr, ac, x0 + 22, EY + 38, 35, font=M, renk=ALTIN, alfa=a * gir(t, z + .7, .4))


TUR = dict(cizim=k_cizim, serit=k_serit, isaret=k_isaret, kesit=k_kesit, kalan=k_kalan, taktik=k_taktik, kiyas=k_kiyas, zincir=k_zincir, saat=k_saat, ordu=k_ordu, sayac=k_sayac, canli=k_canli, duzen=k_duzen, isim=k_isim, tarih=k_tarih, sayi=k_sayi, liste=k_liste, durum=k_durum, cizelge=k_cizelge, tek=k_tek)
PANELLI = {'cizim', 'serit', 'canli', 'isaret', 'zincir', 'saat', 'ordu', 'sayac', 'kesit', 'kalan', 'taktik', 'kiyas'}
ORTEN = {'sayi', 'liste', 'durum', 'cizelge', 'duzen'}     # tam ekran kartlar: arkadaki klip kararır ve buğulanır


EKLE = dict(ofs=0., top=None, serit=None)            # ofs/top: kart birkaç klip boyunca kesilmeden sürer · serit: üstte ikinci katman


def ciz(kare, t, S, sure):
    """Kart (sürüyorsa kaldığı andan) + istenirse üstte akış şeridi."""
    k = _ciz(kare, t + EKLE['ofs'], S, EKLE['top'] or sure); e = EKLE['serit']
    return _ciz(k, t + e['ofs'], dict(e, tur='serit'), e['top']) if e else k


def _ciz(kare, t, S, sure):
    if S['tur'] not in ORTEN and S['tur'] != 'serit' and sure > 4.6 and not EKLE['top']: sure = max(4., sure - 1.)      # uzun sahnede kart önce çıkar, son saniye tertemiz
    q = yum(t / .35) * yum((sure - t) / .5)        # giriş ve çıkış
    if S['tur'] in ORTEN and q > 0:
        k = cv2.GaussianBlur(cv2.resize(kare, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 1.1)
        k = cv2.convertScaleAbs(cv2.resize(k, (W, H), interpolation=cv2.INTER_CUBIC), alpha=.56)
        kare = cv2.addWeighted(kare, 1 - q, k, q, 0)
    if S['tur'] in PANELLI:                      # buzlu cam için sahnenin bulanık hâli (çeyrek boy)
        bz = cv2.cvtColor(cv2.GaussianBlur(cv2.resize(kare, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 5), cv2.COLOR_RGB2BGRA); CAM[0] = cairo.ImageSurface.create_for_data(memoryview(bz), cairo.FORMAT_ARGB32, W // 4, H // 4)
    b = cv2.cvtColor(kare, cv2.COLOR_RGB2BGRA); y = cairo.ImageSurface.create_for_data(memoryview(b), cairo.FORMAT_ARGB32, W, H)
    if S['tur'] in ('zincir', 'saat', 'cizim', 'ordu', 'sayac', 'kesit', 'kalan', 'taktik', 'kiyas') and sure < 3.8: t *= 3.8 / sure        # kısa sahnede animasyon hızlanır, okumaya süre kalır
    c = cairo.Context(y); o = S.get('olcek', 1.) * (KUCUK if S['tur'] in PANELLI and S['tur'] not in ('serit', 'isaret') or S['tur'] in ('isim', 'tarih', 'tek') else 1.)
    if o != 1: ax = W - 96 if S.get('sag') else 96; c.translate(ax, H - 72); c.scale(o, o); c.translate(-ax, -(H - 72))      # alt köşe sabit; perdeler paint ile bütün ekrana yayılır
    TUR[S['tur']](c, t, S, q); y.flush()
    return cv2.cvtColor(b, cv2.COLOR_BGRA2RGB)


def main():
    a = sys.argv; S = json.load(open(a[1], encoding='utf-8'))[a[2]]; arka, cikti, sure = a[3], a[4], float(a[5]); yazitiplerini_kur()
    bas = float(a[a.index('--bas') + 1]) if '--bas' in a else 0.
    if '--ekle' in a: EKLE.update(json.loads(a[a.index('--ekle') + 1]))
    if '--kare' in a:
        u = float(a[a.index('--kare') + 1]); t = u * sure
        ham = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(bas + min(t, 4)), '-i', arka, '-frames:v', '1', '-vf', f'scale={W}:{H}:flags=lanczos', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
        cv2.imwrite(cikti, cv2.cvtColor(ciz(np.frombuffer(ham, np.uint8).reshape(H, W, 3), t, S, sure), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92]); return
    o = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', str(bas), '-i', arka, '-t', str(sure), '-vf', f'scale={W}:{H}:flags=lanczos,fps={FPS}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    g = cikti + '.gecici.mp4'
    y = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '14', '-preset', 'medium', '-pix_fmt', 'yuv420p', g], stdin=subprocess.PIPE)
    n = 0
    while True:
        ham = o.stdout.read(W * H * 3)
        if len(ham) < W * H * 3: break
        y.stdin.write(ciz(np.frombuffer(ham, np.uint8).reshape(H, W, 3), n / FPS, S, sure).tobytes()); n += 1
    y.stdin.close(); y.wait(); o.wait()
    if y.returncode or n < sure * FPS - 3: sys.exit(f'KART_EKSIK {n} kare (klip karttan kısa)')
    os.replace(g, cikti); print('KART_TAMAM', n)


if __name__ == '__main__': main()
