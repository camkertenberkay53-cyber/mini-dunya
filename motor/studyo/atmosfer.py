"""Faz-75 — format bazlı sinematik atmosfer ayarları (kurallar/atmosfer.yaml).

'ortak' bölümü ile format bölümü ('shorts' | 'uzun') derin birleştirilir; format yalnız farkı yazar. ATMOSFER=0 ortam
değişkeni bütün Faz-75 katmanını kapatır (kurgu Faz-74 davranışıyla sürer). Yalnız yerel dosya okur."""
from __future__ import annotations

import copy
import os

FORMATLAR = ("shorts", "uzun")


def _birlestir(a: dict, b: dict) -> dict:
    out = copy.deepcopy(a)
    for k, v in (b or {}).items():
        out[k] = _birlestir(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


def format_adi(plan_ya_da_format) -> str:
    """Plan sözlüğü ya da ad → 'uzun' | 'shorts' (bilinmeyen biçim Shorts sayılır: dikey kısa video)."""
    f = plan_ya_da_format.get("format") if isinstance(plan_ya_da_format, dict) else plan_ya_da_format
    return "uzun" if f == "uzun" else "shorts"


def kapali() -> bool:
    return os.environ.get("ATMOSFER", "").strip().lower() in ("0", "false", "hayir", "kapali")


def ayar(fmt) -> dict:
    """Formatın birleşik ayarı. Okunamazsa ya da ATMOSFER=0 ise {} (çağıran katman devre dışı kalır)."""
    if kapali():
        return {}
    try:
        from motor.uretim import veri
        k = veri.kural("atmosfer")
    except Exception:   # noqa: BLE001
        return {}
    return _birlestir(k.get("ortak") or {}, k.get(format_adi(fmt)) or {})


def bolum(fmt, ad: str) -> dict | None:
    """Bir bölüm ('lut' | 'overlay' | 'altyazi' | 'ambiyans' | 'ses' ...); kapalıysa None."""
    b = ayar(fmt).get(ad)
    if not isinstance(b, dict) or b.get("acik", True) is False:
        return None
    return b


def ass_rengi(hex_renk: str) -> str:
    """'#RRGGBB' → ASS satır içi renk '&HBBGGRR&' (ASS mavi-yeşil-kırmızı sırası)."""
    h = hex_renk.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"renk #RRGGBB olmalı: {hex_renk!r}")
    return f"&H{h[4:6]}{h[2:4]}{h[0:2]}&".upper().replace("&H", "&H", 1)
