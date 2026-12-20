"""Faz-81 — sahne listesini videoya çevirir: cairo kareleri → ffmpeg (rawvideo boru) → H.264. Sahneler arası kısa
çapraz geçiş (iki sahne aynı karede harmanlanır), CPU, GPU gerekmez."""
from __future__ import annotations

import subprocess
from pathlib import Path

import cairo

from motor.anlatim import sahneler as sh

GECIS_SN = 0.35

# Faz-139: video başına GÖRSEL DİL (kimlik üreteci verir; varsayılan = eski davranış)
GECISLER = ("capraz", "sil", "murekkep", "kayma", "yakinlas")
KAMERA_DILLERI = ("sabit", "itis", "suzulme", "nefes")
DOKULAR = ("temiz", "gren", "kagit", "vinyet", "isik")
DIL = {"gecis": "capraz", "kamera": "sabit", "doku": "temiz", "gecis_sn": GECIS_SN, "yon": 0, "cerceve": "tam",
       "dekor": None}


def ayarla(dil: dict | None) -> dict:
    DIL.update({"gecis": "capraz", "kamera": "sabit", "doku": "temiz", "gecis_sn": GECIS_SN, "yon": 0,
                "cerceve": "tam", "dekor": None})
    DIL.update({k: v for k, v in (dil or {}).items() if k in DIL})
    return dict(DIL)


def _murekkep_maskesi(w, h, ilerleme, tohum):
    """Mürekkep lekesi gibi düzensiz kenarlı, büyüyen daire maskesi."""
    import math
    import random
    r = random.Random(tohum)
    m = cairo.ImageSurface(cairo.FORMAT_A8, w, h)
    c = cairo.Context(m)
    cx, cy = w * r.uniform(0.35, 0.65), h * r.uniform(0.35, 0.65)
    R = math.hypot(w, h) * 0.62 * ilerleme
    fazlar = [r.uniform(0, 6.28) for _ in range(3)]
    for k in range(64):
        a = k / 64 * 2 * math.pi
        rr = R * (1 + 0.10 * math.sin(5 * a + fazlar[0]) + 0.06 * math.sin(9 * a + fazlar[1])
                  + 0.04 * math.sin(13 * a + fazlar[2]))
        (c.move_to if k == 0 else c.line_to)(cx + rr * math.cos(a), cy + rr * math.sin(a))
    c.close_path()
    c.fill()
    return m


def _gecis(ctx, yeni, eski, w, h, p, tohum):
    """yeni ve eski: tam kare yüzeyler; p: 0→1 geçiş ilerlemesi. Sonuç ctx'e çizilir."""
    import math
    tur = DIL["gecis"]
    yu = 1 - (1 - p) ** 3   # yumuşak çıkış
    if tur == "sil":   # yumuşak kenarlı yönlü silme
        ctx.set_source_surface(eski, 0, 0)
        ctx.paint()
        yon = DIL.get("yon", 0) % 4
        uz = w if yon in (0, 1) else h
        pos = -0.15 * uz + yu * 1.3 * uz
        g = (cairo.LinearGradient(pos - 0.15 * uz, 0, pos, 0) if yon == 0 else
             cairo.LinearGradient(w - pos + 0.15 * uz, 0, w - pos, 0) if yon == 1 else
             cairo.LinearGradient(0, pos - 0.15 * uz, 0, pos) if yon == 2 else
             cairo.LinearGradient(0, h - pos + 0.15 * uz, 0, h - pos))
        g.add_color_stop_rgba(0, 0, 0, 0, 1)
        g.add_color_stop_rgba(1, 0, 0, 0, 0)
        ctx.set_source_surface(yeni, 0, 0)
        ctx.mask(g)
    elif tur == "murekkep":
        ctx.set_source_surface(eski, 0, 0)
        ctx.paint()
        ctx.set_source_surface(yeni, 0, 0)
        ctx.mask_surface(_murekkep_maskesi(w, h, yu, tohum), 0, 0)
    elif tur == "kayma":   # eski kare kayarak çıkar, yeni kayarak girer (itme)
        dx = w * yu * (1 if DIL.get("yon", 0) % 2 == 0 else -1)
        ctx.set_source_surface(eski, -dx, 0)
        ctx.paint()
        ctx.set_source_surface(yeni, (w if dx > 0 else -w) - dx, 0)
        ctx.paint()
    elif tur == "yakinlas":   # eski kare büyüyerek söner, yeni altta
        ctx.set_source_surface(yeni, 0, 0)
        ctx.paint()
        olc = 1 + 0.25 * yu
        ctx.save()
        ctx.translate(w / 2, h / 2)
        ctx.scale(olc, olc)
        ctx.translate(-w / 2, -h / 2)
        ctx.set_source_surface(eski, 0, 0)
        ctx.paint_with_alpha(1 - yu)
        ctx.restore()
    else:   # capraz
        ctx.set_source_surface(yeni, 0, 0)
        ctx.paint()
        ctx.set_source_surface(eski, 0, 0)
        ctx.paint_with_alpha(1 - p)
    del math


