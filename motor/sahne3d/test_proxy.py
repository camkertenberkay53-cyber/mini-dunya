"""Faz-76B — TEST AMAÇLI rig'li proxy iskelet üretici (bpy; internet gerektirmez).

YALNIZ test içindir: üretilen modeller kaynak_turu=test_proxy olarak kaydedilir; varlik_deposu bunları ancak
test_modu=True iken kabul eder, final profili (qa3d) her durumda reddeder. Gerçek üretimde insan/at modeli
kütüphaneden (assets/3d_library) gelir; Python ile geometrik insan/at çizmek kural gereği yasaktır.

    python3 -m motor.sahne3d.test_proxy <hedef_kutuphane_dizini>
Üretir: karakterler/proxy_{a,b,c}.glb (Walk/Run/Idle), hayvanlar/proxy_at.glb (Gallop), deniz_gemi/proxy_gemi.glb,
kayit.json (test_proxy) ve
dokular_pbr/ altına depodaki gerçek PBR doku setlerinin bağlantısı (çevrimdışı)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _bpy():
    import bpy
    return bpy


def _sifirla():
    bpy = _bpy()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy


def _kemikler_insan(boy: float, omuz: float):
    h = boy
    return [  # ad, bas, kuyruk, ebeveyn
        ("hips", (0, 0, 0.53 * h), (0, 0, 0.62 * h), None),
        ("spine", (0, 0, 0.62 * h), (0, 0, 0.80 * h), "hips"),
        ("head", (0, 0, 0.84 * h), (0, 0, 0.99 * h), "spine"),
        ("upperarm.L", (omuz, 0, 0.80 * h), (omuz, 0, 0.62 * h), "spine"),
        ("forearm.L", (omuz, 0, 0.62 * h), (omuz, 0, 0.45 * h), "upperarm.L"),
        ("upperarm.R", (-omuz, 0, 0.80 * h), (-omuz, 0, 0.62 * h), "spine"),
        ("forearm.R", (-omuz, 0, 0.62 * h), (-omuz, 0, 0.45 * h), "upperarm.R"),
        ("thigh.L", (0.1 * h / 1.8, 0, 0.53 * h), (0.1 * h / 1.8, 0, 0.28 * h), "hips"),
        ("shin.L", (0.1 * h / 1.8, 0, 0.28 * h), (0.1 * h / 1.8, 0, 0.03 * h), "thigh.L"),
        ("thigh.R", (-0.1 * h / 1.8, 0, 0.53 * h), (-0.1 * h / 1.8, 0, 0.28 * h), "hips"),
        ("shin.R", (-0.1 * h / 1.8, 0, 0.28 * h), (-0.1 * h / 1.8, 0, 0.03 * h), "thigh.R"),
    ]


def _kemikler_at():
    return [
        ("body", (0, -0.7, 1.35), (0, 0.7, 1.35), None),
        ("neck", (0, 0.7, 1.4), (0, 1.15, 1.95), "body"),
        ("head", (0, 1.15, 1.95), (0, 1.55, 1.75), "neck"),
        ("leg.FL", (0.22, 0.6, 1.15), (0.22, 0.6, 0.05), "body"),
        ("leg.FR", (-0.22, 0.6, 1.15), (-0.22, 0.6, 0.05), "body"),
        ("leg.BL", (0.22, -0.6, 1.15), (0.22, -0.6, 0.05), "body"),
        ("leg.BR", (-0.22, -0.6, 1.15), (-0.22, -0.6, 0.05), "body"),
        ("tail", (0, -0.7, 1.4), (0, -1.1, 0.9), "body"),
    ]


def _iskelet_ve_govde(ad: str, kemikler, yaricap: dict, renk):
    """Kemik başına bir kapsül (silindir) ağ; her kapsül tamamen kendi kemiğine ağırlıklı (rig'li proxy)."""
    bpy = _bpy()
    import bmesh
    from mathutils import Vector
    arm_d = bpy.data.armatures.new(ad + "_rig")
    arm = bpy.data.objects.new(ad, arm_d)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for k, b, t, e in kemikler:
        eb = arm_d.edit_bones.new(k)
        eb.head, eb.tail = b, t
        if e:
            eb.parent = arm_d.edit_bones[e]
    bpy.ops.object.mode_set(mode="OBJECT")
    me = bpy.data.meshes.new(ad + "_govde")
    bm = bmesh.new()
    gruplar = []
    for k, b, t, _ in kemikler:
        b, t = Vector(b), Vector(t)
        r = yaricap.get(k, 0.06)
        n0 = len(bm.verts)
        eksen = (t - b)
        boy = eksen.length
        q = eksen.normalized().to_track_quat("Z", "Y")
        geo = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=r, radius2=r * 0.85, depth=boy)
        for v in geo["verts"]:
            v.co = q @ v.co + (b + t) / 2
        gruplar.append((k, list(range(n0, len(bm.verts)))))
    bm.to_mesh(me)
    bm.free()
    gov = bpy.data.objects.new(ad + "_govde", me)
    bpy.context.scene.collection.objects.link(gov)
    for k, idx in gruplar:
        vg = gov.vertex_groups.new(name=k)
        vg.add(idx, 1.0, "REPLACE")
    gov.parent = arm
    mod = gov.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    mat = bpy.data.materials.new(ad + "_malzeme")
    mat.diffuse_color = (*renk, 1.0)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*renk, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.7
    me.materials.append(mat)
    return arm, gov


