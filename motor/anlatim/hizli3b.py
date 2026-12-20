"""Faz-152: hızlı 3B çizim — C rasterleyici (derinlik tamponu) + gölge haritası + ekran uzayı ortam gölgesi (SSAO)
+ 2× süper örnekleme (kenar yumuşatma). GPU yok; C kodu çalışma anında gcc ile derlenir (önbellekte), derlenemezse
None döner ve sahne eski ressam yoluna (uc_boyut.Sahne3B.ciz) düşer — üretim durmaz.

Akış: opak yüzler → üçgenler → (1) ışık uzayında derinlik = gölge haritası, (2) kameradan renk + gölge testi,
yer düzlemi aynı derinlik tamponuna ışın izlemeyle yazılır (gölge de düşer), (3) SSAO, (4) 2× → 1× küçültme.
Saydam / kesik çizgili yüzler sonra Cairo ile üstüne çizilir.
"""
from __future__ import annotations

import ctypes
import hashlib
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from motor.anlatim import uc_boyut as ub

_KAYNAK = Path(__file__).with_name("rasterci.c")
_LIB = None
_DENENDI = False


def kutuphane():
    """Derlenmiş rasterleyici (ctypes) ya da None."""
    global _LIB, _DENENDI
    if _DENENDI:
        return _LIB
    _DENENDI = True
    try:
        kod = _KAYNAK.read_bytes()
        kok = Path(os.environ.get("MOTOR_ONBELLEK") or tempfile.gettempdir()) / "hizli3b"
        kok.mkdir(parents=True, exist_ok=True)
        so = kok / f"rasterci_{hashlib.sha1(kod).hexdigest()[:12]}.so"
        if not so.exists():
            tmp = so.with_suffix(".tmp.so")
            subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-shared", "-fPIC", str(_KAYNAK), "-o", str(tmp),
                            "-lm"], check=True, capture_output=True, timeout=120)
            tmp.replace(so)
        lib = ctypes.CDLL(str(so))
        f = ctypes.POINTER(ctypes.c_float)
        lib.rasterle.argtypes = [f, f, f, ctypes.c_int, ctypes.c_int, ctypes.c_int, f, f, f, ctypes.c_int, ctypes.c_int,
                                 ctypes.c_float, ctypes.c_float, ctypes.c_int]
        _LIB = lib
    except Exception:   # noqa: BLE001 — derleyici yoksa ressam yoluna düşülür
        _LIB = None
    return _LIB


def _p(a):
    return a.ctypes.data_as(ctypes.POINTER(ctypes.c_float)) if a is not None else None


def _ucgenler(yuzler):
    """Opak yüzler → üçgen köşeleri (n,3,3) ve yüz indeksi."""
    tri, idx = [], []
    for k, y in enumerate(yuzler):
        P = y.noktalar
        for i in range(1, len(P) - 1):
            tri.append((P[0], P[i], P[i + 1]))
            idx.append(k)
    if not tri:
        return np.zeros((0, 3, 3)), np.zeros(0, int)
    return np.asarray(tri, float), np.asarray(idx)


class IsikKamera:
    """Güneş yönünde dik (ortografik) izdüşüm: gölge haritası."""

    def __init__(self, merkez, yaricap, boyut=2048):
        lf = -ub.ISIK / np.linalg.norm(ub.ISIK)          # ışığın gidiş yönü
        u = np.cross(lf, [0, 0, 1.0])
        u /= np.linalg.norm(u)
        v = np.cross(u, lf)
        self.R = np.stack([u, v, lf])
        self.m = np.asarray(merkez, float)
        self.r = float(yaricap)
        self.n = boyut

    def donustur(self, P):
        c = (np.asarray(P, float) - self.m) @ self.R.T
        gx = (c[..., 0] / self.r * 0.5 + 0.5) * self.n
        gy = (0.5 - c[..., 1] / self.r * 0.5) * self.n
        return np.stack([gx, gy, c[..., 2] + 1e5], axis=-1)   # derinlik +1e5: 1/z ara değeri ≈ doğrusal


