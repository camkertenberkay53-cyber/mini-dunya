"""Faz-76E — Sahne Yönetmeni için GERÇEKÇİ varlıkları otomatik indirir (tarayıcı / giriş yok, lisans filtresi yok).

    python scripts/otomatik_varlik_indir.py            # her şey (var olanlar atlanır)
    python scripts/otomatik_varlik_indir.py --doku     # yalnız PBR dokular
    python scripts/otomatik_varlik_indir.py --model    # yalnız modeller
    python scripts/otomatik_varlik_indir.py --stilize-sil   # eski low-poly/stilize dosyaları diskten de sil

1) PBR dokular (2K: albedo + normal + roughness + displacement) — sırayla:
   Poly Haven doğrudan dosya API'si (api.polyhaven.com/files/<id>; aday kimlikler, yoksa anahtar kelime araması) →
   AmbientCG doğrudan zip API'si (ambientcg.com/api/v2 + /get?file=…_2K-JPG.zip) → depodaki Poly Haven önbelleği (1K).
   Roller: bozkir_topragi, islak_camur, kar, col_kumu, kale_tasi, koyu_ahsap, cimen_ortusu, kaya_yuzeyi, mermer.
2) Gerçekçi modeller (doğrudan HTTP):
   * Microsoft 3D kitaplığı modelleri (ir-engine-assets-basic, Git LFS): fotogerçekçi at (35k üçgen, 2K doku;
     iskeletsiz → motor 'oto_rig: dortayakli' ile otomatik iskelet + dörtnala), meşe / köknar / karlı çam / çam /
     palmiye ağaçları, çimen öbeği.
   * Khronos glTF-Sample-Assets: Sponza (mermer sütunlu, kemerli saray avlusu; çok dosyalı glTF).
   * Poly Haven model API'si (çalışma anında anahtar kelimeyle): kaya, çalı, çimen, ağaç, top, kılıç, kalkan, gemi…
     Ağa ulaşılırsa en çok indirilenlerden rol başına 2 model.
   * Faz-76F (GitHub LFS, girişsiz): zırhlı şövalye (mixamo iskeletli), demir uçlu mızrak, Nao Victoria yelkenli
     kalyonu; Poly Haven top (cannon_01), kaya bloğu, kaya, eğrelti aynaları.
   * Bir rolün (insan / mızrak / gemi) HİÇBİR kaynağına ulaşılamazsa scripts/varlik_uret_blender.py ile Blender'da
     yedek model üretilir (2K PBR çelik/ahşap/kumaş; şövalyede iskelet) — kaynak_turu=uretim_yedek. --uretme kapatır.
3) Var olan dosyalar yeniden indirilmez (ZATEN_VAR). Eksik/indirilemeyen her şey UYARI basar; varsayılan çıkış 0
   (Colab akışı durmaz), --kati ile 1. Rapor: assets/3d_library/indirme_raporu.json."""
from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from motor.sahne3d import varlik_deposu as vd, varlik_ekle  # noqa: E402

UA = {"User-Agent": "mini-dunya-varlik-indirici/2.0"}
PH_API = "https://api.polyhaven.com"
ACG_API = "https://ambientcg.com/api/v2/full_json"
GH = "https://raw.githubusercontent.com"
LFS = "https://media.githubusercontent.com/media"
IR = f"{LFS}/ir-engine/ir-engine-assets-basic/main/assets"            # Microsoft 3D kitaplığı modelleri (LFS)
KH = f"{GH}/KhronosGroup/glTF-Sample-Assets/main/Models"
HUB = f"{LFS}/ConcordDev/concord-cognitive-engine/main/concord-frontend/public/unity-client/StreamingAssets/HubKit"

