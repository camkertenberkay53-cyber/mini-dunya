#!/usr/bin/env python3
"""Faz-76B/76C — Sahne Yönetmeni varlıklarını OTOMATİK indirir (tarayıcı / giriş yok).

    python scripts/otomatik_varlik_indir.py            # her şey
    python scripts/otomatik_varlik_indir.py --doku     # yalnız PBR dokular
    python scripts/otomatik_varlik_indir.py --model    # yalnız GLB modeller

1) PBR dokular — Poly Haven doğrudan dosya API'si (api.polyhaven.com/files/<id>, dosyalar dl.polyhaven.org), 2K JPG.
   Faz-76C coğrafya rolleri: bozkir_topragi, islak_camur, kar, col_kumu, kale_tasi, koyu_ahsap. Her set:
   albedo (Diffuse), normal (nor_gl), roughness (Rough) → assets/3d_library/dokular_pbr/<rol>/. Aday kimlikler
   sırayla denenir; olmazsa varlık listesi anahtar kelimeyle aranır. Poly Haven'a ulaşılamazsa depodaki önbellek
   kopyası (motor/varlik/cc0/polyhaven, 1K) denenir ve kayda 'kaynak: yerel_onbellek' yazılır; önbellekte de
   karşılığı olmayan rol (ör. kar, ıslak çamur) RED olarak raporlanır (sahte doku yok).
2) Modeller — açık (CC0), doğrudan indirilebilir GLB'ler (GitHub raw): Quaternius paketleri (rig'li Orta Çağ şövalyesi,
   maceracı, köylü-asker, kral; rig'li at ×2; kılıç/mızrak/kalkan/miğfer; sur-kule-kapı ve kule mimarisi), Kenney
   Survival Kit çadırı (otağ). Ortaçağ kapı/kale modülleri depodaki Poly Haven glTF'lerinden kopyalanır.
   Faz-76C: modern Soldier/Xbot/CesiumMan ve köşeli three.js Horse kütüphaneden çıkarıldı (--eskiyi-temizle).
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
DOKULAR = {   # coğrafya rolü → aday Poly Haven kimlikleri (sırayla) + arama anahtarı
    "bozkir_topragi": (["dry_ground_01", "dry_ground_rocks", "aerial_grass_rock", "sparse_grass"], "dry"),
    "islak_camur": (["brown_mud_leaves_01", "brown_mud_02", "brown_mud_rocks_01", "muddy_ground_01"], "mud"),
    "kar": (["snow_02", "snow_03", "snow_field_aerial", "snow_01"], "snow"),
    "col_kumu": (["aerial_beach_01", "sand_01", "coast_sand_01", "red_sand"], "sand"),
    "kale_tasi": (["castle_brick_07", "castle_wall_slates", "defense_wall", "medieval_wall_01"], "castle"),
    "koyu_ahsap": (["dark_wood", "wood_planks_dark", "medieval_wood", "rough_wood"], "wood"),
}
# Poly Haven'a ulaşılamazsa depodaki önbellekten denenecek (yalnız tam albedo+normal+roughness/arm seti olanlar);
# önbellekte karşılığı olmayan rol (kar, ıslak çamur) boş: RED raporlanır, yönetmen gölgelendiriciyle (kar örtüsü,
# ıslaklık) temel zemini dönüştürür ve bunu rapora yazar.
YEREL_YEDEK = {"bozkir_topragi": ["sparse_grass", "rocky_terrain_02"], "islak_camur": [], "kar": [],
               "col_kumu": ["coast_sand_01"], "kale_tasi": ["castle_brick_07", "castle_wall_slates"],
               "koyu_ahsap": ["medieval_wood", "rough_wood"]}
PH_HARITA = {"albedo": ("Diffuse", "diff"), "normal": ("nor_gl",), "roughness": ("Rough", "rough")}
YEREL_PH = [KOK / "motor/varlik/cc0/polyhaven", KOK / "motor/varlik/polyhaven"]
GH = "https://raw.githubusercontent.com"
QT = f"{GH}/trebeljahr/quaternius-showcase/main/public/glb"   # Quaternius (CC0-1.0; LICENSES.md)
KN = f"{GH}/sobaya-0141/Seedance_Madogiwa/main/04_GAME_ASSETS/models3d/kenney/survival-kit"   # Kenney (CC0)
MODELLER = [   # (kategori, id, url, not)
    ("insan", "sovalye_quaternius", f"{QT}/single_knight_pack/KnightCharacter.glb",
     "rig'li zırhlı Orta Çağ şövalyesi (piyade) — Quaternius Knight Pack, CC0"),
    ("insan", "maceraci_quaternius", f"{QT}/modular_men/Adventurer.glb",
     "rig'li pelerinli/kapüşonlu savaşçı — Quaternius Ultimate Modular Men, CC0"),
    ("insan", "koylu_asker_quaternius", f"{QT}/modular_men/Farmer.glb",
     "rig'li köylü (sefer piyadesi/levy) — Quaternius Ultimate Modular Men, CC0"),
    ("insan", "kral_quaternius", f"{QT}/modular_men/King.glb",
     "rig'li hükümdar (saray sahnesi) — Quaternius Ultimate Modular Men, CC0"),
    ("insan", "ortacag_kadin_quaternius", f"{QT}/modular_women/Medieval.glb",
     "rig'li Orta Çağ giyimli figür (saray halkı) — Quaternius Ultimate Modular Women, CC0"),
    ("at", "at_quaternius", f"{QT}/animals_pack/Horse.glb",
     "rig'li at (Idle/Walk/Gallop…) — Quaternius Ultimate Animated Animals, CC0"),
    ("at", "beyaz_at_quaternius", f"{QT}/animals_pack/Horse_White.glb",
     "rig'li beyaz at — Quaternius Ultimate Animated Animals, CC0"),
    ("silah_ekipman", "kilic_quaternius", f"{QT}/medieval_weapons_pack/Sword.glb", "kılıç — Quaternius, CC0"),
    ("silah_ekipman", "mizrak_quaternius", f"{QT}/medieval_weapons_pack/Spear.glb", "mızrak — Quaternius, CC0"),
    ("silah_ekipman", "yuvarlak_kalkan_quaternius", f"{QT}/medieval_weapons_pack/Shield_Round.glb",
     "yuvarlak kalkan — Quaternius, CC0"),
    ("silah_ekipman", "kalkan_heater_quaternius", f"{QT}/medieval_weapons_pack/Shield_Heater.glb",
     "heater kalkan — Quaternius, CC0"),
    ("silah_ekipman", "migfer_quaternius", f"{QT}/single_knight_pack/Helmet1.glb", "miğfer — Quaternius, CC0"),
    ("yapi", "sur_kule_kapi_quaternius", f"{QT}/real_time_strategy_pack/WallTowers_Door_FirstAge.glb",
     "kuleli sur + kapı — Quaternius RTS, CC0"),
    ("yapi", "sur_quaternius", f"{QT}/real_time_strategy_pack/Wall_FirstAge.glb", "sur parçası — Quaternius RTS, CC0"),
    ("yapi", "buyuk_kule_quaternius", f"{QT}/modular_medieval_buildings_pack/LargeTower.glb",
     "büyük kule — Quaternius Modular Medieval Buildings, CC0"),
    ("yapi", "otag_cadir_kenney", f"{KN}/tent-canvas.glb",
     "kanvas çadır (otağ) — Kenney Survival Kit, CC0 (GitHub aynası; doku Textures/colormap.png)"),
]
EKLER = {"otag_cadir_kenney": [(f"{KN}/Textures/colormap.png", "Textures/colormap.png")]}   # GLB'nin dış dokuları
ESKI_MODELLER = ["insan/soldier_threejs.glb", "insan/xbot_threejs.glb", "insan/cesium_man.glb", "at/horse_threejs.glb"]
ESKI_DOKULAR = ["dokular_pbr/rocky_terrain_02", "dokular_pbr/castle_wall_slates", "dokular_pbr/weathered_planks"]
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


DOSYA_ADI = {"albedo": "diff", "normal": "nor_gl", "roughness": "rough"}
JPEG, PNG = b"\xff\xd8\xff", b"\x89PNG"


def dosya_dogrula(d: Path) -> list[str]:
    """İndirilen doku setinde albedo+normal+roughness var mı, her dosya geçerli JPEG/PNG ve boş değil mi?"""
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


def kutuphane_dokulari_denetle(kok: Path) -> list[str]:
    """Sahne yönetmeninin (blender_sahne.py → render_blender.doku_sec → cesitlilik profilleri) kullandığı her
    dokular_pbr rolü kütüphanede eksiksiz mi? Eksik/bozuk olanlar için uyarı listesi."""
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
    sorunlar = []
    for pid in denenen:
        try:
            u = ph_haritalar(json_al(f"{PH_API}/files/{pid}"))
        except Exception as e:   # noqa: BLE001
            sorunlar.append(f"{pid}: {type(e).__name__}")
            continue
        if len(u) < 3:
            sorunlar.append(f"{pid}: eksik harita {sorted(set(PH_HARITA) - set(u))}")
            continue
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / pid
            try:   # Poly Haven adlandırması: diff.jpg / nor_gl.jpg / rough.jpg (blender_sahne kayıttan okur)
                for h, url in u.items():
                    indir(url, d / f"{DOSYA_ADI[h]}{Path(url).suffix or '.jpg'}")
                hata = dosya_dogrula(d)
            except Exception as e:   # noqa: BLE001
                hata = [f"indirme: {type(e).__name__}: {str(e)[:80]}"]
            if hata:
                print(f"UYARI: {hedef_ad} ← {pid}: {hata}; sonraki aday deneniyor", flush=True)
                sorunlar.append(f"{pid}: {hata}")
                continue
            r = varlik_ekle.ekle(d, "dokular_pbr", kok, hedef_ad, f"https://polyhaven.com/a/{pid}", "CC0 (Poly Haven)",
                                 f"{hedef_ad} ← Poly Haven {pid} (2K)", "tarama")
        return {"hedef": hedef_ad, "kaynak": "polyhaven_api", "id": pid, **r}
    if sorunlar:
        print(f"UYARI: {hedef_ad}: Poly Haven adaylarının hiçbiri indirilemedi: {sorunlar[:4]}", flush=True)
    raise RuntimeError("Poly Haven API'de uygun doku bulunamadı")


def doku_yerel(hedef_ad: str, adaylar: list[str], kok: Path) -> dict:
    for pid in list(dict.fromkeys(adaylar + YEREL_YEDEK.get(hedef_ad, []))):
        for k in YEREL_PH:
            d = k / pid
            if d.is_dir() and not dosya_dogrula(d):
                r = varlik_ekle.ekle(d, "dokular_pbr", kok, hedef_ad, f"https://polyhaven.com/a/{pid}",
                                     "CC0 (Poly Haven)", f"{hedef_ad} ← Poly Haven {pid} (depodaki önbellek, 1K)", "tarama")
                return {"hedef": hedef_ad, "kaynak": "yerel_onbellek", "id": pid, **r}
    print(f"UYARI: {hedef_ad}: Poly Haven'a ulaşılamadı ve depodaki önbellekte karşılığı yok", flush=True)
    return {"hedef": hedef_ad, "durum": "RED", "hatalar": ["Poly Haven'a ulaşılamadı ve depodaki önbellekte karşılığı yok"]}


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
            for ek_url, rel in EKLER.get(vid, []):   # dış doku: GLB'nin yanına (göreli uri çözülsün)
                indir(ek_url, kok / kat / rel)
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


def eskiyi_temizle(kok: Path) -> list[str]:
    """Faz-76C: modern/köşeli eski varlıkları kütüphaneden ve kayıttan çıkarır."""
    silinen = []
    for g in ESKI_MODELLER + ESKI_DOKULAR:
        p = kok / g
        if p.is_dir():
            shutil.rmtree(p)
        elif p.exists():
            p.unlink()
        else:
            continue
        silinen.append(g)
    k = vd.kayit_oku(kok)
    k["varliklar"] = [v for v in k.get("varliklar", []) if v.get("dosya") not in ESKI_MODELLER + ESKI_DOKULAR]
    vd.kayit_yolu(kok).write_text(json.dumps(k, ensure_ascii=False, indent=1) + "\n")
    return silinen


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--doku", action="store_true")
    a.add_argument("--model", action="store_true")
    a.add_argument("--kok", default=str(vd.KOK))
    a.add_argument("--eskiyi-koru", action="store_true", help="eski modern/köşeli varlıkları silme")
    a.add_argument("--kati", action="store_true", help="eksik varlıkta çıkış kodu 1 (varsayılan 0: akış durmaz)")
    o = a.parse_args(argv)
    kok = Path(o.kok)
    hepsi = not (o.doku or o.model)
    t = time.time()
    temiz = [] if o.eskiyi_koru else eskiyi_temizle(kok)
    rapor = {"temizlenen": temiz, "dokular": dokular(kok) if (hepsi or o.doku) else [], "modeller": modeller(kok) if (hepsi or o.model) else []}
    rapor["sure_sn"] = round(time.time() - t, 1)
    for x in rapor["dokular"] + rapor["modeller"]:
        print(f"{'✓' if x.get('durum') == 'EKLENDI' else '✗'} {x.get('hedef', x.get('id'))}: {x.get('kaynak', '')} "
              f"{'' if x.get('durum') == 'EKLENDI' else x.get('hatalar')}")
    rapor["doku_denetimi"] = kutuphane_dokulari_denetle(kok)
    for u in rapor["doku_denetimi"]:
        print(f"UYARI: {u} — sahne bu rol için yedek/dönüştürülmüş doku kullanır; "
              f"internet açıkken betiği yeniden çalıştırın", flush=True)
    if not rapor["doku_denetimi"]:
        print("✓ sahne yönetmeninin kullandığı tüm dokular_pbr rolleri eksiksiz")
    print(f"süre {rapor['sure_sn']} sn")
    (kok / "indirme_raporu.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1, default=str) + "\n")
    eksik = not all(x.get("durum") == "EKLENDI" for x in rapor["dokular"] + rapor["modeller"]) \
        or bool(rapor["doku_denetimi"])
    if eksik:   # Colab/otomasyon akışı durmasın: varsayılan çıkış 0 (uyarılar yukarıda); --kati ile 1
        print("UYARI: bazı varlıklar eksik — ayrıntı indirme_raporu.json; sahne eksik roller için yedek/"
              "dönüştürülmüş doku kullanır" + (" (--kati: çıkış kodu 1)" if o.kati else ""), flush=True)
    return 1 if (eksik and o.kati) else 0


if __name__ == "__main__":
    sys.exit(main())
