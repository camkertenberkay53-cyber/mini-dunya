"""Faz-76B/E — yeni indirilen modeli/doku setini assets/3d_library/ altına tek komutla ekler.

    python3 -m motor.sahne3d.varlik_ekle <dosya_ya_da_klasor> --kategori karakterler [--id asker-01] [--kaynak URL] [--not ...]

* Model (.glb/.gltf/.fbx/.blend) kategori klasörüne kopyalanır; glTF/GLB ise iskelet, animasyon ve PBR bağlantıları
  bpy'siz okunur. .gltf'nin yanındaki .bin ve doku klasörü de kopyalanır.
* Klasör (doku seti) dokular_pbr/<ad>/ altına kopyalanır; albedo / normal / roughness (ya da 'arm') aranır.
* Lisans türü sorulmaz (kullanıcı kararı); --lisans yalnız bilgi olarak yazılır.
Teknik denetimden geçmeyen varlık eklenmez (çıkış kodu 1)."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

from motor.sahne3d import varlik_deposu as vd


def _ad(s: str) -> str:
    s = s.lower().translate(str.maketrans("çğıöşüâîû ", "cgiosuaiu_"))
    return re.sub(r"[^a-z0-9_\-]+", "_", s).strip("_") or "varlik"


def ekle(kaynak: Path, kategori: str, kok: Path | None = None, kimlik: str | None = None, kaynak_url: str = "",
         lisans: str = "", notu: str = "", kaynak_turu: str = "bilinmiyor", test_modu: bool = False,
         ek: dict | None = None) -> dict:
    """ek: kayda yazılacak ek alanlar (ör. {'oto_rig': 'dortayakli', 'rol': 'saray', 'stilize': True})."""
    kok = Path(kok or vd.KOK)
    kaynak = Path(kaynak)
    if kategori not in vd.KATEGORILER:
        return {"durum": "RED", "hatalar": [f"bilinmeyen kategori {kategori!r} (geçerli: {', '.join(vd.KATEGORILER)})"]}
    if not kaynak.exists():
        return {"durum": "RED", "hatalar": [f"kaynak yok: {kaynak}"]}
    hedef_kat = kok / kategori
    hedef_kat.mkdir(parents=True, exist_ok=True)
    if kaynak.is_dir():
        ad = _ad(kimlik or kaynak.name)
        hedef = hedef_kat / ad
        if hedef.exists():
            shutil.rmtree(hedef)
        shutil.copytree(kaynak, hedef)
        vid = f"{kategori}-{ad}"
    else:
        if kaynak.suffix.lower() not in vd.MODEL_UZANTILARI + vd.RESIM_UZANTILARI + (".hdr",):
            return {"durum": "RED", "hatalar": [f"desteklenmeyen dosya türü {kaynak.suffix}"]}
        ad = _ad(kimlik or kaynak.stem)
        gltf = kaynak.suffix.lower() == ".gltf"
        ust = hedef_kat / ad if gltf else hedef_kat   # çok dosyalı glTF kendi alt klasöründe (yan dosyalar çakışmaz)
        ust.mkdir(parents=True, exist_ok=True)
        hedef = ust / f"{ad}{kaynak.suffix.lower()}"
        shutil.copy2(kaynak, hedef)
        if gltf:   # yan dosyalar (.bin, dokular) göreli uri ile kopyalanır
            try:
                g = json.loads(kaynak.read_text())
                yanlar = [b.get("uri") for b in g.get("buffers") or []] + [i.get("uri") for i in g.get("images") or []]
                for u in yanlar:
                    if u and not u.startswith("data:") and (kaynak.parent / u).exists():
                        (ust / u).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(kaynak.parent / u, ust / u)
            except (OSError, ValueError):
                pass
        vid = f"{kategori}-{hedef.stem}"
    v = next((x for x in vd.tara(kok) if x["id"] == vid), None)
    if v is None:
        return {"durum": "RED", "hatalar": [f"{vid}: taramada bulunamadı"]}
    v = {**v, "kaynak_turu": kaynak_turu, **({"kaynak_url": kaynak_url} if kaynak_url else {}),
         **({"lisans": lisans} if lisans else {}), **({"not": notu} if notu else {}), **(ek or {})}
    if hedef.is_file():
        v["sha256"] = vd.sha(hedef)
    h = vd.kayit_ekle({k: x for k, x in v.items()}, kok, test_modu=test_modu)
    if h:
        if hedef.is_dir():
            shutil.rmtree(hedef, ignore_errors=True)
        elif hedef.suffix == ".gltf":
            shutil.rmtree(hedef.parent, ignore_errors=True)
        else:
            hedef.unlink(missing_ok=True)
        return {"durum": "RED", "hatalar": h}
    return {"durum": "EKLENDI", "varlik": v}


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="assets/3d_library'ye model ya da PBR doku seti ekler")
    a.add_argument("kaynak")
    a.add_argument("--kategori", required=True, choices=vd.KATEGORILER)
    a.add_argument("--id")
    a.add_argument("--kaynak", dest="kaynak_url", default="")
    a.add_argument("--lisans", default="")
    a.add_argument("--not", dest="notu", default="")
    a.add_argument("--kok")
    o = a.parse_args(argv)
    r = ekle(Path(o.kaynak), o.kategori, Path(o.kok) if o.kok else None, o.id, o.kaynak_url, o.lisans, o.notu)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["durum"] == "EKLENDI" else 1


if __name__ == "__main__":
    sys.exit(main())
