"""Faz-75 — final ses çıkış standardı: true peak (dBTP) ölçümü, kontrollü tepe sınırlayıcı ve AAC sonrası doğrulama.

* true_peak: 4× aşırı örnekleme (ITU-R BS.1770 yaklaşımı) ile örnekler ARASI tepe.
* tp_sinirla: ileri bakışlı (look-ahead) tepe sınırlayıcı; kazanç zarfı min-süzgeç + kutu ortalamasıyla kurulur (her
  noktada gereken kazancın altında kalır → tavan aşılmaz, ani kazanç sıçraması yok). Gerekli kısma en_cok_gr_db'yi
  aşarsa karışım önce SABİT kazançla indirilir: limiter sesi ezmez (aşırı gain reduction yok); loudness kaybı raporlanır.
* nihai_dogrula: final MP4'te (AAC kodlamasından SONRA) FFmpeg ebur128 true peak + entegre loudness; tavan aşılırsa
  yalnız ses akışı küçük bir sabit kazançla yeniden kodlanır (görüntü kopyalanır), sonra yeniden ölçülür."""
from __future__ import annotations

import math
import re
import subprocess
from pathlib import Path

import numpy as np


def _db(x: float) -> float:
    return 20 * math.log10(max(float(x), 1e-12))


def _tepe_os(x: np.ndarray, kat: int = 4) -> np.ndarray:
    """Kanal başına 4× aşırı örneklenmiş mutlak değer (örnek uzunluğunda, her örneğin çevresindeki en büyük)."""
    from scipy.signal import resample_poly
    a = np.asarray(x, np.float64)
    if a.ndim == 1:
        a = a[:, None]
    os_ = np.abs(resample_poly(a, kat, 1, axis=0))
    n = a.shape[0]
    os_ = os_[: n * kat].reshape(n, kat, -1).max(axis=1)
    return np.maximum(os_.max(axis=1), np.abs(a).max(axis=1))


def true_peak(x: np.ndarray) -> float:
    """dBTP (4× aşırı örnekleme)."""
    if len(x) == 0:
        return -120.0
    return _db(float(_tepe_os(x).max()))


def tp_sinirla(x: np.ndarray, sr: int, tavan_dbtp: float = -1.5, en_cok_gr_db: float = 3.0, atak_ms: float = 1.5,
               birakma_ms: float = 60.0) -> tuple[np.ndarray, dict]:
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    y = np.asarray(x, np.float32).copy()
    tp0 = true_peak(y)
    rap = {"tavan_dbtp": tavan_dbtp, "once_dbtp": round(tp0, 2), "statik_kazanc_db": 0.0, "en_cok_gr_db": 0.0,
           "sinirlanan_oran": 0.0}
    if tp0 <= tavan_dbtp:
        rap["sonra_dbtp"] = rap["once_dbtp"]
        return y, rap
    tavan = 10 ** (tavan_dbtp / 20)
    tepe = _tepe_os(y)
    gerek = np.minimum(1.0, tavan / np.maximum(tepe, 1e-12))
    en_cok = -_db(float(gerek.min()))
    if en_cok > en_cok_gr_db:   # limiter'ı ezmeye zorlamak yerine bütün karışım sabit kazançla iner
        st = -(en_cok - en_cok_gr_db)
        y *= 10 ** (st / 20)
        gerek = np.minimum(1.0, gerek / 10 ** (st / 20))
        rap["statik_kazanc_db"] = round(st, 2)
    # kazanç zarfı: min-süzgeç (2k+1) + aynı genişlikte kutu ortalaması → her örnekte g ≤ gerek (tavan aşılmaz).
    # Kısa pencere (atak) tepeyi yakalar; uzun pencere (bırakma) kazancın yavaş geri dönmesini sağlar (pompalama yok).
    w = max(1, int(sr * atak_ms / 1000))
    r = max(w, int(sr * birakma_ms / 2000))
    g_atak = uniform_filter1d(minimum_filter1d(gerek, 2 * w + 1, mode="nearest"), 2 * w + 1, mode="nearest")
    g_birak = uniform_filter1d(minimum_filter1d(gerek, 2 * r + 1, mode="nearest"), 2 * r + 1, mode="nearest")
    g = np.minimum(g_atak, g_birak)
    y = (y.T * g.astype(np.float32)).T if y.ndim == 2 else y * g.astype(np.float32)
    tp1 = true_peak(y)
    if tp1 > tavan_dbtp:   # sınırlayıcı kenarında kalan örnekler arası artık: çok küçük son sabit düzeltme
        y *= 10 ** ((tavan_dbtp - tp1 - 0.02) / 20)
        rap["statik_kazanc_db"] = round(rap["statik_kazanc_db"] + (tavan_dbtp - tp1 - 0.02), 2)
        tp1 = true_peak(y)
    rap.update(sonra_dbtp=round(tp1, 2), en_cok_gr_db=round(-_db(float(g.min())), 2),
               sinirlanan_oran=round(float(np.mean(g < 0.999)), 5))
    return y, rap


def ffmpeg_olc(yol: Path) -> dict:
    """FFmpeg ebur128 (peak=true): {'tp_dbtp', 'lufs'} — gerçek kodlanmış dosya üzerinde."""
    p = subprocess.run(["ffmpeg", "-nostats", "-hide_banner", "-i", str(yol), "-map", "0:a:0", "-filter_complex",
                        "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, timeout=600)
    o = p.stderr
    ozet = o[o.rfind("Summary:"):] if "Summary:" in o else o
    tp = re.search(r"True peak:\s*Peak:\s*(-?[\d.]+|-inf)", ozet, re.S)
    i_ = re.search(r"Integrated loudness:\s*I:\s*(-?[\d.]+)", ozet, re.S)
    if not tp:
        raise ValueError("true peak ölçülemedi: " + o.strip()[-200:])
    return {"tp_dbtp": -120.0 if tp.group(1) == "-inf" else float(tp.group(1)),
            "lufs": float(i_.group(1)) if i_ else None}


def nihai_dogrula(video: Path, tavan_dbtp: float = -1.0, bitrate: str = "160k") -> dict:
    """Final MP4: AAC sonrası true peak tavanı. Aşılırsa ses akışı sabit kazançla yeniden kodlanır (görüntü kopya)."""
    video = Path(video)
    o = ffmpeg_olc(video)
    rap = {"tavan_dbtp": tavan_dbtp, "once": o, "duzeltme_db": 0.0}
    deneme = 0
    while o["tp_dbtp"] > tavan_dbtp and deneme < 3:
        deneme += 1
        d = round(tavan_dbtp - o["tp_dbtp"] - 0.15 * deneme, 2)
        gecici = video.with_suffix(".tp.mp4")
        p = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(video), "-map", "0:v:0", "-map", "0:a:0",
                            "-c:v", "copy", "-af", f"volume={d}dB", "-c:a", "aac", "-b:a", bitrate, "-ar", "48000",
                            "-ac", "2", "-movflags", "+faststart", str(gecici)], capture_output=True, text=True)
        if p.returncode != 0:
            gecici.unlink(missing_ok=True)
            rap["hata"] = p.stderr.strip()[-200:]
            break
        gecici.replace(video)
        rap["duzeltme_db"] = round(rap["duzeltme_db"] + d, 2)
        o = ffmpeg_olc(video)
    rap["sonra"] = o
    rap["gecti"] = o["tp_dbtp"] <= tavan_dbtp
    return rap
