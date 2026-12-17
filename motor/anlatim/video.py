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
DIL = {"gecis": "capraz", "kamera": "sabit", "doku": "temiz", "gecis_sn": GECIS_SN, "yon": 0}


def ayarla(dil: dict | None) -> dict:
    DIL.update({"gecis": "capraz", "kamera": "sabit", "doku": "temiz", "gecis_sn": GECIS_SN, "yon": 0})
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
    return 1.0, 0.0, 0.0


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
    duz = DIL["gecis"] == "capraz" and DIL["kamera"] == "sabit"   # eski yol (bire bir aynı çıktı)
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
                    nesne.ciz(ctx3, ts)
                    ctx3.restore()
                    o, ox, oy = _kamera_olcegi(ts, sure_)
                    hctx.save()
                    hctx.translate(w / 2 + ox * w, h / 2 + oy * h)
                    hctx.scale(o, o)
                    hctx.translate(-w / 2, -h / 2)
                    hctx.set_source_surface(sahne_k, 0, 0)
                    hctx.paint()
                    hctx.restore()
                if j > 0 and gecen < gsn:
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
    return {"kare": kare_say, "sure_sn": round(toplam, 3), "raporlar": raporlar, "sesler": sesler,
            "harita_denetim": denetim}
