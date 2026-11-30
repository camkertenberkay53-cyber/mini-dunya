"""Faz-76A — yerel 3D varlık deposu (assets/3d_library/) kayıt sözleşmesi ve denetimi.

Kural: insan ve at Python ile geometrik olarak ÇİZİLMEZ. Yalnız harici, rig'li, lisansı kayıtlı modeller (CC0 / atıflı
CC-BY / kullanıcının kendi Mixamo indirmesi) ve PBR doku setleri (albedo + normal + roughness) kullanılır.
Mixamo dosyaları Adobe koşulları gereği depoya GİRMEZ: yalnız yerel/ altında (gitignore) durur, kaydı depoda olur.
Ağ çağrısı yapmaz; yalnız kayit.json ve (istenirse) dosya varlığı/özeti denetlenir."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from motor import ayar
from motor.uretim import veri

KOK = ayar.REPO / "assets" / "3d_library"
KATEGORILER = ("insan", "at", "silah_ekipman", "yapi", "yapi_ic", "mobilya", "kusatma_aleti", "sancak_kumas",
               "dogal", "dokular_pbr", "hdri", "animasyon")
LISANSLAR = ("CC0-1.0", "CC-BY-4.0", "MIXAMO")
KAYNAK_TURLERI = ("tarama", "fotogrametri", "modelleme", "prosedurel")
ISKELETLER = ("mixamo", "ubc", "quaternius", "rigify", "ozel")


def kayit_yolu(kok: Path | None = None) -> Path:
    return Path(kok or KOK) / "kayit.json"


def kayit_oku(kok: Path | None = None) -> dict:
    p = kayit_yolu(kok)
    return json.loads(p.read_text()) if p.exists() else {"surum": 1, "varliklar": []}


def varlik_denetle(v: dict, kok: Path | None = None, dosya_kontrol: bool = False) -> list[str]:
    aw = veri.kural("sahne_yonetmeni")["anti_warband"]["varlik"]
    i = v.get("id") or "?"
    h = []
    for a in ("id", "kategori", "dosya", "kaynak_url", "lisans", "kaynak_turu", "sha256"):
        if not v.get(a):
            h.append(f"{i}: eksik alan {a}")
    kat = v.get("kategori")
    if kat and kat not in KATEGORILER:
        h.append(f"{i}: bilinmeyen kategori {kat!r}")
    lis = v.get("lisans")
    if lis and lis not in LISANSLAR:
        h.append(f"{i}: izinsiz lisans {lis!r} (izinli: {', '.join(LISANSLAR)})")
    if lis == "CC-BY-4.0" and not all((v.get("atif") or {}).get(a) for a in ("yazar", "kaynak")):
        h.append(f"{i}: CC-BY için atıf (yazar, kaynak) zorunlu")
    dosya = str(v.get("dosya") or "")
    if lis == "MIXAMO" and (v.get("depoya_girer", True) or not dosya.startswith("yerel/")):
        h.append(f"{i}: Mixamo dosyası depoya girmez — dosya 'yerel/' altında ve depoya_girer: false olmalı")
    if kat and dosya and lis != "MIXAMO" and not dosya.startswith(f"{kat}/"):
        h.append(f"{i}: dosya kendi kategori klasöründe değil ({dosya})")
    if v.get("kaynak_turu") and v["kaynak_turu"] not in KAYNAK_TURLERI:
        h.append(f"{i}: bilinmeyen kaynak türü {v['kaynak_turu']!r}")
    if kat in ("insan", "at") and aw["prosedurel_insan_at_yasak"] and v.get("kaynak_turu") == "prosedurel":
        h.append(f"{i}: {kat} prosedürel (Python ile çizilmiş) olamaz — harici rig'li model kullan")
    if kat in aw["rig_zorunlu"] and v.get("iskelet") not in ISKELETLER:
        h.append(f"{i}: {kat} için rig (iskelet: {', '.join(ISKELETLER)}) zorunlu")
    if kat == "dokular_pbr":
        eksik = [m for m in aw["pbr_zorunlu_haritalar"] if m not in (v.get("haritalar") or {})]
        if eksik:
            h.append(f"{i}: PBR haritası eksik: {', '.join(eksik)}")
    if v.get("sha256") and not re.fullmatch(r"[0-9a-f]{64}", str(v["sha256"])):
        h.append(f"{i}: sha256 biçimi geçersiz")
    if dosya_kontrol and dosya and not h:
        p = Path(kok or KOK) / dosya
        if not p.is_file():
            h.append(f"{i}: dosya yok ({dosya})")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != v["sha256"]:
            h.append(f"{i}: sha256 tutmuyor")
    return h


def depo_denetle(kok: Path | None = None, dosya_kontrol: bool = False) -> list[str]:
    k = kayit_oku(kok)
    h, gorulen = [], set()
    for v in k.get("varliklar") or []:
        if v.get("id") in gorulen:
            h.append(f"{v.get('id')}: tekrar eden kimlik")
        gorulen.add(v.get("id"))
        h += varlik_denetle(v, kok, dosya_kontrol)
    return h


def set_hazir_mi(set_adi: str, kok: Path | None = None) -> dict:
    """Bir set için zorunlu kategorilerden hangileri depoda geçerli kayıtla var? {'hazir': bool, 'eksik': [...]}"""
    s = veri.kural("sahne_yonetmeni")["setler"][set_adi]
    gecerli = {v["kategori"] for v in kayit_oku(kok).get("varliklar") or [] if not varlik_denetle(v, kok)}
    eksik = [x for x in s["zorunlu_varlik_kategorileri"] if x not in gecerli]
    return {"hazir": not eksik, "eksik": eksik}
