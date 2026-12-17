"""Faz-148/2: ALTERNATİF GELECEK MOTORU — aynı fizik modeli farklı başlangıç koşullarıyla koşturulur, sonuçlar
yan yana. Önce dallanan "olasılık ağacı", sonra her dalın hesaplanmış sonucu.

model "eksen_egikligi": Dünya'nın eksen eğikliği ε değişseydi — atmosfer üstüne gelen günlük ortalama güneş ışınımı
  Q = (S₀/π)·(h₀·sinφ·sinδ + cosφ·cosδ·sin h₀),  cos h₀ = −tanφ·tanδ,  δ = asin(sin ε · sin λ)
  S₀ = 1361 W/m² (Kopp & Lean 2011); yörünge dairesel varsayılır; atmosfer, okyanus ve buz geri beslemesi YOK →
  bu iklim değil, "Güneş'ten gelen enerjinin dağılımı"dır (ekranda yazılı).
model "gun_uzunlugu": aynı ε dalları için 21 Haziran'da enleme göre gündüz süresi (saat) — h₀ formülünden.

  {"tur": "alternatif", "model": "eksen_egikligi", "baslik": "EKSEN EĞİKLİĞİ DEĞİŞSEYDİ?", "degerler": [0, 23.44, 45, 90]}
"""
from __future__ import annotations

import math

import cv2
import numpy as np

from motor.anlatim import cizim as z
from motor.anlatim import gz_ortak as go
from motor.anlatim import sahneler

S0 = 1361.0
GERCEK_EGIM = 23.44
AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


def isinim(egim_derece: float, n_enlem: int = 181, n_gun: int = 365) -> np.ndarray:
    """(enlem, gün) → W/m²; enlem +90'dan −90'a, gün 1 Ocak'tan."""
    phi = np.radians(np.linspace(90, -90, n_enlem))[:, None]
    gun = np.arange(n_gun)[None, :]
    lam = 2 * np.pi * (gun - 79) / 365.25          # 20-21 Mart ılım noktası
    dek = np.arcsin(np.sin(math.radians(egim_derece)) * np.sin(lam))
    c = np.clip(-np.tan(phi) * np.tan(dek), -1, 1)
    h0 = np.arccos(c)
    return S0 / np.pi * (h0 * np.sin(phi) * np.sin(dek) + np.cos(phi) * np.cos(dek) * np.sin(h0))


def gun_uzunlugu(egim_derece: float, enlem: np.ndarray, gun: int = 171) -> np.ndarray:
    lam = 2 * np.pi * (gun - 79) / 365.25
    dek = math.asin(math.sin(math.radians(egim_derece)) * math.sin(lam))
    c = np.clip(-np.tan(np.radians(enlem)) * math.tan(dek), -1, 1)
    return 24 * np.arccos(c) / np.pi


def _renk(q: np.ndarray, en: float) -> np.ndarray:
    """0..en W/m² → BGR (koyu mor → turuncu → sarı-beyaz)."""
    x = np.clip(q / en, 0, 1)
    duraklar = np.array([[0.05, 0.02, 0.12], [0.35, 0.05, 0.45], [0.85, 0.25, 0.20], [1.0, 0.65, 0.15], [1.0, 0.97, 0.75]])
    k = x * (len(duraklar) - 1)
    i = np.clip(k.astype(int), 0, len(duraklar) - 2)
    f = (k - i)[..., None]
    rgb = duraklar[i] * (1 - f) + duraklar[i + 1] * f
    return (rgb[..., ::-1] * 255).astype(np.uint8)