DOKULAR = {   # rol → (Poly Haven adayları, PH anahtar kelimesi, AmbientCG arama sözcüğü)
    "bozkir_topragi": (["dry_ground_01", "dry_ground_rocks", "aerial_grass_rock", "sparse_grass"], "dry", "ground dry"),
    "islak_camur": (["brown_mud_leaves_01", "brown_mud_02", "brown_mud_rocks_01", "muddy_ground_01"], "mud", "mud"),
    "kar": (["snow_02", "snow_03", "snow_field_aerial", "snow_01"], "snow", "snow"),
    "col_kumu": (["aerial_beach_01", "sand_01", "coast_sand_01", "red_sand"], "sand", "sand"),
    "kale_tasi": (["castle_brick_07", "castle_wall_slates", "defense_wall", "medieval_wall_01"], "castle", "castle wall"),
    "koyu_ahsap": (["dark_wood", "wood_planks_dark", "medieval_wood", "rough_wood"], "wood", "planks"),
    "cimen_ortusu": (["forest_ground_04", "aerial_grass_rock", "grass_path_2", "sparse_grass"], "grass", "grass"),
    "kaya_yuzeyi": (["rock_face", "rocky_terrain_02", "aerial_rocks_02", "cliff_side"], "rock", "rock"),
    "mermer": (["marble_01", "white_marble_03", "marble_tiles"], "marble", "marble"),
}
YEREL_YEDEK = {"bozkir_topragi": ["sparse_grass", "rocky_terrain_02"], "islak_camur": [], "kar": [],
               "col_kumu": ["coast_sand_01"], "kale_tasi": ["castle_brick_07", "castle_wall_slates"],
               "koyu_ahsap": ["medieval_wood", "rough_wood"], "cimen_ortusu": ["sparse_grass"],
               "kaya_yuzeyi": ["rocky_terrain_02", "aerial_rocks_02"], "mermer": []}
PH_HARITA = {"albedo": ("Diffuse", "diff"), "normal": ("nor_gl",), "roughness": ("Rough", "rough"),
             "displacement": ("Displacement", "disp")}
DOSYA_ADI = {"albedo": "diff", "normal": "nor_gl", "roughness": "rough", "displacement": "disp"}
ACG_HARITA = {"albedo": "_Color", "normal": "_NormalGL", "roughness": "_Roughness", "displacement": "_Displacement"}
YEREL_PH = [KOK / "motor/varlik/cc0/polyhaven", KOK / "motor/varlik/polyhaven"]

