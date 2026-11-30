"""Faz-76A/B — yerel 3D varlık deposu (assets/3d_library/).

Kullanıcı kararı (2026-11-30): lisans türü ayrımı (CC0 / CC-BY / Mixamo) ZORUNLU DEĞİL. Kategori klasörüne konan her
geçerli `.glb` / `.gltf` / `.fbx` model ve PBR doku seti doğrudan kabul edilir; `lisans` / `kaynak_url` yalnız bilgi
alanıdır. Korunan teknik kurallar:
  * insan ve at Python ile geometrik olarak ÇİZİLMEZ (kaynak_turu 'prosedurel' reddedilir); hareketli olmalı
    (iskelet/rig ya da en az bir animasyon);
  * PBR doku setinde albedo + normal + roughness (roughness ayrı dosya ya da 'arm' paketinin G kanalı);
  * test vekili ('test_proxy') yalnız test/önizleme denetiminde (test_modu=True) kabul edilir, final'de asla.
Klasörler `tara()` ile otomatik keşfedilir; kayit.json yalnız ek bilgi (kaynak, not) taşır. Ağ çağrısı yapmaz."""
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
KAYNAK_TURLERI = ("tarama", "fotogrametri", "modelleme", "prosedurel", "test_proxy", "bilinmiyor")
MODEL_UZANTILARI = (".glb", ".gltf", ".fbx", ".blend")
RESIM_UZANTILARI = (".jpg", ".jpeg", ".png", ".exr", ".tif", ".tiff", ".webp")
HAREKETLI_KATEGORILER = ("insan", "at")
# doku dosya adı → harita (Poly Haven, ambientCG ve yaygın adlandırmalar)
HARITA_DESEN = {
    "albedo": r"(albedo|diff(use)?|basecolor|base_color|color|col)(?![a-z])",
    "normal": r"(nor(_gl|_dx)?|normal(gl)?)(?![a-z])",
    "roughness": r"(rough(ness)?)(?![a-z])",
    "arm": r"(?<![a-z])(arm)(?![a-z])",
    "ao": r"(?<![a-z])(ao|ambientocclusion)(?![a-z])",
    "displacement": r"(disp(lacement)?|height)(?![a-z])",
}


def kayit_yolu(kok: Path | None = None) -> Path:
    return Path(kok or KOK) / "kayit.json"


def kayit_oku(kok: Path | None = None) -> dict:
    p = kayit_yolu(kok)
    return json.loads(p.read_text()) if p.exists() else {"surum": 1, "varliklar": []}


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def doku_haritalari(klasor: Path) -> dict:
    """Klasördeki resim dosyalarını haritalara eşler. 'arm' paketi varsa roughness ondan (G kanalı) sağlanır."""
    out = {}
    for p in sorted(Path(klasor).iterdir()):
        if p.suffix.lower() not in RESIM_UZANTILARI:
            continue
        ad = p.stem.lower()
        for h, d in HARITA_DESEN.items():
            if h not in out and re.search(d, ad):
                out[h] = p.name
                break
    if "roughness" not in out and "arm" in out:
        out["roughness"] = out["arm"] + "#G"
    return out


def model_ozeti(p: Path) -> dict:
    """glTF/GLB: iskelet/animasyon/malzeme bpy'siz okunur. FBX/Blend: içerik bpy ile yüklemede doğrulanır."""
    if p.suffix.lower() in (".glb", ".gltf"):
        from motor.sahne3d import gltf_bilgi
        o = gltf_bilgi.ozet(p)
        return {"iskelet": o["iskelet"], "kemik": o["kemik"], "animasyonlar": o["animasyonlar"],
                "haritalar": {k: v for k, v in o["haritalar"].items() if v}, "ozet_kaynagi": "gltf"}
    return {"iskelet": None, "animasyonlar": None, "ozet_kaynagi": "bpy_yuklemede"}


def tara(kok: Path | None = None) -> list[dict]:
    """Kategori klasörlerini tarar: modeller ve doku setleri (+ kayit.json'daki ek bilgiler aynı id ile birleşir)."""
    kok = Path(kok or KOK)
    ek = {v.get("id"): v for v in kayit_oku(kok).get("varliklar") or []}
    out = []
    for kat in KATEGORILER:
        d = kok / kat
        if not d.is_dir():
            continue
        if kat in ("dokular_pbr", "hdri"):
            for alt in sorted(x for x in d.iterdir() if x.is_dir()):
                v = {"id": f"{kat}-{alt.name}", "kategori": kat, "dosya": f"{kat}/{alt.name}",
                     "haritalar": doku_haritalari(alt), "kaynak_turu": "bilinmiyor"}
                out.append({**v, **{k: x for k, x in (ek.get(v["id"]) or {}).items() if k not in ("dosya",)}})
            if kat == "hdri":
                for p in sorted(d.glob("*")):
                    if p.suffix.lower() in (".exr", ".hdr"):
                        v = {"id": f"hdri-{p.stem}", "kategori": kat, "dosya": f"{kat}/{p.name}", "kaynak_turu": "bilinmiyor"}
                        out.append({**v, **(ek.get(v["id"]) or {})})
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file() and p.suffix.lower() in MODEL_UZANTILARI:
                v = {"id": f"{kat}-{p.stem}", "kategori": kat, "dosya": p.relative_to(kok).as_posix(),
                     "kaynak_turu": "bilinmiyor"}
                try:
                    v.update(model_ozeti(p))
                except Exception as e:   # noqa: BLE001
                    v["okuma_hatasi"] = f"{type(e).__name__}: {str(e)[:120]}"
                out.append({**v, **{k: x for k, x in (ek.get(v["id"]) or {}).items() if k not in ("dosya",)}})
    yerel = kok / "yerel"   # isteğe bağlı: depoya girmeyen yerel dosyalar (kategori kayıttan ya da alt klasörden)
    if yerel.is_dir():
        for p in sorted(yerel.rglob("*")):
            if p.is_file() and p.suffix.lower() in MODEL_UZANTILARI:
                kat = p.parent.name if p.parent.name in KATEGORILER else (ek.get(f"yerel-{p.stem}") or {}).get("kategori")
                if not kat:
                    continue
                v = {"id": f"yerel-{p.stem}", "kategori": kat, "dosya": p.relative_to(kok).as_posix(),
                     "kaynak_turu": "bilinmiyor"}
                try:
                    v.update(model_ozeti(p))
                except Exception as e:   # noqa: BLE001
                    v["okuma_hatasi"] = f"{type(e).__name__}: {str(e)[:120]}"
                out.append({**v, **{k: x for k, x in (ek.get(v["id"]) or {}).items() if k not in ("dosya",)}})
    return out


