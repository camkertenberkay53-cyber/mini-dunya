"""Faz-76A/B/E — yerel 3D varlık deposu (assets/3d_library/).

Lisans denetimi YOK (kullanıcı kararı): kategori klasörüne konan her geçerli `.glb` / `.gltf` / `.fbx` / `.blend` model
ve PBR doku seti otomatik tanınır (`tara`), dışarıdan elle eklenen dosyalar dahil. Faz-76E kategori düzeni:
  karakterler · hayvanlar · mimari · deniz_gemi · silah_kusatma · doga · dokular_pbr · hdri · animasyon
Her varlığın bir ROLÜ vardır (klasör + dosya adından: insan, at, hayvan, sur, kule, kapi, saray, otag, yapi, gemi,
top, mancinik, kilic, kalkan, mizrak, sancak, migfer, silah, agac, cali, cimen, kaya, bitki). Kayıtta 'rol' alanı
elle de verilebilir. Teknik kurallar:
  * insan ve at Python ile çizilmez ('prosedurel' red); hareketli olmalı (rig, animasyon ya da at için 'oto_rig');
  * 'stilize' (low-poly) işaretli varlıklar önizlemede kullanılabilir, FINAL'de reddedilir;
  * PBR doku setinde albedo + normal + roughness (roughness ayrı dosya ya da 'arm' G kanalı);
  * test vekili ('test_proxy') yalnız test_modu'nda.
Kayıtta olup diskte olmayan (henüz indirilmemiş) varlıklar etkin listeye girmez, 'eksik_dosyalar'da raporlanır."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from motor import ayar
from motor.uretim import veri

KOK = ayar.REPO / "assets" / "3d_library"
KATEGORILER = ("karakterler", "hayvanlar", "mimari", "deniz_gemi", "silah_kusatma", "doga", "dokular_pbr", "hdri",
               "animasyon")
ESKI_KATEGORI = {"insan": "karakterler", "at": "hayvanlar", "yapi": "mimari", "yapi_ic": "mimari", "mobilya": "mimari",
                 "silah_ekipman": "silah_kusatma", "kusatma_aleti": "silah_kusatma", "sancak_kumas": "silah_kusatma",
                 "dogal": "doga"}
ROL_DESEN = {   # kategori → [(rol, ad deseni)] — ilk eşleşen; hiçbiri değilse son öğe varsayılan
    "karakterler": [("insan", r".")],
    "hayvanlar": [("at", r"(?<![a-z])(at|horse|beygir|stallion|mare|steed|kisrak|ayg[ıi]r)(?![a-z])|horse|_at$|^at_"),
                  ("hayvan", r".")],
    "mimari": [("saray", r"saray|palace|hall|sponza|taht|throne|divan|harem"), ("sur", r"(?<![a-z])sur(?![a-z])|wall|sur_"),
               ("kule", r"kule|tower|burc|keep"), ("kapi", r"kapi|gate|door"),
               ("otag", r"otag|cadir|tent|yurt|teepee"), ("yapi", r".")],
    "deniz_gemi": [("gemi", r".")],
    "silah_kusatma": [("top", r"(?<![a-z])top(?![a-z])|cannon|kolomborna|balyemez"),
                      ("mancinik", r"mancinik|catapult|trebuchet|ballista"), ("kalkan", r"kalkan|shield"),
                      ("mizrak", r"mizrak|spear|pike|lance|halberd"), ("kilic", r"kilic|sword|sabre|saber|scimitar|pala"),
                      ("sancak", r"sancak|flag|banner|bayrak"), ("migfer", r"migfer|helmet|helm"), ("silah", r".")],
    "doga": [("agac", r"agac|tree|oak|pine|fir|palm|cypress|birch|willow"), ("cali", r"cali|bush|shrub|fern|hedge"),
             ("cimen", r"cimen|grass|tuft|cayir|ot_"), ("kaya", r"kaya|rock|boulder|stone|cliff"), ("bitki", r".")],
}
HAREKETLI_ROLLER = ("insan", "at")
KAYNAK_TURLERI = ("tarama", "fotogrametri", "modelleme", "prosedurel", "test_proxy", "bilinmiyor", "uretim_yedek")
MODEL_UZANTILARI = (".glb", ".gltf", ".fbx", ".blend")
RESIM_UZANTILARI = (".jpg", ".jpeg", ".png", ".exr", ".tif", ".tiff", ".webp")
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


def rol_bul(kategori: str, ad: str) -> str:
    """Klasör + dosya adından rol (ör. mimari/castle_wall → sur; hayvanlar/Horse → at)."""
    a = (ad or "").lower()
    for rol, desen in ROL_DESEN.get(kategori, []):
        if re.search(desen, a):
            return rol
    return kategori


def eski_yapidan_tasi(kok: Path | None = None) -> list[str]:
    """Faz-76E: eski kategori klasörlerini (insan/at/yapi/silah_ekipman/dogal/…) yeni düzene taşır, kayıttaki
    kimlik/kategori/dosya alanlarını günceller. Taşınan dosya listesini döndürür (tekrar çağrı güvenli)."""
    import shutil
    kok = Path(kok or KOK)
    tasinan, yol_esle = [], {}
    for eski, yeni in ESKI_KATEGORI.items():
        d = kok / eski
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file():
                hedef = kok / yeni / p.relative_to(d)
                hedef.parent.mkdir(parents=True, exist_ok=True)
                if not hedef.exists():
                    shutil.move(str(p), str(hedef))
                    tasinan.append(f"{eski}/{p.relative_to(d).as_posix()} → {yeni}/")
                yol_esle[p.relative_to(kok).as_posix()] = hedef.relative_to(kok).as_posix()
        shutil.rmtree(d, ignore_errors=True)
    if yol_esle:
        k = kayit_oku(kok)
        for v in k.get("varliklar", []):
            if v.get("dosya") in yol_esle:
                v["dosya"] = yol_esle[v["dosya"]]
                eski_k = v.get("kategori")
                v["kategori"] = ESKI_KATEGORI.get(eski_k, eski_k)
                v["id"] = f"{v['kategori']}-{Path(v['dosya']).stem}"
        k["varliklar"] = sorted(k.get("varliklar", []), key=lambda x: x["id"])
        kayit_yolu(kok).write_text(json.dumps(k, ensure_ascii=False, indent=1) + "\n")
    return tasinan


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
    for v in out:
        v.setdefault("rol", rol_bul(v["kategori"], Path(v["dosya"]).stem) if v["kategori"] not in
                     ("dokular_pbr", "hdri", "animasyon") else v["kategori"])
    yerel = kok / "yerel"   # isteğe bağlı: depoya girmeyen yerel dosyalar (kategori kayıttan ya da alt klasörden)
    if yerel.is_dir():
        for p in sorted(yerel.rglob("*")):
            if p.is_file() and p.suffix.lower() in MODEL_UZANTILARI:
                kat = p.parent.name if p.parent.name in KATEGORILER else (ek.get(f"yerel-{p.stem}") or {}).get("kategori")
                if not kat:
                    continue
                v = {"id": f"yerel-{p.stem}", "kategori": kat, "dosya": p.relative_to(kok).as_posix(),
                     "kaynak_turu": "bilinmiyor", "rol": rol_bul(kat, p.stem)}
                try:
                    v.update(model_ozeti(p))
                except Exception as e:   # noqa: BLE001
                    v["okuma_hatasi"] = f"{type(e).__name__}: {str(e)[:120]}"
                out.append({**v, **{k: x for k, x in (ek.get(v["id"]) or {}).items() if k not in ("dosya",)}})
    return out


def varlik_denetle(v: dict, kok: Path | None = None, dosya_kontrol: bool = False, test_modu: bool = False,
                   final: bool = False) -> list[str]:
    """Teknik geçerlilik (lisans denetimi YOK). test_modu=True yalnız testler içindir; final=True stilizeyi reddeder."""
    aw = veri.kural("sahne_yonetmeni")["anti_warband"]["varlik"]
    i = v.get("id") or "?"
    h = []
    for a in ("id", "kategori", "dosya"):
        if not v.get(a):
            h.append(f"{i}: eksik alan {a}")
    kat = v.get("kategori")
    eski_rol = kat if kat in ("insan", "at") else None   # Faz-76E: eski kayıt (insan/at/yapi/…) geriye uyumlu
    kat = ESKI_KATEGORI.get(kat, kat)
    if kat and kat not in KATEGORILER:
        h.append(f"{i}: bilinmeyen kategori {kat!r}")
    if v.get("okuma_hatasi"):
        h.append(f"{i}: dosya okunamadı ({v['okuma_hatasi']})")
    kt = v.get("kaynak_turu") or "bilinmiyor"
    if kt not in KAYNAK_TURLERI:
        h.append(f"{i}: bilinmeyen kaynak türü {kt!r}")
    if final and kt == "uretim_yedek":
        h.append(f"{i}: final render'da Blender üretim yedeği kullanılamaz; gerçek kaynak model gerekli")
    rol = v.get("rol") or eski_rol or (rol_bul(kat, Path(v.get("dosya") or "").stem) if kat else None)
    if rol in HAREKETLI_ROLLER and aw["prosedurel_insan_at_yasak"] and kt == "prosedurel":
        h.append(f"{i}: {rol} prosedürel (Python ile çizilmiş) olamaz — harici model kullan")
    if kt == "test_proxy" and not test_modu:
        h.append(f"{i}: test vekili (proxy) üretimde/final render'da kullanılamaz")
    if rol in HAREKETLI_ROLLER and v.get("iskelet") is False and not v.get("animasyonlar") \
            and not (rol == "at" and v.get("oto_rig")):
        h.append(f"{i}: {rol} hareketsiz (iskelet/rig, animasyon ya da at için oto_rig yok)")
    if rol == "insan":
        clips = [str(x).casefold().replace("_", "").replace(" ", "")
                 for x in (v.get("animasyonlar") or [])]
        yuruyus = any(x.split("|")[-1].startswith(("walk", "run", "march")) for x in clips)
        idle = any(x.split("|")[-1].startswith(("idle", "stand")) for x in clips)
        if not (yuruyus and idle):
            h.append(f"{i}: insan modeli sahne için adlandırılmış Walk/Run ve Idle/Stand kliplerine sahip değil")
    elif rol == "at" and not v.get("oto_rig"):
        clips = [str(x).casefold().replace("_", "").replace(" ", "")
                 for x in (v.get("animasyonlar") or [])]
        if not any(x.split("|")[-1].startswith(("gallop", "run", "horse")) for x in clips):
            h.append(f"{i}: at modeli sahne için adlandırılmış Gallop/Run klibine sahip değil")
    if final and v.get("stilize"):
        h.append(f"{i}: stilize/low-poly varlık final render'da kullanılamaz (gerçekçi model ekleyin)")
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


def gecerli_varliklar(kategori: str, kok: Path | None = None, test_modu: bool = False,
                      final: bool = False) -> list[dict]:
    return [v for v in tara(kok) if v.get("kategori") == kategori
            and not varlik_denetle(v, kok, test_modu=test_modu, final=final)]


def rol_varliklari(rol: str, kok: Path | None = None, test_modu: bool = False, final: bool = False) -> list[dict]:
    return [v for v in tara(kok) if v.get("rol") == rol and not varlik_denetle(v, kok, test_modu=test_modu, final=final)]


def eksik_dosyalar(kok: Path | None = None) -> list[dict]:
    """Kayıtta olup diskte bulunmayan (indirilecek) varlıklar — hata değil, bilgi."""
    kok = Path(kok or KOK)
    return [v for v in kayit_oku(kok).get("varliklar", []) if v.get("dosya") and not (kok / v["dosya"]).exists()]


def set_hazir_mi(set_adi: str, kok: Path | None = None, test_modu: bool = False, final: bool = False) -> dict:
    """Set için zorunlu ROLLERDEN (ör. insan, at, dokular_pbr) hangileri depoda geçerli varlıkla var?
    final=True: final zorunluları da (setler.<set>.final_zorunlu_roller) ve stilize hariç. {'hazir', 'eksik'}"""
    s = veri.kural("sahne_yonetmeni")["setler"][set_adi]
    gecerli = {v.get("rol") or v["kategori"] for v in tara(kok)
               if not varlik_denetle(v, kok, test_modu=test_modu, final=final)}
    istenen = list(s["zorunlu_varlik_kategorileri"]) + (list(s.get("final_zorunlu_roller") or []) if final else [])
    eksik = []
    for x in dict.fromkeys(istenen):
        secenek = x.split("|")   # "sur|kule": biri yeter
        if not any(y in gecerli for y in secenek):
            eksik.append(x)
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
