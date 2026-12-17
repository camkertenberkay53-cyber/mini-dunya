"""Faz-139: GÖRSEL KİMLİK ÜRETECİ — her video, eksenlerin bir birleşimini alır:

  palet  — harita paleti (Tarih: 5 sabit tema + tohumdan üretilen sınırsız palet; Bilgi Topu: görünüm stili)
  yazi   — yazı tipi kiti (Tarih: klasik / belgesel / garamond; Bilgi Topu: klasik / modern / manset)
  gecis  — sahne geçişi (çapraz, yönlü silme, mürekkep lekesi, itme, yakınlaşarak)
  kamera — kare düzeyinde kamera dili (sabit, yavaş itiş, süzülme, nefes)
  doku   — çerçeve dokusu (temiz, film greni, kâğıt, güçlü vinyet, ışık sızıntısı)

Seçim kimlikten türeyen tohumla yapılır (aynı görev aynı sonucu verir). Kural: (yazi, gecis, kamera, doku, palet
ailesi) birleşimi son 10 videoda kullanılmamış olmalı VE bir önceki videodan en az 3 eksende farklı olmalı.
Hepsi yerel çizim — ek maliyet yok.
"""
from __future__ import annotations

import json
import os
import random
import zlib
from pathlib import Path

EKSENLER = {
    "tarih": {"palet": ["parsomen", "gece", "bozkir", "murekkep", "zumrut", "uret", "uret", "uret"],
              "yazi": ["klasik", "belgesel", "garamond"],
              "gecis": ["capraz", "sil", "murekkep", "yakinlas", "kayma"],
              "kamera": ["sabit", "itis", "suzulme", "nefes"],
              "doku": ["temiz", "gren", "kagit", "vinyet", "isik"]},
    "dunya": {"palet": ["canli", "gece", "altin", "sepya", "buz"],
              "yazi": ["klasik", "modern", "manset"],
              "gecis": ["capraz", "sil", "murekkep", "yakinlas", "kayma"],
              "kamera": ["sabit", "itis", "suzulme", "nefes"],
              "doku": ["temiz", "gren", "vinyet", "isik"]},
}
SON = 10
EN_AZ_FARK = 3


def _aile(palet: str) -> str:
    return palet.split(":")[0]


def _anahtar(b: dict) -> tuple:
    return (b["yazi"], b["gecis"], b["kamera"], b["doku"], _aile(b["palet"]))


def gecmis(durum_yolu: Path | None = None) -> list[dict]:
    yol = Path(durum_yolu or os.environ.get("YAYIN_DURUM") or "yayin/durum.json")
    try:
        d = json.loads(yol.read_text()) if yol.exists() else {}
    except (OSError, ValueError):
        return []
    sirali = sorted((v for v in d.values() if isinstance(v, dict) and v.get("gorsel_birlesim")),
                    key=lambda v: str(v.get("guncelleme")))
    return [v["gorsel_birlesim"] for v in sirali][-SON:]


def sec(aile: str, kimlik: str, onceki: list[dict] | None = None) -> dict:
    eks = EKSENLER["dunya" if aile == "dunya" else "tarih"]
    onceki = onceki or []
    kullanilan = {_anahtar(b) for b in onceki if all(k in b for k in ("yazi", "gecis", "kamera", "doku", "palet"))}
    son = onceki[-1] if onceki else None
    r = random.Random(zlib.crc32(kimlik.encode()))
    adaylar = []
    for _ in range(400):
        b = {k: r.choice(v) for k, v in eks.items()}
        if b["palet"] == "uret":
            b["palet"] = f"uret:{r.randrange(1, 10 ** 6)}"
        adaylar.append(b)
    def fark(b):
        if not son:
            return 5
        return sum(1 for k in ("yazi", "gecis", "kamera", "doku") if b[k] != son.get(k)) + \
            (_aile(b["palet"]) != _aile(str(son.get("palet", ""))) or b["palet"].startswith("uret"))
    secim = next((b for b in adaylar if _anahtar(b) not in kullanilan and fark(b) >= EN_AZ_FARK),
                 next((b for b in adaylar if _anahtar(b) not in kullanilan), adaylar[0]))
    secim["yon"] = r.randrange(4)
    # Faz-141: Tarih Sahnesi kâşif masası (anahtar açık + dekor varsa; uygula'da yönelime göre dekor seçilir)
    secim["cerceve"] = "masa" if (aile != "dunya" and os.environ.get("MASA_CERCEVE", "0") == "1"
                                  and r.random() < 0.6) else "tam"
    secim["dekor_tohum"] = r.randrange(10 ** 6)
    secim["gecis_sn"] = round(r.uniform(0.35, 0.6), 2) if secim["gecis"] != "capraz" else 0.35
    return secim


def dekorlar(dikey: bool) -> list[str]:
    d = Path(os.environ.get("MASA_DEKOR_DIR") or "/tmp/motor_onbellek/masa")
    return sorted(str(p) for p in d.glob(f"masa_{'9x16' if dikey else '16x9'}_*.jpg")) if d.exists() else []


def uygula(b: dict, aile: str, dikey: bool = True) -> None:
    from motor.anlatim import cizim as z
    from motor.anlatim import video
    z.yazi_kiti_uygula(b["yazi"])
    if aile != "dunya":
        z.tema_uygula(b["palet"])
    dil = {k: b[k] for k in ("gecis", "kamera", "doku", "yon", "gecis_sn")}
    if b.get("cerceve") == "masa":
        liste = dekorlar(dikey)
        if liste:
            dil.update(cerceve="masa", dekor=liste[int(b.get("dekor_tohum", 0)) % len(liste)])
            b["dekor"] = Path(dil["dekor"]).name
        else:
            b["cerceve"] = "tam"   # bu yönelimde dekor yok
    video.ayarla(dil)


def sifirla() -> None:
    from motor.anlatim import cizim as z
    from motor.anlatim import video
    z.yazi_kiti_uygula("klasik")
    z.tema_uygula("parsomen")
    video.ayarla(None)


def jetonlar(b: dict) -> list[str]:
    return [f"palet:{_aile(b['palet'])}", f"yazi:{b['yazi']}", f"gecis:{b['gecis']}", f"kameradili:{b['kamera']}",
            f"doku:{b['doku']}", f"cerceve:{b.get('cerceve', 'tam')}"] + ([f"dekor:{b['dekor']}"] if b.get("dekor") else [])