def varlik_denetle(v: dict, kok: Path | None = None, dosya_kontrol: bool = False, test_modu: bool = False) -> list[str]:
    """Teknik geçerlilik (lisans denetimi YOK). test_modu=True yalnız testler/önizleme içindir."""
    aw = veri.kural("sahne_yonetmeni")["anti_warband"]["varlik"]
    i = v.get("id") or "?"
    h = []
    for a in ("id", "kategori", "dosya"):
        if not v.get(a):
            h.append(f"{i}: eksik alan {a}")
    kat = v.get("kategori")
    if kat and kat not in KATEGORILER:
        h.append(f"{i}: bilinmeyen kategori {kat!r}")
    if v.get("okuma_hatasi"):
        h.append(f"{i}: dosya okunamadı ({v['okuma_hatasi']})")
    kt = v.get("kaynak_turu") or "bilinmiyor"
    if kt not in KAYNAK_TURLERI:
        h.append(f"{i}: bilinmeyen kaynak türü {kt!r}")
    if kat in HAREKETLI_KATEGORILER and aw["prosedurel_insan_at_yasak"] and kt == "prosedurel":
        h.append(f"{i}: {kat} prosedürel (Python ile çizilmiş) olamaz — harici rig'li model kullan")
    if kt == "test_proxy" and not test_modu:
        h.append(f"{i}: test vekili (proxy) üretimde/final render'da kullanılamaz")
    if kat in HAREKETLI_KATEGORILER and v.get("iskelet") is False and not v.get("animasyonlar"):
        h.append(f"{i}: {kat} hareketsiz (iskelet/rig ya da animasyon yok)")
    if kat == "dokular_pbr":
        eksik = [m for m in aw["pbr_zorunlu_haritalar"] if m not in (v.get("haritalar") or {})]
        if eksik:
            h.append(f"{i}: PBR haritası eksik: {', '.join(eksik)}")
    if v.get("sha256") and not re.fullmatch(r"[0-9a-f]{64}", str(v["sha256"])):
        h.append(f"{i}: sha256 biçimi geçersiz")
    if dosya_kontrol and v.get("dosya"):
        p = Path(kok or KOK) / v["dosya"]
        if not p.exists():
            h.append(f"{i}: dosya yok ({v['dosya']})")
        elif v.get("sha256") and p.is_file() and sha(p) != v["sha256"]:
            h.append(f"{i}: sha256 tutmuyor")
    return h


def depo_denetle(kok: Path | None = None, dosya_kontrol: bool = False, test_modu: bool = False) -> list[str]:
    h, gorulen = [], set()
    for v in tara(kok):
        if v.get("id") in gorulen:
            h.append(f"{v.get('id')}: tekrar eden kimlik")
        gorulen.add(v.get("id"))
        h += varlik_denetle(v, kok, dosya_kontrol, test_modu)
    return h


def gecerli_varliklar(kategori: str, kok: Path | None = None, test_modu: bool = False) -> list[dict]:
    return [v for v in tara(kok) if v.get("kategori") == kategori and not varlik_denetle(v, kok, test_modu=test_modu)]


def set_hazir_mi(set_adi: str, kok: Path | None = None, test_modu: bool = False) -> dict:
    """Set için zorunlu kategorilerden hangileri depoda geçerli varlıkla var? {'hazir': bool, 'eksik': [...]}"""
    s = veri.kural("sahne_yonetmeni")["setler"][set_adi]
    gecerli = {v["kategori"] for v in tara(kok) if not varlik_denetle(v, kok, test_modu=test_modu)}
    eksik = [x for x in s["zorunlu_varlik_kategorileri"] if x not in gecerli]
    return {"hazir": not eksik, "eksik": eksik}


def kayit_ekle(v: dict, kok: Path | None = None, test_modu: bool = False) -> list[str]:
    """Ek bilgiyi kayit.json'a yazar (aynı id güncellenir). Teknik denetimden geçmezse yazılmaz."""
    h = varlik_denetle(v, kok, dosya_kontrol=True, test_modu=test_modu)
    if h:
        return h
    k = kayit_oku(kok)
    vs = [x for x in k.get("varliklar") or [] if x.get("id") != v["id"]] + [v]
    k["varliklar"] = sorted(vs, key=lambda x: x["id"])
    p = kayit_yolu(kok)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(k, ensure_ascii=False, indent=1) + "\n")
    return []
