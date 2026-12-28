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
KIRMIZI, MAVI, SOLUK = (.86, .20, .14), (.33, .55, .86), (.78, .74, .66)
TARAF = {0: KIRMIZI, 1: MAVI, 2: ALTIN}
yum = lambda x: (lambda q: q * q * (3 - 2 * q))(min(1., max(0., x)))
cik = lambda x: 1 - (1 - min(1., max(0., x))) ** 3
gir = lambda t, a, s=.7: yum((t - a) / s)


def perde(cr, x0, y0, x1, y1, duraklar):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    for p, a in duraklar: g.add_color_stop_rgba(p, .035, .03, .025, a)
    cr.set_source(g); cr.paint()


def cizgi(cr, x0, y0, x1, y1, q, renk=ALTIN, en=2.5, a=1.):
    if q <= 0: return
    cr.set_source_rgba(*renk, a); cr.set_line_width(en); cr.set_line_cap(cairo.LINE_CAP_BUTT)
    cr.move_to(x0, y0); cr.line_to(x0 + (x1 - x0) * q, y0 + (y1 - y0) * q); cr.stroke()


def golge_metin(cr, s, x, y, boy, **k):
    a = k.get('alfa', 1.); g = dict(k, renk=(0, 0, 0), alfa=a * .55)
    metin(cr, s, x + 2, y + 3, boy, **g); metin(cr, s, x, y, boy, **k)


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
    x, y, a = 120, 958, q; en = 0
    for m, boy, f, k in ((buyuk(S['ad']), 32, B, True), (S['alt'], 36, M, False)):
        cr.select_font_face(f, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if k else cairo.FONT_WEIGHT_NORMAL); cr.set_font_size(boy); en = max(en, cr.text_extents(m).width + (2.2 * len(m) if k else 0))
    en += 76; s = cik(t / .6); cr.save(); cr.rectangle(x - 24, y - 58, en * s, 116); cr.clip()
    g = cairo.LinearGradient(x - 24, 0, x - 24 + en, 0)
    for p, u in ((0, .66), (.75, .5), (1, 0)): g.add_color_stop_rgba(p, .035, .03, .025, u * a)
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


def panel(cr, S, q, t, en, boy):
    """Yan/alt bilgi paneli: görüntü açık kalır, yalnız panelin arkası kararır. Sol üst köşesini verir."""
    x = W - 110 - en if S.get('sag') else 110; y = H - 90 - boy; s = cik(t / .6); m = x + en / 2
    cr.save(); cr.rectangle(x, y, en * s, boy); cr.clip(); g = cairo.LinearGradient(x, 0, x + en, 0)
    for p, u in ((0, .74), (.8, .66), (1, .5)): g.add_color_stop_rgba(p, .035, .03, .025, u * q)
    cr.set_source(g); cr.paint(); cr.restore()
    cizgi(cr, x, y, x, y + boy, s, ALTIN, 5, q); golge_metin(cr, buyuk(S['ad']), x + 32, y + 50, 32, font=B, renk=ALTIN, alfa=q * gir(t, .2, .5), kalin=True, aralik=2)
    return x + 32, y


def nokta(cr, x, y, r, renk, a):
    cr.new_path(); cr.set_source_rgba(*renk, a); cr.arc(x, y, max(r, .01), 0, 7); cr.fill()


def k_zincir(cr, t, S, q):
    """Birbirine bağlanan adımlar: çizgi ilerler, her durakta bilgi açılır. adim: [[ad, açıklama], ...]"""
    n = len(S['adim']); ad = S.get('en', 1420) / n; x, y = panel(cr, S, q, t, S.get('en', 1420) + 40, 212); T = max(1.6, min(S.get('hiz', 3.2), 1. * n))
    u = min(1., max(0., (t - .4) / T)); X = lambda i: x + 14 + ad * i; cizgi(cr, X(0), y + 92, X(n - 1), y + 92, 1, SOLUK, 2, q * .25); cizgi(cr, X(0), y + 92, X(n - 1), y + 92, u, ALTIN, 3, q)
    if 0 < u < 1: nokta(cr, X((n - 1) * u), y + 92, 15, ALTIN, q * .25); nokta(cr, X((n - 1) * u), y + 92, 6, KREM, q)
    for i, m in enumerate(S['adim']):
        z = .4 + T * i / max(1, n - 1); a = q * gir(t, z, .45); r = KIRMIZI if i == S.get('vurgu', -1) else ALTIN; nokta(cr, X(i), y + 92, 11 * cik((t - z) / .4), r, a)
        golge_metin(cr, m[0], X(i) - 12, y + 146, 36, font=B, renk=KREM, alfa=a, kalin=True, en_cok=ad - 24)
        if len(m) > 1: golge_metin(cr, m[1], X(i) - 12, y + 188, 32, font=M, renk=SOLUK, alfa=q * gir(t, z + .2, .45), en_cok=ad - 24)


