"""Faz-76A — hızlı önizleme bütçe planı. Ölçülen kare süresiyle 5–6 sn'lik test sahnesinin ≤ 30 sn'de nasıl
önizleneceğini hesaplar: kare süresi yetiyorsa tam hareket (her kare), yetmiyorsa eşit aralıklı anahtar kareler
(animatik). Render çağırmaz; yalnız plan üretir."""
from __future__ import annotations

import math

from motor.uretim import veri


def profil(ad: str) -> dict:
    return dict(veri.kural("sahne_yonetmeni")["profiller"][ad])


def kare_plani(sure_sn: float, kare_sn: float, butce_sn: float = 30.0, derleme_sn: float = 0.0,
               fps: int = 24) -> dict:
    """Dönüş: {'kip': 'tam_hareket' | 'anahtar_kare', 'kareler': [kare no], 'tahmini_sn', 'efektif_fps'}."""
    toplam = max(1, int(round(sure_sn * fps)))
    sigar = max(0, int(math.floor((butce_sn - derleme_sn) / max(kare_sn, 1e-6))))
    if sigar >= toplam:
        kareler = list(range(1, toplam + 1))
        kip = "tam_hareket"
    else:
        n = max(2, sigar)
        kareler = sorted({1 + round(i * (toplam - 1) / (n - 1)) for i in range(n)})
        kip = "anahtar_kare"
    return {"kip": kip, "kareler": kareler, "tahmini_sn": round(derleme_sn + len(kareler) * kare_sn, 1),
            "efektif_fps": round(len(kareler) / sure_sn, 2), "toplam_kare": toplam}
