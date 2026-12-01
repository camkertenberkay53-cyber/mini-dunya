"""Faz-76C — Coğrafya, iklim ve dönem çeşitlilik motoru (saf Python; bpy'siz, belirlenimci).

Beş atmosfer/coğrafya profili (sahne_yonetmeni.yaml → cesitlilik.profiller):
  bozkir_safak (altın tozlu pus) · kusatma_firtina (ıslak çamur, koyu bulut, yağmur) · kis_seferi (karlı zemin, soğuk
  mavi sis, kar) · col_seferi (kızıl ışık, kumtaşı) · gece_baskini (ay ışığı + meşaleler).
profil_sec(tohum, ipucu, gecmis): senaryo metninde iklim/yer ipucu varsa ona uyar; yoksa tohumla seçer ve son kullanılan
profilleri (gecmis) tekrar etmez → ardışık videolar aynı görünmez.
sahne_varyasyonu(profil, tohum): profil aralıklarını tohumla somut değerlere indirger (güneş yüksekliği/sapması/enerjisi,
sis yoğunluğu, rüzgâr yönü). Blender tarafı (blender_sahne.py) bunları ışık/sis/doku/parçacığa ve Object Info → Random
gölgelendirici düğümleriyle at tüyü (yağız/kır/doru/al), pelerin/sancak tonu ve zırh yıpranmasına uygular."""
from __future__ import annotations

import hashlib
import random
import re

from motor.sahne3d import kurallar

PROFILLER = ("bozkir_safak", "kusatma_firtina", "kis_seferi", "col_seferi", "gece_baskini")


def ayar() -> dict:
    return kurallar.ayar()["cesitlilik"]


def _rnd(tohum, *ek) -> random.Random:
    h = hashlib.sha256("|".join(str(x) for x in (tohum, *ek)).encode()).hexdigest()
    return random.Random(int(h[:16], 16))


def ipucu_profili(metin: str) -> str | None:
    """Metindeki iklim/yer/zaman ipucuyla en çok eşleşen profil (eşleşme yoksa None). Gece ve kış ipuçları önceliklidir
    (ışığı/zemini en çok değiştirenler)."""
    m = (metin or "").lower()
    if not m:
        return None
    sayi = {}
    for ad, p in ayar()["profiller"].items():
        n = sum(1 for k in p.get("ipucu", []) if re.search(rf"(?<!\w){re.escape(k.lower())}", m))
        if n:
            sayi[ad] = n
    if not sayi:
        return None
    oncelik = {"gece_baskini": 3, "kis_seferi": 2, "col_seferi": 1, "kusatma_firtina": 1, "bozkir_safak": 0}
    return max(sayi, key=lambda a: (sayi[a], oncelik.get(a, 0), a))


def profil_sec(tohum: int, ipucu: str = "", gecmis: list[str] | tuple = ()) -> str:
    """Belirlenimci profil seçimi. Önce ipucu; yoksa son len(PROFILLER)-1 kullanımın dışından tohumla seçim."""
    p = ipucu_profili(ipucu)
    if p:
        return p
    son = list(gecmis)[-(len(PROFILLER) - 1):]
    aday = [x for x in PROFILLER if x not in son] or list(PROFILLER)
    return _rnd(tohum, "profil").choice(aday)


def _ornek(r: random.Random, a):
    return round(r.uniform(a[0], a[1]), 4) if isinstance(a, (list, tuple)) and len(a) == 2 else a


def sahne_varyasyonu(profil: str, tohum: int) -> dict:
    """Profilin somut, tohumla örneklenmiş değerleri (Blender'a giden tarif['cesitlilik'])."""
    k = ayar()
    if profil not in k["profiller"]:
        raise ValueError(f"profil '{profil}' tanımsız (geçerli: {', '.join(k['profiller'])})")
    p = k["profiller"][profil]
    r = _rnd(tohum, profil)
    an = p["anahtar"]
    out = {"profil": profil, "aciklama": p["aciklama"], "tohum": tohum,
           "anahtar": {"tur": an["tur"], "yukseklik_derece": _ornek(r, an["yukseklik_derece"]),
                       "sapma_derece": _ornek(r, an["sapma_derece"]), "enerji": _ornek(r, an["enerji"]),
                       "renk": list(an["renk"])},
           "gok": dict(p["gok"]),
           "sis": {"yogunluk": _ornek(r, p["sis"]["yogunluk"]), "renk": list(p["sis"]["renk"]),
                   "anizotropi": p["sis"]["anizotropi"]},
           "pozlama_ev": p["pozlama_ev"], "anahtar_isik_orani": p.get("anahtar_isik_orani", 0.38), "doku": {a: list(b) for a, b in p["doku"].items()},
           "zemin_donusum": p.get("zemin_donusum"), "tas_renk": list(p.get("tas_renk", [1, 1, 1])),
           "parcacik": dict(p["parcacik"]), "ruzgar_carpan": p.get("ruzgar_carpan", 1.0),
           "ruzgar_sapma_derece": round(r.uniform(-25, 25), 1),
           "sancak_paleti": [list(c) for c in p["sancak_paleti"]],
           "mesale": dict(p["mesale"]) if p.get("mesale") else None,
           "at_tuy_renkleri": {a: list(b) for a, b in k["at_tuy_renkleri"].items()},
           "zirh_yipranma": list(k["zirh_yipranma"]), "kumas_ton_kaymasi": k["kumas_ton_kaymasi"],
           "kumas_parlaklik": list(k["kumas_parlaklik"])}
    return out


def denetle(v: dict) -> list[str]:
    """Varyasyon Anti-Warband sınırları içinde mi (sis aralığı, pozlama, alçak ters ışık)?"""
    aw = kurallar.ayar()["anti_warband"]
    h = []
    y0, y1 = aw["hacimsel_atmosfer"]["yogunluk"]
    if not (y0 <= v["sis"]["yogunluk"] <= y1):
        h.append(f"{v['profil']}: sis yoğunluğu {v['sis']['yogunluk']} aralık dışı {y0}-{y1}")
    e0, e1 = aw["renk_yonetimi"]["pozlama_ev"]
    if not (e0 <= v["pozlama_ev"] <= e1):
        h.append(f"{v['profil']}: pozlama {v['pozlama_ev']} aralık dışı")
    if not (0 < v["anahtar"]["yukseklik_derece"] <= 35):
        h.append(f"{v['profil']}: anahtar ışık yüksekliği {v['anahtar']['yukseklik_derece']}° (alçak ters ışık değil)")
    if abs(v["anahtar"]["sapma_derece"]) > 10:
        h.append(f"{v['profil']}: güneş sapması {v['anahtar']['sapma_derece']}° (ters ışık açısını bozar)")
    if len(v["at_tuy_renkleri"]) < 4 or len(v["sancak_paleti"]) < 3:
        h.append(f"{v['profil']}: renk paleti yetersiz")
    return h
