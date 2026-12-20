"""Faz-90 — harita canlılık efektleri (maliyetsiz, cairo): harita hiçbir karede durgun kalmaz.

- isik_supurme: haritanın üstünden periyodik geçen sıcak ışık bandı (parşömen üzerinde güneş yansıması)
- nefes: ana devletin rengi yavaşça parlayıp söner (renk canlılığı)
- carpisma: savaş boyunca tekrar eden çarpışma — parlama, kıvılcım, şok halkası, duman
- top_atesi_halkasi / kor: kuşatma ve ok uçlarında renkli ışıma
"""
from __future__ import annotations

import math
import random

import cairo


def _rng(*anahtar):
    return random.Random(hash(anahtar) & 0xFFFFFFFF)


def isik_supurme(ctx, w, h, u, t, periyot=5.5, alfa=0.16):
    """Çapraz, yumuşak, sıcak bir ışık bandı soldan sağa geçer; her `periyot` saniyede bir."""
    f = (t % periyot) / periyot
    if f > 0.55:
        return
    g = f / 0.55
    merkez = -0.4 * w + g * 1.8 * w
    gen = 0.32 * w
    lg = cairo.LinearGradient(merkez - gen, 0, merkez + gen * 0.4, h * 0.5)
    tepe = alfa * math.sin(g * math.pi)
    lg.add_color_stop_rgba(0.0, 1, 0.92, 0.70, 0)
    lg.add_color_stop_rgba(0.5, 1, 0.90, 0.62, tepe)
    lg.add_color_stop_rgba(1.0, 1, 0.92, 0.70, 0)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_SCREEN)
    ctx.set_source(lg)
    ctx.paint()
    ctx.restore()


def nefes(t, i=0):
    """0..1 arası yavaş nabız (devlet rengi parlaklığı için)."""
    return 0.5 + 0.5 * math.sin(t * 2.1 + i * 1.7)


def parilti(ctx, x, y, r, renk, alfa):
    """Renkli radyal ışıma (ADD benzeri)."""
    if alfa <= 0.01 or r <= 0:
        return
    rg = cairo.RadialGradient(x, y, 0, x, y, r)
    rg.add_color_stop_rgba(0, 1, 1, 0.92, alfa)
    rg.add_color_stop_rgba(0.25, *renk, alfa * 0.85)
    rg.add_color_stop_rgba(1, *renk, 0)
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_SCREEN)
    ctx.set_source(rg)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()


def carpisma(ctx, x, y, u, t, tc, bitis, yaricap=110):
    """Savaş anından (tc) bitişe kadar ~0,5 sn'de bir rastgele noktada çarpışma: beyaz-turuncu parlama, kıvılcım
    çizgileri, genişleyen şok halkası; arka planda kızıl savaş ışığı nabzı."""
    if t < tc - 0.05 or t > bitis + 0.8:
        return
    genel = min(1.0, (t - tc) / 0.3) * (1 - max(0.0, (t - bitis) / 0.8))
    if genel <= 0:
        return
    # savaş alanının kızıl-turuncu ışığı (nabız)
    parilti(ctx, x, y, (230 + 30 * math.sin(t * 5)) * u, (0.95, 0.35, 0.10), 0.22 * genel)
    adim = 0.5
    k0 = int((t - tc) / adim)
    for k in range(max(0, k0 - 2), k0 + 1):
        t0 = tc + k * adim
        yas = t - t0
        if yas < 0 or yas > 0.9:
            continue
        r = _rng("carpisma", k, round(x), round(y))
        cx = x + r.uniform(-1, 1) * yaricap * u
        cy = y + r.uniform(-0.6, 0.6) * yaricap * u
        g = yas / 0.9
        # parlama
        parilti(ctx, cx, cy, (40 + 90 * g) * u, (1.0, 0.55, 0.12), (1 - g) ** 2 * 0.95 * genel)
        # şok halkası
        ctx.save()
        ctx.arc(cx, cy, (12 + 95 * g) * u, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 0.85, 0.55, (1 - g) * 0.7 * genel)
        ctx.set_line_width((5 * (1 - g) + 1) * u)
        ctx.stroke()
        # kıvılcımlar
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for j in range(12):
            a = r.uniform(0, 2 * math.pi)
            hiz = r.uniform(70, 170) * u
            d0, d1 = hiz * g, hiz * g + r.uniform(10, 26) * u * (1 - g)
            yer = 40 * u * g * g   # yerçekimi
            ctx.move_to(cx + math.cos(a) * d0, cy + math.sin(a) * d0 + yer)
            ctx.line_to(cx + math.cos(a) * d1, cy + math.sin(a) * d1 + yer)
            ctx.set_source_rgba(1, r.uniform(0.6, 0.95), 0.25, (1 - g) * genel)
            ctx.set_line_width(3.2 * u)
            ctx.stroke()
        ctx.restore()


