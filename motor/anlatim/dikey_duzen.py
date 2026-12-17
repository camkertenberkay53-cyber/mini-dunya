"""Faz-151: DİKEY (9:16) KOMPOZİSYON MOTORU + BİLİMSEL VERİ GÜVEN KATMANI.

Dikey ekran bölgeleri (oran, yükseklik): başlık şeridi → ana görsel (en büyük alan) → veri kartları → altyazı
bölgesi (BOŞ bırakılır). Yatay ekranda veri kartları sağ sütuna geçer.
Veri kartı: büyük rakam + birim + kısa ad + GÜVEN çipi. Dört güven seviyesi tek yerde tanımlı — her sahne aynı
dili konuşur:
  olculmus     ÖLÇÜLMÜŞ     kaynakta ölçüm/kayıt olarak geçen değer
  hesaplanmis  HESAPLANMIŞ  denklemle bu sahnede hesaplanan değer
  tahmin       TAHMİN       kaynaklarda aralık/tahmin olarak geçen değer
  temsili      TEMSİLÎ      görsel anlatım için seçilmiş, ölçü iddiası yok
"""
from __future__ import annotations

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go

GUVEN = {"olculmus": ("ÖLÇÜLMÜŞ", (0.40, 0.85, 0.55)), "hesaplanmis": ("HESAPLANMIŞ", (0.50, 0.78, 1.0)),
         "tahmin": ("TAHMİN", (1.0, 0.72, 0.35)), "temsili": ("TEMSİLÎ", (0.72, 0.72, 0.80))}


def bolgeler(w, h, dikey):
    """{'baslik', 'ana', 'veri', 'altyazi'} → (x, y, w, h)."""
    if dikey:
        return {"baslik": (0, 0.03 * h, w, 0.09 * h), "ana": (0, 0.12 * h, w, 0.45 * h),
                "veri": (0.04 * w, 0.575 * h, 0.92 * w, 0.115 * h), "altyazi": (0, 0.70 * h, w, 0.18 * h)}
    return {"baslik": (0, 0.02 * h, w, 0.10 * h), "ana": (0, 0.12 * h, 0.70 * w, 0.80 * h),
            "veri": (0.71 * w, 0.16 * h, 0.27 * w, 0.66 * h), "altyazi": (0, 0.86 * h, w, 0.14 * h)}


def veri_kartlari(ctx, sahne, kartlar, a=1.0):
    """kartlar: [{"deger": "84", "birim": "km", "ad": "kırılma uzunluğu", "guven": "hesaplanmis"}] (en çok 3)."""
    u = sahne.u
    x, y, bw, bh = bolgeler(sahne.w, sahne.h, sahne.dikey)["veri"]
    kartlar = kartlar[:3]
    n = max(1, len(kartlar))
    for i, k in enumerate(kartlar):
        if sahne.dikey:
            kx, ky, kw, kh = x + i * bw / n + 6 * u, y, bw / n - 12 * u, bh
        else:
            kx, ky, kw, kh = x, y + i * bh / n + 6 * u, bw, bh / n - 12 * u
        ctx.set_source_rgba(0.04, 0.05, 0.07, 0.82 * a)
        r = 16 * u
        ctx.new_sub_path()
        ctx.arc(kx + kw - r, ky + r, r, -1.5708, 0)
        ctx.arc(kx + kw - r, ky + kh - r, r, 0, 1.5708)
        ctx.arc(kx + r, ky + kh - r, r, 1.5708, 3.1416)
        ctx.arc(kx + r, ky + r, r, 3.1416, 4.7124)
        ctx.close_path()
        ctx.fill()
        ad, renk = GUVEN.get(k.get("guven"), GUVEN["temsili"])
        ctx.set_source_rgba(*renk, 0.9 * a)
        ctx.rectangle(kx, ky + 12 * u, 5 * u, kh - 24 * u)
        ctx.fill()
        deg = z.yazi(str(k.get("deger", "")), int(46 * u), "kalin", (1, 1, 1))
        bir = z.yazi(str(k.get("birim", "")), int(22 * u), "orta", (0.85, 0.88, 0.95))
        top = deg.get_width() + 8 * u + bir.get_width()
        sx = kx + kw / 2 - top / 2
        z.yuzey_ciz(ctx, deg, sx + deg.get_width() / 2, ky + kh * 0.34, a)
        z.yuzey_ciz(ctx, bir, sx + deg.get_width() + 8 * u + bir.get_width() / 2, ky + kh * 0.38, a)
        etk = z.yazi(str(k.get("ad", "")), int(17 * u), "orta", (0.85, 0.85, 0.9), en_genis=int(kw - 20 * u))
        z.yuzey_ciz(ctx, etk, kx + kw / 2, ky + kh * 0.64, a)
        cw = z.yazi(ad, int(13 * u), "kalin", (0, 0, 0)).get_width() + 20 * u
        go.cip(ctx, kx + kw / 2 - cw / 2, ky + kh * 0.78, ad, renk, u, boy=13, a=a)


def guven_lejanti(ctx, sahne, y=None, seviyeler=("olculmus", "hesaplanmis", "tahmin", "temsili")):
    go.cipler(ctx, sahne, [GUVEN[s] for s in seviyeler], y=y)