class Alternatif(sahneler.Sahne):
    def __init__(self, spec, w, h, sure):
        super().__init__(spec, w, h, sure)
        self.model = spec.get("model") if spec.get("model") in ("eksen_egikligi", "gun_uzunlugu") else "eksen_egikligi"
        d = [float(v) for v in (spec.get("degerler") or [0, GERCEK_EGIM, 45, 90]) if 0 <= float(v) <= 90][:4]
        self.degerler = d if len(d) >= 2 else [0, GERCEK_EGIM, 45, 90]
        self.sonuc = [isinim(e) for e in self.degerler]
        self.en = max(float(q.max()) for q in self.sonuc)
        self.sesler = [(0.0, "vuus")] + [(1.6 + i * 0.35, "pop") for i in range(len(self.degerler))]

    def _dal_adi(self, e):
        return f"Eğiklik {e:g}°".replace(".", ",") + (" (bugün)" if abs(e - GERCEK_EGIM) < 0.01 else "")

    def ciz(self, ctx, t):
        w, h, u = self.w, self.h, self.u
        go.zemin(ctx, w, h, (0.05, 0.05, 0.09), (0.01, 0.01, 0.03))
        go.baslik(ctx, self, t, self.s.get("baslik"))
        go.cipler(ctx, self, [("MODEL HESABI", go.MODEL), ("ATMOSFER ÜSTÜ IŞINIM", go.VERI), ("İKLİM DEĞİL", go.TEMSILI)])
        n = len(self.degerler)
        # yerleşim: dikeyde 2×2, yatayda 1×n panel
        sut = 2 if (self.dikey and n > 2) else n
        sat = math.ceil(n / sut)
        pw = w * 0.78 / sut - 16 * u
        ph = h * (0.40 if self.dikey else 0.42) / sat - 70 * u
        py0 = h * (0.25 if self.dikey else 0.37)
        kutular = []
        for i in range(n):
            r_, c_ = divmod(i, sut)
            kutular.append((w * 0.14 + c_ * (pw + 16 * u), py0 + r_ * (ph + 92 * u)))
        # 1) olasılık ağacı: başlangıç düğümünden her panelin başlığına dal
        agac = z.cikis(z.aralik(t, 0.2, 1.4))
        kok = (w * 0.06, h * (0.18 if self.dikey else 0.24))
        for i, e in enumerate(self.degerler):
            px, py = kutular[i]
            renk = (0.45, 0.95, 0.6) if abs(e - GERCEK_EGIM) < 0.01 else (1.0, 0.6, 0.45)
            ctx.set_source_rgba(*renk, 0.85)
            ctx.set_line_width(3 * u)
            go.yay(ctx, kok, (px + pw / 2, py - 30 * u), egim=-0.12, ilerleme=min(1.0, agac * 1.2 - i * 0.05))
            ctx.stroke()
            if agac > 0.7:
                ys = z.yazi(self._dal_adi(e), int(22 * u), "kalin", renk, golge=int(2 * u))
                z.yuzey_ciz(ctx, ys, px + pw / 2, py - 18 * u, z.cikis((agac - 0.7) / 0.3))
        ctx.set_source_rgba(1, 1, 1, 1)
        ctx.arc(*kok, 7 * u, 0, 2 * math.pi)
        ctx.fill()
        # 2) her dalın hesaplanmış sonucu (aynı renk ölçeği)
        for i, (e, q) in enumerate(zip(self.degerler, self.sonuc)):
            a = z.cikis(z.aralik(t, 1.6 + i * 0.35, 0.6))
            if a <= 0:
                continue
            px, py = kutular[i]
            if self.model == "eksen_egikligi":
                im = _renk(q, self.en)
                im = cv2.resize(im, (int(pw), max(1, int(ph * a))), interpolation=cv2.INTER_LINEAR)
                ctx.set_source_surface(go.yuzey(im), px, py)
                ctx.paint()
                ys = z.yazi(f"Kutup, Haziran: {int(round(q[0, 171]))} · Ekvator ort.: {int(round(q[90].mean()))}",
                            int(15 * u), "orta", (1, 1, 1), en_genis=int(pw))
                z.yuzey_ciz(ctx, ys, px + pw / 2, py + ph + 18 * u, a)
            else:   # gün uzunluğu eğrisi
                enlem = np.linspace(-90, 90, 181)
                gs = gun_uzunlugu(e, enlem)
                ctx.set_source_rgba(1, 1, 1, 0.12)
                ctx.rectangle(px, py, pw, ph)
                ctx.fill()
                ctx.set_source_rgba(1.0, 0.8, 0.3, a)
                ctx.set_line_width(2.5 * u)
                for k, (la, g_) in enumerate(zip(enlem, gs)):
                    x_, y_ = px + g_ / 24 * pw, py + (90 - la) / 180 * ph
                    (ctx.move_to if k == 0 else ctx.line_to)(x_, y_)
                ctx.stroke()
        py, ph_son = kutular[0][1], kutular[-1][1] + ph
        # eksenler + renk ölçeği
        if t > 1.8 and self.model == "eksen_egikligi":
            for metin, yy in (("K", py + 8 * u), ("0°", py + ph / 2), ("G", py + ph - 8 * u)):
                ys = z.yazi(metin, int(15 * u), "kalin", (0.8, 0.8, 0.85))
                z.yuzey_ciz(ctx, ys, w * 0.10, yy, 0.9)
            cb = _renk(np.linspace(0, self.en, 256)[None, :].repeat(10, 0), self.en)
            cb = cv2.resize(cb, (int(w * 0.6), int(14 * u)))
            cy_ = ph_son + 50 * u
            ys = z.yazi("panel: yatay Ocak → Aralık, dikey kuzey → güney enlem · W/m²", int(15 * u), "duz",
                        (0.8, 0.8, 0.85))
            z.yuzey_ciz(ctx, ys, w / 2, cy_ - 16 * u, 0.9)
            ctx.set_source_surface(go.yuzey(cb), w * 0.2, cy_)
            ctx.paint()
            for metin, xx in (("0", w * 0.2), (f"{int(round(self.en))} W/m²", w * 0.8)):
                ys = z.yazi(metin, int(14 * u), "orta", (0.9, 0.9, 0.95))
                z.yuzey_ciz(ctx, ys, xx, cy_ + 28 * u, 0.9)
        y0 = h * (0.69 if self.dikey else 0.90)
        go.satirlar(ctx, self, ["Q = (S₀/π)·(h₀·sinφ·sinδ + cosφ·cosδ·sin h₀) · δ = asin(sin(eğiklik)·sin λ) · S₀ = 1361 W/m²",
                                "dairesel yörünge; atmosfer, okyanus ve buz etkisi yok — sıcaklık değil, gelen enerji"],
                    y0 if self.dikey else h * 0.93)


def kaydet():
    sahneler.TURLER.setdefault("alternatif", Alternatif)


kaydet()
