"""Faz-76B — bpy gerektirmeden glTF/GLB içeriğini okur: iskelet (skin), animasyon, ağ, malzeme ve PBR doku
bağlantıları (taban renk / normal / pürüzlülük). varlik_ekle ve yükleyici ön denetimi bunu kullanır."""
from __future__ import annotations

import json
import struct
from pathlib import Path


class GltfHatasi(ValueError):
    pass


def oku(yol: Path) -> dict:
    yol = Path(yol)
    veri = yol.read_bytes()
    if yol.suffix.lower() == ".glb":
        if len(veri) < 20 or veri[:4] != b"glTF":
            raise GltfHatasi(f"{yol.name}: GLB başlığı yok")
        uz, tur = struct.unpack_from("<I4s", veri, 12)
        if tur != b"JSON":
            raise GltfHatasi(f"{yol.name}: ilk parça JSON değil")
        return json.loads(veri[20:20 + uz].decode("utf-8"))
    if yol.suffix.lower() == ".gltf":
        return json.loads(veri.decode("utf-8"))
    raise GltfHatasi(f"{yol.name}: glTF/GLB değil")


def ozet(yol: Path) -> dict:
    """{'iskelet': bool, 'kemik': n, 'animasyonlar': [...], 'ag': n, 'malzeme': n, 'haritalar': {albedo, normal,
    roughness: bool}}. PBR: en az bir malzemede ilgili doku bağlıysa True."""
    g = oku(yol)
    skins = g.get("skins") or []
    harita = {"albedo": False, "normal": False, "roughness": False}
    for m in g.get("materials") or []:
        pbr = m.get("pbrMetallicRoughness") or {}
        harita["albedo"] |= "baseColorTexture" in pbr
        harita["roughness"] |= "metallicRoughnessTexture" in pbr
        harita["normal"] |= "normalTexture" in m
    return {"iskelet": bool(skins), "kemik": sum(len(s.get("joints") or []) for s in skins),
            "animasyonlar": [a.get("name") or f"anim{i}" for i, a in enumerate(g.get("animations") or [])],
            "ag": len(g.get("meshes") or []), "malzeme": len(g.get("materials") or []), "haritalar": harita}