MODELLER = [   # (kategori, id, url, not, ek alanlar) — gerçekçi, yüksek poligonlu, doğrudan HTTP
    ("hayvanlar", "at_gercekci", f"{IR}/animals/Horse.glb",
     "fotogerçekçi at (35k üçgen, 2K PBR) — Microsoft 3D kitaplığı / ir-engine-assets-basic; iskeletsiz → oto_rig",
     {"oto_rig": "dortayakli", "kaynak_turu": "modelleme"}),
    ("doga", "agac_mese", f"{IR}/nature/WhiteOakTree.glb", "beyaz meşe ağacı (67k üçgen)", {}),
    ("doga", "agac_koknar", f"{IR}/nature/SmallDouglasFirTree.glb", "Douglas köknarı", {}),
    ("doga", "agac_karli_cam", f"{IR}/nature/SnowyPineTree.glb", "karlı çam (kış seferi)", {}),
    ("doga", "agac_cam", f"{IR}/nature/EvergreenTree.glb", "çam ağacı", {}),
    ("doga", "agac_palmiye", f"{IR}/nature/PalmTree.glb", "palmiye (çöl seferi)", {}),
    ("doga", "cimen_obegi", f"{IR}/nature/Tuftofgrass.glb", "çimen öbeği (28k üçgen)", {}),
    ("mimari", "saray_sponza", f"{KH}/Sponza/glTF/Sponza.gltf",
     "Sponza — mermer sütunlu, kemerli saray avlusu (Khronos glTF-Sample-Assets; çok dosyalı glTF)", {"rol": "saray"}),
    # Faz-76F: eksik üç rol (asker/şövalye, mızrak, tarihî gemi) + kuşatma topu / gülle kayası / çalı — GitHub LFS
    ("karakterler", "sovalye_zirhli",
     (f"{LFS}/JeremiasMeister/enigma-3d/main/src/res/models/skinned-mesh/knight.glb",),
     "zırhlı şövalye (kalkan + kılıç, 15k üçgen, dokulu; mixamo iskeleti 69 kemik) — enigma-3d deposu",
     {"kaynak_turu": "modelleme", "on_yonu": None}),
    ("silah_kusatma", "mizrak_demir",
     (f"{LFS}/ConcordDev/concord-cognitive-engine/main/concord-frontend/public/models/weapon/spear.glb",),
     "demir uçlu mızrak (2.06 m) — concord-cognitive-engine deposu", {"rol": "mizrak"}),
    ("deniz_gemi", "kalyon_nao_victoria",
     (f"{LFS}/umitalgan061-sudo/aapw/main/assets/models/fbx/nao_victoria_galleon_ship.glb",),
     "Nao Victoria — 16. yy. yelkenli (karaka/kalyon; 21k üçgen, 6 doku) — aapw deposu",
     {"rol": "gemi", "on_yonu": "-Y"}),
    ("silah_kusatma", "top_bronz", (f"{HUB}/cannon_01_1k.glb",),
     "kundaklı bronz/demir top (Poly Haven cannon_01, 41k üçgen, 1K) — HubKit aynası", {"rol": "top"}),
    ("doga", "kaya_kaya_blogu", (f"{HUB}/boulder_01_1k.glb",),
     "kaya bloğu (Poly Haven boulder_01, fotogrametri 124k üçgen) — mancınık güllesi / arazi", {"rol": "kaya"}),
    ("doga", "kaya_07", (f"{HUB}/rock_07_1k.glb",), "kaya (Poly Haven rock_07, fotogrametri)", {"rol": "kaya"}),
    ("doga", "cali_egrelti", (f"{HUB}/fern_02_1k.glb",), "eğrelti/çalı (Poly Haven fern_02)", {"rol": "cali"}),
]
# Faz-76F: rolün hiçbir kaynağına ulaşılamazsa Blender ile üretilen yedek (Colab akışı durmaz)
URETIM_YEDEGI = {"insan": "karakterler", "mizrak": "silah_kusatma", "gemi": "deniz_gemi"}
PH_MODEL_ROLLERI = {   # rol → (kategori, anahtar kelimeler) — Poly Haven model API'sinde çalışma anında aranır
    "kaya": ("doga", ["boulder", "rock"]), "cali": ("doga", ["shrub", "bush", "fern"]),
    "cimen": ("doga", ["grass"]), "agac": ("doga", ["tree"]),
    "top": ("silah_kusatma", ["cannon"]), "kilic": ("silah_kusatma", ["sword", "katana"]),
    "kalkan": ("silah_kusatma", ["shield"]), "sancak": ("silah_kusatma", ["flag", "banner"]),
    "gemi": ("deniz_gemi", ["boat", "ship"]),
}
ELLE_GEREKEN: dict = {}   # Faz-76F: asker/şövalye, mızrak ve tarihî gemi artık otomatik (indirme ya da üretim yedeği)
ESKI_MODELLER = ["insan/soldier_threejs.glb", "insan/xbot_threejs.glb", "insan/cesium_man.glb", "at/horse_threejs.glb",
                 "karakterler/soldier_threejs.glb", "karakterler/xbot_threejs.glb", "karakterler/cesium_man.glb",
                 "hayvanlar/horse_threejs.glb"]
ESKI_DOKULAR = ["dokular_pbr/rocky_terrain_02", "dokular_pbr/castle_wall_slates", "dokular_pbr/weathered_planks"]
JPEG, PNG = b"\xff\xd8\xff", b"\x89PNG"


def uyar(m: str) -> None:
    print(f"UYARI: {m}", flush=True)