def _dongu(arm, ad: str, uzunluk: int, salinim: dict):
    """Döngüsel eylem: salinim = {kemik: (genlik_derece, faz)}; X ekseninde ileri-geri (yürüme/koşu/dörtnala)."""
    bpy = _bpy()
    from mathutils import Euler
    arm.animation_data_create()
    act = bpy.data.actions.new(ad)
    arm.animation_data.action = act
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    for f in range(0, uzunluk + 1, max(1, uzunluk // 8)):
        for k, (g, faz) in salinim.items():
            pb = arm.pose.bones[k]
            pb.rotation_euler = Euler((math.radians(g) * math.sin(2 * math.pi * f / uzunluk + faz), 0, 0))
            pb.keyframe_insert("rotation_euler", frame=f + 1)
    tr = arm.animation_data.nla_tracks.new()
    tr.name = ad
    st = tr.strips.new(ad, 1, act)
    st.action_slot = arm.animation_data.action_slot
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.rotation_euler = (0, 0, 0)
    return act


def proxy_insan(ad: str, hedef: Path, boy: float, omuz: float, renk) -> Path:
    bpy = _sifirla()
    arm, _ = _iskelet_ve_govde(ad, _kemikler_insan(boy, omuz),
                               {"hips": 0.15, "spine": 0.17, "head": 0.11, "thigh.L": 0.08, "thigh.R": 0.08,
                                "shin.L": 0.06, "shin.R": 0.06}, renk)
    p = math.pi
    _dongu(arm, "Walk", 24, {"thigh.L": (28, 0), "thigh.R": (28, p), "shin.L": (18, p / 2), "shin.R": (18, -p / 2),
                             "upperarm.L": (20, p), "upperarm.R": (20, 0)})
    _dongu(arm, "Run", 16, {"thigh.L": (45, 0), "thigh.R": (45, p), "shin.L": (40, p / 2), "shin.R": (40, -p / 2),
                            "upperarm.L": (35, p), "upperarm.R": (35, 0), "spine": (6, 0)})
    _dongu(arm, "Idle", 48, {"spine": (2, 0), "head": (3, p / 3), "upperarm.L": (2, 0), "upperarm.R": (2, p)})
    return _disa_aktar(hedef / "karakterler" / f"{ad}.glb")


def proxy_at(hedef: Path) -> Path:
    bpy = _sifirla()
    arm, _ = _iskelet_ve_govde("proxy_at", _kemikler_at(),
                               {"body": 0.34, "neck": 0.16, "head": 0.12, "leg.FL": 0.07, "leg.FR": 0.07,
                                "leg.BL": 0.08, "leg.BR": 0.08, "tail": 0.05}, (0.22, 0.14, 0.08))
    p = math.pi
    _dongu(arm, "Gallop", 12, {"leg.FL": (40, 0), "leg.FR": (40, 0.6), "leg.BL": (38, p), "leg.BR": (38, p + 0.6),
                               "neck": (8, p / 2), "body": (4, 0)})
    _dongu(arm, "Idle", 48, {"neck": (4, 0), "tail": (10, p / 2)})
    del bpy
    return _disa_aktar(hedef / "hayvanlar" / "proxy_at.glb")


def proxy_gemi(hedef: Path) -> Path:
    """Test gemisi (yalnız deniz seti testi için): gövde + direk + yelken bloğu, 30 m (kaynak_turu=test_proxy)."""
    bpy = _sifirla()
    import bmesh
    me = bpy.data.meshes.new("proxy_gemi")
    bm = bmesh.new()
    for (sx, sy, sz), (x, y, z) in (((7, 30, 4), (0, 0, 2)), ((0.6, 0.6, 18), (0, 2, 13)), ((10, 0.3, 9), (0, 2, 14))):
        geo = bmesh.ops.create_cube(bm, size=1.0)
        for v in geo["verts"]:
            v.co = (v.co.x * sx + x, v.co.y * sy + y, v.co.z * sz + z)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("proxy_gemi", me)
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new("gemi")
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.25, 0.16, 0.09, 1)
    me.materials.append(m)
    yol = hedef / "deniz_gemi" / "proxy_gemi.glb"
    yol.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(yol), export_format="GLB")
    return yol


