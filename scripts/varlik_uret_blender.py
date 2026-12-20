#!/usr/bin/env python3
"""Faz-76F — yedek varlık üretici (Blender). İndirici bir rolün (insan / mizrak / gemi) hiçbir açık kaynağına
ulaşamazsa Colab akışı durmasın diye o rolün modelini Blender'da üretir ve .glb olarak kaydeder:

  * sovalye  → karakterler/sovalye_uretim.glb   (zırhlı şövalye: Skin+Subsurf gövde, eğimli/bevel zırh plakaları,
                                                 kumaş cübbe; mixamo adlı 22 kemiklik iskelet + ağırlıklar)
  * mizrak   → silah_kusatma/mizrak_uretim.glb  (dişbudak sap, yaprak biçimli çelik uç, yuva ve dip demiri)
  * gemi     → deniz_gemi/kalyon_uretim.glb     (loft gövde + kaplama, baş/kıç kasarası, 3 direk, şişkin yelkenler,
                                                 halatlar; 30 m)

Malzemeler: çelik / ahşap / kumaş (+ deri) için numpy ile üretilmiş 2K PBR dokular (albedo, normal, roughness),
.glb içine gömülü. Animasyon döngüleri (Walk/Run/Idle) sahne motorunda iskelete göre üretilir (insansi_dongu).

  python3 scripts/varlik_uret_blender.py --rol sovalye --cikti assets/3d_library   (bpy modülü)
  blender -b -P scripts/varlik_uret_blender.py -- --rol gemi --cikti assets/3d_library   (Blender ikilisi)

Not: bunlar elle modellenmiş/taranmış varlıkların yerine geçmez; kayıtta kaynak_turu="uretim_yedek" yazılır ve
rapor bunu açıkça gösterir.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np

HEDEF = {"sovalye": ("karakterler", "sovalye_uretim"), "mizrak": ("silah_kusatma", "mizrak_uretim"),
         "gemi": ("deniz_gemi", "kalyon_uretim")}
ROL_ICIN = {"insan": "sovalye", "mizrak": "mizrak", "gemi": "gemi"}


# ------------------------------------------------------------------ prosedürel 2K PBR dokular (numpy)
def _gurultu(n: int, olcek: int, rng) -> np.ndarray:
    """Değer gürültüsü (çift doğrusal büyütme), [0,1]."""
    k = max(2, n // olcek)
    g = rng.random((k + 1, k + 1))
    x = np.linspace(0, k, n, endpoint=False)
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    a = g[i][:, i] * (1 - f)[None, :] + g[i][:, i + 1] * f[None, :]
    b = g[i + 1][:, i] * (1 - f)[None, :] + g[i + 1][:, i + 1] * f[None, :]
    return a * (1 - f)[:, None] + b * f[:, None]


def _fbm(n, rng, oktav=5, taban=4):
    s, a, t = np.zeros((n, n)), 1.0, 0.0
    for o in range(oktav):
        s += a * _gurultu(n, max(2, n // (taban * 2 ** o)), rng)
        t += a
        a *= 0.5
    return s / t


def _normal(h: np.ndarray, guc: float) -> np.ndarray:
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * guc
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * guc
    nz = np.ones_like(h)
    L = np.sqrt(gx * gx + gy * gy + nz * nz)
    return np.stack([(-gx / L) * 0.5 + 0.5, (gy / L) * 0.5 + 0.5, (nz / L) * 0.5 + 0.5], -1)


def doku_seti(tur: str, n: int, tohum: int = 7, renk=None) -> dict:
    """tur: celik | ahsap | kumas | deri | yelken → {'albedo','normal','roughness'} float32 (n,n,3) ∈ [0,1]."""
    rng = np.random.default_rng(tohum)
    y, x = np.mgrid[0:n, 0:n] / n
    if tur == "celik":
        cizik = _gurultu(n, max(2, n // 512), rng)[:, :1].repeat(n, 1) * 0.5 + _fbm(n, rng) * 0.5   # fırçalanmış
        kir = _fbm(n, rng, 4, 2)
        h = 0.6 * cizik + 0.4 * kir
        a = np.clip(0.50 + 0.12 * (cizik - 0.5) - 0.18 * np.clip(kir - 0.55, 0, 1), 0, 1)
        alb = np.stack([a * 0.98, a, a * 1.03], -1)
        rough = np.clip(0.28 + 0.25 * kir + 0.08 * cizik, 0, 1)
        nrm = _normal(h, 1.5)
    elif tur == "ahsap":
        bozulma = _fbm(n, rng, 4, 3)
        hal = np.sin((y * 38 + bozulma * 5.0) * math.pi) * 0.5 + 0.5      # yıllık halkalar (lif boyunca U)
        lif = _gurultu(n, max(2, n // 256), rng)
        tahta = (np.floor(x * 6) % 2) * 0.06                                # kaplama tahtaları
        h = 0.55 * hal + 0.3 * lif + tahta
        c0, c1 = np.array(renk or (0.34, 0.21, 0.11)), np.array((0.20, 0.11, 0.05))
        t = np.clip(0.6 * hal + 0.4 * lif - tahta, 0, 1)[..., None]
        alb = c0 * (1 - t) + c1 * t
        ek = np.abs((x * 6) % 1 - 0.5) > 0.485                               # tahta derzleri
        alb[ek] *= 0.45
        rough = np.clip(0.62 + 0.2 * lif, 0, 1)
        nrm = _normal(h - ek * 0.6, 2.5)
    elif tur in ("kumas", "yelken"):
        sik = 220 if tur == "kumas" else 140
        atki = np.sin(x * sik * math.pi) ** 2
        cozgu = np.sin(y * sik * math.pi) ** 2
        dokuma = np.where((np.floor(x * sik) + np.floor(y * sik)) % 2 == 0, atki, cozgu)
        leke = _fbm(n, rng, 4, 2)
        h = 0.7 * dokuma + 0.3 * leke
        c = np.array(renk or ((0.58, 0.06, 0.05) if tur == "kumas" else (0.83, 0.79, 0.68)))
        alb = c * (0.82 + 0.18 * dokuma[..., None]) * (0.85 + 0.15 * leke[..., None])
        rough = np.clip(0.82 + 0.12 * leke, 0, 1)
        nrm = _normal(h, 1.2)
    elif tur == "deri":
        hucre = _fbm(n, rng, 5, 16)
        h = hucre
        c = np.array(renk or (0.24, 0.13, 0.07))
        alb = c * (0.75 + 0.5 * hucre[..., None])
        rough = np.clip(0.55 + 0.3 * hucre, 0, 1)
        nrm = _normal(h, 2.0)
    else:
        raise ValueError(tur)
    rough3 = np.repeat(rough[..., None], 3, -1)
    return {"albedo": np.clip(alb, 0, 1).astype(np.float32), "normal": nrm.astype(np.float32),
            "roughness": rough3.astype(np.float32)}


# ------------------------------------------------------------------ Blender yardımcıları
def _bpy():
    import bpy
    return bpy


def _sifirla():
    bpy = _bpy()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy


def _goruntu(ad: str, piksel: np.ndarray, renk_uzayi: str):
    bpy = _bpy()
    n = piksel.shape[0]
    im = bpy.data.images.new(ad, n, n, alpha=False, is_data=renk_uzayi == "Non-Color")
    im.colorspace_settings.name = renk_uzayi   # ÖNCE: renk uzayı değişimi üretilmiş tamponu sıfırlar
    rgba = np.concatenate([piksel[::-1], np.ones((n, n, 1), np.float32)], -1)   # Blender: alt satır önce
    im.pixels.foreach_set(np.ascontiguousarray(rgba, np.float32).ravel())
    im.update()
    im.file_format = "JPEG"
    im.pack()
    return im


def malzeme(ad: str, tur: str, n: int, metal: float = 0.0, renk=None, tohum: int = 7, olcek: float = 1.0):
    bpy = _bpy()
    d = doku_seti(tur, n, tohum, renk)
    m = bpy.data.materials.new(ad)
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Metallic"].default_value = metal
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (olcek, olcek, olcek)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    def tex(harita, uzay):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _goruntu(f"{ad}_{harita}", d[harita], uzay)
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t
    nt.links.new(tex("albedo", "sRGB").outputs["Color"], b.inputs["Base Color"])
    # glTF metallicRoughness düzeni: G = pürüz, B = metal (dışa aktarıcı kanalları doğrudan kullanır)
    d["roughness"][..., 0] = 1.0
    d["roughness"][..., 2] = metal
    ayir = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex("roughness", "Non-Color").outputs["Color"], ayir.inputs["Color"])
    nt.links.new(ayir.outputs["Green"], b.inputs["Roughness"])
    nt.links.new(ayir.outputs["Blue"], b.inputs["Metallic"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex("normal", "Non-Color").outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def _nesne(ad, me):
    bpy = _bpy()
    o = bpy.data.objects.new(ad, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _uygula(o, *mods):
    """Değiştiricileri ekleyip uygula (depsgraph üzerinden; bağlam gerektirmez)."""
    bpy = _bpy()
    for tur, ayar in mods:
        m = o.modifiers.new(tur.lower(), tur)
        for k, v in ayar.items():
            setattr(m, k, v)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    eski = o.data
    o.data = me
    if eski.users == 0:
        bpy.data.meshes.remove(eski)
    return o


def _uv_ve_yumusat(o, malz):
    """Kutu izdüşümlü UV (dünya ölçekli: doku yoğunluğu sabit) + Shade Smooth + malzeme."""
    import bmesh
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        nx, ny, nz = (abs(c) for c in f.normal)
        for l in f.loops:
            p = o.matrix_world @ l.vert.co
            if nz >= nx and nz >= ny:
                l[uv].uv = (p.x, p.y)
            elif nx >= ny:
                l[uv].uv = (p.y, p.z)
            else:
                l[uv].uv = (p.x, p.z)
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.materials.clear()
    me.materials.append(malz)
    return o


def _ilkel(tur: str, ad: str, **k):
    """bmesh ilkel → nesne (ops bağlamı gerektirmez)."""
    import bmesh
    bpy = _bpy()
    bm = bmesh.new()
    if tur == "kure":
        bmesh.ops.create_uvsphere(bm, u_segments=k.get("u", 32), v_segments=k.get("v", 16), radius=1.0)
    elif tur == "silindir":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=k.get("seg", 32), radius1=k.get("r1", 1.0),
                              radius2=k.get("r2", 1.0), depth=1.0)
    elif tur == "kutu":
        bmesh.ops.create_cube(bm, size=1.0)
    me = bpy.data.meshes.new(ad)
    bm.to_mesh(me)
    bm.free()
    return _nesne(ad, me)


def _yerlestir(o, konum=(0, 0, 0), olcek=(1, 1, 1), don=(0, 0, 0)):
    o.location, o.scale, o.rotation_euler = konum, olcek, don
    _bpy().context.view_layer.update()
    o.data.transform(o.matrix_world)
    o.location, o.scale, o.rotation_euler = (0, 0, 0), (1, 1, 1), (0, 0, 0)
    return o


def _birlestir(parcalar, ad):
    """Aynı malzemeli parçaları tek ağda birleştir (bmesh; bağlam gerektirmez)."""
    import bmesh
    bpy = _bpy()
    bm = bmesh.new()
    for o in parcalar:
        bm.from_mesh(o.data)
    me = bpy.data.meshes.new(ad)
    bm.to_mesh(me)
    bm.free()
    for o in parcalar:
        bpy.data.objects.remove(o)
    return _nesne(ad, me)


def _disa_aktar(yol: Path):
    bpy = _bpy()
    yol.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(yol), export_format="GLB", export_image_format="JPEG",
                              export_jpeg_quality=90, export_apply=False, export_animations=False, export_skins=True)
    return yol


# ------------------------------------------------------------------ şövalye (mixamo adlı iskelet)
KEMIKLER = [   # (ad, baş, uç, ebeveyn) — model +Y'ye bakar, ayak tabanı Z=0, boy 1.82 m
    ("mixamorig:Hips", (0, 0, 0.98), (0, 0, 1.10), None),
    ("mixamorig:Spine", (0, 0, 1.10), (0, 0, 1.24), "mixamorig:Hips"),
    ("mixamorig:Spine1", (0, 0, 1.24), (0, 0, 1.36), "mixamorig:Spine"),
    ("mixamorig:Spine2", (0, 0, 1.36), (0, 0, 1.50), "mixamorig:Spine1"),
    ("mixamorig:Neck", (0, 0, 1.50), (0, 0.01, 1.60), "mixamorig:Spine2"),
    ("mixamorig:Head", (0, 0.01, 1.60), (0, 0.01, 1.82), "mixamorig:Neck"),
]
for _s, _x in (("Left", 1), ("Right", -1)):
    KEMIKLER += [
        (f"mixamorig:{_s}UpLeg", (0.10 * _x, 0, 0.95), (0.105 * _x, 0.0, 0.52), "mixamorig:Hips"),
        (f"mixamorig:{_s}Leg", (0.105 * _x, 0.0, 0.52), (0.11 * _x, -0.02, 0.09), f"mixamorig:{_s}UpLeg"),
        (f"mixamorig:{_s}Foot", (0.11 * _x, -0.02, 0.09), (0.11 * _x, 0.13, 0.03), f"mixamorig:{_s}Leg"),
        (f"mixamorig:{_s}Shoulder", (0.05 * _x, 0, 1.46), (0.18 * _x, 0, 1.46), "mixamorig:Spine2"),
        (f"mixamorig:{_s}Arm", (0.19 * _x, 0, 1.45), (0.25 * _x, 0.0, 1.17), f"mixamorig:{_s}Shoulder"),
        (f"mixamorig:{_s}ForeArm", (0.25 * _x, 0.0, 1.17), (0.28 * _x, 0.03, 0.92), f"mixamorig:{_s}Arm"),
        (f"mixamorig:{_s}Hand", (0.28 * _x, 0.03, 0.92), (0.29 * _x, 0.05, 0.80), f"mixamorig:{_s}ForeArm"),
    ]


def _iskelet():
    bpy = _bpy()
    ad_ = bpy.data.armatures.new("Armature")
    arm = _nesne("Armature", ad_)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for ad, h, t, p in KEMIKLER:
        b = ad_.edit_bones.new(ad)
        b.head, b.tail = h, t
        if p:
            b.parent = ad_.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def _kemik_parcasi(o, kemik):
    """Sert zırh plakası: tüm köşeler tek kemiğe (ağırlık 1)."""
    g = o.vertex_groups.new(name=kemik)
    g.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")


def _govde_agirliklari(o):
    """Yumuşak gövde: her köşe en yakın iki kemik parçasına (uzaklık tersiyle) ağırlıklanır."""
    from mathutils import Vector
    from mathutils.geometry import intersect_point_line
    seg = [(ad, Vector(h), Vector(t)) for ad, h, t, _ in KEMIKLER if "Shoulder" not in ad]
    gruplar = {ad: o.vertex_groups.new(name=ad) for ad, *_ in seg}
    for v in o.data.vertices:
        d = []
        for ad, h, t in seg:
            p, f = intersect_point_line(v.co, h, t)
            f = min(1.0, max(0.0, f))
            d.append(((v.co - (h + (t - h) * f)).length, ad))
        d.sort()
        (d0, a0), (d1, a1) = d[0], d[1]
        w0 = 1.0 / max(d0, 1e-3) ** 3
        w1 = 1.0 / max(d1, 1e-3) ** 3
        if d1 > 2.2 * d0 + 0.02:
            w1 = 0.0
        s = w0 + w1
        gruplar[a0].add([v.index], w0 / s, "REPLACE")
        if w1:
            gruplar[a1].add([v.index], w1 / s, "REPLACE")


def sovalye(kok: Path, n: int = 2048) -> Path:
    bpy = _sifirla()
    import bmesh
    celik = malzeme("celik_zirh", "celik", n, metal=1.0, tohum=3, olcek=2.0)
    kumas = malzeme("kumas_cubbe", "kumas", n, tohum=5, renk=(0.62, 0.07, 0.05), olcek=1.5)
    deri = malzeme("deri_kemer", "deri", n, tohum=9, olcek=2.0)
    zincir = malzeme("zincir_zirh", "celik", n, metal=0.9, tohum=11, olcek=12.0)
    # 1) gövde (zincir zırh altlığı): iskelet grafından Skin + Subsurf → organik, kapalı ağ
    noktalar = {"kalca": (0, 0, 0.98), "bel": (0, 0, 1.16), "gogus": (0, 0, 1.36), "omuz": (0, 0, 1.47),
                "boyun": (0, 0.01, 1.56), "bas": (0, 0.02, 1.66), "tepe": (0, 0.02, 1.79)}
    yaricap = {"kalca": (0.16, 0.11), "bel": (0.14, 0.10), "gogus": (0.17, 0.115), "omuz": (0.13, 0.09),
               "boyun": (0.055, 0.055), "bas": (0.095, 0.105), "tepe": (0.075, 0.085)}
    kenar = [("kalca", "bel"), ("bel", "gogus"), ("gogus", "omuz"), ("omuz", "boyun"), ("boyun", "bas"), ("bas", "tepe")]
    for s, x in (("L", 1), ("R", -1)):
        noktalar.update({f"kalca{s}": (0.10 * x, 0, 0.94), f"diz{s}": (0.105 * x, 0.01, 0.52),
                         f"bilek{s}": (0.11 * x, -0.02, 0.09), f"parmak{s}": (0.11 * x, 0.14, 0.04),
                         f"omuz{s}": (0.19 * x, 0, 1.45), f"dirsek{s}": (0.25 * x, 0, 1.17),
                         f"elbilek{s}": (0.28 * x, 0.03, 0.92), f"el{s}": (0.29 * x, 0.05, 0.81)})
        yaricap.update({f"kalca{s}": (0.085, 0.085), f"diz{s}": (0.058, 0.06), f"bilek{s}": (0.042, 0.045),
                        f"parmak{s}": (0.04, 0.03), f"omuz{s}": (0.058, 0.058), f"dirsek{s}": (0.045, 0.045),
                        f"elbilek{s}": (0.035, 0.03), f"el{s}": (0.04, 0.02)})
        kenar += [("kalca", f"kalca{s}"), (f"kalca{s}", f"diz{s}"), (f"diz{s}", f"bilek{s}"),
                  (f"bilek{s}", f"parmak{s}"), ("omuz", f"omuz{s}"), (f"omuz{s}", f"dirsek{s}"),
                  (f"dirsek{s}", f"elbilek{s}"), (f"elbilek{s}", f"el{s}")]
    adlar = list(noktalar)
    me = bpy.data.meshes.new("govde")
    me.from_pydata([noktalar[a] for a in adlar], [(adlar.index(a), adlar.index(b)) for a, b in kenar], [])
    govde = _nesne("govde", me)
    govde.modifiers.new("skin", "SKIN")
    for i, a in enumerate(adlar):
        me.skin_vertices[0].data[i].radius = yaricap[a]
    me.skin_vertices[0].data[0].use_root = True
    _uygula(govde, ("SUBSURF", {"levels": 2}))   # Skin + Subsurf birlikte uygulanır
    _uv_ve_yumusat(govde, zincir)
    parcalar = []   # (nesne, kemik, malzeme)

    def plaka(o, kemik, m, bevel=0.006, sub=1):
        mods = [("SOLIDIFY", {"thickness": 0.012, "offset": 1.0})] if o.get("kabuk") else []
        mods += [("BEVEL", {"width": bevel, "segments": 2, "limit_method": "ANGLE"}), ("SUBSURF", {"levels": sub})]
        _uygula(o, *mods)
        _uv_ve_yumusat(o, m)
        parcalar.append((o, kemik, m))
    # 2) zırh: miğfer (büyük miğfer + vizör yarığı + tepe), göğüslük, omuzluk, kolluk, dizlik, baldırlık, eldiven
    h = _yerlestir(_ilkel("silindir", "migfer", seg=40, r1=1.0, r2=0.86), (0, 0.02, 1.71), (0.118, 0.13, 0.25))
    plaka(h, "mixamorig:Head", celik)
    t = _yerlestir(_ilkel("kure", "migfer_tepe", u=40, v=20), (0, 0.02, 1.835), (0.103, 0.114, 0.05))
    plaka(t, "mixamorig:Head", celik)
    for z in (1.725, 1.695):   # vizör yarıkları (koyu deri ile içerisi kararır)
        v = _yerlestir(_ilkel("kutu", "vizor"), (0, 0.142, z), (0.17, 0.012, 0.011))
        plaka(v, "mixamorig:Head", deri, bevel=0.002, sub=0)
    g = _yerlestir(_ilkel("kure", "gogusluk", u=48, v=24), (0, 0.025, 1.30), (0.185, 0.135, 0.25))
    g["kabuk"] = True
    plaka(g, "mixamorig:Spine1", celik)
    for s, x in (("Left", 1), ("Right", -1)):
        o = _yerlestir(_ilkel("kure", f"omuzluk_{s}", u=32, v=16), (0.20 * x, 0, 1.45), (0.09, 0.095, 0.07))
        plaka(o, f"mixamorig:{s}Arm", celik)
        for kemik, merkez, r, boy in ((f"mixamorig:{s}Arm", (0.225 * x, 0, 1.30), 0.056, 0.20),
                                      (f"mixamorig:{s}ForeArm", (0.265 * x, 0.015, 1.04), 0.048, 0.22),
                                      (f"mixamorig:{s}UpLeg", (0.103 * x, 0.005, 0.74), 0.092, 0.34),
                                      (f"mixamorig:{s}Leg", (0.108 * x, -0.005, 0.30), 0.066, 0.36)):
            a = Vector_(kemik)
            c = _yerlestir(_ilkel("silindir", f"plaka_{kemik}", seg=32, r1=r, r2=r * 0.86),
                           merkez, (1.0, 1.0, boy), (a, 0, 0))
            plaka(c, kemik, celik)
        d = _yerlestir(_ilkel("kure", f"dizlik_{s}", u=24, v=12), (0.105 * x, 0.045, 0.53), (0.065, 0.05, 0.065))
        plaka(d, f"mixamorig:{s}Leg", celik)
        e = _yerlestir(_ilkel("kure", f"eldiven_{s}", u=24, v=12), (0.29 * x, 0.05, 0.84), (0.045, 0.035, 0.07))
        plaka(e, f"mixamorig:{s}Hand", celik)
        ay = _yerlestir(_ilkel("kure", f"solleret_{s}", u=24, v=12), (0.11 * x, 0.05, 0.05), (0.055, 0.12, 0.05))
        plaka(ay, f"mixamorig:{s}Foot", celik)
    # 3) kumaş cübbe (önde/arkada etek parçaları, haç amblemi) + deri kemer
    for y, ad in ((0.14, "cubbe_on"), (-0.13, "cubbe_arka")):
        c = _yerlestir(_ilkel("kutu", ad), (0, y, 0.86), (0.30, 0.012, 0.40))
        _uygula(c, ("SUBSURF", {"levels": 2, "subdivision_type": "SIMPLE"}))
        bm = bmesh.new()
        bm.from_mesh(c.data)
        for v in bm.verts:   # kıvrımlar
            v.co.y += 0.012 * math.sin(v.co.x * 60) * (1.06 - v.co.z) * (1 if y > 0 else -1)
        bm.to_mesh(c.data)
        bm.free()
        c["kabuk"] = False
        plaka(c, "mixamorig:Hips", kumas, bevel=0.003, sub=1)
    k = _yerlestir(_ilkel("silindir", "kemer", seg=48, r1=1.0, r2=1.0), (0, 0, 1.06), (0.165, 0.125, 0.05))
    plaka(k, "mixamorig:Hips", deri, bevel=0.004)
    # 4) iskelet + ağırlıklar + Armature değiştiricisi
    arm = _iskelet()
    _govde_agirliklari(govde)
    hepsi = [govde]
    for o, kemik, _ in parcalar:
        _kemik_parcasi(o, kemik)
        hepsi.append(o)
    for o in hepsi:
        o.parent = arm
        m = o.modifiers.new("Armature", "ARMATURE")
        m.object = arm
    yol = Path(kok) / HEDEF["sovalye"][0] / f"{HEDEF['sovalye'][1]}.glb"
    return _disa_aktar(yol)


def Vector_(kemik: str) -> float:
    """Kol/bacak plakasının yatıklığı (kemik eğimine yaklaşık): x ekseni etrafında radyan."""
    return 0.0 if "Leg" in kemik else -0.06


# ------------------------------------------------------------------ mızrak
def mizrak(kok: Path, n: int = 2048) -> Path:
    bpy = _sifirla()
    import bmesh
    ahsap = malzeme("disbudak_sap", "ahsap", n, renk=(0.45, 0.32, 0.18), tohum=4, olcek=6.0)
    celik = malzeme("celik_uc", "celik", n, metal=1.0, tohum=6, olcek=6.0)
    deri = malzeme("deri_sargi", "deri", n, tohum=8, olcek=8.0)
    sap = _yerlestir(_ilkel("silindir", "sap", seg=24, r1=0.017, r2=0.014), (0, 0, 1.30), (1, 1, 2.6))
    _uygula(sap, ("BEVEL", {"width": 0.003, "segments": 2}), ("SUBSURF", {"levels": 1}))
    _uv_ve_yumusat(sap, ahsap)
    # yaprak biçimli uç: elmas kesitli, ortası kalın, kenarları keskin
    bm = bmesh.new()
    L, W, T = 0.36, 0.055, 0.012
    profil = [(0.0, 0.010), (0.05, 0.035), (0.12, W), (0.20, 0.045), (0.30, 0.020), (L, 0.0)]
    halka = []
    for z, w in profil:
        halka.append([bm.verts.new((sx * w, sy * (T if w > 0.012 else 0.004), 2.6 + z))
                      for sx, sy in ((1, 0), (0, 1), (-1, 0), (0, -1))])
    for a, b in zip(halka, halka[1:]):
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    bm.faces.new(halka[0][::-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new("uc")
    bm.to_mesh(me)
    bm.free()
    uc = _nesne("uc", me)
    _uygula(uc, ("SUBSURF", {"levels": 2}))
    _uv_ve_yumusat(uc, celik)
    yuva = _yerlestir(_ilkel("silindir", "yuva", seg=24, r1=0.021, r2=0.013), (0, 0, 2.55), (1, 1, 0.12))
    _uygula(yuva, ("BEVEL", {"width": 0.002, "segments": 2}))
    _uv_ve_yumusat(yuva, celik)
    dip = _yerlestir(_ilkel("silindir", "dip_demiri", seg=24, r1=0.006, r2=0.018), (0, 0, 0.04), (1, 1, 0.08))
    _uv_ve_yumusat(dip, celik)
    sargi = _yerlestir(_ilkel("silindir", "sargi", seg=24, r1=0.0185, r2=0.0185), (0, 0, 1.25), (1, 1, 0.30))
    _uygula(sargi, ("BEVEL", {"width": 0.002, "segments": 2}))
    _uv_ve_yumusat(sargi, deri)
    yol = Path(kok) / HEDEF["mizrak"][0] / f"{HEDEF['mizrak'][1]}.glb"
    return _disa_aktar(yol)


# ------------------------------------------------------------------ yelkenli tarihî gemi (kalyon)
def gemi(kok: Path, n: int = 2048) -> Path:
    bpy = _sifirla()
    import bmesh
    kaplama = malzeme("mese_kaplama", "ahsap", n, renk=(0.30, 0.19, 0.10), tohum=12, olcek=0.6)
    guverte = malzeme("guverte", "ahsap", n, renk=(0.47, 0.35, 0.22), tohum=13, olcek=0.8)
    direk_m = malzeme("direk", "ahsap", n, renk=(0.36, 0.24, 0.13), tohum=14, olcek=1.5)
    yelken = malzeme("yelken_bezi", "yelken", n, tohum=15, olcek=0.5)
    halat = malzeme("kendir_halat", "deri", n, renk=(0.30, 0.25, 0.17), tohum=16, olcek=20.0)
    L, B, D = 30.0, 8.0, 5.0
    # 1) gövde: istasyonlar boyunca U kesitler (loft) — baş sivri, kıç dolgun, borda yayı (sheer)
    ist, nk = 40, 18
    bm = bmesh.new()
    satir = []
    for i in range(ist + 1):
        u = i / ist                       # 0: kıç, 1: baş
        y = (u - 0.5) * L
        gen = B / 2 * (math.sin(math.pi * min(1.0, u * 1.15)) ** 0.55 if u < 0.87 else
                       math.sin(math.pi * min(1.0, u * 1.15)) ** 0.55 * max(0.04, (1 - u) / 0.13))
        gen = max(gen, 0.08)
        ust = D + 1.6 * (2 * u - 1) ** 2 + (0.8 if u < 0.18 else 0.0)   # sheer + kıç yükselmesi
        alt = 0.15 + 1.2 * (2 * u - 1) ** 4
        s = []
        for j in range(nk + 1):
            a = math.pi * j / nk              # sancak üst → omurga → iskele üst
            x = gen * math.cos(a)
            z = alt + (ust - alt) * (1 - math.sin(a) ** 1.6)
            s.append(bm.verts.new((x, y, z)))
        satir.append(s)
    for a, b in zip(satir, satir[1:]):
        for j in range(nk):
            bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
    me = bpy.data.meshes.new("govde")
    bm.to_mesh(me)
    bm.free()
    govde = _nesne("govde", me)
    _uygula(govde, ("SOLIDIFY", {"thickness": 0.18, "offset": 1.0}), ("SUBSURF", {"levels": 1}))
    _uv_ve_yumusat(govde, kaplama)
    # 2) güverte + kasaralar + küpeşte
    g = _yerlestir(_ilkel("kutu", "guverte"), (0, 0, D - 0.3), (B * 0.9, L * 0.86, 0.15))
    _uv_ve_yumusat(g, guverte)
    for y, uz, h, ad in ((-L * 0.36, L * 0.22, 2.4, "kic_kasarasi"), (L * 0.33, L * 0.14, 1.8, "bas_kasarasi")):
        k = _yerlestir(_ilkel("kutu", ad), (0, y, D + h / 2 + (0.6 if y < 0 else 1.0)), (B * 0.78, uz, h))
        _uygula(k, ("BEVEL", {"width": 0.08, "segments": 3}))
        _uv_ve_yumusat(k, kaplama)
    for x in (-1, 1):
        r = _yerlestir(_ilkel("kutu", "kupeste"), (x * B * 0.44, 0, D + 0.55), (0.12, L * 0.62, 0.9))
        _uygula(r, ("BEVEL", {"width": 0.03, "segments": 2}))
        _uv_ve_yumusat(r, kaplama)
    # top lumbarları (koyu kare açıklıklar) — borda boyunca
    for x in (-1, 1):
        for i in range(7):
            p = _yerlestir(_ilkel("kutu", "lumbar"), (x * B * 0.47, -L * 0.25 + i * 2.6, D - 1.4), (0.08, 0.55, 0.5))
            _uv_ve_yumusat(p, halat)
    # 3) direkler, serenler, şişkin yelkenler, halatlar, bayrak
    direkler = [(-L * 0.26, 17.0), (L * 0.02, 22.0), (L * 0.27, 18.0)]
    for i, (y, h) in enumerate(direkler):
        d = _yerlestir(_ilkel("silindir", f"direk_{i}", seg=20, r1=0.32, r2=0.16), (0, y, D + h / 2), (1, 1, h))
        _uv_ve_yumusat(d, direk_m)
        for k, (z, gen) in enumerate(((D + h * 0.42, 9.5), (D + h * 0.78, 6.5))):
            s = _yerlestir(_ilkel("silindir", f"seren_{i}_{k}", seg=12, r1=0.14, r2=0.14), (0, y, z),
                           (1, 1, gen), (0, math.pi / 2, 0))
            _uv_ve_yumusat(s, direk_m)
            # yelken: seren altından inen, rüzgârla +Y'ye şişen ızgara
            yh = h * (0.32 if k == 0 else 0.30)
            nx, nz = 16, 12
            bmy = bmesh.new()
            vs = [[bmy.verts.new(((a / nx - 0.5) * gen * (0.96 - 0.08 * (b / nz)),
                                  y + 1.6 * math.sin(math.pi * a / nx) * math.sin(math.pi * (0.15 + 0.85 * b / nz)),
                                  z - 0.2 - yh * b / nz)) for a in range(nx + 1)] for b in range(nz + 1)]
            for b in range(nz):
                for a in range(nx):
                    bmy.faces.new((vs[b][a], vs[b][a + 1], vs[b + 1][a + 1], vs[b + 1][a]))
            mey = bpy.data.meshes.new("yelken")
            bmy.to_mesh(mey)
            bmy.free()
            yo = _nesne(f"yelken_{i}_{k}", mey)
            _uygula(yo, ("SOLIDIFY", {"thickness": 0.03}), ("SUBSURF", {"levels": 1}))
            _uv_ve_yumusat(yo, yelken)
        # çarmıh halatları (direk tepesinden iki bordaya)
        for x in (-1, 1):
            for j in range(4):
                bas = (0, y, D + h * 0.95)
                son = (x * B * 0.46, y - 2.0 + j * 1.3, D + 0.6)
                dx, dy, dz = son[0] - bas[0], son[1] - bas[1], son[2] - bas[2]
                uz = math.sqrt(dx * dx + dy * dy + dz * dz)
                from mathutils import Vector
                c = _ilkel("silindir", "halat", seg=6, r1=0.025, r2=0.025)
                don = Vector((0, 0, 1)).rotation_difference(Vector((dx, dy, dz)) / uz).to_euler()
                _yerlestir(c, ((bas[0] + son[0]) / 2, (bas[1] + son[1]) / 2, (bas[2] + son[2]) / 2), (1, 1, uz),
                           tuple(don))
                _uv_ve_yumusat(c, halat)
    # baş bodoslaması (cıvadra)
    cv = _yerlestir(_ilkel("silindir", "civadra", seg=12, r1=0.22, r2=0.1), (0, L * 0.55, D + 2.4),
                    (1, 1, 9.0), (math.radians(-62), 0, 0))
    _uv_ve_yumusat(cv, direk_m)
    yol = Path(kok) / HEDEF["gemi"][0] / f"{HEDEF['gemi'][1]}.glb"
    return _disa_aktar(yol)


URETICI = {"sovalye": sovalye, "mizrak": mizrak, "gemi": gemi}


def uret(rol: str, kok: Path, n: int = 2048) -> Path:
    """rol: sovalye | mizrak | gemi (ya da insan/mizrak/gemi)."""
    return URETICI[ROL_ICIN.get(rol, rol)](Path(kok), n)


def main(argv=None) -> int:
    if argv is None:
        argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rol", required=True, choices=sorted(set(URETICI) | set(ROL_ICIN)))
    ap.add_argument("--cikti", type=Path, required=True, help="kütüphane kökü (assets/3d_library)")
    ap.add_argument("--doku", type=int, default=2048, help="doku çözünürlüğü (px)")
    a = ap.parse_args(argv)
    p = uret(a.rol, a.cikti, a.doku)
    print(f"URETILDI {p}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