# ------------------------------------------------------------------ Faz-141: kâşif masası çerçevesi
MASA_OLCEK = {"dikey": 0.76, "yatay": 0.80}   # sahnenin masadaki kâğıt boyutu (ekran oranı)


def _dekor_yuzeyi(yol, w, h):
    from PIL import Image
    from motor.anlatim import cizim as z
    im = Image.open(yol).convert("RGB")
    o = max(w / im.width, h / im.height) * 1.08   # Ken Burns payı
    im = im.resize((int(im.width * o) + 1, int(im.height * o) + 1), Image.LANCZOS)
    return z.pil_yuzey(im.convert("RGBA"))


def _kagit_ciz(ctx, sahne, w, h, cx, cy, olc, aci, alfa=1.0):
    """Sahne karesini masadaki kâğıt olarak çizer: yumuşak gölge, eskimiş kâğıt kenarı, hafif dönüş."""
    import math
    pw, ph = w * olc, h * olc
    kenar = 10 * min(w, h) / 1080
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(math.radians(aci))
    for k, a_ in ((26, 0.10), (16, 0.14), (8, 0.20)):   # yumuşak gölge
        ctx.set_source_rgba(0, 0, 0, a_ * alfa)
        ctx.rectangle(-pw / 2 - kenar + k * 0.6, -ph / 2 - kenar + k, pw + 2 * kenar, ph + 2 * kenar)
        ctx.fill()
    ctx.set_source_rgba(0.93, 0.88, 0.76, alfa)   # kâğıt kenarı (paspartu)
    ctx.rectangle(-pw / 2 - kenar, -ph / 2 - kenar, pw + 2 * kenar, ph + 2 * kenar)
    ctx.fill()
    ctx.translate(-pw / 2, -ph / 2)
    ctx.scale(olc, olc)
    ctx.set_source_surface(sahne, 0, 0)
    ctx.get_source().set_filter(cairo.FILTER_GOOD)
    ctx.paint_with_alpha(alfa)
    ctx.restore()


def _masa_zemini(ctx, dekor, w, h, t_video, toplam):
    import math
    p = t_video / max(1.0, toplam)
    o = 1.0 + 0.05 * p
    dx = math.sin(t_video * 0.05) * 0.015 * w
    ctx.save()
    ctx.translate(w / 2 + dx, h / 2)
    ctx.scale(o, o)
    ctx.translate(-dekor.get_width() / 2, -dekor.get_height() / 2)
    ctx.set_source_surface(dekor, 0, 0)
    ctx.paint()
    ctx.restore()


