"""Faz-81 — sahne listesini videoya çevirir: cairo kareleri → ffmpeg (rawvideo boru) → H.264. Sahneler arası kısa
çapraz geçiş (iki sahne aynı karede harmanlanır), CPU, GPU gerekmez."""
from __future__ import annotations

import subprocess
from pathlib import Path

import cairo

from motor.anlatim import sahneler as sh

GECIS_SN = 0.35


def render(sahne_listesi: list[dict], cikti: Path, w: int, h: int, fps: int = 30, log=print) -> dict:
    """sahne_listesi: [{"spec": {...}, "sure": sn}]. Dönüş: {"kare", "sure_sn", "raporlar"}."""
    nesneler = []
    raporlar = []
    for i, s in enumerate(sahne_listesi):
        n = sh.sahne(s["spec"], w, h, s["sure"] + GECIS_SN)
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
    ctx, ctx2 = cairo.Context(yuzey), cairo.Context(ara)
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
            ctx.save()
            n.ciz(ctx, t - baslangic[j])
            ctx.restore()
            gecen = t - baslangic[j]
            if j > 0 and gecen < GECIS_SN:   # önceki sahnenin kuyruğu ile çapraz geçiş
                onceki, od = nesneler[j - 1]
                ctx2.save()
                onceki.ciz(ctx2, od + gecen)
                ctx2.restore()
                ctx.set_source_surface(ara, 0, 0)
                ctx.paint_with_alpha(1 - gecen / GECIS_SN)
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
