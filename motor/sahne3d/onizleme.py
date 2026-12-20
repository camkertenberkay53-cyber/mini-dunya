"""Faz-76A — hızlı önizleme bütçe planı. Ölçülen kare süresiyle 5–6 sn'lik test sahnesinin ≤ 30 sn'de nasıl
önizleneceğini hesaplar: kare süresi yetiyorsa tam hareket (her kare), yetmiyorsa eşit aralıklı anahtar kareler
(animatik). Render çağırmaz; yalnız plan üretir."""
from __future__ import annotations

import math

from motor.uretim import veri


TAM_HAREKET = ("final", "hizli", "cpu_onizleme")   # her kare render edilen profiller (gerçek hareket; anahtar kare animatiği değil)


def profil(ad: str) -> dict:
    return dict(veri.kural("sahne_yonetmeni")["profiller"][ad])


def kare_plani(sure_sn: float, kare_sn: float, butce_sn: float = 30.0, derleme_sn: float = 0.0,
               fps: int = 24, en_cok: int | None = None, en_az: int = 2) -> dict:
    """Dönüş: {'kip': 'tam_hareket' | 'anahtar_kare', 'kareler': [kare no], 'tahmini_sn', 'efektif_fps'}."""
    toplam = max(1, int(round(sure_sn * fps)))
    sigar = max(0, int(math.floor((butce_sn - derleme_sn) / max(kare_sn, 1e-6))))
    if en_cok is not None:
        sigar = min(sigar, en_cok)
    if sigar >= toplam:
        kareler = list(range(1, toplam + 1))
        kip = "tam_hareket"
    else:
        n = max(en_az, sigar)
        kareler = sorted({1 + round(i * (toplam - 1) / (n - 1)) for i in range(n)})
        kip = "anahtar_kare"
    tahmini = round(derleme_sn + len(kareler) * kare_sn, 1)
    return {"kip": kip, "kareler": kareler, "tahmini_sn": tahmini, "butce_icinde": tahmini <= butce_sn,
            "efektif_fps": round(len(kareler) / sure_sn, 2), "toplam_kare": toplam}


def profil_plani(ad: str, sure_sn: float, kare_sn: float | None = None) -> dict:
    """Profil adına göre kare planı. 'onizleme': bütçeye sığan, profilin [en az, en çok] anahtar kare aralığında
    animatik. 'final': her kare (24 fps, tam hareket)."""
    p = profil(ad)
    fps = int(p.get("fps") or p.get("fps_cikis") or 24)
    if ad in TAM_HAREKET:
        n = max(1, int(round(sure_sn * fps)))
        return {"kip": "tam_hareket", "kareler": list(range(1, n + 1)), "toplam_kare": n, "efektif_fps": fps,
                "tahmini_sn": None, "butce_icinde": None}
    a, b = p["anahtar_kare"]
    return kare_plani(sure_sn, kare_sn or p["kare_sn_olcum"], p["hedef_toplam_sn"], p["derleme_sn"], fps, b, a)