def indir(url: str, hedef: Path, zaman: float = 120.0) -> Path:
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_suffix(hedef.suffix + ".part")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=zaman) as r, open(gecici, "wb") as f:
        shutil.copyfileobj(r, f)
    gecici.replace(hedef)
    if hedef.stat().st_size < 400 and hedef.read_bytes().startswith(b"version https://git-lfs"):
        hedef.unlink()
        raise RuntimeError(f"Git LFS işaretçisi indi (gerçek dosya değil): {url}")
    return hedef


def json_al(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


# ------------------------------------------------------------------ dokular
def dosya_dogrula(d: Path) -> list[str]:
    """Doku setinde albedo+normal+roughness var mı, her dosya geçerli JPEG/PNG ve boş değil mi?"""
    h = []
    haritalar = vd.doku_haritalari(d)
    for k in ("albedo", "normal", "roughness"):
        if k not in haritalar:
            h.append(f"{k} yok")
            continue
        f = d / str(haritalar[k]).split("#")[0]
        if not f.exists() or f.stat().st_size < 1024:
            h.append(f"{f.name} boş/eksik")
        elif not f.read_bytes()[:4].startswith((JPEG, PNG)):
            h.append(f"{f.name} resim değil (HTML/hata sayfası?)")
    return h


def ph_haritalar(dosyalar: dict, coz: str = "2k") -> dict:
    out = {}
    for h, adlar in PH_HARITA.items():
        for a in adlar:
            m = (dosyalar.get(a) or {}).get(coz) or {}
            u = (m.get("jpg") or m.get("png") or {}).get("url")
            if u:
                out[h] = u
                break
    return out


def _kaydet(d: Path, rol: str, kok: Path, url: str, notu: str) -> dict:
    return varlik_ekle.ekle(d, "dokular_pbr", kok, rol, url, "", notu, "tarama")


def doku_indir_api(rol: str, adaylar: list[str], anahtar: str, kok: Path) -> dict:
    denenen = list(adaylar)
    try:
        liste = json_al(f"{PH_API}/assets?t=textures")
        ek = sorted((k for k in liste if anahtar in k), key=lambda k: -int(liste[k].get("download_count", 0)))
        denenen += [k for k in ek if k not in denenen][:6]
    except Exception:   # noqa: BLE001
        pass
    sorunlar = []
    for pid in denenen:
        try:
            u = ph_haritalar(json_al(f"{PH_API}/files/{pid}"))
        except Exception as e:   # noqa: BLE001
            sorunlar.append(f"{pid}: {type(e).__name__}")
            continue
        if not {"albedo", "normal", "roughness"} <= set(u):
            sorunlar.append(f"{pid}: eksik harita")
            continue
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / pid
            try:
                for h, url in u.items():
                    indir(url, d / f"{DOSYA_ADI[h]}{Path(url).suffix or '.jpg'}")
                hata = dosya_dogrula(d)
            except Exception as e:   # noqa: BLE001
                hata = [f"indirme: {type(e).__name__}: {str(e)[:80]}"]
            if hata:
                uyar(f"{rol} ← Poly Haven {pid}: {hata}; sonraki aday")
                sorunlar.append(f"{pid}: {hata}")
                continue
            r = _kaydet(d, rol, kok, f"https://polyhaven.com/a/{pid}", f"{rol} ← Poly Haven {pid} (2K)")
        return {"hedef": rol, "kaynak": "polyhaven_api", "id": pid, **r}
    raise RuntimeError(f"Poly Haven: uygun doku yok ({sorunlar[:3]})")


def doku_indir_ambientcg(rol: str, arama: str, kok: Path) -> dict:
    q = urllib.parse.urlencode({"type": "Material", "q": arama, "include": "downloadData", "sort": "Popular",
                                "limit": 6})
    j = json_al(f"{ACG_API}?{q}")
    for a in j.get("foundAssets", []):
        indirmeler = [x for grp in (a.get("downloadFolders") or {}).values()
                      for c in (grp.get("downloadFiletypeCategories") or {}).values() for x in c.get("downloads", [])]
        z = next((x for x in indirmeler if x.get("attribute") == "2K-JPG"), None)
        if not z:
            continue
        with urllib.request.urlopen(urllib.request.Request(z["downloadLink"], headers=UA), timeout=120) as r:
            veri = r.read()
        with tempfile.TemporaryDirectory() as t, zipfile.ZipFile(io.BytesIO(veri)) as zf:
            d = Path(t) / a["assetId"]
            d.mkdir()
            for ad in zf.namelist():
                for h, ek in ACG_HARITA.items():
                    if ek in ad and ad.lower().endswith((".jpg", ".png")):
                        (d / f"{DOSYA_ADI[h]}{Path(ad).suffix}").write_bytes(zf.read(ad))
            if dosya_dogrula(d):
                continue
            r = _kaydet(d, rol, kok, f"https://ambientcg.com/view?id={a['assetId']}",
                        f"{rol} ← AmbientCG {a['assetId']} (2K)")
        return {"hedef": rol, "kaynak": "ambientcg", "id": a["assetId"], **r}
    raise RuntimeError("AmbientCG: uygun doku yok")


def doku_yerel(rol: str, adaylar: list[str], kok: Path) -> dict:
    for pid in list(dict.fromkeys(adaylar + YEREL_YEDEK.get(rol, []))):
        for k in YEREL_PH:
            d = k / pid
            if d.is_dir() and not dosya_dogrula(d):
                r = _kaydet(d, rol, kok, f"https://polyhaven.com/a/{pid}",
                            f"{rol} ← Poly Haven {pid} (depodaki önbellek, 1K)")
                return {"hedef": rol, "kaynak": "yerel_onbellek", "id": pid, **r}
    uyar(f"{rol}: Poly Haven/AmbientCG'ye ulaşılamadı ve depodaki önbellekte karşılığı yok")
    return {"hedef": rol, "durum": "RED", "hatalar": ["Poly Haven'a ulaşılamadı ve depodaki önbellekte karşılığı yok"]}


def doku_var_mi(rol: str, kok: Path) -> bool:
    d = kok / "dokular_pbr" / rol
    return d.is_dir() and not dosya_dogrula(d)


def dokular(kok: Path, zorla: bool = False) -> list[dict]:
    out = []
    for rol, (adaylar, anahtar, acg) in DOKULAR.items():
        if not zorla and doku_var_mi(rol, kok):
            out.append({"hedef": rol, "durum": "EKLENDI", "kaynak": "ZATEN_VAR"})
            continue
        hatalar = []
        for adim in (lambda: doku_indir_api(rol, adaylar, anahtar, kok), lambda: doku_indir_ambientcg(rol, acg, kok)):
            try:
                out.append(adim())
                break
            except Exception as e:   # noqa: BLE001 — ağ kapalı ya da kaynakta yok: sıradaki
                hatalar.append(f"{type(e).__name__}: {str(e)[:100]}")
        else:
            r = doku_yerel(rol, adaylar, kok)
            r["api_hatasi"] = " | ".join(hatalar)
            out.append(r)
    return out


# ------------------------------------------------------------------ modeller
def _gltf_coklu_indir(url: str, d: Path) -> Path:
    """Çok dosyalı .gltf: ana dosya + buffers/images uri'leri (göreli) indirilir."""
    ana = indir(url, d / Path(urllib.parse.urlparse(url).path).name)
    j = json.loads(ana.read_text())
    taban = url.rsplit("/", 1)[0]
    for x in (j.get("buffers") or []) + (j.get("images") or []):
        u = x.get("uri")
        if u and not u.startswith("data:"):
            indir(f"{taban}/{urllib.parse.quote(u)}", d / urllib.parse.unquote(u))
    return ana


def model_var_mi(kat: str, vid: str, kok: Path) -> bool:
    d = kok / kat
    return d.is_dir() and any(p.stem == vid and p.suffix.lower() in vd.MODEL_UZANTILARI for p in d.rglob("*"))


def modeller(kok: Path, zorla: bool = False, uret_yedek: bool = True, uret_doku: int = 2048) -> list[dict]:
    out = []
    for kat, vid, urller, notu, ek in MODELLER:
        if not zorla and model_var_mi(kat, vid, kok):
            out.append({"hedef": vid, "durum": "EKLENDI", "kaynak": "ZATEN_VAR"})
            continue
        ek = {k: v for k, v in ek.items() if v is not None}
        hatalar = []
        for url in ((urller,) if isinstance(urller, str) else urller):   # aday bağlantılar sırayla
            try:
                with tempfile.TemporaryDirectory() as t:
                    if url.endswith(".gltf"):
                        tmp = Path(t) / vid
                        ana = _gltf_coklu_indir(url, tmp)
                        yeni = tmp / f"{vid}.gltf"
                        ana.rename(yeni)
                        r = varlik_ekle.ekle(yeni, kat, kok, vid, url, "", notu, "tarama", ek=ek)
                    else:
                        p = indir(url, Path(t) / f"{vid}.glb")
                        r = varlik_ekle.ekle(p, kat, kok, vid, url, "", notu, ek.get("kaynak_turu", "tarama"),
                                             ek={k: v for k, v in ek.items() if k != "kaynak_turu"})
                if r.get("durum") != "EKLENDI":
                    raise RuntimeError(f"doğrulama: {r.get('hatalar')}")
                out.append({"hedef": vid, "kaynak": url, **r})
                break
            except Exception as e:   # noqa: BLE001
                hatalar.append(f"{url.split('/')[2]}: {type(e).__name__}: {str(e)[:140]}")
        else:
            uyar(f"{vid}: hiçbir kaynağa ulaşılamadı ({'; '.join(hatalar)[:200]})")
            out.append({"hedef": vid, "durum": "RED", "hatalar": hatalar})
    out += ph_modeller(kok, zorla)
    if uret_yedek:
        out += uretim_yedekleri(kok, uret_doku)
    return out


def _gercekci_var(rol: str, kok: Path) -> bool:
    return any(v.get("rol") == rol and not v.get("stilize") and v.get("kaynak_turu") != "test_proxy"
               for v in vd.tara(kok))


def _uretici_komutu(rol: str, cikti: Path, doku: int) -> list[str]:
    """Blender üretim betiği: bpy modülü varsa bu Python ile, yoksa MINI_DUNYA_BLENDER ikilisiyle."""
    import importlib.util
    import os
    betik = str(KOK / "scripts" / "varlik_uret_blender.py")
    arg = ["--rol", rol, "--cikti", str(cikti), "--doku", str(doku)]
    if importlib.util.find_spec("bpy") is not None:
        return [sys.executable, betik, *arg]
    b = os.environ.get("MINI_DUNYA_BLENDER") or shutil.which("blender")
    if not b:
        raise RuntimeError("Blender yok (bpy modülü ya da MINI_DUNYA_BLENDER) — üretim yedeği yapılamadı")
    return [b, "-b", "--factory-startup", "-noaudio", "-P", betik, "--", *arg]


def uretim_yedekleri(kok: Path, doku: int = 2048) -> list[dict]:
    """Faz-76F: insan / mızrak / gemi rolünde gerçekçi (stilize olmayan) model yoksa Blender ile üret ve kaydet
    (kaynak_turu=uretim_yedek; rapor ve QA bunu açıkça gösterir)."""
    import subprocess
    out = []
    for rol, kat in URETIM_YEDEGI.items():
        if _gercekci_var(rol, kok):
            continue
        try:
            with tempfile.TemporaryDirectory() as t:
                r = subprocess.run(_uretici_komutu(rol, Path(t), doku), capture_output=True, text=True, timeout=1800)
                yol = next(Path(t).rglob("*.glb"), None)
                if r.returncode != 0 or yol is None:
                    raise RuntimeError((r.stderr or r.stdout)[-300:])
                ek = {"rol": rol}
                x = varlik_ekle.ekle(yol, kat, kok, yol.stem, "uretim:scripts/varlik_uret_blender.py", "",
                                     f"{rol} — Blender üretim yedeği (indirilemedi)", "uretim_yedek", ek=ek)
            uyar(f"{rol}: açık kaynağa ulaşılamadı → Blender ile üretildi ({kat}/{yol.stem}.glb)")
            out.append({"hedef": f"{rol}_uretim", "kaynak": "blender_uretim", **x})
        except Exception as e:   # noqa: BLE001
            uyar(f"{rol}: üretim yedeği başarısız ({type(e).__name__}: {str(e)[:160]})")
            out.append({"hedef": f"{rol}_uretim", "durum": "RED", "hatalar": [f"{type(e).__name__}: {str(e)[:200]}"]})
    return out


def ph_modeller(kok: Path, zorla: bool = False, rol_basina: int = 2) -> list[dict]:
    """Poly Haven model API'si: rol başına en çok indirilen 2 model (glTF 2K + dokuları)."""
    try:
        liste = json_al(f"{PH_API}/assets?t=models")
    except Exception as e:   # noqa: BLE001
        uyar(f"Poly Haven model listesi alınamadı ({type(e).__name__}); kaya/çalı/top/kılıç/kalkan/gemi atlandı")
        return [{"hedef": "polyhaven_modelleri", "durum": "RED", "hatalar": [f"{type(e).__name__}"]}]
    out = []
    for rol, (kat, sozcukler) in PH_MODEL_ROLLERI.items():
        aday = sorted((k for k, v in liste.items() if any(s in k or s in " ".join(v.get("tags", [])) for s in sozcukler)),
                      key=lambda k: -int(liste[k].get("download_count", 0)))[:rol_basina]
        if not aday:
            uyar(f"Poly Haven'da '{rol}' için model yok")
        for pid in aday:
            vid = f"{rol}_{pid}"
            if not zorla and model_var_mi(kat, vid, kok):
                out.append({"hedef": vid, "durum": "EKLENDI", "kaynak": "ZATEN_VAR"})
                continue
            try:
                g = (json_al(f"{PH_API}/files/{pid}").get("gltf") or {}).get("2k", {}).get("gltf") or {}
                with tempfile.TemporaryDirectory() as t:
                    d = Path(t) / vid
                    ana = indir(g["url"], d / f"{vid}.gltf")
                    for rel, inf in (g.get("include") or {}).items():
                        indir(inf["url"], d / rel)
                    r = varlik_ekle.ekle(ana, kat, kok, vid, f"https://polyhaven.com/a/{pid}", "", f"{rol} ← Poly Haven",
                                         "tarama", ek={"rol": rol})
                out.append({"hedef": vid, "kaynak": "polyhaven_model", **r})
            except Exception as e:   # noqa: BLE001
                uyar(f"{vid}: indirilemedi ({type(e).__name__})")
                out.append({"hedef": vid, "durum": "RED", "hatalar": [f"{type(e).__name__}: {str(e)[:120]}"]})
    return out


# ------------------------------------------------------------------ temizlik + denetim
def eskiyi_temizle(kok: Path, stilize: bool = False) -> list[str]:
    """Modern eski modelleri (ve --stilize-sil ile stilize/low-poly işaretli olanları) siler, kayıttan çıkarır."""
    k = vd.kayit_oku(kok)
    sil = set(ESKI_MODELLER + ESKI_DOKULAR)
    if stilize:
        sil |= {v["dosya"] for v in k.get("varliklar", []) if v.get("stilize")}
    silinen = []
    for g in sorted(sil):
        p = kok / g
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
        else:
            continue
        silinen.append(g)
    k["varliklar"] = [v for v in k.get("varliklar", []) if v.get("dosya") not in sil]
    vd.kayit_yolu(kok).parent.mkdir(parents=True, exist_ok=True)
    vd.kayit_yolu(kok).write_text(json.dumps(k, ensure_ascii=False, indent=1) + "\n")
    return silinen


def kutuphane_dokulari_denetle(kok: Path) -> list[str]:
    """Sahne yönetmeninin kullandığı (profil tercihleri + doğa karışımı) her dokular_pbr rolü eksiksiz mi?"""
    from motor.sahne3d import kurallar
    roller = set(DOKULAR)
    for p in kurallar.ayar()["cesitlilik"]["profiller"].values():
        for liste in p["doku"].values():
            roller.update(liste)
    uyari = []
    for rol in sorted(roller):
        d = kok / "dokular_pbr" / rol
        if not d.is_dir():
            uyari.append(f"dokular_pbr/{rol}: klasör yok")
            continue
        uyari += [f"dokular_pbr/{rol}: {x}" for x in dosya_dogrula(d)]
    return uyari


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--doku", action="store_true")
    a.add_argument("--model", action="store_true")
    a.add_argument("--kok", default=str(vd.KOK))
    a.add_argument("--zorla", action="store_true", help="var olanları da yeniden indir")
    a.add_argument("--stilize-sil", action="store_true", help="stilize/low-poly işaretli eski dosyaları diskten sil")
    a.add_argument("--eskiyi-koru", action="store_true", help="eski modern modelleri silme")
    a.add_argument("--kati", action="store_true", help="eksik varlıkta çıkış kodu 1 (varsayılan 0: akış durmaz)")
    a.add_argument("--uretme", action="store_true", help="indirilemeyen insan/mızrak/gemi için Blender yedeği üretme")
    a.add_argument("--uretim-doku", type=int, default=2048, help="üretim yedeği doku çözünürlüğü (px)")
    o = a.parse_args(argv)
    kok = Path(o.kok)
    hepsi = not (o.doku or o.model)
    t = time.time()
    tasinan = vd.eski_yapidan_tasi(kok)
    temiz = [] if o.eskiyi_koru else eskiyi_temizle(kok, o.stilize_sil)
    rapor = {"tasinan": tasinan, "temizlenen": temiz,
             "dokular": dokular(kok, o.zorla) if (hepsi or o.doku) else [],
             "modeller": modeller(kok, o.zorla, not o.uretme, o.uretim_doku) if (hepsi or o.model) else []}
    rapor["sure_sn"] = round(time.time() - t, 1)
    for x in rapor["dokular"] + rapor["modeller"]:
        print(f"{'✓' if x.get('durum') == 'EKLENDI' else '✗'} {x.get('hedef', x.get('id'))}: {x.get('kaynak', '')} "
              f"{'' if x.get('durum') == 'EKLENDI' else x.get('hatalar')}")
    rapor["doku_denetimi"] = kutuphane_dokulari_denetle(kok)
    for u in rapor["doku_denetimi"]:
        uyar(f"{u} — sahne bu rol için yedek/dönüştürülmüş doku kullanır (final'de doğa karışımı eksik kalır)")
    rapor["elle_gereken"] = ELLE_GEREKEN
    for ne, nereye in ELLE_GEREKEN.items():
        if not any(v.get("rol") in ("insan", "gemi") and not v.get("stilize") for v in vd.tara(kok)
                   if v["kategori"] == nereye.rstrip("/").split("/")[-1]):
            uyar(f"{ne}: girişsiz doğrudan HTTP kaynağı yok — gerçekçi .glb/.fbx dosyalarını {nereye} altına koyun "
                 f"(ya da İndirilenler'deyse: python3 scripts/yerel_varlik_tara.py)")
    print(f"süre {rapor['sure_sn']} sn")
    (kok / "indirme_raporu.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1, default=str) + "\n")
    eksik = not all(x.get("durum") == "EKLENDI" for x in rapor["dokular"] + rapor["modeller"]) \
        or bool(rapor["doku_denetimi"])
    if eksik:
        uyar("bazı varlıklar eksik — ayrıntı indirme_raporu.json" + (" (--kati: çıkış kodu 1)" if o.kati else ""))
    return 1 if (eksik and o.kati) else 0


if __name__ == "__main__":
    sys.exit(main())