def ok_kivilcim(ctx, x, y, u, t, renk):
    """Saldırı okunun ucunda ilerleyen renkli ışıma + küçük kıvılcımlar."""
    parilti(ctx, x, y, (46 + 8 * math.sin(t * 9)) * u, renk, 0.55)
    r = _rng("ok", int(t * 12))
    ctx.save()
    for _ in range(5):
        a = r.uniform(0, 2 * math.pi)
        d = r.uniform(14, 40) * u
        ctx.arc(x + math.cos(a) * d, y + math.sin(a) * d, r.uniform(1.5, 3.2) * u, 0, 2 * math.pi)
        ctx.set_source_rgba(1, r.uniform(0.75, 0.95), 0.45, r.uniform(0.5, 0.9))
        ctx.fill()
    ctx.restore()


def spot(ctx, w, h, x, y, r, alfa):
    """Faz-92: odak dışını karartan yumuşak spot ışığı — göz savaşın/kuşatmanın olduğu yere gider."""
    if alfa <= 0.01:
        return
    rg = cairo.RadialGradient(x, y, r * 0.55, x, y, r * 2.2)
    rg.add_color_stop_rgba(0, 0.05, 0.04, 0.03, 0)
    rg.add_color_stop_rgba(1, 0.05, 0.04, 0.03, alfa)
    ctx.save()
    ctx.set_source(rg)
    ctx.rectangle(0, 0, w, h)
    ctx.fill()
    ctx.restore()


def akis(ctx, pts, u, t, renk, hiz=0.45):
    """Faz-95: tamamlanmış rota/okun üstünden sürekli akan parlak ışık kuyruğu (yön ve hareket hissi)."""
    if len(pts) < 2:
        return
    d = [0.0]
    for p, q in zip(pts, pts[1:]):
        d.append(d[-1] + math.hypot(q[0] - p[0], q[1] - p[1]))
    if d[-1] < 40 * u:
        return

    def nokta(f):
        h_ = d[-1] * max(0.0, min(1.0, f))
        j = next((k for k in range(1, len(d)) if d[k] >= h_), len(d) - 1)
        g = (h_ - d[j - 1]) / max(1e-9, d[j] - d[j - 1])
        return (pts[j - 1][0] + (pts[j][0] - pts[j - 1][0]) * g, pts[j - 1][1] + (pts[j][1] - pts[j - 1][1]) * g)
    f = (t * hiz) % 1.25
    if f > 1.0:
        return
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(10):   # kuyruk: arkaya doğru incelen, sönen parçalar
        a, b = nokta(f - (k + 1) * 0.012), nokta(f - k * 0.012)
        ctx.move_to(*a)
        ctx.line_to(*b)
        ctx.set_source_rgba(1, 0.97, 0.85, 0.9 * (1 - k / 10))
        ctx.set_line_width((9 - 0.6 * k) * u)
        ctx.stroke()
    ctx.restore()
    x, y = nokta(f)
    parilti(ctx, x, y, 34 * u, renk, 0.6)


def zerreler(ctx, w, h, u, t, renk=(1.0, 0.9, 0.55), adet=28, alfa=0.55):
    """Faz-109: ekranda süzülen, göz kırpan ışık zerreleri (iki kanalda ortak; sabit tohum)."""
    import cairo
    ctx.save()
    ctx.set_operator(cairo.OPERATOR_SCREEN)
    for i in range(adet):
        fx_ = (i * 0.6180339) % 1.0
        hiz = 18 + (i * 37) % 30
        x = fx_ * w + math.sin(t * 0.7 + i) * 18 * u
        y = h * (1 - ((i * 0.37 + t * hiz * u / h) % 1.0))
        par = max(0.0, math.sin(t * (2.0 + (i % 5) * 0.5) + i * 1.9))
        r = (2.0 + (i % 4)) * u * (0.6 + par)
        parilti(ctx, x, y, r * 4, renk, alfa * par)
    ctx.restore()