def _disa_aktar(yol: Path) -> Path:
    bpy = _bpy()
    yol.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(yol), export_format="GLB", export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_apply=False)
    return yol


def kutuphane_kur(hedef: Path) -> dict:
    """Test kütüphanesi: 3 proxy insan varyantı + proxy at + depodaki gerçek PBR doku setleri (bağlantı)."""
    from motor.sahne3d import varlik_deposu as vd
    hedef = Path(hedef)
    hedef.mkdir(parents=True, exist_ok=True)
    uretilen = [proxy_insan("proxy_a", hedef, 1.80, 0.22, (0.35, 0.28, 0.22)),
                proxy_insan("proxy_b", hedef, 1.72, 0.20, (0.25, 0.27, 0.30)),
                proxy_insan("proxy_c", hedef, 1.86, 0.24, (0.40, 0.34, 0.26)),
                proxy_at(hedef), proxy_gemi(hedef)]
    (hedef / "dokular_pbr").mkdir(exist_ok=True)
    for d in sorted((vd.KOK / "dokular_pbr").iterdir()) if (vd.KOK / "dokular_pbr").exists() else []:
        if d.is_dir() and not (hedef / "dokular_pbr" / d.name).exists():
            (hedef / "dokular_pbr" / d.name).symlink_to(d.resolve(), target_is_directory=True)
    kayitlar = []
    for v in vd.tara(hedef):
        if v["kategori"] in ("karakterler", "hayvanlar", "deniz_gemi"):
            v = dict(v, kaynak_turu="test_proxy", kaynak="motor/sahne3d/test_proxy.py")
        kayitlar.append(v)
    (hedef / "kayit.json").write_text(json.dumps({"surum": 1, "varliklar": kayitlar}, ensure_ascii=False, indent=1))
    return {"kok": str(hedef), "uretilen": [str(p) for p in uretilen], "varlik": len(kayitlar)}


if __name__ == "__main__":
    print(json.dumps(kutuphane_kur(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/f76b_proxy_kutuphane")),
                     ensure_ascii=False, indent=1))