def k_saat(cr, t, S, q):
    """Gece kadranı: gün batımından şafağa ilerleyen ışık. an: 0-1 (gecenin neresi), bas: ibrenin başladığı yer"""
    import math
    x, y = panel(cr, S, q, t, 760, 250); cx, cy, R = x + 158, y + 206, 112; u = S.get('bas', 0.) + (S['an'] - S.get('bas', 0.)) * cik((t - .4) / 2.); aci = lambda v: math.pi * (1 + v)
    cr.new_path(); cr.set_source_rgba(*SOLUK, q * .3); cr.set_line_width(3); cr.arc(cx, cy, R, aci(0), aci(1)); cr.stroke(); cr.new_path(); cr.set_source_rgba(*ALTIN, q); cr.set_line_width(5); cr.arc(cx, cy, R, aci(0), aci(max(u, .001))); cr.stroke()
    for i in range(9): v = aci(i / 8); cizgi(cr, cx + math.cos(v) * (R - 14), cy + math.sin(v) * (R - 14), cx + math.cos(v) * (R - 4), cy + math.sin(v) * (R - 4), 1, SOLUK, 2, q * .6 * gir(t, .2 + i * .05, .3))
    v = aci(u); nokta(cr, cx + math.cos(v) * R, cy + math.sin(v) * R, 20, KREM, q * .22); nokta(cr, cx + math.cos(v) * R, cy + math.sin(v) * R, 11, KREM, q); cizgi(cr, cx - R - 16, cy, cx + R + 16, cy, 1, SOLUK, 2, q * .5)
    golge_metin(cr, "gün batımı", cx - R, cy + 32, 24, font=M, renk=SOLUK, alfa=q * gir(t, .5), hiza="orta"); golge_metin(cr, "şafak", cx + R, cy + 32, 24, font=M, renk=SOLUK, alfa=q * gir(t, .5), hiza="orta")
    for j, s in enumerate(S['satir']): golge_metin(cr, s, x + 326, y + 124 + j * 50, 42 if j == 0 else 34, font=M, renk=KREM if j == 0 else SOLUK, alfa=q * gir(t, .8 + .35 * j), en_cok=390)


def k_ordu(cr, t, S, q):
    """Nokta nokta ordu karşılaştırması (bir nokta = 1.000 kişi). ordular: [[ad, aralık, en az, en çok, taraf], ...] (bin kişi)"""
    x, y = panel(cr, S, q, t, 1180, 330); yy = y + 82
    for i, (ad, ar, az, cok, tr) in enumerate(S['ordular']):
        r = TARAF[tr]; z = .5 + i * .7; a = q * gir(t, z); golge_metin(cr, ad, x, yy + 26, 32, font=B, renk=KREM, alfa=a, kalin=True); golge_metin(cr, ar, x, yy + 66, 32, font=M, renk=r, alfa=a)
        for j in range(cok): b = q * gir(t, z + .1 + j * 1.5 / cok, .3); nokta(cr, x + 330 + (j % 50) * 16, yy + 16 + (j // 50) * 20, 5.6, r, b * (1 if j < az else .32))
        yy += 100
    golge_metin(cr, S.get('not', "Bir nokta 1.000 kişi · soluk noktalar: üst tahmin"), x, y + 306, 27, font=M, renk=SOLUK, alfa=q * gir(t, 1.6))


def k_sayac(cr, t, S, q):
    """Sıfırdan akan büyük sayı + açıklama (yan panel)."""
    u = cik((t - .3) / 1.6); s = f"{int(round(S['say'] * u)):,}".replace(",", "" if S.get('yil') else "."); g = 150 + 62 * len(str(S['say'])); x, y = panel(cr, S, q, t, g + 620, 212)
    golge_metin(cr, s, x, y + 172, 112, font=B, renk=KREM, alfa=q * gir(t, .25), kalin=True); cizgi(cr, x + g - 46, y + 82, x + g - 46, y + 186, cik((t - .5) / .7), ALTIN, 2.5, q)
    for j, m in enumerate(S['satir']): golge_metin(cr, m, x + g - 14, y + 122 + j * 48, 38 if j == 0 else 33, font=M, renk=KREM if j == 0 else SOLUK, alfa=q * gir(t, .6 + .35 * j), en_cok=570)


TUR = dict(zincir=k_zincir, saat=k_saat, ordu=k_ordu, sayac=k_sayac, canli=k_canli, duzen=k_duzen, isim=k_isim, tarih=k_tarih, sayi=k_sayi, liste=k_liste, durum=k_durum, cizelge=k_cizelge, tek=k_tek)
ORTEN = {'sayi', 'liste', 'durum', 'cizelge', 'duzen'}     # tam ekran kartlar: arkadaki klip kararır ve buğulanır


def ciz(kare, t, S, sure):
    q = yum(t / .35) * yum((sure - t) / .5)        # giriş ve çıkış
    if S['tur'] in ORTEN and q > 0:
        k = cv2.GaussianBlur(cv2.resize(kare, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 3.2)
        k = cv2.convertScaleAbs(cv2.resize(k, (W, H), interpolation=cv2.INTER_CUBIC), alpha=.34)
        kare = cv2.addWeighted(kare, 1 - q, k, q, 0)
    b = cv2.cvtColor(kare, cv2.COLOR_RGB2BGRA); y = cairo.ImageSurface.create_for_data(memoryview(b), cairo.FORMAT_ARGB32, W, H)
    if S['tur'] in ('zincir', 'saat', 'ordu', 'sayac') and sure < 3.8: t *= 3.8 / sure        # kısa sahnede animasyon hızlanır, okumaya süre kalır
    c = cairo.Context(y); o = S.get('olcek', 1.)
    if o != 1: c.translate(96, H - 72); c.scale(o, o); c.translate(-96, -(H - 72))      # sol alt köşe sabit, kart büyür (telefonda okunsun)
    TUR[S['tur']](c, t, S, q); y.flush()
    return cv2.cvtColor(b, cv2.COLOR_BGRA2RGB)


def main():
    a = sys.argv; S = json.load(open(a[1], encoding='utf-8'))[a[2]]; arka, cikti, sure = a[3], a[4], float(a[5]); yazitiplerini_kur()
    bas = float(a[a.index('--bas') + 1]) if '--bas' in a else 0.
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