def _kamera_olcegi(t_sahne, sure):
    """Kare düzeyinde kamera dili: (ölçek, dx, dy) — en çok %4 (yazılar kenardan taşmaz)."""
    import math
    k = DIL["kamera"]
    p = min(1.0, max(0.0, t_sahne / max(0.1, sure)))
    if k == "itis":
        return 1.0 + 0.035 * p, 0.0, 0.0
    if k == "suzulme":
        return 1.025, math.sin(t_sahne * 0.35) * 0.008, math.cos(t_sahne * 0.27) * 0.006
    if k == "nefes":
        return 1.015 + 0.012 * math.sin(t_sahne * 0.6), 0.0, 0.0
    # Faz-159 (kullanıcı: "hep hareketli olsun"): 'sabit' kamera da hiçbir karede durmaz — yavaş itiş + hafif süzülme
    return 1.0 + 0.03 * p, math.sin(t_sahne * 0.3) * 0.004, 0.0


BOS_ESIK = 0.06   # blok kenar oranı bunun altındaysa kare "boş" (düz kâğıt / yalnız başlıklı koyu kart)


def doluluk(yuzey, w, h) -> float:
    """Faz-159: karenin dolu oranı. Kâğıt dokusu gürültüsünü bastırmak için ~45 sütunluk blok ortalamaları
    arasındaki belirgin farkların oranı (boş kart ≈ 0,04; normal harita ≥ 0,15)."""
    import numpy as np
    blok = max(8, w // 45)
    a = np.frombuffer(yuzey.get_data(), np.uint8).reshape(h, yuzey.get_stride() // 4, 4)
    h2, w2 = h // blok * blok, w // blok * blok
    b = a[:h2:2, :w2:2, :3].astype(np.float32).reshape(h2 // blok, blok // 2, w2 // blok, blok // 2, 3)
    b = b.mean(axis=(1, 3)).sum(axis=2)
    e = (np.abs(np.diff(b, axis=1))[:-1, :] + np.abs(np.diff(b, axis=0))[:, :-1]) > 45
    return float(e.mean())


def acik_mi(yuzey, w, h) -> bool:
    import numpy as np
    a = np.frombuffer(yuzey.get_data(), np.uint8).reshape(h, yuzey.get_stride() // 4, 4)[::16, :w:16, :3]
    return float(a.mean()) > 120


def canli_zemin(ctx, w, h, t, tohum=0, acik=False):
    """Faz-159: boş kalan kareye hareket — ağır dönen küre ağı + pusula gülü + süzülen zerreler (+ koyu zeminde
    ışık şeridi). Açık (kâğıt) zeminde mürekkep rengi, koyu zeminde açık renk. Bilgi taşımaz; içerik üstte okunur."""
    import math
    import random
    ink = (0.30, 0.20, 0.10) if acik else (0.62, 0.80, 1.0)
    ctx.save()
    cx, cy, r = w * 0.5, h * 0.53, min(w, h) * 0.40
    lw = max(1.2, w / 700)
    ctx.set_line_width(lw)
    ctx.arc(cx, cy, r, 0, 2 * math.pi)
    ctx.set_source_rgba(*ink, 0.30)
    ctx.stroke()
    for i in range(12):   # dönen boylamlar
        a = (i / 12.0 + t * 0.025) % 1.0 * math.pi
        rx = abs(math.cos(a)) * r
        if rx < 2:
            continue
        ctx.save()
        ctx.translate(cx, cy)
        ctx.scale(rx / r, 1.0)
        ctx.arc(0, 0, r, -math.pi / 2, math.pi / 2) if math.cos(a) > 0 else ctx.arc(0, 0, r, math.pi / 2, 3 * math.pi / 2)
        ctx.restore()
        ctx.set_source_rgba(*ink, 0.10 + 0.14 * abs(math.cos(a)))
        ctx.stroke()
    for j in range(1, 8):   # enlemler
        yy = cy + (j - 4) * r / 4.0
        hw = math.sqrt(max(r * r - (yy - cy) ** 2, 0))
        ctx.move_to(cx - hw, yy)
        ctx.line_to(cx + hw, yy)
        ctx.set_source_rgba(*ink, 0.14)
        ctx.stroke()
    # pusula gülü (sağ alt), yavaşça döner
    ctx.save()
    ctx.translate(w * 0.17, h * 0.88)
    ctx.rotate(t * 0.12)
    pr = w * 0.07
    for k_ in range(8):
        ctx.save()
        ctx.rotate(k_ * math.pi / 4)
        uz = pr if k_ % 2 == 0 else pr * 0.55
        ctx.move_to(0, -uz)
        ctx.line_to(pr * 0.12, 0)
        ctx.line_to(-pr * 0.12, 0)
        ctx.close_path()
        ctx.set_source_rgba(*ink, 0.28 if k_ % 2 == 0 else 0.18)
        ctx.fill()
        ctx.restore()
    ctx.restore()
    if not acik:   # koyu zeminde süzülen ışık şeridi
        x = ((t * 0.18 + tohum * 0.37) % 1.6 - 0.3) * w
        g = cairo.LinearGradient(x - w * 0.25, 0, x + w * 0.25, h * 0.3)
        g.add_color_stop_rgba(0, 1, 0.9, 0.7, 0)
        g.add_color_stop_rgba(0.5, 1, 0.9, 0.7, 0.10)
        g.add_color_stop_rgba(1, 1, 0.9, 0.7, 0)
        ctx.set_source(g)
        ctx.paint()
    rnd = random.Random(tohum)
    for _ in range(46):   # zerreler
        px, py, hz, bo = rnd.random(), rnd.random(), rnd.uniform(0.01, 0.04), rnd.uniform(1.2, 3.4)
        yy = ((py - t * hz) % 1.0) * h
        xx = (px + 0.02 * math.sin(t * 0.7 + px * 9)) * w
        ctx.arc(xx, yy, bo * w / 1080, 0, 2 * math.pi)
        ctx.set_source_rgba(*ink, 0.25 + 0.15 * math.sin(t * 2 + px * 20))
        ctx.fill()
    ctx.restore()


def _dokular(w, h):
    """Doku katmanları bir kez hazırlanır."""
    import numpy as np
    tur = DIL["doku"]
    if tur == "gren":
        out = []
        r = np.random.default_rng(3)
        for _ in range(4):
            a = (r.random((h, w)) * 255).astype(np.uint8)
            img = np.dstack([a, a, a, np.full_like(a, 255)])
            srf = cairo.ImageSurface.create_for_data(bytearray(img.tobytes()), cairo.FORMAT_ARGB32, w, h, w * 4)
            out.append(srf)
        return out
    if tur == "kagit":
        from motor.anlatim import cizim as z
        return [z.kagit_dokusu(w, h, 21)]
    return []


def _doku_ciz(ctx, katman, w, h, k, fps):
    tur = DIL["doku"]
    if tur == "gren" and katman:
        ctx.set_operator(cairo.OPERATOR_OVERLAY)
        ctx.set_source_surface(katman[(k // 2) % len(katman)], 0, 0)
        ctx.paint_with_alpha(0.07)
        ctx.set_operator(cairo.OPERATOR_OVER)
    elif tur == "kagit" and katman:
        ctx.set_operator(cairo.OPERATOR_MULTIPLY)
        ctx.set_source_surface(katman[0], 0, 0)
        ctx.paint_with_alpha(0.10)
        ctx.set_operator(cairo.OPERATOR_OVER)
    elif tur == "vinyet":
        g = cairo.RadialGradient(w / 2, h / 2, min(w, h) * 0.35, w / 2, h / 2, max(w, h) * 0.75)
        g.add_color_stop_rgba(0, 0, 0, 0, 0)
        g.add_color_stop_rgba(1, 0, 0, 0, 0.42)
        ctx.set_source(g)
        ctx.paint()
    elif tur == "isik":   # kenardan süzülen sıcak ışık sızıntısı
        import math
        t = k / fps
        x = w * (0.5 + 0.6 * math.sin(t * 0.12))
        g = cairo.RadialGradient(x, -h * 0.1, 0, x, -h * 0.1, max(w, h) * 0.7)
        g.add_color_stop_rgba(0, 1.0, 0.72, 0.38, 0.16)
        g.add_color_stop_rgba(1, 1.0, 0.72, 0.38, 0)
        ctx.set_operator(cairo.OPERATOR_SCREEN)
        ctx.set_source(g)
        ctx.paint()
        ctx.set_operator(cairo.OPERATOR_OVER)


def render(sahne_listesi: list[dict], cikti: Path, w: int, h: int, fps: int = 30, log=print) -> dict:
    """sahne_listesi: [{"spec": {...}, "sure": sn}]. Dönüş: {"kare", "sure_sn", "raporlar"}."""
    nesneler = []
    raporlar = []
    gsn = float(DIL.get("gecis_sn") or GECIS_SN)
    for i, s in enumerate(sahne_listesi):
        n = sh.sahne(s["spec"], w, h, s["sure"] + gsn)
        nesneler.append((n, float(s["sure"])))
        raporlar += getattr(n, "raporlar", [])
    toplam = sum(d for _, d in nesneler)
    kare_say = int(round(toplam * fps))
    cikti = Path(cikti)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    gecici = cikti.with_name(cikti.stem + ".yaziliyor.mp4")
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(gecici)], stdin=subprocess.PIPE)
    yuzey = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ara = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    sahne_k = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)   # Faz-139: kamera dili / geçiş için ara yüzey
    yeni_k = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx4 = cairo.Context(yeni_k)
    ctx, ctx2, ctx3 = cairo.Context(yuzey), cairo.Context(ara), cairo.Context(sahne_k)
    masa = None
    if DIL.get("cerceve") == "masa" and DIL.get("dekor"):
        try:
            masa = _dekor_yuzeyi(DIL["dekor"], w, h)
        except Exception as e:   # noqa: BLE001 — dekor okunamazsa tam ekran
            log(f"  masa dekoru okunamadı: {e}")
    duz = False   # Faz-159: her sahne kamera katmanından geçer (hiçbir kare durmaz) + boş kare koruması
    bos_say = [0]
    bos_karar: dict = {}
    m_olc = MASA_OLCEK["dikey" if h > w else "yatay"]
    m_cy = h * (0.405 if h > w else 0.47)
    import random as _r
    m_aci = [(_r.Random(i * 7 + 3).uniform(-1.8, 1.8)) for i in range(len(nesneler))]
    doku = _dokular(w, h)
    baslangic = [0.0]
    for _, d in nesneler:
        baslangic.append(baslangic[-1] + d)
    # Faz-87: sahnelerin efekt sesleri (harita açılışı, küre, savaş, top…) mutlak zamana
    sesler = [(baslangic[i] + st, tur) for i, (n, d) in enumerate(nesneler)
              for st, tur in getattr(n, "sesler", []) if st < d]
    j = 0
    try:
        for k in range(kare_say):
            t = k / fps
            while j < len(nesneler) - 1 and t >= baslangic[j + 1]:
                j += 1
            n, d = nesneler[j]
            gecen = t - baslangic[j]
            if duz:
                ctx.save()
                n.ciz(ctx, gecen)
                ctx.restore()
                if j > 0 and gecen < gsn:   # önceki sahnenin kuyruğu ile çapraz geçiş
                    onceki, od = nesneler[j - 1]
                    ctx2.save()
                    onceki.ciz(ctx2, od + gecen)
                    ctx2.restore()
                    ctx.set_source_surface(ara, 0, 0)
                    ctx.paint_with_alpha(1 - gecen / gsn)
            else:   # Faz-139: sahne ayrı yüzeye çizilir → kamera dili → geçiş
                def _kare(nesne, ts, sure_, hedef, hctx):
                    ctx3.save()
                    ctx3.set_operator(cairo.OPERATOR_SOURCE)   # eski kareden artık kalmasın
                    ctx3.set_source_rgb(0.04, 0.05, 0.07)
                    ctx3.paint()
                    ctx3.restore()
                    ctx3.save()
                    nesne.ciz(ctx3, ts)
                    ctx3.restore()
                    sahne_k.flush()
                    anahtar = id(nesne)
                    if k % 6 == 0 or anahtar not in bos_karar:   # 6 karede bir ölç (hız), arada kararı koru
                        bos_karar[anahtar] = (("acik" if acik_mi(sahne_k, w, h) else "koyu")
                                              if doluluk(sahne_k, w, h) < BOS_ESIK else False)
                    if bos_karar[anahtar]:   # Faz-159: boş sayfa asla görünmez
                        bos_say[0] += 1
                        canli_zemin(ctx3, w, h, t, tohum=id(nesne) % 997, acik=bos_karar[anahtar] == "acik")
                        sahne_k.flush()
                    o, ox, oy = _kamera_olcegi(ts, sure_)
                    hctx.save()
                    hctx.translate(w / 2 + ox * w, h / 2 + oy * h)
                    hctx.scale(o, o)
                    hctx.translate(-w / 2, -h / 2)
                    hctx.set_source_surface(sahne_k, 0, 0)
                    hctx.paint()
                    hctx.restore()
                if masa is not None:   # Faz-141: kâşif masası — sahne masadaki kâğıt; geçişte kâğıt kayar
                    _masa_zemini(ctx, masa, w, h, t, toplam)
                    if j > 0 and gecen < max(gsn, 0.6):
                        g_ = gecen / max(gsn, 0.6)
                        g_ = 1 - (1 - g_) ** 3
                        onceki, od = nesneler[j - 1]
                        _kare(onceki, od + gecen, od, ara, ctx2)
                        _kare(n, gecen, d, yeni_k, ctx4)
                        yon = -1 if j % 2 else 1
                        _kagit_ciz(ctx, ara, w, h, w / 2 + yon * g_ * w * 1.05, m_cy, m_olc,
                                   m_aci[j - 1] + yon * 6 * g_)
                        _kagit_ciz(ctx, yeni_k, w, h, w / 2 - yon * (1 - g_) * w * 1.05, m_cy, m_olc,
                                   m_aci[j] - yon * 6 * (1 - g_))
                    else:
                        _kare(n, gecen, d, yeni_k, ctx4)
                        _kagit_ciz(ctx, yeni_k, w, h, w / 2, m_cy, m_olc, m_aci[j])
                elif j > 0 and gecen < gsn:
                    onceki, od = nesneler[j - 1]
                    _kare(onceki, od + gecen, od, ara, ctx2)
                    _kare(n, gecen, d, yeni_k, ctx4)
                    ctx.save()
                    _gecis(ctx, yeni_k, ara, w, h, gecen / gsn, j)
                    ctx.restore()
                else:
                    _kare(n, gecen, d, yuzey, ctx)
            if doku or DIL["doku"] in ("vinyet", "isik"):
                ctx.save()
                _doku_ciz(ctx, doku, w, h, k, fps)
                ctx.restore()
            yuzey.flush()
            p.stdin.write(bytes(yuzey.get_data()))
            if k % (fps * 10) == 0:
                log(f"  anlatım render: {k}/{kare_say} kare")
    finally:
        p.stdin.close()
        p.wait()
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg çıkış kodu {p.returncode}")
    gecici.replace(cikti)
    denetim = [{"sahne": i + 1, **n.denetim} for i, (n, _) in enumerate(nesneler)
               if getattr(n, "denetim", None) and n.denetim.get("cakisma")]
    if bos_say[0]:
        log(f"  boş kare koruması: {bos_say[0]} kareye canlı zemin eklendi ({bos_say[0] / fps:.1f} sn)")
    return {"kare": kare_say, "sure_sn": round(toplam, 3), "raporlar": raporlar, "sesler": sesler,
            "harita_denetim": denetim, "bos_kare": bos_say[0]}
