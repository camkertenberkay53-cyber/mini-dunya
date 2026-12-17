"""Faz-134: bitmiş görüntünün tekrar ölçümü (ücretsiz, yerel). Belirli aralıklarla küçük gri kareler alınır, her kareye
fark-özeti (dHash, 64 bit) çıkarılır; birbirinden uzak (Shorts ≥6 sn, uzun ≥20 sn) iki an neredeyse aynı görünüyorsa
o kare "tekrar" sayılır. Uçak videosunda ABD doğu kıyısı kadrajı ~25 kez tekrarlanmıştı."""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

YAKIN_BIT = 6            # 64 bitten en çok 6'sı farklıysa "aynı görüntü"
# Kalibrasyon (kontrol-kareleri, 31 video): Shorts 0,00-0,16; Uçak uzun videosu 0,29 (kullanıcı şikâyeti), Osmanlı 0,12.
TEKRAR_EN_COK = {"shorts": 0.30, "uzun": 0.35}   # bundan fazlası kalite kapısında hata (video yayınlanmaz)
TEKRAR_UYARI = 0.22                              # bundan fazlası rapora uyarı


def kareler(video: Path, aralik: float) -> np.ndarray:
    """(n, 9, 8) gri kareler — dHash için 9x8."""
    cmd = ["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps=1/{aralik},scale=9:8:flags=area,format=gray",
           "-f", "rawvideo", "-"]
    ham = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(ham, np.uint8).reshape(-1, 8, 9)


def ozet(k: np.ndarray) -> np.ndarray:
    """(n,) uint64 dHash."""
    bit = (k[:, :, 1:] > k[:, :, :-1]).reshape(len(k), 64)
    return np.packbits(bit, axis=1).view(">u8").ravel()


def tekrar_orani(ozetler: np.ndarray, aralik: float, en_az_ayri_sn: float) -> float:
    n = len(ozetler)
    if n < 4:
        return 0.0
    ayri = max(1, int(round(en_az_ayri_sn / aralik)))
    tekrar = 0
    for i in range(ayri, n):
        onceki = ozetler[: i - ayri + 1]
        fark = np.unpackbits((onceki ^ ozetler[i]).view(np.uint8).reshape(-1, 8), axis=1).sum(axis=1)
        if (fark <= YAKIN_BIT).any():
            tekrar += 1
    return round(tekrar / n, 3)


def olc(video: Path, bicim: str) -> dict:
    aralik = 1.5 if bicim == "shorts" else 6.0
    oz = ozet(kareler(video, aralik))
    return {"kare": int(len(oz)), "tekrar_orani": tekrar_orani(oz, aralik, 6.0 if bicim == "shorts" else 20.0)}