def ciz(sahne3b, kam: ub.Kamera, w: int, h: int, zemin=None, golge=True, ss=1.5, golge_merkez=None,
        golge_yaricap=4000.0, ssao=True):
    """BGRA uint8 (h, w, 4) ya da None (rasterleyici yoksa).
    zemin: dict(maske, kutu, kara, deniz, gok_ust, gok_ufuk, pus) — yer düzlemi ışın izleme (uc_boyut.zemin_isin ile aynı)."""
    lib = kutuphane()
    if lib is None:
        return None
    import cv2
    W, H = int(round(w * ss)), int(round(h * ss))
    opak = [y for y in sahne3b.yuzler if y.alfa >= 0.99 and not y.kesik and y.etiket != "golge"]
    T, idx = _ucgenler(opak)
    # yüz rengi: yarım-Lambert + sıcak güneş / soğuk gök + kendinden ışık; pus kameradan uzaklığa göre
    if len(T):
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        bakis = np.einsum("ij,ij->i", n, T[:, 0] - kam.konum)
        n[bakis > 0] *= -1                                      # iki yüzlü: kameraya bakan normal
        lam = np.clip(n @ ub.ISIK, 0, 1)
        temel = np.array([opak[k].renk for k in idx])
        parlak = np.array([opak[k].parlak for k in idx])[:, None]
        renk = temel * (ub.GOLGE_RENK * 0.50 + ub.GUNES_RENK * 0.75 * lam[:, None]) + parlak * np.array([1, .85, .55]) * .5
    else:
        renk = np.zeros((0, 3))
    pus_renk = np.array(zemin["gok_ufuk"]) if zemin else np.array([0.8, 0.8, 0.82])
    pus_m = zemin.get("pus", 16000.0) if zemin else 16000.0
    # kamera izdüşümü (süper örneklemeli ekran)
    kss = ub.Kamera(hedef=kam.hedef, yaw=kam.yaw, pitch=kam.pitch, uzaklik=kam.uzaklik, odak=kam.odak * ss,
                    merkez=(kam.merkez[0] * ss, kam.merkez[1] * ss))
    if len(T):
        ek, d = kss.izdus(T.reshape(-1, 3))
        tri = np.concatenate([ek, d[:, None]], axis=1).reshape(-1, 9).astype(np.float32)
        dort = d.reshape(-1, 3).mean(axis=1)
        pus = np.clip((np.maximum(dort, 0) / pus_m) ** 1.3, 0, 0.85)[:, None]
        renk = np.clip(renk * (1 - pus) + pus_renk * pus, 0, 1).astype(np.float32)
    else:
        tri = np.zeros((0, 9), np.float32)
    # yer: ışın izleme → derinlik + renk
    zbuf = np.full((H, W), np.float32(1e30), np.float32)
    cbuf = np.zeros((H, W, 3), np.float32)
    zem_px = None
    if zemin:
        bgra, t, px, py = ub.zemin_isin(kss, W, H, zemin["maske"], zemin["kutu"], zemin["kara"], zemin["deniz"],
                                        zemin["gok_ust"], zemin["gok_ufuk"], pus_m, olcek=max(1, int(round(2 * ss))),
                                        ayrinti=True)
        cbuf[:] = bgra[..., 2::-1].astype(np.float32) / 255.0
        zbuf[:] = np.where(np.isfinite(t), t, 1e30).astype(np.float32)
        zem_px = (px, py, np.isfinite(t))
    # gölge haritası
    gh = None
    Lk = None
    if golge and len(T):
        merk = golge_merkez if golge_merkez is not None else np.array([kam.hedef[0], kam.hedef[1], 0.0])
        lk = IsikKamera(merk, golge_yaricap)
        Lp = lk.donustur(T.reshape(-1, 3)).astype(np.float32)
        gtri = Lp.reshape(-1, 9).copy()
        gh = np.full((lk.n, lk.n), np.float32(1e30), np.float32)
        lib.rasterle(_p(gtri), None, None, len(gtri), lk.n, lk.n, _p(gh), None, None, 0, 0, 0.0, 1.0, 1)
        Lk = Lp.reshape(-1, 9).copy()
        if zem_px is not None:   # yere düşen gölge (zemin pikselleri; 1/4 çözünürlükte hesaplanıp büyütülür)
            px, py, sonlu = (a[::4, ::4] for a in zem_px)
            P = np.stack([px, py, np.zeros_like(px)], axis=-1)
            q = lk.donustur(P)
            gx, gy = q[..., 0].astype(int), q[..., 1].astype(int)
            ok = sonlu & (gx >= 0) & (gy >= 0) & (gx < lk.n) & (gy < lk.n)
            gölgeli = np.zeros_like(ok)
            gölgeli[ok] = q[..., 2][ok] - 2.0 > gh[gy[ok], gx[ok]]
            g_ = cv2.resize(gölgeli.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
            cbuf *= (1 - 0.42 * g_)[..., None]
    lib.rasterle(_p(np.ascontiguousarray(tri)), _p(np.ascontiguousarray(renk)), _p(Lk), len(tri), W, H, _p(zbuf),
                 _p(cbuf), _p(gh), gh.shape[1] if gh is not None else 0, gh.shape[0] if gh is not None else 0,
                 2.0, 0.58, 0)
    # SSAO (ekran uzayı): çevresinden derinde kalan pikseller (köşeler, sokak araları) koyulaşır
    if ssao:   # 1/4 çözünürlükte hesapla, büyüt
        zk = zbuf[::4, ::4]
        zf = np.where(zk < 1e29, zk, 0).astype(np.float32)
        maske = (zk < 1e29).astype(np.float32)
        bz = cv2.GaussianBlur(zf, (0, 0), 1.6 * ss)
        bm = cv2.GaussianBlur(maske, (0, 0), 1.6 * ss)
        ort = bz / np.maximum(bm, 1e-4)
        occ = np.clip((zf - ort) / np.maximum(zf * 0.02, 1e-3), 0, 1) * maske * 0.38
        occ = cv2.resize(occ, (W, H), interpolation=cv2.INTER_LINEAR)
        cbuf *= (1 - occ)[..., None]
    out = (np.clip(cbuf, 0, 1) * 255).astype(np.uint8)[..., ::-1]
    if ss != 1:
        out = cv2.resize(out, (w, h), interpolation=cv2.INTER_AREA)
    return np.dstack([out, np.full((h, w), 255, np.uint8)])


def saydamlar(sahne3b):
    """Rasterleyiciden sonra Cairo ile çizilecek yüzler (saydam, kesik; yer gölgesi çokgenleri hariç)."""
    s = ub.Sahne3B()
    s.yuzler = [y for y in sahne3b.yuzler if (y.alfa < 0.99 or y.kesik) and y.etiket != "golge"]
    return s
