#!/usr/bin/env python3
"""Faz-76B — Sahne Yönetmeni varlıklarını OTOMATİK indirir (tarayıcı / giriş yok).

    python scripts/otomatik_varlik_indir.py            # her şey
    python scripts/otomatik_varlik_indir.py --doku     # yalnız PBR dokular
    python scripts/otomatik_varlik_indir.py --model    # yalnız GLB modeller

1) PBR dokular — Poly Haven doğrudan dosya API'si (api.polyhaven.com/files/<id>, dosyalar dl.polyhaven.org), 2K JPG:
   çamur/toprak (mud), kale taş duvarı (stone_wall), ahşap (wood). Her set: albedo (Diffuse), normal (nor_gl),
   roughness (Rough) → assets/3d_library/dokular_pbr/<id>/. Aday kimlikler sırayla denenir; olmazsa varlık listesi
   anahtar kelimeyle aranır. Poly Haven'a ulaşılamazsa depodaki önbellek kopyası (motor/varlik/cc0/polyhaven, 1K)
   kullanılır ve kayda 'kaynak: yerel_onbellek' yazılır.
2) Modeller — açık, doğrudan indirilebilir GLB bağlantıları (Khronos glTF Sample Assets, three.js örnekleri; GitHub raw):
   rig'li/animasyonlu asker, at ve figürler → assets/3d_library/<kategori>/. Ortaçağ mimarisi depodaki Poly Haven
   glTF modellerinden (modular_fort_01, large_castle_door) kopyalanır.
Her adım kayit.json'a işlenir (motor.sahne3d.varlik_ekle ile aynı denetim). Yalnız standart kütüphane + depo kodu."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from motor.sahne3d import varlik_deposu as vd  # noqa: E402
from motor.sahne3d import varlik_ekle  # noqa: E402

UA = {"User-Agent": "mini-dunya-varlik-indirici/1.0"}
PH_API = "https://api.polyhaven.com"
DOKULAR = {   # hedef → aday Poly Haven kimlikleri (sırayla) + arama anahtarı
    "mud": (["brown_mud_leaves_01", "brown_mud_02", "mud_cracked_dry_03", "brown_mud_rocks_01"], "mud"),
    "stone_wall": (["castle_wall_slates", "stone_wall", "medieval_wall_01", "rustic_stone_wall"], "wall"),
    "wood": (["weathered_planks", "rough_wood", "wood_planks", "medieval_wood"], "wood"),
}
# Poly Haven'a ulaşılamazsa depodaki önbellekten denenecek (yalnız tam albedo+normal+roughness/arm seti olanlar)
YEREL_YEDEK = {"mud": ["rocky_terrain_02", "aerial_rocks_02"], "stone_wall": ["castle_wall_slates", "medieval_wall_01"],
               "wood": ["weathered_planks", "rough_wood"]}
PH_HARITA = {"albedo": ("Diffuse", "diff"), "normal": ("nor_gl",), "roughness": ("Rough", "rough")}
YEREL_PH = [KOK / "motor/varlik/cc0/polyhaven", KOK / "motor/varlik/polyhaven"]
GH = "https://raw.githubusercontent.com"
MODELLER = [   # (kategori, id, url, not)
    ("insan", "soldier_threejs", f"{GH}/mrdoob/three.js/dev/examples/models/gltf/Soldier.glb",
     "rig'li asker (Idle/Walk/Run animasyonları) — three.js örnekleri"),
    ("insan", "cesium_man", f"{GH}/KhronosGroup/glTF-Sample-Assets/main/Models/CesiumMan/glTF-Binary/CesiumMan.glb",
     "rig'li yürüyen figür — Khronos glTF Sample Assets"),
    ("insan", "xbot_threejs", f"{GH}/mrdoob/three.js/dev/examples/models/gltf/Xbot.glb",
     "rig'li figür (çok animasyon) — three.js örnekleri"),
    ("at", "horse_threejs", f"{GH}/mrdoob/three.js/dev/examples/models/gltf/Horse.glb",
     "dörtnala animasyonlu at (morph animasyon, iskeletsiz) — three.js örnekleri"),
    ("dogal", "fox_khronos", f"{GH}/KhronosGroup/glTF-Sample-Assets/main/Models/Fox/glTF-Binary/Fox.glb",
     "rig'li dört ayaklı (koşu animasyonu) — Khronos; at iskeleti/yürüyüş testi için"),
]
YEREL_MIMARI = [("yapi", "modular_fort_01"), ("yapi", "large_castle_door")]


def indir(url: str, hedef: Path, zaman: float = 60.0) -> Path:
    hedef.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=UA)
    gecici = hedef.with_suffix(hedef.suffix + ".part")
    with urllib.request.urlopen(req, timeout=zaman) as r, open(gecici, "wb") as f:
        shutil.copyfileobj(r, f)
    gecici.replace(hedef)
    return hedef


def json_al(url: str) -> dict:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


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


def doku_indir_api(hedef_ad: str, adaylar: list[str], anahtar: str, kok: Path) -> dict:
    denenen = list(adaylar)
    try:   # aday yoksa listeden anahtar kelimeyle ara (en çok indirilen önce)
        liste = json_al(f"{PH_API}/assets?t=textures")
        ek = sorted((k for k in liste if anahtar in k), key=lambda k: -int(liste[k].get("download_count", 0)))
        denenen += [k for k in ek if k not in denenen][:6]
    except Exception:   # noqa: BLE001
        pass
    for pid in denenen:
        try:
            u = ph_haritalar(json_al(f"{PH_API}/files/{pid}"))
        except Exception:   # noqa: BLE001
            continue
        if len(u) < 3:
            continue
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / pid
            for h, url in u.items():
                indir(url, d / f"{h}{Path(url).suffix or '.jpg'}")
            r = varlik_ekle.ekle(d, "dokular_pbr", kok, pid, f"https://polyhaven.com/a/{pid}", "CC0 (Poly Haven)",
                                 f"{hedef_ad} — Poly Haven 2K", "tarama")
        return {"hedef": hedef_ad, "kaynak": "polyhaven_api", "id": pid, **r}
    raise RuntimeError("Poly Haven API'de uygun doku bulunamadı")


def doku_yerel(hedef_ad: str, adaylar: list[str], kok: Path) -> dict:
    for pid in list(dict.fromkeys(adaylar + YEREL_YEDEK.get(hedef_ad, []))):
        for k in YEREL_PH:
            d = k / pid
            if d.is_dir() and {"albedo", "normal", "roughness"} <= set(vd.doku_haritalari(d)):
                r = varlik_ekle.ekle(d, "dokular_pbr", kok, pid, f"https://polyhaven.com/a/{pid}", "CC0 (Poly Haven)",
                                     f"{hedef_ad} — depodaki Poly Haven önbelleği (1K)", "tarama")
                return {"hedef": hedef_ad, "kaynak": "yerel_onbellek", "id": pid, **r}
    return {"hedef": hedef_ad, "durum": "RED", "hatalar": ["ne API ne yerel önbellek"]}


def dokular(kok: Path) -> list[dict]:
    out = []
    for ad, (adaylar, anahtar) in DOKULAR.items():
        try:
            out.append(doku_indir_api(ad, adaylar, anahtar, kok))
        except Exception as e:   # noqa: BLE001 — ağ kapalı: depodaki önbellek
            r = doku_yerel(ad, adaylar, kok)
            r["api_hatasi"] = f"{type(e).__name__}: {str(e)[:100]}"
            out.append(r)
    return out


def modeller(kok: Path) -> list[dict]:
    out = []
    for kat, vid, url, notu in MODELLER:
        try:
            with tempfile.TemporaryDirectory() as t:
                p = indir(url, Path(t) / f"{vid}.glb")
                r = varlik_ekle.ekle(p, kat, kok, vid, url, "", notu, "modelleme")
            out.append({"id": vid, "kaynak": url, **r})
        except Exception as e:   # noqa: BLE001
            out.append({"id": vid, "durum": "HATA", "hatalar": [f"{type(e).__name__}: {str(e)[:120]}"]})
    for kat, pid in YEREL_MIMARI:
        d = KOK / "motor/varlik/cc0/polyhaven" / pid
        g = next(d.glob("*.gltf"), None) if d.is_dir() else None
        if g is None:
            out.append({"id": pid, "durum": "RED", "hatalar": ["depoda yok"]})
            continue
        out.append({"id": pid, "kaynak": "yerel_onbellek",
                    **varlik_ekle.ekle(g, kat, kok, pid, f"https://polyhaven.com/a/{pid}", "CC0 (Poly Haven)",
                                       "ortaçağ mimarisi — depodaki Poly Haven glTF", "tarama")})
    return out


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--doku", action="store_true")
    a.add_argument("--model", action="store_true")
    a.add_argument("--kok", default=str(vd.KOK))
    o = a.parse_args(argv)
    kok = Path(o.kok)
    hepsi = not (o.doku or o.model)
    t = time.time()
    rapor = {"dokular": dokular(kok) if (hepsi or o.doku) else [], "modeller": modeller(kok) if (hepsi or o.model) else []}
    rapor["sure_sn"] = round(time.time() - t, 1)
    for x in rapor["dokular"] + rapor["modeller"]:
        print(f"{'✓' if x.get('durum') == 'EKLENDI' else '✗'} {x.get('hedef', x.get('id'))}: {x.get('kaynak', '')} "
              f"{'' if x.get('durum') == 'EKLENDI' else x.get('hatalar')}")
    print(f"süre {rapor['sure_sn']} sn")
    (kok / "indirme_raporu.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1, default=str) + "\n")
    return 0 if all(x.get("durum") == "EKLENDI" for x in rapor["dokular"] + rapor["modeller"]) else 1


if __name__ == "__main__":
    sys.exit(main())
