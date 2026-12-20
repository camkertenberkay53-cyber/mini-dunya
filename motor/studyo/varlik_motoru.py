"""Faz-72 — varlık motoru giriş noktası: ayarlar, açık/kapalı, katalog + seçici. Kurgu yalnız buradan bağlanır.

Her çağrı güvenlidir: katalog taranamazsa ya da ayar okunamazsa None döner ve kurgu Faz-71 davranışıyla sürer.
VARLIK_MOTORU=0 ortam değişkeni ya da kurgu.yaml 'varlik_motoru.acik: false' bütün motoru kapatır."""
from __future__ import annotations

import os


def ayarlar() -> dict:
    try:
        from motor.uretim import veri
        a = dict(veri.kural("kurgu").get("varlik_motoru") or {})
    except Exception:   # noqa: BLE001
        a = {}
    if os.environ.get("VARLIK_MOTORU", "").strip().lower() in ("0", "false", "hayir", "kapali"):
        a["acik"] = False
    return a


def bolum(ad: str) -> dict | None:
    """'ses' | 'overlay' | 'lut' bölüm ayarı; motor ya da bölüm kapalıysa None."""
    a = ayarlar()
    if not a.get("acik", False):
        return None
    b = dict(a.get(ad) or {})
    return b if b.get("acik", True) else None


def secici(uretim: str):
    """Katalog güncellenir ve bu üretim için belirlenimci seçici döner; hata → None (yerleşik sistem)."""
    if not ayarlar().get("acik", False):
        return None
    try:
        from motor.studyo import varlik_katalogu as vk
        return vk.Secici(vk.guncelle(), uretim)
    except Exception as e:   # noqa: BLE001
        print(f"[varlik_motoru] katalog kullanılamadı ({type(e).__name__}: {str(e)[:120]}) — yerleşik sistem", flush=True)
        return None
