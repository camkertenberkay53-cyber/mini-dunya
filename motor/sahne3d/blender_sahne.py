"""Faz-76B — Blender (bpy 5.3) sahne kurucu ve render'ı. render_blender.py'nin hazırladığı is.json ile çalışır.

    python3 motor/sahne3d/blender_sahne.py is.json                 # bpy Python modülü (bu ortam)
    blender -b --factory-startup -P motor/sahne3d/blender_sahne.py -- is.json   # Blender ikilisi (GPU/Colab)

Bu dosya kendi kendine yeter (depo modüllerini içe aktarmaz): bütün kurallar/varlık yolları is.json'dadır.
Kurulan: set (arazi/sur/saray) + PBR malzemeler, AgX renk yönetimi, alçak ters güneş/pencere ışığı + hacimsel sis,
telefoto kamera yönetmeni (DOF, el kamerası salınımı, marker'larla kesme), rüzgâr alanı, kumaş sancak/perde,
toz/kıvılcım/kırpıntı parçacıkları, araziye oturan kalabalık (NLA zaman kaydırma). Çıktı: kareler + rapor.json."""
from __future__ import annotations

import json
import math
import os
import random
import re
import sys
import time
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector, noise


T0 = time.time()


# ================================================================== genel
def animasyon_adi_sec(adlar, adaylar, kati=False):
    """Blender betiğinin bağımsız çalışması için eylem tipine göre yerel klip seçici."""
    norm = lambda x: str(x).casefold().replace(" ", "").replace("_", "").replace("-", "")
    sirali = sorted(adlar)
    for aday in adaylar:
        hedef = norm(aday)
        for ad in sirali:
            kisa = norm(ad.split("|")[-1])
            if kisa == hedef or kisa.startswith(hedef):
                return ad
    if kati:
        return None
    istek = " ".join(norm(x) for x in adaylar)
    if any(x in istek for x in ("gallop", "run", "walk", "charge", "move", "march")):
        tercihler = ("gallop", "run", "walk", "march", "idle", "stand")
    elif any(x in istek for x in ("attack", "hit", "strike", "fight", "defend", "block")):
        tercihler = ("attack", "strike", "hit", "defend", "block", "idle", "stand")
    else:
        tercihler = ("idle", "stand", "walk", "run")
    for tercih in tercihler:
        for ad in sirali:
            if norm(ad.split("|")[-1]).startswith(tercih):
                return ad
    yasak = ("death", "die", "kick", "fall")
    return next((ad for ad in sirali if not any(x in norm(ad.split("|")[-1]) for x in yasak)), None)


def argv_is() -> Path:
    a = sys.argv
    a = a[a.index("--") + 1:] if "--" in a else a[1:]
    if not a:
        raise SystemExit("kullanım: blender_sahne.py is.json")
    return Path(a[0])


IS = json.loads(argv_is().read_text())
TARIF = IS["tarif"]
PROFIL = IS["profil"]
FIZ = TARIF["fizik"]
CV = TARIF["cesitlilik"]   # Faz-76C
GECE = CV["anahtar"]["tur"] == "ay"   # Faz-76C
NISAN_ORANI = float(TARIF.get("nisan_yukseklik_orani", 0.72))   # Faz-76D: kadraj üstte sancağa yer: atmosfer/coğrafya profili (cesitlilik.sahne_varyasyonu)
FPS = int(TARIF["fps"])
N = int(TARIF["olaylar"]["toplam_kare"])
RND = random.Random(int(TARIF.get("tohum", 76)))
SC = None


def _md(m: str) -> None:
    """Colab'a canlı iletilen durum satırı (render_blender '[MD]' ile başlayanları anında basar)."""
    print(f"[MD] {m}", flush=True)
RAPOR: dict = {"set": TARIF["set"], "aksiyon": TARIF["aksiyon"], "profil": PROFIL["ad"], "uyarilar": [],
               "kalabalik": [], "parcacik": [], "kumas": [], "ruzgar": [], "karakterler": [], "kameralar": []}


def sahne_hazirla():
    global SC
    bpy.ops.wm.read_factory_settings(use_empty=True)
    SC = bpy.context.scene
    SC.render.fps = FPS
    SC.frame_start, SC.frame_end = 1, N
    m = IS["motor"]
    SC.view_settings.view_transform = m["view_transform"]
    SC.view_settings.look = m["look"]
    SC.view_settings.exposure = float(TARIF["render"]["pozlama_ev"])
    if TARIF["set"] == "deniz_savasi":   # Faz-76F: açık deniz = geniş gök + beyaz yelken + su yansıması → −0.4 EV
        SC.view_settings.exposure = max(-1.5, SC.view_settings.exposure - 0.4)
    W, H = PROFIL["cozunurluk"]
    SC.render.resolution_x, SC.render.resolution_y, SC.render.resolution_percentage = W, H, 100
    SC.render.image_settings.file_format = "PNG"
    motor = PROFIL.get("motor_zorla") or PROFIL["motor"]
    SC.render.engine = motor
    _md(f"render motoru: {motor} | {W}x{H} | profil {PROFIL['ad']} | {len(IS['kareler'])} kare")
    if motor == "BLENDER_WORKBENCH":   # Faz-76B.2: CPU'da saniyeler; gerçek 3D geometri + dokular + gölge
        sh = SC.display.shading
        sh.light, sh.color_type = "STUDIO", "TEXTURE"
        sh.show_shadows, sh.show_cavity = True, False
        SC.display.render_aa = "FXAA"
    e = SC.eevee
    e.taa_render_samples = int(PROFIL["ornek"])
    e.volumetric_tile_size = str(PROFIL["hacim_karo"])
    e.volumetric_samples = int(PROFIL["hacim_ornek"])
    e.use_volumetric_shadows = bool(PROFIL.get("hacim_golge", False))
    e.volumetric_start, e.volumetric_end = 0.5, (600.0 if TARIF["set"] == "deniz_savasi" else 220.0)
    if hasattr(e, "use_volume_custom_range"):
        e.use_volume_custom_range = True
    e.use_raytracing = bool(PROFIL.get("isin_izleme", False))
    e.shadow_ray_count = int(PROFIL.get("golge_isini", 1))
    if hasattr(e, "shadow_resolution_scale"):
        e.shadow_resolution_scale = float(PROFIL.get("golge_olcek", 1.0))
    SC.render.use_motion_blur = bool(PROFIL.get("hareket_bulanikligi", False))
    SC.render.motion_blur_shutter = float(PROFIL.get("deklansor", TARIF["render"]["deklansor"]))
    if motor == "CYCLES":   # yalnız açıkça istenirse (final_cli --cycles-gpu): GPU aygıtı + T4 hız ayarı
        cy, ca = SC.cycles, IS.get("cycles") or {}
        cy.samples = int(PROFIL.get("cycles_ornek") or PROFIL["ornek"])
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = float(ca.get("adaptive_threshold", 0.05))
        cy.max_bounces = int(ca.get("max_bounces", 4))
        cy.diffuse_bounces = int(ca.get("diffuse_bounces", 2))
        cy.glossy_bounces = int(ca.get("glossy_bounces", 2))
        cy.volume_bounces = int(ca.get("volume_bounces", 1))
        cy.transmission_bounces = min(cy.transmission_bounces, cy.max_bounces)
        # Faz-77c: T4 kararlılık/hız — kaliteyi değiştirmeyen ayarlar (örnek/eşik/sekme/denoiser aynı)
        gv = IS.get("guvenli") or {}   # yeniden denemede güvenli mod (render_blender seçer; yine Cycles GPU final)
        SC.render.use_persistent_data = bool(ca.get("kalici_veri", True)) and not gv.get("kalici_veri_kapali")
        if hasattr(cy, "caustics_reflective"):
            cy.caustics_reflective = cy.caustics_refractive = False   # kostik: gürültü + süre, sahnede görünmez
        cy.blur_glossy = float(ca.get("blur_glossy", 1.0))
        cy.volume_step_rate = float(ca.get("volume_step_rate", 1.0))
        cy.volume_max_steps = int(ca.get("volume_max_steps", 1024))
        if hasattr(cy, "texture_limit_render"):
            cy.texture_limit_render = str(gv.get("doku_siniri") or ca.get("doku_siniri", "OFF"))
        if gv.get("karo"):
            cy.use_auto_tile, cy.tile_size = True, int(gv["karo"])
        aygitlar = tuple(gv.get("aygitlar") or ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"))
        pr = bpy.context.preferences.addons["cycles"].preferences
        _md(f"cihaz taraması başlıyor ({' → '.join(aygitlar)})" + (f" | güvenli mod: {gv}" if gv else ""))
        for tur in aygitlar:
            try:
                pr.compute_device_type = tur
                pr.get_devices()
                bulunan = [d.name for d in pr.devices if d.type == tur]
                _md(f"  {tur}: {', '.join(bulunan) if bulunan else 'yok'}")
                if bulunan:
                    for d in pr.devices:
                        d.use = d.type == tur
                    SC.cycles.device = "GPU"
                    RAPOR["cycles_aygit"] = tur
                    break
            except (TypeError, ValueError) as hata:
                _md(f"  {tur}: desteklenmiyor ({hata})")
                continue
        else:
            # Faz-76B.1: GPU yoksa CPU'ya AÇIKÇA geçilir (yalnız MINI_DUNYA_GPU_ZORUNLU=1 iken durur)
            if os.environ.get("MINI_DUNYA_GPU_ZORUNLU") == "1":
                raise SystemExit("Cycles GPU zorunlu (MINI_DUNYA_GPU_ZORUNLU=1) ama GPU aygıtı bulunamadı")
            SC.cycles.device = "CPU"
            RAPOR["cycles_aygit"] = "CPU (GPU bulunamadı)"
            RAPOR["uyarilar"].append("Cycles GPU aygıtı bulunamadı → CPU")
        _md(f"Cycles aygıtı: {RAPOR['cycles_aygit']} | örnek {cy.samples}")
        # gürültü giderici: OptiX aygıtında OptiX denoiser, değilse OpenImageDenoise (GPU'da)
        cy.use_denoising = True
        adaylar = [d for d in (gv.get("gurultu_giderici") or ca.get("gurultu_giderici", ["OPTIX", "OPENIMAGEDENOISE"]))
                   if d != "OPTIX" or RAPOR.get("cycles_aygit") == "OPTIX"]
        gecerli = {e.identifier for e in cy.bl_rna.properties["denoiser"].enum_items}
        cy.denoiser = next((d for d in adaylar if d in gecerli), "OPENIMAGEDENOISE")
        if hasattr(cy, "denoising_use_gpu"):
            cy.denoising_use_gpu = True
        RAPOR["cycles"] = {"ornek": cy.samples, "adaptif_esik": cy.adaptive_threshold, "denoiser": cy.denoiser,
                           "sekme": [cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.volume_bounces],
                           "kalici_veri": SC.render.use_persistent_data, "hacim_adim": cy.volume_step_rate,
                           "guvenli_mod": gv or None}


def koleksiyon(ad):
    c = bpy.data.collections.new(ad)
    SC.collection.children.link(c)
    return c


def nesne(ad, veri=None, kol=None):
    o = bpy.data.objects.new(ad, veri)
    (kol or SC.collection).objects.link(o)
    return o


def fcurve_listesi(id_):
    ad = id_.animation_data
    if not ad or not ad.action:
        return []
    from bpy_extras import anim_utils
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return list(cb.fcurves) if cb else []


def gurultu_ekle(id_, yol, guc, olcek, faz=None):
    for fc in fcurve_listesi(id_):
        if fc.data_path == yol:
            m = fc.modifiers.new("NOISE")
            m.strength, m.scale, m.phase = guc, olcek, RND.uniform(0, 100) if faz is None else faz


# ================================================================== malzeme
def _img(yol, renk=True):
    """Doku yükle. Dosya diskte yoksa çökmez: uyarı basar, rapora yazar ve 64x64 düz yedek doku üretir
    (adında 'nor' geçen → nötr normal [0.5, 0.5, 1.0] Non-Color; diğerleri → taş/toprak tonu)."""
    yol = str(yol).split("#")[0]
    if not os.path.exists(yol):
        ad = os.path.basename(yol)
        normal = "nor" in ad.lower()
        renk_d = [0.5, 0.5, 1.0, 1.0] if normal else [0.52, 0.50, 0.47, 1.0]
        mesaj = f"doku dosyası yok: {yol} → 64x64 yedek doku ({'normal' if normal else 'taş/toprak tonu'})"
        print(f"UYARI: {mesaj}", flush=True)
        RAPOR.setdefault("uyarilar", []).append(mesaj)
        RAPOR.setdefault("eksik_dokular", []).append(yol)
        yedek_ad = f"yedek_{'nor' if normal else 'renk'}_{ad}"
        im = bpy.data.images.get(yedek_ad)
        if im is None:
            im = bpy.data.images.new(yedek_ad, width=64, height=64, alpha=True)
            im.generated_type = "BLANK"
            im.generated_color = renk_d
            im.pixels.foreach_set(renk_d * (64 * 64))
        im.colorspace_settings.name = "Non-Color" if (normal or not renk) else "sRGB"
        return im
    im = bpy.data.images.load(yol, check_existing=True)
    if not renk:
        im.colorspace_settings.name = "Non-Color"
    return im


def pbr_malzeme(ad, doku: dict, karo_m: float = 4.0, renk_carp=(1, 1, 1), izdusum="BOX"):
    """Albedo + normal + roughness (arm.jpg#G → G kanalı). Kutu izdüşümü (UV'siz set geometrisinde de doğru);
    arazi için düz (XY) izdüşüm: 3 kat daha az doku okuması."""
    for k in ("albedo", "normal", "roughness"):
        if not doku.get(k):
            raise SystemExit(f"PBR doku eksik: {ad} {k}")
    m = bpy.data.materials.new(ad)
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    bsdf = n.get("Principled BSDF")
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / karo_m,) * 3
    l.new(tc.outputs["Object"], mp.inputs["Vector"])

    def tex(yol, renk):
        t = n.new("ShaderNodeTexImage")
        t.image = _img(yol, renk)
        t.projection, t.projection_blend = izdusum, 0.25
        l.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t
    a = tex(doku["albedo"], True)
    if renk_carp != (1, 1, 1):
        mx = n.new("ShaderNodeMix")
        mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
        mx.inputs["Factor"].default_value = 1.0
        l.new(a.outputs["Color"], mx.inputs["A"])
        mx.inputs["B"].default_value = (*renk_carp, 1)
        l.new(mx.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        l.new(a.outputs["Color"], bsdf.inputs["Base Color"])
    r = tex(doku["roughness"], False)
    if str(doku["roughness"]).endswith("#G"):
        sp = n.new("ShaderNodeSeparateColor")
        l.new(r.outputs["Color"], sp.inputs["Color"])
        l.new(sp.outputs["Green"], bsdf.inputs["Roughness"])
    else:
        l.new(r.outputs["Color"], bsdf.inputs["Roughness"])
    nm = n.new("ShaderNodeNormalMap")
    l.new(tex(doku["normal"], False).outputs["Color"], nm.inputs["Color"])
    nm.inputs["Strength"].default_value = 1.0
    l.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def duz_malzeme(ad, renk, puruz=0.6, isima=0.0, alfa=1.0, metal=0.0):
    m = bpy.data.materials.new(ad)
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*renk, 1)
    b.inputs["Roughness"].default_value = puruz
    b.inputs["Metallic"].default_value = metal
    if isima:
        b.inputs["Emission Color"].default_value = (*renk, 1)
        b.inputs["Emission Strength"].default_value = isima
    if alfa < 1:
        b.inputs["Alpha"].default_value = alfa
        m.surface_render_method = "BLENDED"
    m.diffuse_color = (*renk, alfa)
    return m


def puf_malzeme(ad, renk, alfa):
    """Yumuşak kenarlı toz/duman pufu: alfa = (1 - kenar)^2 · alfa (Layer Weight 'Facing'); pürüzsüz küre."""
    m = bpy.data.materials.new(ad)
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*renk, 1)
    b.inputs["Roughness"].default_value = 1.0
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    mt = nt.nodes.new("ShaderNodeMath")
    mt.operation = "SUBTRACT"
    mt.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], mt.inputs[1])
    us = nt.nodes.new("ShaderNodeMath")
    us.operation = "POWER"
    us.inputs[1].default_value = 2.0
    nt.links.new(mt.outputs[0], us.inputs[0])
    ca = nt.nodes.new("ShaderNodeMath")
    ca.operation = "MULTIPLY"
    ca.inputs[1].default_value = alfa
    nt.links.new(us.outputs[0], ca.inputs[0])
    nt.links.new(ca.outputs[0], b.inputs["Alpha"])
    m.surface_render_method = "BLENDED"
    if hasattr(m, "use_transparent_shadow"):
        m.use_transparent_shadow = True
    m.diffuse_color = (*renk, alfa)
    return m


def hacim_malzeme(ad, yogunluk, anizotropi, renk=(0.92, 0.88, 0.8)):
    m = bpy.data.materials.new(ad)
    nt = m.node_tree
    for x in list(nt.nodes):
        if x.type == "BSDF_PRINCIPLED":
            nt.nodes.remove(x)
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value = yogunluk
    v.inputs["Anisotropy"].default_value = anizotropi
    v.inputs["Color"].default_value = (*renk, 1)
    out = nt.nodes.get("Material Output")
    nt.links.new(v.outputs[0], out.inputs["Volume"])
    return m


# ================================================================== geometri
def kutu(ad, merkez, boyut, malzeme, kol=None, don=(0, 0, 0)):
    import bmesh
    me = bpy.data.meshes.new(ad)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * boyut[0], v.co.y * boyut[1], v.co.z * boyut[2]))
    bm.to_mesh(me)
    bm.free()
    me.materials.append(malzeme)
    o = nesne(ad, me, kol)
    o.location, o.rotation_euler = merkez, don
    return o


def silindir(ad, merkez, r, h, malzeme, kol=None, seg=16, r2=None):
    import bmesh
    me = bpy.data.meshes.new(ad)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(malzeme)
    o = nesne(ad, me, kol)
    o.location = (merkez[0], merkez[1], merkez[2] + h / 2)
    return o


def kure(ad, r, malzeme, seg=8):
    import bmesh
    me = bpy.data.meshes.new(ad)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1 if seg <= 6 else 2, radius=r)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(malzeme)
    return me


class Arazi:
    """Yükseklik alanı + ışın atma. h(x,y) çok oktavlı Perlin; set kenarlarında silüet tepeleri."""

    def __init__(self, ad, boyut, adim, h, malzeme):
        n = int(boyut / adim) + 1
        vs, fs = [], []
        for j in range(n):
            for i in range(n):
                x, y = -boyut / 2 + i * adim, -boyut / 2 + j * adim + 40
                vs.append((x, y, h(x, y)))
        for j in range(n - 1):
            for i in range(n - 1):
                a = j * n + i
                fs.append((a, a + 1, a + n + 1, a + n))
        me = bpy.data.meshes.new(ad)
        me.from_pydata(vs, [], fs)
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(malzeme)
        self.o = nesne(ad, me)
        self.h = h

    def yukseklik(self, x, y):
        ok, loc, nor, _ = self.o.ray_cast(Vector((x, y, 500.0)), Vector((0, 0, -1)))
        return (loc.z, nor) if ok else (self.h(x, y), Vector((0, 0, 1)))


def perlin(x, y, olcek, tohum=0.0, oktav=3):
    t, a, f = 0.0, 1.0, 1.0
    for _ in range(oktav):
        t += a * noise.noise(Vector((x * f / olcek, y * f / olcek, tohum + f * 3.1)))
        a, f = a * 0.5, f * 2.0
    return t


# ================================================================== varlık yükleyici
def model_ice_aktar(yol: str):
    once = set(bpy.data.objects)
    uz = Path(yol).suffix.lower()
    if uz in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=yol)
    elif uz == ".fbx":
        if hasattr(bpy.ops.wm, "fbx_import"):
            bpy.ops.wm.fbx_import(filepath=yol)
        else:
            bpy.ops.import_scene.fbx(filepath=yol)
    elif uz == ".blend":
        with bpy.data.libraries.load(yol) as (src, dst):
            dst.objects = src.objects
        for o in dst.objects:
            if o is not None:
                SC.collection.objects.link(o)
    else:
        raise SystemExit(f"desteklenmeyen model biçimi: {yol}")
    yeni = [o for o in bpy.data.objects if o not in once]
    sekil = {pb.custom_shape.name for o in yeni if o.type == "ARMATURE" for pb in o.pose.bones if pb.custom_shape}
    kalan = [o for o in yeni if o.name not in sekil]
    for ad in sekil:   # glTF içe aktarıcının kemik görünüm küresi (render'a girmez, ölçüyü bozar)
        bpy.data.objects.remove(bpy.data.objects[ad], do_unlink=True)
    return kalan


def _dunya_kutusu(objs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs if o.type == "MESH" for c in o.bound_box]
    if not pts:
        raise SystemExit("modelde görünür ağ yok")
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


class Sablon:
    """İçe aktarılmış model şablonu: kök boşluk (ölçek/yön), iskelet ve animasyon kaynakları. Kopyalanarak çoğalır."""

    def __init__(self, v: dict, hedef_boy: float, sablon_kol):
        self.v = v
        self.id = v["id"]
        self.rol = v.get("rol") or {"karakterler": "insan", "hayvanlar": "at"}.get(v["kategori"], v["kategori"])
        once_act = set(bpy.data.actions)
        objs = model_ice_aktar(v["yol"])
        self.yeni_act = [a for a in bpy.data.actions if a not in once_act]
        self.arm = next((o for o in objs if o.type == "ARMATURE"), None)
        self.mesler = [o for o in objs if o.type == "MESH"]
        self.key_mesh = next((o for o in self.mesler if o.data.shape_keys and o.data.shape_keys.animation_data), None)
        anim = sorted({a.name for a in self.yeni_act if self._uygun(a)})
        oto = self.rol == "at" and self.arm is None and self.key_mesh is None
        if self.arm is None and self.key_mesh is None and not oto:
            raise SystemExit(f"{self.id}: iskelet/rig ya da şekil animasyonu yok (hareketsiz model reddedildi)")
        self.animler = {a: bpy.data.actions[a] for a in anim}
        if not self.animler and self.arm is None and not oto:
            raise SystemExit(f"{self.id}: animasyon klibi yok")
        self.aktarim = None   # Faz-76C: animasyonsuz rig'e başka şablondan animasyon aktarımı (sablonlari_yukle)
        self.kok = nesne(f"SABLON_{self.id}", None, sablon_kol)
        for o in objs:
            for k in o.users_collection:
                k.objects.unlink(o)
            sablon_kol.objects.link(o)
        self.ust = [o for o in objs if o.parent is None]
        for o in self.ust:
            o.parent = self.kok
        if self.arm:   # dinlenme pozunda ölç
            if self.arm.animation_data:
                self.arm.animation_data.action = None
                for t in self.arm.animation_data.nla_tracks:
                    t.mute = True
        mn, mx = _dunya_kutusu(objs)
        merkez = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
        for o in self.ust:
            o.location -= merkez
        self.ham_boy = mx.z - mn.z
        olcek, self.birim = metrik_olcek(self.rol, mx - mn)   # Faz-76E: 1 birim = 1 m (birim tahmini)
        self.ileri = self._ileri_yon(objs, mn, mx)
        don = math.atan2(-self.ileri.x, self.ileri.y)   # ileri → +Y
        self.kok.scale = (olcek,) * 3
        self.kok.rotation_euler = (0, 0, -don)
        bpy.context.view_layer.update()
        mn2, mx2 = _dunya_kutusu(objs)
        self.boy = mx2.z - mn2.z
        self.boyut = mx2 - mn2
        if oto:   # Faz-76E: iskeletsiz gerçekçi at → otomatik dört ayaklı iskelet + döngüler
            self.arm, self.animler = dortayakli_rig(self)
            objs = objs + [self.arm]
        self.kalca_z = self._kalca_z()
        self.eyer = eyer_bul(self) if self.rol == "at" else None
        for o in objs + [self.kok]:
            o.hide_render = True
            o.hide_viewport = True
        RAPOR["karakterler"].append({"id": self.id, "kategori": self.rol, "kaynak_turu": v.get("kaynak_turu"),
                                     "klasor": v["kategori"], "stilize": bool(v.get("stilize")),
                                     "kaynak_birim": self.birim, "oto_rig": oto, "pbr": pbr_denetle(self.mesler),
                                     "iskelet": self.arm is not None, "animasyonlar": list(self.animler),
                                     "boy_m": round(self.boy, 2), "ileri_tahmini": [round(self.ileri.x, 2),
                                                                                     round(self.ileri.y, 2)]})

    def _uygun(self, a):
        try:
            hedef = {"OBJECT"} if self.arm else {"KEY"}
            return any(s.target_id_type in hedef for s in a.slots)
        except AttributeError:
            return True

    def _ileri_yon(self, objs, mn, mx):
        on = self.v.get("on_yonu")
        if on:
            return Vector({"+Y": (0, 1, 0), "-Y": (0, -1, 0), "+X": (1, 0, 0), "-X": (-1, 0, 0)}[on])
        if self.rol == "at":   # baş/boyun ucu daha yüksek: uzun eksenin yüksek ucu ileri
            pts = [o.matrix_world @ v.co for o in objs if o.type == "MESH" for v in o.data.vertices]
            eks = 0 if (mx.x - mn.x) > (mx.y - mn.y) else 1
            orta = (mn[eks] + mx[eks]) / 2
            uz = (mx[eks] - mn[eks]) * 0.3
            a = max((p.z for p in pts if p[eks] > orta + uz), default=0)
            b = max((p.z for p in pts if p[eks] < orta - uz), default=0)
            v = Vector((0, 0, 0))
            v[eks] = 1 if a > b else -1
            return v
        if self.arm:   # ayak/parmak kemikleri ileri bakar
            mw = self.arm.matrix_world
            t = Vector((0, 0, 0))
            for b in self.arm.data.bones:
                if re.search(r"(foot|toe)", b.name, re.I):
                    d = (mw @ b.tail_local) - (mw @ b.head_local)
                    t += Vector((d.x, d.y, 0))
            if t.length > 1e-6:
                t.normalize()
                return Vector((round(t.x), round(t.y), 0)) if abs(t.x) > 0.7 or abs(t.y) > 0.7 else t
        return Vector((0, -1, 0))   # glTF sözleşmesi (+Z ileri → Blender -Y)

    @property
    def kalca_y(self):
        if not self.arm:
            return 0.0
        for b in self.arm.data.bones:
            if re.search(r"hips?$|pelvis", b.name, re.I):
                return (self.arm.matrix_world @ b.head_local).y
        return 0.0

    def _kalca_z(self):
        if not self.arm:
            return self.boy * 0.5
        for b in self.arm.data.bones:
            if re.search(r"hips?$|pelvis", b.name, re.I):
                return (self.arm.matrix_world @ b.head_local).z
        return self.boy * 0.53

    def kopya(self, ad, kol):
        harita = {}
        kok = nesne(ad, None, kol)
        kok.scale, kok.rotation_euler = self.kok.scale, self.kok.rotation_euler.copy()
        for o in self.kok.children_recursive:
            n = o.copy()
            if o.type == "MESH" and o.data.shape_keys:   # şekil anahtarları kopya başına (zaman kaydırma)
                n.data = o.data.copy()
            kol.objects.link(n)
            n.hide_render = n.hide_viewport = False
            harita[o] = n
        for o, n in harita.items():
            n.parent = harita.get(o.parent, kok)
            if o.parent is self.kok:
                n.matrix_parent_inverse = o.matrix_parent_inverse.copy()
            for m in n.modifiers:
                if m.type == "ARMATURE" and m.object in harita:
                    m.object = harita[m.object]
                    m.show_viewport = False   # kare adımlama ucuz; render'da deforme olur
        arm = harita.get(self.arm)
        km = harita.get(self.key_mesh)
        return kok, arm, km

    def anim_bul(self, *adaylar, kati=False):
        """İstenen eylem tipine göre deterministik klip seç; hareket isteğini Idle ile maskeleme."""
        ad = animasyon_adi_sec(self.animler, adaylar, kati=kati)
        return self.animler.get(ad) if ad else None


def _slot(act, tur, ad=None):
    sl = [s for s in act.slots if s.target_id_type == tur]
    for s in sl:
        if ad and s.identifier[2:] == ad:
            return s
    return sl[0] if sl else None


def nla_ata(id_, act, kaydirma=0, hiz=1.0, sablon_ad=None, ust=None, bitis=None, sonra=None, tepki=None, tepki_sure=12):
    ad = id_.animation_data or id_.animation_data_create()
    ad.action = None
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    tur = "KEY" if isinstance(id_, bpy.types.Key) else "OBJECT"
    tr = ad.nla_tracks.new()
    f0, f1 = act.frame_range
    L = max(1.0, f1 - f0)
    st = tr.strips.new(act.name, int(1 - kaydirma), act)
    sl = _slot(act, tur, sablon_ad)
    if sl:
        st.action_slot = sl
    st.scale = 1.0 / max(0.05, hiz)
    son_kare = bitis or N
    st.repeat = max(1.0, math.ceil((son_kare + kaydirma + 4) / (L * st.scale)))
    if bitis:
        st.frame_end = bitis
        sonraki = int(bitis + 1)
        if tepki is not None:
            tr_hit = ad.nla_tracks.new()
            hit = tr_hit.strips.new(tepki.name, sonraki, tepki)
            sh = _slot(tepki, tur, sablon_ad)
            if sh:
                hit.action_slot = sh
            hit.repeat = 1.0
            hit.frame_end = min(N, sonraki + max(2, int(tepki_sure)) - 1)
            sonraki = int(hit.frame_end) + 1
        if sonra is not None and sonraki <= N:
            tr2 = ad.nla_tracks.new()
            f0b, f1b = sonra.frame_range
            st2 = tr2.strips.new(sonra.name, sonraki, sonra)
            s2 = _slot(sonra, tur, sablon_ad)
            if s2:
                st2.action_slot = s2
            st2.repeat = max(1.0, math.ceil((N - sonraki + 4) / max(1.0, f1b - f0b)))

    if ust is not None:
        t3 = ad.nla_tracks.new()
        st3 = t3.strips.new(ust.name, -200, ust)
        s3 = _slot(ust, tur, sablon_ad)
        if s3:
            st3.action_slot = s3
        st3.frame_end = N + 200
        st3.blend_type = "REPLACE"
        st3.extrapolation = "HOLD"


def binici_aksiyonu(s: Sablon):
    """Süvari oturuş pozu: uyluk ileri-dışa, baldır aşağı (yalnız bacak kemikleri; üst gövde Idle'dan gelir)."""
    if not s.arm:
        return None
    arm = s.arm
    bpy.context.view_layer.update()
    aq = arm.matrix_world.to_quaternion()
    ileri = Vector((0, 1, 0))
    act = bpy.data.actions.new(f"Binici_{s.id}")
    arm.animation_data_create()
    eski = arm.animation_data.action
    arm.animation_data.action = act
    yapildi = 0
    mw = arm.matrix_world
    boy = s.boy

    def uc(b):
        """(baş, uç) dünyada; uç = en alçak çocuğun başı (glTF kemik kuyrukları güvenilmez), çocuk yoksa kuyruk."""
        h = mw @ b.head_local
        cs = [mw @ c.head_local for c in b.children]
        if cs:
            return h, min(cs, key=lambda v: v.z)
        if b.parent is not None:   # yaprak kemik: ebeveyn yönünde devam (glTF yaprak kuyruğu keyfî yönlü olabilir)
            return h, h + (h - mw @ b.parent.head_local)
        return h, mw @ b.tail_local
    # bacak zinciri geometriden (ad sözleşmesine bağlı değil): kalça yüksekliğinde başlayıp aşağı inen kemik = uyluk,
    # onun aşağı inen ilk çocuğu = baldır. Dış yön = uyluk başının x işareti (karakter +Y'ye bakar).
    uyluk = []
    for b in arm.data.bones:
        h, t = uc(b)
        ata, ust_ok = b.parent, True   # kol zinciri değil: hiçbir atası göğüs/omuz yüksekliğinde olamaz
        while ata is not None:
            if (mw @ ata.head_local).z > 0.7 * boy:
                ust_ok = False
            ata = ata.parent
        if ust_ok and 0.28 * boy < h.z < 0.68 * boy and t.z < h.z - 0.12 * boy and abs(h.x) > 0.02 * boy \
                and abs(t.x - h.x) < 0.15 * boy:
            if not any(abs(uc(u)[0].x - h.x) < 0.01 * boy for u in uyluk):
                uyluk.append(b)
    uyluk = sorted(uyluk, key=lambda b: -uc(b)[0].z)[:2]
    donus: dict = {}
    for ub in uyluk:
        dis = 1.0 if uc(ub)[0].x > 0 else -1.0
        baldir = next((c for c in ub.children if uc(c)[1].z < uc(c)[0].z - 0.08 * boy), None)
        zincir = [(ub, (ileri * 0.85 + Vector((0.45 * dis, 0, -0.25))).normalized())]
        if baldir is not None:
            zincir.append((baldir, Vector((0.12 * dis, -0.15, -1)).normalized()))
        for b, hedef in zincir:
            ust_q = donus.get(b.parent.name, Quaternion()) if b.parent else Quaternion()
            h, t = uc(b)
            su_an = ust_q @ (t - h).normalized()                              # dünyadaki güncel kemik yönü
            q_dunya = su_an.rotation_difference(hedef)
            Q = aq.inverted() @ q_dunya @ aq                                # iskelet uzayı
            Qp = aq.inverted() @ ust_q @ aq
            Rc = b.matrix_local.to_quaternion()
            L = Rc.inverted() @ Qp.inverted() @ Q @ Qp @ Rc
            pb = arm.pose.bones[b.name]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = L
            pb.keyframe_insert("rotation_quaternion", frame=1)
            donus[b.name] = q_dunya @ ust_q
            yapildi += 1
    # doğrulama (yapısal): iki bacak zinciri (uyluk + baldır) bulunmalı; yoksa model binici olamaz
    gecti = len(uyluk) == 2 and yapildi == 4
    arm.animation_data.action = eski
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
    if not gecti:
        RAPOR["uyarilar"].append(f"{s.id}: süvari oturuş pozu doğrulanamadı; binici olarak kullanılmadı")
    return act if gecti else None


# ================================================================== hareketli özne (kök) yardımcıları
def yol_anahtarla(o, konum_fn, arazi=None, adim=3, egim=False, ofset_z=0.0):
    """Kökü kare kare (adım aralıklı) yol üzerinde anahtarla; z araziden (ışın), atlar eğime göre eğilir."""
    for f in list(range(1, N + 1, adim)) + [N]:
        x, y, rz = konum_fn(f)
        z, nor = arazi.yukseklik(x, y) if arazi else (0.0, Vector((0, 0, 1)))
        o.location = (x, y, z + ofset_z)
        o.rotation_euler = (0, 0, rz)
        if egim:
            fw = Vector((-math.sin(rz), math.cos(rz), 0))
            pitch = math.asin(max(-0.5, min(0.5, -nor.dot(fw))))
            o.rotation_euler = (pitch * 0.9, 0, rz)
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_euler", frame=f)


class Ozne:
    """Kameranın izlediği özne: konum fonksiyonu (kare → x, y) ve göğüs yüksekliği."""

    def __init__(self, fn, boy, arazi):
        self.fn, self.boy, self.arazi = fn, boy, arazi

    def konum(self, f):
        x, y = self.fn(f)
        z = self.arazi.yukseklik(x, y)[0] if self.arazi else 0.0
        return Vector((x, y, z))


# ================================================================== ışık / atmosfer
def gunes(yon, enerji, renk=(1.0, 0.68, 0.42), aci=0.6):
    d = bpy.data.lights.new("gunes", "SUN")
    d.energy, d.color, d.angle = enerji, renk, math.radians(aci)
    o = nesne("gunes", d)
    o.rotation_euler = Vector(yon).to_track_quat("-Z", "Y").to_euler()
    return o


def dunya(gok: bool, gok_gucu: float, yon, hacim: dict | None, renk=(0.02, 0.02, 0.025), gok_ayar: dict | None = None):
    w = bpy.data.worlds.new("dunya")
    SC.world = w
    if hasattr(w, "use_nodes"):
        w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes.get("Background") or nt.nodes.new("ShaderNodeBackground")
    out = nt.nodes.get("World Output") or nt.nodes.new("ShaderNodeOutputWorld")
    if gok:
        sky = nt.nodes.new("ShaderNodeTexSky")
        sky.sky_type = "MULTIPLE_SCATTERING"
        g = -Vector(yon)
        sky.sun_elevation = math.asin(max(0.01, g.z))
        sky.sun_rotation = math.atan2(g.x, g.y) % (2 * math.pi)
        ga = gok_ayar or {}
        for a, v in (("air_density", ga.get("hava", 1.2)), ("aerosol_density", ga.get("toz", 2.5)),
                     ("dust_density", ga.get("toz", 2.5)), ("ozone_density", ga.get("ozon", 1.0))):
            if hasattr(sky, a):
                setattr(sky, a, v)
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    else:
        bg.inputs["Color"].default_value = (*renk, 1)
    bg.inputs["Strength"].default_value = gok_gucu
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    if hacim:
        v = nt.nodes.new("ShaderNodeVolumePrincipled")
        v.inputs["Density"].default_value = hacim["yogunluk"]
        v.inputs["Anisotropy"].default_value = hacim["anizotropi"]
        v.inputs["Color"].default_value = (0.95, 0.9, 0.82, 1)
        nt.links.new(v.outputs[0], out.inputs["Volume"])
    RAPOR["dunya"] = {"gok": gok, "gok_gucu": gok_gucu, "hacim": hacim}


def ruzgar(guc, akis, gurultu, yon_derece, ad="ruzgar"):
    bpy.ops.object.effector_add(type="WIND", location=(0, 0, 3))
    o = bpy.context.view_layer.objects.active
    o.name = ad
    o.field.strength, o.field.flow, o.field.noise, o.field.seed = guc, akis, gurultu, 7
    r = math.radians(yon_derece)
    o.rotation_euler = Vector((math.cos(r), math.sin(r), 0.05)).to_track_quat("Z", "Y").to_euler()
    o.location = (0, 0, 3)
    RAPOR["ruzgar"].append({"ad": ad, "guc": guc, "akis": akis, "gurultu": gurultu, "yon_derece": yon_derece})
    return o


# ================================================================== fizik: kumaş + parçacık
def sancak(ad, ebeveyn, ofset, renk, kol=None, direk_h=4.2):
    """Direk + kumaş (direğe sabit kenar 'sabit' grubunda); rüzgâr alanından etkilenir."""
    sc = FIZ["sancak"]
    w, h = sc["boyut_m"]
    nx, ny = sc["cozunurluk"]
    direk_m = statik("mizrak", "silah_kusatma", zorunlu_final=True)   # FINAL: gerçek direk/mızrak modeli
    if direk_m is not None:
        direk = direk_m.yerlestir(ad + "_direk", kol or SC.collection, (ofset[0], ofset[1], ofset[2]),
                                  olcek=direk_h / max(1e-3, direk_m.boyut.z))
        direk.parent = ebeveyn
    else:
        direk = silindir(ad + "_direk", (0, 0, 0), 0.035, direk_h, MALZ["ahsap"], kol, seg=8)
        direk.parent = ebeveyn
        direk.location = (ofset[0], ofset[1], ofset[2] + direk_h / 2)
    vs = [(i * w / (nx - 1), 0, -j * h / (ny - 1)) for j in range(ny) for i in range(nx)]
    fs = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
    me = bpy.data.meshes.new(ad)
    me.from_pydata(vs, [], fs)
    me.materials.append(MALZ.get("sancak") or duz_malzeme(ad + "_kumas", renk, 0.8))
    o = nesne(ad, me, kol)
    o.parent = ebeveyn
    o.location = (ofset[0] + 0.04, ofset[1], ofset[2] + direk_h - 0.05)
    vg = o.vertex_groups.new(name="sabit")
    vg.add([j * nx for j in range(ny)], 1.0, "REPLACE")
    if HAFIF:   # kumaş simülasyonu yok (sancak durağan); sahne ve hareket gerçek kalır
        RAPOR.setdefault("hafif_kapali", []).append("kumas")
        return o
    m = o.modifiers.new("kumas", "CLOTH")
    s = m.settings
    s.mass, s.tension_stiffness, s.compression_stiffness = sc["kutle_kg"], sc["katilik"], sc["katilik"]
    s.vertex_group_mass = "sabit"
    s.quality = 5
    s.air_damping = 1.0
    m.point_cache.frame_start, m.point_cache.frame_end = 1, N
    o.modifiers.new("yumusat", "SUBSURF").levels = 1
    RAPOR["kumas"].append({"ad": ad, "kutle": s.mass, "cozunurluk": [nx, ny]})
    return o


def parcacik(ad, yayici, adet, f0, f1, omur, boyut, ornek_me, hiz_normal=1.0, rastgele=1.0, yercekimi=0.05,
             surtunme=0.3, brown=0.0, kaynak="FACE"):
    m = yayici.modifiers.new(ad, "PARTICLE_SYSTEM")
    ps = yayici.particle_systems[m.name]
    s = ps.settings
    s.name = ad
    s.count, s.frame_start, s.frame_end, s.lifetime = int(adet), float(f0), float(f1), float(omur)
    s.lifetime_random = 0.35
    s.emit_from = kaynak
    s.normal_factor, s.factor_random = hiz_normal, rastgele
    s.effector_weights.gravity = yercekimi
    s.drag_factor = surtunme
    s.brownian_factor = brown
    s.render_type = "OBJECT"
    ornek = nesne(ad + "_ornek", ornek_me, SABLON_KOL)
    ornek.location = (0, 0, -1000)   # örnek nesne yer altında (gizlemek örnekleri de gizler)
    s.instance_object = ornek
    s.particle_size, s.size_random = boyut, 0.5
    s.use_rotations, s.rotation_factor_random = True, 1.0
    s.display_percentage = 100
    ps.seed = RND.randint(0, 9999)
    yayici.show_instancer_for_render = False
    RAPOR["parcacik"].append({"ad": ad, "adet": int(adet), "kare": [int(f0), int(f1)], "omur": omur, "boyut": boyut})
    return ps


def yayici(ad, boyut, ebeveyn=None, konum=(0, 0, 0)):
    me = bpy.data.meshes.new(ad)
    w, h = boyut
    me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
    o = nesne(ad, me)
    if ebeveyn:
        o.parent = ebeveyn
    o.location = konum
    o.hide_render = False
    return o


def darbe(ad, konum, kare, kivilcim=True, kirpinti=False, toz=True, nor=(0, -1, 0.4)):
    """Darbe anı: kıvılcım (ışıklı) + toz bulutu (+ taş kırpıntısı) + kısa ışık çakması."""
    e = yayici(ad + "_yayici", (1.2, 1.2), konum=konum)
    e.rotation_euler = Vector(nor).to_track_quat("Z", "Y").to_euler()
    k = FIZ["kivilcim"]
    if kivilcim:
        parcacik(ad + "_kivilcim", e, k["adet"], kare - 1, kare + 2, k["omur_kare"], k["boyut_m"],
                 kure(ad + "_kv", 1.0, duz_malzeme("kivilcim", (1.0, 0.45, 0.12), 0.4, isima=40.0)),
                 hiz_normal=k["hiz_m_sn"], rastgele=k["hiz_m_sn"] * 0.7, yercekimi=1.0, surtunme=0.05)
        d = bpy.data.lights.new(ad + "_cakma", "POINT")
        d.color, d.shadow_soft_size = (1.0, 0.55, 0.25), 0.3
        lo = nesne(ad + "_cakma", d)
        lo.location = Vector(konum) + Vector(nor) * 0.6
        for f, en in ((kare - 2, 0), (kare, k["isik_gucu"]), (kare + 3, k["isik_gucu"] * 0.25), (kare + 8, 0)):
            d.energy = en
            d.keyframe_insert("energy", frame=f)
    if toz:
        t = FIZ["toz"]
        parcacik(ad + "_toz", e, t["adet"] // 2, kare - 1, kare + 4, t["omur_kare"] * 1.5, t["boyut_m"] * 1.6,
                 kure(ad + "_tz", 1.0, MALZ["toz"]), hiz_normal=2.5, rastgele=2.0, yercekimi=-0.02, surtunme=0.6)
    if kirpinti:
        kp = FIZ["kirpinti"]
        parcacik(ad + "_kirpinti", e, kp["adet"], kare - 1, kare + 1, 60, kp["boyut_m"],
                 kure(ad + "_kp", 1.0, MALZ["tas"]), hiz_normal=kp["hiz_m_sn"], rastgele=kp["hiz_m_sn"] * 0.6,
                 yercekimi=1.0, surtunme=0.02)
    RAPOR.setdefault("darbeler", []).append({"ad": ad, "kare": kare, "konum": [round(c, 2) for c in konum]})


# ================================================================== kalabalık
def carpisma_geri_adim(kare, darbe_kare, mesafe_m=0.65, sure_kare=12):
    """Darbe sonrası yumuşak geri tepme zarfı; Blender betiği depo içe aktarımına bağımlı değildir."""
    if mesafe_m <= 0 or sure_kare < 2 or kare <= darbe_kare or kare >= darbe_kare + sure_kare:
        return 0.0
    t = (kare - darbe_kare) / sure_kare
    tepe = 1.0 / 3.0
    if t <= tepe:
        u = t / tepe
        return mesafe_m * (u * u * (3.0 - 2.0 * u))
    u = (t - tepe) / (1.0 - tepe)
    return mesafe_m * (1.0 - u * u * (3.0 - 2.0 * u))


def kalabalik_kur(plan, sablonlar: dict, kol, arazi, hareket_fn, eylem=("Walk",), yon=1, hiz=1.0, bitis=None,
                  sonra=("Idle",), tepki_kare=None, tepki_mesafe=0.65, tepki_sure_kare=12):
    """Kalabalık hareketi; isteğe bağlı çarpışma geri tepmesi kök taşıyıcıya uygulanır."""
    out = []
    if HAFIF:
        plan = plan[:6]
    for i, p in enumerate(plan):
        sid, _, anim = p["varyant"].partition(":")
        s = sablonlar[sid]
        kok, arm, km = s.kopya(f"kisi_{i:03d}_{sid}", kol)
        olc = p["olcek"]
        kok.scale = tuple(c * olc for c in s.kok.scale)
        ozel_rz = math.radians(p["donus_derece"] - (0 if yon > 0 else 180))
        rz0 = kok.rotation_euler.z
        tasiyici = nesne(f"tasiyici_{i:03d}", None, kol)
        kok.parent = tasiyici
        kok.location = (0, 0, 0)
        kok.rotation_euler = (0, 0, rz0 + ozel_rz)

        def fn(f, p=p):
            dx, dy = hareket_fn(f)
            geri = carpisma_geri_adim(f, tepki_kare, tepki_mesafe, tepki_sure_kare) if tepki_kare else 0.0
            return p["x"] + dx, p["y"] + dy - yon * geri, 0.0 if yon > 0 else math.pi
        yol_anahtarla(tasiyici, fn, arazi, adim=1 if tepki_kare else 4)
        istenen_eylem = (anim,) + tuple(eylem) if anim else tuple(eylem)
        act = s.anim_bul(*istenen_eylem)
        if act is None:
            raise SystemExit(f"{sid}: kullanılabilir animasyon klibi bulunamadı (istenen: {istenen_eylem})")
        son = s.anim_bul(*sonra) if bitis else None
        tepki_act = s.anim_bul("hit", "damage", "stagger", "react", kati=True) if tepki_kare else None
        ad_ = s.arm.name if s.arm else None
        if arm:
            nla_ata(arm, act, p["zaman_kaydirma"], hiz, ad_, bitis=bitis, sonra=son,
                    tepki=tepki_act, tepki_sure=tepki_sure_kare)
        if km:
            nla_ata(km.data.shape_keys, act, p["zaman_kaydirma"], hiz, ad_, bitis=bitis, sonra=son,
                    tepki=None, tepki_sure=tepki_sure_kare)
        z0 = arazi.yukseklik(p["x"] + hareket_fn(1)[0], p["y"] + hareket_fn(1)[1])[0] if arazi else 0.0
        ms = CV.get("mesale")
        if ms and (i * 7919) % 100 < ms["oran"] * 100:   # gece: kalabalığın bir kısmı meşale taşır (titrek)
            ld = bpy.data.lights.new(f"mesale_{i:03d}", "POINT")
            ld.energy, ld.color, ld.shadow_soft_size = ms["enerji"], tuple(ms["renk"]), 0.12
            ld.use_shadow = PROFIL["ad"] == "final"
            lo = nesne(ld.name, ld, kol)
            lo.parent = tasiyici
            lo.location = (0.35, 0.25, 2.25)
            alev = None if FINAL else silindir(f"mesale_alev_{i:03d}", (0, 0, 0), 0.045, 0.18, MALZ.setdefault(
                "alev_kucuk", duz_malzeme("alev_kucuk", (1.0, 0.42, 0.1), 1, isima=6)), kol, seg=6, r2=0.0)
            if alev is not None:
                alev.parent = tasiyici
                alev.location = (0.35, 0.25, 2.0)
            ld.keyframe_insert("energy", frame=1)
            ld.keyframe_insert("energy", frame=N)
            gurultu_ekle(ld, "energy", ms["enerji"] * 0.4, 3.0)
            RAPOR.setdefault("mesaleler", 0)
            RAPOR["mesaleler"] += 1
        out.append({"id": sid, "anim": act.name, "istenen_anim": list(istenen_eylem),
                    "anim_yedegi_kullanildi": not any(
                        act.name.split("|")[-1].casefold().replace(" ", "").replace("_", "").startswith(
                            x.casefold().replace(" ", "").replace("_", "")) for x in istenen_eylem),
                    "zaman_kaydirma": p["zaman_kaydirma"], "olcek": olc,
                    "x": p["x"], "y": p["y"], "satir": p["satir"], "sutun": p["sutun"],
                    "z": round(z0, 3), "tasiyici": tasiyici.name,
                    "carpisma_tepki_kare": tepki_kare,
                    "carpisma_geri_adim_m": tepki_mesafe if tepki_kare else 0.0,
                    "carpisma_animasyonu": tepki_act.name if tepki_act else None})
    RAPOR["kalabalik"] += out
    return out


# ================================================================== setler
MALZ: dict = {}
SABLON_KOL = None


def malzemeler():
    d = IS["dokular"]
    MALZ["zemin"] = pbr_malzeme("zemin", d["zemin"], 3.0, (0.95, 0.88, 0.78), "FLAT")
    MALZ["tas"] = pbr_malzeme("tas", d["tas"], 3.5, tuple(CV.get("tas_renk", (1, 1, 1))))
    MALZ["ahsap"] = pbr_malzeme("ahsap", d["ahsap"], 1.6, (0.62, 0.55, 0.5))   # koyu ahşap tonu
    MALZ["toz"] = puf_malzeme("toz", tuple(CV["parcacik"]["toz_renk"]), 0.32)
    arazi_malzemesi()   # Faz-76E: çimen/kaya eğim karışımı + displacement (zemin dönüşümünden önce)
    zemin_donustur(MALZ["zemin"], CV.get("zemin_donusum"), d["zemin"])
    MALZ["sancak"] = sancak_malzemesi()
    MALZ["koyu"] = duz_malzeme("koyu", (0.06, 0.05, 0.045), 0.9)


def zemin_donustur(m, tur, doku):
    """Tercih edilen coğrafya dokusu kütüphanede yoksa (ör. bulutta kar/çamur indirilemedi) ya da profil istiyorsa:
    kar örtüsü (yukarı bakan yüzlerde gürültülü beyaz örtü) / ıslaklık (koyulaşma + parlak su birikintisi)."""
    if not tur:
        return
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    renk_src = b.inputs["Base Color"].links[0].from_socket
    rough_src = b.inputs["Roughness"].links[0].from_socket if b.inputs["Roughness"].links else None
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.12
    nz.inputs["Detail"].default_value = 6.0
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    esik = nt.nodes.new("ShaderNodeMapRange")
    nt.links.new(nz.outputs["Fac"], esik.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    nt.links.new(renk_src, mx.inputs["A"])
    nt.links.new(esik.outputs["Result"], mx.inputs["Factor"])
    rr = nt.nodes.new("ShaderNodeMix")
    rr.data_type = "FLOAT"
    nt.links.new(esik.outputs["Result"], rr.inputs["Factor"])
    if rough_src:
        nt.links.new(rough_src, rr.inputs["A"])
    kendi = doku.get("tercih") in (doku.get("id", "").split("-", 1)[-1],)
    if tur == "kar_ortusu":
        esik.inputs["From Min"].default_value, esik.inputs["From Max"].default_value = (0.25, 0.45) if not kendi else (0.6, 0.7)
        mx.inputs["B"].default_value = (0.7, 0.74, 0.82, 1)
        rr.inputs["B"].default_value = 0.55
    else:   # ıslaklık
        esik.inputs["From Min"].default_value, esik.inputs["From Max"].default_value = 0.42, 0.62
        mx.blend_type = "MULTIPLY"
        mx.inputs["B"].default_value = (0.38, 0.34, 0.3, 1)
        rr.inputs["B"].default_value = 0.08
        mx.inputs["Factor"].default_value = 1.0
        islak = nt.nodes.new("ShaderNodeMath")
        islak.operation = "MAXIMUM"
        islak.inputs[1].default_value = 0.55
        nt.links.new(esik.outputs["Result"], islak.inputs[0])
        nt.links.new(islak.outputs[0], mx.inputs["Factor"])
    nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    nt.links.new(rr.outputs["Result"], b.inputs["Roughness"])
    RAPOR["zemin_donusum"] = {"tur": tur, "doku": doku.get("id"), "tercih": doku.get("tercih"),
                              "yedek_doku": bool(doku.get("yedek"))}


def sancak_malzemesi():
    """Tek paylaşılan sancak/perde kumaşı: renk = profil paletinden Object Info Random ile (nesne başına)."""
    m = bpy.data.materials.new("sancak_kumas")
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Roughness"].default_value = 0.85
    c = _rampa(nt, _rastgele(nt), [tuple(x) for x in CV["sancak_paleti"]])
    nt.links.new(c, b.inputs["Base Color"])
    return m


# ================================================================== Faz-76E: gerçekçi varlık çekirdeği
FINAL = PROFIL.get("ad") == "final"
HAFIF = bool(PROFIL.get("hafif"))   # Faz-76B.2: GPU'suz ultra-hızlı önizleme — ağır öğeler kapalı
OLCEK = {   # rol → (ölçü, hedef m, makul aralık) — 1 birim = 1 metre; aralıktaysa model kendi metrik boyunda kalır
    "insan": ("boy", 1.78, (1.5, 2.05)), "at": ("boy", 2.4, (1.9, 2.8)), "hayvan": ("en_buyuk", 1.5, (0.2, 6)),
    "sur": ("en_buyuk", 20.0, (5, 150)), "kule": ("boy", 18.0, (6, 70)), "kapi": ("boy", 6.0, (2.5, 20)),
    "saray": ("en_buyuk", 40.0, (12, 250)), "otag": ("boy", 5.0, (2.2, 14)), "yapi": ("en_buyuk", 12.0, (2, 200)),
    "gemi": ("uzunluk", 32.0, (10, 90)), "top": ("uzunluk", 2.8, (1.2, 5.5)), "mancinik": ("boy", 8.0, (3, 18)),
    "kilic": ("en_buyuk", 1.0, (0.6, 1.5)), "kalkan": ("en_buyuk", 0.8, (0.45, 1.4)),
    "mizrak": ("en_buyuk", 2.6, (1.7, 4.5)), "sancak": ("boy", 4.0, (1.8, 9)), "migfer": ("en_buyuk", 0.35, (0.2, 0.6)),
    "silah": ("en_buyuk", 1.0, (0.3, 3)), "agac": ("boy", 12.0, (3.5, 40)), "cali": ("boy", 1.3, (0.3, 3.5)),
    "cimen": ("boy", 0.45, (0.08, 1.2)), "kaya": ("en_buyuk", 1.6, (0.25, 10)), "bitki": ("boy", 0.8, (0.1, 4)),
}


def metrik_olcek(rol: str, boyut: Vector) -> tuple[float, str]:
    """Kaynak birimi (m/cm/mm/dm) tahmin edip 1 birim = 1 m yapan ölçek. Hiçbir birim makul aralığa düşmüyorsa
    rolün gerçek dünya hedefine oturtulur ('uydurma')."""
    olcu, hedef, (lo, hi) = OLCEK.get(rol, ("en_buyuk", 2.0, (0.1, 500)))
    x = {"boy": boyut.z, "uzunluk": max(boyut.x, boyut.y), "en_buyuk": max(boyut)}[olcu]
    x = max(x, 1e-6)
    for f, ad in ((1.0, "m"), (0.01, "cm"), (0.001, "mm"), (0.1, "dm"), (0.0254, "inç")):
        if lo <= x * f <= hi:
            return f, ad
    return hedef / x, "uydurma"


def pbr_denetle(objs) -> dict:
    """Her malzemede Base Color / Normal / Roughness / Metallic bağlantısı: doku mu, değer mi? Eksik normal haritası
    olan glTF malzemeleri raporlanır (glTF içe aktarıcı mevcut haritaları zaten bağlar)."""
    say = {"malzeme": 0, "doku_base": 0, "doku_normal": 0, "doku_rough": 0, "doku_metal": 0}
    for o in objs:
        for sl in getattr(o, "material_slots", []):
            m = sl.material
            b = m and m.node_tree and m.node_tree.nodes.get("Principled BSDF")
            if not b:
                continue
            say["malzeme"] += 1
            for k, g in (("doku_base", "Base Color"), ("doku_normal", "Normal"), ("doku_rough", "Roughness"),
                         ("doku_metal", "Metallic")):
                if b.inputs[g].is_linked:
                    say[k] += 1
    return say


def ilkel_yasak(ne: str, kategori: str):
    """Final modunda ilkel blok yedeği YOK: eksik varlıkta açık hata."""
    raise SystemExit(f"FINAL: '{ne}' için kütüphanede gerçekçi model yok — kodla üretilen ilkel bloğa düşülmez. "
                     f"Modeli assets/3d_library/{kategori}/ altına koyun (ya da scripts/otomatik_varlik_indir.py).")


def eyer_bul(s) -> Vector:
    """At sırtındaki eyer noktası: gövdenin orta-arka bölgesinde, orta hatta en yüksek sırt noktası (şablon uzayı)."""
    pts = [o.matrix_world @ v.co for o in s.mesler for v in o.data.vertices]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    L, W = mx.y - mn.y, mx.x - mn.x
    orta = (mn.y + mx.y) / 2
    aday = [p for p in pts if abs(p.x - (mn.x + mx.x) / 2) < 0.12 * W and orta - 0.2 * L <= p.y <= orta + 0.02 * L
            and p.z < 0.8 * mx.z]
    if not aday:
        return Vector((0, orta - 0.05 * L, 0.66 * mx.z))
    en = max(aday, key=lambda p: p.z)
    return Vector(((mn.x + mx.x) / 2, en.y, en.z))


def dortayakli_rig(s):
    """Faz-76E oto-rig: iskeletsiz gerçekçi at (+Y ileri, Z=0 taban) için gövde/boyun + 4 bacak × 2 kemik,
    geometriden ağırlık (diz ve karın geçişleri yumuşak) ve Gallop / Walk / Idle döngüleri."""
    pts = [(o, i, o.matrix_world @ v.co) for o in s.mesler for i, v in enumerate(o.data.vertices)]
    zs = [p.z for _, _, p in pts]
    H = max(zs)
    xs = [p.x for _, _, p in pts]
    ys = [p.y for _, _, p in pts]
    L = max(ys) - min(ys)
    karin, diz = 0.42 * H, 0.21 * H
    alt_p = [p for _, _, p in pts if p.z < 0.5 * karin]
    if len(alt_p) < 40:
        raise SystemExit(f"{s.id}: oto_rig — bacak bölgesi bulunamadı")
    ort_y = sorted(p.y for p in alt_p)[len(alt_p) // 2]
    ort_x = sorted(p.x for p in alt_p)[len(alt_p) // 2]
    bacak = {}
    for ad, sx, sy in (("FL", 1, 1), ("FR", -1, 1), ("BL", 1, -1), ("BR", -1, -1)):
        grup = [p for p in alt_p if (p.x - ort_x) * sx > 0 and (p.y - ort_y) * sy > 0]
        if len(grup) < 10:
            raise SystemExit(f"{s.id}: oto_rig — {ad} bacağı ayrıştırılamadı")
        bacak[ad] = Vector((sum(p.x for p in grup) / len(grup), sum(p.y for p in grup) / len(grup), 0))
    y_on = max(b.y for b in bacak.values())
    y_arka = min(b.y for b in bacak.values())
    ad_ = bpy.data.armatures.new(f"{s.id}_oto_rig")
    arm = nesne(f"{s.id}_oto_rig", ad_, SABLON_KOL)
    arm.parent = s.kok
    arm.matrix_parent_inverse = s.kok.matrix_world.inverted()
    bpy.context.view_layer.objects.active = arm
    arm.hide_viewport = False
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ad_.edit_bones
    g = eb.new("govde")
    g.head, g.tail = (ort_x, y_arka - 0.1, karin + 0.3), (ort_x, y_on + 0.1, karin + 0.3)
    b_ = eb.new("boyun")
    b_.head, b_.tail = (ort_x, y_on + 0.05, karin + 0.45), (ort_x, y_on + 0.22 * L, 0.88 * H)
    b_.parent = g
    for ad, c in bacak.items():
        u = eb.new(f"ust.{ad}")
        u.head, u.tail = (c.x, c.y, karin + 0.05), (c.x, c.y, diz)
        u.parent = g
        a = eb.new(f"alt.{ad}")
        a.head, a.tail = (c.x, c.y, diz), (c.x, c.y + 0.001, 0.02)
        a.parent, a.use_connect = u, True
    bpy.ops.object.mode_set(mode="OBJECT")
    yaricap = 0.42 * min((bacak["FL"] - bacak["FR"]).length, (bacak["FL"] - bacak["BL"]).length)
    y_boyun = y_on - 0.02 * L
    for o in s.mesler:
        gruplar = {}

        def vg(ad, o=o, gruplar=gruplar):
            if ad not in gruplar:
                gruplar[ad] = o.vertex_groups.get(ad) or o.vertex_groups.new(name=ad)
            return gruplar[ad]
        mw = o.matrix_world
        for i, v in enumerate(o.data.vertices):
            p = mw @ v.co
            yakin = min(bacak.items(), key=lambda kv: (kv[1].x - p.x) ** 2 + (kv[1].y - p.y) ** 2)
            d = math.hypot(yakin[1].x - p.x, yakin[1].y - p.y)
            if p.z < karin + 0.12 and d < yaricap:
                ust = min(1.0, max(0.0, (karin + 0.12 - p.z) / 0.30))
                k = min(1.0, max(0.0, (diz + 0.08 - p.z) / 0.16))
                for ad, w in ((f"ust.{yakin[0]}", ust * (1 - k)), (f"alt.{yakin[0]}", ust * k), ("govde", 1 - ust)):
                    if w > 1e-3:
                        vg(ad).add([i], w, "REPLACE")
            elif p.y > y_boyun and p.z > karin + 0.25:
                w = min(1.0, max(0.0, (p.y - y_boyun) / (0.18 * L)))
                vg("boyun").add([i], w, "REPLACE")
                if w < 1:
                    vg("govde").add([i], 1 - w, "REPLACE")
            else:
                vg("govde").add([i], 1.0, "REPLACE")
        m = o.modifiers.new("Armature", "ARMATURE")
        m.object = arm
        o.modifiers.move(len(o.modifiers) - 1, 0)
    arm.animation_data_create()
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    faz = {"FL": 0.0, "FR": 0.25, "BL": 0.55, "BR": 0.8}
    animler = {}
    for ad, uz, gu, ga in (("Gallop", 10, 34, 46), ("Walk", 26, 16, 24), ("Idle", 48, 0, 0)):
        act = bpy.data.actions.new(f"{s.id}|{ad}")
        arm.animation_data.action = act
        for f in range(0, uz + 1):
            t = 2 * math.pi * f / uz
            for b, ph in faz.items():
                arm.pose.bones[f"ust.{b}"].rotation_euler = (math.radians(gu) * math.sin(t + 2 * math.pi * ph), 0, 0)
                arm.pose.bones[f"alt.{b}"].rotation_euler = (
                    math.radians(ga) * max(0.0, math.sin(t + 2 * math.pi * ph + 1.2)), 0, 0)
            arm.pose.bones["govde"].rotation_euler = (math.radians(3 if gu else 0.6) * math.sin(2 * t), 0, 0)
            arm.pose.bones["boyun"].rotation_euler = (math.radians(7 if gu else 2.5) * math.sin(t + 0.8), 0, 0)
            for pb in arm.pose.bones:
                pb.keyframe_insert("rotation_euler", frame=f + 1)
        animler[act.name] = act
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.rotation_euler = (0, 0, 0)
    arm.hide_viewport = arm.hide_render = True
    RAPOR.setdefault("oto_rig", {})[s.id] = {"kemik": len(ad_.bones), "karin_z": round(karin, 2),
                                             "diz_z": round(diz, 2), "bacak_yaricap": round(yaricap, 2)}
    return arm, animler


class StatikSablon:
    """Statik gerçekçi model (yapı/gemi/silah/doğa): içe aktar → metrik ölçek (1 birim = 1 m) → taban Z=0 → yön →
    Shade Smooth + keskin kenar → PBR denetimi. yerlestir() veri paylaşan kopya üretir (bellek dostu)."""

    def __init__(self, v: dict, kol):
        self.v, self.id = v, v["id"]
        self.rol = v.get("rol") or v["kategori"]
        objs = model_ice_aktar(v["yol"])
        self.mesler = [o for o in objs if o.type == "MESH"]
        if not self.mesler:
            raise SystemExit(f"{self.id}: modelde ağ yok")
        self.kok = nesne(f"STATIK_{self.id}", None, kol)
        for o in objs:
            for k in o.users_collection:
                k.objects.unlink(o)
            kol.objects.link(o)
            if o.parent is None:
                o.parent = self.kok
        mn, mx = _dunya_kutusu(objs)
        olc, self.birim = metrik_olcek(self.rol, mx - mn)
        for o in self.kok.children:
            o.location -= Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))
        self.kok.scale = (olc,) * 3
        b = mx - mn
        if self.rol == "gemi" and b.x > b.y:      # gemi boyu +Y
            self.kok.rotation_euler.z = math.pi / 2
        elif self.rol in ("sur",) and b.y > b.x:  # sur boyu X (kameraya cephe)
            self.kok.rotation_euler.z = math.pi / 2
        elif self.rol == "saray" and b.x > b.y:   # saray/avlu boyu +Y (yürüyüş ekseni)
            self.kok.rotation_euler.z = math.pi / 2
        if v.get("on_yonu") in ("-Y", "-X"):      # Faz-76F: kayıtta pruva ters → 180° (gemi geri geri gitmesin)
            self.kok.rotation_euler.z += math.pi
        bpy.context.view_layer.update()
        mn2, mx2 = _dunya_kutusu(objs)
        self.boyut = mx2 - mn2
        yumusat_aglar(self.mesler, 35.0, self.id)
        RAPOR.setdefault("statik_modeller", []).append({
            "id": self.id, "rol": self.rol, "kaynak_birim": self.birim, "olcek": round(olc, 5),
            "boyut_m": [round(x, 2) for x in self.boyut], "taban_z": round(mn2.z, 3), "pbr": pbr_denetle(self.mesler),
            "stilize": bool(v.get("stilize")), "kaynak_turu": v.get("kaynak_turu")})
        for o in [self.kok, *self.kok.children_recursive]:
            o.hide_render = o.hide_viewport = True

    def yerlestir(self, ad, kol, konum=(0, 0, 0), don_z=0.0, olcek=1.0):
        kok = nesne(ad, None, kol)
        kok.scale = tuple(c * olcek for c in self.kok.scale)
        kok.rotation_euler = (0, 0, self.kok.rotation_euler.z + don_z)
        kok.location = konum
        harita = {}
        for o in self.kok.children_recursive:
            n = o.copy()
            kol.objects.link(n)
            n.hide_render = n.hide_viewport = False
            harita[o] = n
        for o, n in harita.items():
            n.parent = harita.get(o.parent, kok)
            n.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        return kok


def yumusat_aglar(mesler, aci_derece: float, kimlik: str):
    for o in mesler:
        me = o.data
        for pg in me.polygons:
            pg.use_smooth = True
        if hasattr(me, "set_sharp_from_angle"):
            me.set_sharp_from_angle(angle=math.radians(aci_derece))
        if not any(m.type == "WEIGHTED_NORMAL" for m in o.modifiers):
            w = o.modifiers.new("agirlikli_normal", "WEIGHTED_NORMAL")
            w.keep_sharp, w.weight, w.mode = True, 50, "FACE_AREA"
            w.show_viewport = False
    RAPOR.setdefault("yumusatma", {})[kimlik] = len(mesler)


STATIK: dict = {}


def statik(rol: str, kategori: str, zorunlu_final: bool = True, sec: int = 0, desen: str | None = None):
    """Rol için statik şablon (önbellekli). Kütüphanede yoksa None; FINAL'de zorunluysa açık hata."""
    adaylar = sorted((v for v in IS["varliklar"].get(rol, []) if not desen or re.search(desen, v["id"], re.I)),
                     key=lambda v: (bool(v.get("stilize")), v.get("kaynak_turu") == "uretim_yedek", v["id"]))
    # sıra: gerçek indirilen/taranan → Blender üretim yedeği → stilize (yalnız önizleme)
    if not adaylar:
        if FINAL and zorunlu_final:
            ilkel_yasak(rol, kategori)
        return None
    v = adaylar[sec % len(adaylar)]
    if v["id"] not in STATIK:
        STATIK[v["id"]] = StatikSablon(v, SABLON_KOL)
    return STATIK[v["id"]]


# ------------------------------------------------------------------ doğa: yeşillik dağıtımı (parçacık örnekleme)
YESILLIK = {   # profil → grup: (rol, ad deseni, önizleme adedi, final adedi, koridor dışı?)
    "varsayilan": [("agac", r"mese|koknar|cam(?!_karli)|oak|fir|pine|tree", 30, 260, True),
                   ("cimen", r".", 140, 6000, False), ("cali", r".", 40, 900, True), ("kaya", r".", 30, 400, False)],
    "kis_seferi": [("agac", r"karli|snow|koknar|fir", 30, 260, True), ("kaya", r".", 30, 300, False)],
    "col_seferi": [("agac", r"palm", 8, 60, True), ("kaya", r".", 30, 350, False)],
}


def yesillik_dagit(ar, koridor_x: float = 14.0):
    """Ovalara ve dağ eteklerine gerçek 3D yeşillik: kütüphanedeki doga modelleri saç parçacığıyla (koleksiyon
    örnekleme) araziye dağıtılır. Yoğunluk köşe grubu: eğim (düz → çimen/ağaç, dik → kaya) ve aksiyon koridoru."""
    if HAFIF:
        RAPOR.setdefault("hafif_kapali", []).append("yesillik")
        return
    plan = YESILLIK.get(CV["profil"], YESILLIK["varsayilan"])
    me = ar.o.data
    kurulan, eksik = [], []
    for rol, desen, n_on, n_fin, koridor_disi in plan:
        sab = statik(rol, "doga", zorunlu_final=False, desen=desen) or statik(rol, "doga", zorunlu_final=False)
        if sab is None:
            eksik.append(rol)
            continue
        vg = ar.o.vertex_groups.new(name=f"yogunluk_{rol}")
        for v in me.vertices:
            egim = v.normal.z
            w = (min(1.0, max(0.0, (egim - 0.75) / 0.2)) if rol != "kaya" else min(1.0, max(0.15, (0.97 - egim) * 3)))
            if koridor_disi and abs(v.co.x) < koridor_x:
                w = 0.0
            if w > 0:
                vg.add([v.index], w, "REPLACE")
        kol = bpy.data.collections.new(f"ornek_{rol}")   # sahneye bağlı değil: yalnız örnekleme kaynağı
        sab.yerlestir(f"ornek_{rol}_kok", kol)
        m = ar.o.modifiers.new(f"yesillik_{rol}", "PARTICLE_SYSTEM")
        ps = ar.o.particle_systems[m.name]
        s = ps.settings
        s.type = "HAIR"
        s.count = n_fin if FINAL else n_on
        s.use_advanced_hair = True
        s.render_type = "COLLECTION"
        s.instance_collection = kol
        s.use_whole_collection = True
        s.particle_size, s.size_random = 1.0, 0.35
        s.use_rotations, s.rotation_mode = True, "GLOB_Z"
        s.phase_factor_random = 2.0
        s.hair_length = 1.0
        s.display_percentage = 100
        ps.vertex_group_density = vg.name
        ps.seed = RND.randint(0, 9999)
        kurulan.append({"rol": rol, "model": sab.id, "adet": s.count})
    ar.o.show_instancer_for_render = True
    RAPOR["yesillik"] = {"kurulan": kurulan, "eksik": eksik}
    if FINAL and CV["profil"] in ("bozkir_safak", "kusatma_firtina", "gece_baskini") and \
            not any(k["rol"] == "agac" for k in kurulan):
        ilkel_yasak("yeşillik (ağaç/çimen)", "doga")


def arazi_malzemesi() -> bpy.types.Material:
    """Gerçekçi arazi: profil zemini + düz ovalarda çimen örtüsü + dik yamaçlarda kaya (eğime göre karışım) + displacement
    (varsa disp haritası: Cycles'ta gerçek yer değiştirme, EEVEE'de kabartma)."""
    d = IS["dokular"]
    m = MALZ["zemin"]
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    katman = [(k, d[k]) for k in ("cimen", "kaya") if d.get(k)
              and not (k == "cimen" and CV["profil"] in ("kis_seferi", "col_seferi"))]
    if katman:
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Normal"], sep.inputs[0])
        for rol, doku in katman:
            alt = pbr_malzeme(f"arazi_{rol}", doku, 4.0 if rol == "cimen" else 6.0)
            ab = alt.node_tree.nodes.get("Principled BSDF")
            renk = ab.inputs["Base Color"].links[0].from_socket
            mr = nt.nodes.new("ShaderNodeMapRange")
            if rol == "kaya":
                mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.88, 0.72
            else:
                mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.9, 0.97
            nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
            # alt malzemenin doku düğümlerini ana ağaca kopyalamak yerine renk çıktısını grup üzerinden al
            img = next(n for n in alt.node_tree.nodes if n.type == "TEX_IMAGE")
            yeni = nt.nodes.new("ShaderNodeTexImage")
            yeni.image, yeni.projection, yeni.projection_blend = img.image, "BOX", 0.2
            tc = nt.nodes.new("ShaderNodeTexCoord")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (1 / (4.0 if rol == "cimen" else 6.0),) * 3
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], yeni.inputs["Vector"])
            mx = nt.nodes.new("ShaderNodeMix")
            mx.data_type = "RGBA"
            nt.links.new(b.inputs["Base Color"].links[0].from_socket, mx.inputs["A"])
            nt.links.new(yeni.outputs["Color"], mx.inputs["B"])
            nt.links.new(mr.outputs["Result"], mx.inputs["Factor"])
            nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
            del renk
    disp = d["zemin"].get("displacement")
    if disp and os.path.exists(str(disp)):
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = _img(disp, False)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / 3.0,) * 3
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], img.inputs["Vector"])
        dn = nt.nodes.new("ShaderNodeDisplacement")
        dn.inputs["Scale"].default_value = 0.12
        nt.links.new(img.outputs["Color"], dn.inputs["Height"])
        nt.links.new(dn.outputs["Displacement"], nt.nodes.get("Material Output").inputs["Displacement"])
        if hasattr(m, "displacement_method"):
            m.displacement_method = "BOTH"
    RAPOR["arazi_malzemesi"] = {"katman": [k for k, _ in katman], "displacement": bool(disp)}
    return m


# ------------------------------------------------------------------ deniz: Ocean modifier + fiziksel su
def deniz_kur(merkez_y: float, dalga: float = 1.0):
    me = bpy.data.meshes.new("deniz")
    o = nesne("deniz", me)
    o.location = (0, merkez_y, 0)
    oc = o.modifiers.new("okyanus", "OCEAN")
    oc.geometry_mode = "GENERATE"
    oc.resolution = 14 if FINAL else 7
    oc.spatial_size = 120
    oc.repeat_x = oc.repeat_y = 3
    oc.wave_scale = dalga
    oc.choppiness = 1.1
    oc.wind_velocity = 14.0
    oc.use_normals = True
    oc.use_foam, oc.foam_layer_name, oc.foam_coverage = True, "kopuk", 0.08
    for f in (1, N):
        oc.time = (f - 1) / FPS
        oc.keyframe_insert("time", frame=f)
    for fc in fcurve_listesi(o):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    m = bpy.data.materials.new("su")
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (0.03, 0.11, 0.13, 1)
    b.inputs["Roughness"].default_value = 0.035 if FINAL else 0.09   # EEVEE önizlemede gök yansıması yayılsın
    b.inputs["IOR"].default_value = 1.333
    if "Transmission Weight" in b.inputs:
        # Cycles (final): fiziksel kırılma; EEVEE önizleme: altta ışık yolu olmadığından siyaha düşmesin
        b.inputs["Transmission Weight"].default_value = 0.85 if FINAL else 0.0
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_name = "kopuk"
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.inputs["A"].default_value = (0.03, 0.11, 0.13, 1)
    mx.inputs["B"].default_value = (0.85, 0.88, 0.9, 1)
    kr = nt.nodes.new("ShaderNodeMapRange")   # yalnız dalga tepesinde köpük (geniş beyaz lekeler yok)
    kr.inputs["From Min"].default_value, kr.inputs["From Max"].default_value = 0.45, 1.0
    nt.links.new(at.outputs["Fac"], kr.inputs["Value"])
    nt.links.new(kr.outputs["Result"], mx.inputs["Factor"])
    nt.links.new(mx.outputs["Result"], b.inputs["Base Color"])
    ab = nt.nodes.new("ShaderNodeVolumeAbsorption")
    ab.inputs["Color"].default_value = (0.1, 0.45, 0.5, 1)
    ab.inputs["Density"].default_value = 0.15
    if SC.render.engine == "CYCLES":   # EEVEE nesne hacmini sınır kutusunda uygular → yüzey kararır; yalnız Cycles
        nt.links.new(ab.outputs[0], nt.nodes.get("Material Output").inputs["Volume"])
    for a, v in (("use_raytrace_refraction", True), ("use_screen_refraction", True)):
        if hasattr(m, a):
            setattr(m, a, v)
    me.materials.append(m)
    # Faz-76F: ufka kadar uzanan düz deniz (Ocean ağı 360 m'de biter; kenarı kadrajda "duvar" gibi görünmesin)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, merkez_y, -0.15))
    ufuk = bpy.context.active_object
    ufuk.name = "ufuk_denizi"
    ufuk.scale = (6000, 6000, 1)
    ufuk.data.materials.append(m)
    # deniz tabanı: kırılan ışığın düştüğü koyu kum-yosun zemin (sonsuz siyah yerine)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, merkez_y, -9.0))
    taban = bpy.context.active_object
    taban.name = "deniz_tabani"
    taban.scale = (400, 400, 1)
    tm = bpy.data.materials.new("deniz_tabani")
    tb = tm.node_tree.nodes.get("Principled BSDF")
    tb.inputs["Base Color"].default_value = (0.05, 0.09, 0.07, 1)
    tb.inputs["Roughness"].default_value = 0.95
    taban.data.materials.append(tm)
    RAPOR["deniz"] = {"cozunurluk": oc.resolution, "dalga": dalga, "ior": 1.333, "kopuk": True}
    return o


INSANSI_KEMIK = {   # rol → kemik adı deseni (mixamo, Rigify/UE, genel)
    "kalca": r"(^|:)hips$|pelvis",
    "omurga": r"(^|:)spine1?$|spine_0[12]",
    "gogus": r"(^|:)spine2$|chest|spine_03",
    "bas": r"(^|:)head$",
    "uyluk": r"upleg|thigh|upper_?leg",
    "baldir": r"(?<!up)leg$|calf|shin|lower_?leg|(^|:)(left|right)leg$",
    "ust_kol": r"(?<!fore)arm$|upper_?arm|upperarm",
    "on_kol": r"forearm|lower_?arm",
}


def insansi_dongu(s) -> dict:
    """Faz-76F: iskelet ne olursa olsun (mixamo, üretim yedeği, …) Walk / Run / Idle döngüleri: kemikler addan
    ve geometriden (taraf = x işareti) bulunur, salınımlar dünya ekseni etrafında verilip kemik yerel uzayına
    çevrilir (dinlenme pozundan bağımsız). T-pozlu kollar önce yana indirilir."""
    arm = s.arm
    bpy.context.view_layer.update()
    mw = arm.matrix_world
    aq = mw.to_quaternion()

    def bul(rol):
        return [b for b in arm.data.bones if re.search(INSANSI_KEMIK[rol], b.name.lower())]

    def taraf(b):
        return 1.0 if (mw @ b.head_local).x > 0 else -1.0
    kem = {r: bul(r) for r in INSANSI_KEMIK}
    if not kem["uyluk"] or not kem["baldir"]:
        raise SystemExit(f"{s.id}: insansı döngü — bacak kemikleri bulunamadı")
    for pb in arm.pose.bones:   # içe aktarılan klipten kalan poz (ör. mixamo kalça çökmesi) sıfırlanır
        pb.rotation_mode = "QUATERNION"
        pb.location, pb.scale = (0, 0, 0), (1, 1, 1)
    rest = {b.name: (aq @ b.matrix_local.to_quaternion()) for b in arm.data.bones}
    X, Y = Vector((1, 0, 0)), Vector((0, 1, 0))   # şablon +Y'ye bakar: X yanal eksen

    def koy(b, q_dunya, f):
        r = rest[b.name]
        pb = arm.pose.bones[b.name]
        pb.rotation_quaternion = r.inverted() @ q_dunya @ r
        pb.keyframe_insert("rotation_quaternion", frame=f)

    def kol_indir(b):   # T-poz: kol yataysa yana indir (Y ekseni etrafında)
        d = (mw @ b.tail_local) - (mw @ b.head_local)
        if d.length < 1e-6 or abs(d.normalized().z) > 0.6:
            return Quaternion()
        return Quaternion(Y, math.radians(72) * taraf(b))
    planlar = (("Walk", 32, 24, 32, 20, 14, 2.0), ("Run", 20, 42, 70, 38, 70, 9.0), ("Idle", 64, 0, 0, 0, 10, 0.0))
    animler = {}
    arm.animation_data_create()
    eski = arm.animation_data.action
    for ad, uz, bacak, diz, kol, dirsek, egilme in planlar:
        act = bpy.data.actions.new(f"{s.id}|{ad}")
        arm.animation_data.action = act
        for f in range(0, uz + 1):
            t = 2 * math.pi * f / uz
            nefes = math.sin(t) if ad == "Idle" else 0.0
            for b in kem["uyluk"]:
                koy(b, Quaternion(X, math.radians(bacak) * math.sin(t) * taraf(b)), f + 1)
            for b in kem["baldir"]:
                bk = max(0.0, math.sin(t * 1 + (0.0 if taraf(b) > 0 else math.pi) - 1.1)) if bacak else 0.0
                koy(b, Quaternion(X, -math.radians(diz) * bk), f + 1)
            for b in kem["ust_kol"]:
                koy(b, Quaternion(X, -math.radians(kol) * math.sin(t) * taraf(b) + math.radians(1.5) * nefes)
                    @ kol_indir(b), f + 1)
            for b in kem["on_kol"]:
                koy(b, Quaternion(X, math.radians(dirsek) * (1.0 + 0.3 * math.sin(t))), f + 1)
            for b in kem["omurga"][:1]:
                koy(b, Quaternion(X, math.radians(egilme + 1.2 * nefes)) @
                    Quaternion(Vector((0, 0, 1)), math.radians(4 if bacak else 0) * math.sin(t)), f + 1)
            for b in kem["gogus"][:1]:
                koy(b, Quaternion(X, math.radians(0.8) * nefes), f + 1)
            for b in kem["kalca"][:1]:   # kök konumu açıkça sıfır (eski klibin ötelemesi taşınmasın)
                arm.pose.bones[b.name].location = (0, 0, 0)
                arm.pose.bones[b.name].keyframe_insert("location", frame=f + 1)
        animler[act.name] = act
    arm.animation_data.action = eski
    for pb in arm.pose.bones:
        pb.rotation_quaternion = Quaternion()
    RAPOR.setdefault("insansi_dongu", {})[s.id] = {k: len(v) for k, v in kem.items()}
    return animler


def sablonlari_yukle():
    global SABLON_KOL
    SABLON_KOL = koleksiyon("sablonlar")
    sab = {}
    for v in IS["varliklar"].get("insan", []):
        sab[v["id"]] = Sablon(v, 1.78, SABLON_KOL)
    for v in IS["varliklar"].get("at", []):
        sab[v["id"]] = Sablon(v, 2.3, SABLON_KOL)
    for s in sab.values():   # animasyonsuz rig'li modeller: aynı adlandırmalı canlı şablondan aktarım
        if s.rol == "insan" and s.arm and not s.anim_bul("walk", kati=True):
            # Faz-76F: yürü/koş/dur döngüsü olmayan insan rig'i (mixamo vb.): aktarım denenir, olmazsa iskelete göre
            # üretilir (kemik adı + geometri; mevcut klipler korunur)
            for k in sorted(sab.values(), key=lambda x: -len(x.animler)):
                if k is not s and k.rol == "insan" and k.anim_bul("walk", kati=True):
                    yeni = animasyon_aktar(s, k)
                    if yeni:
                        s.animler, s.aktarim = {**s.animler, **yeni}, k.id
                        break
            if not s.anim_bul("walk", kati=True):
                s.animler = {**s.animler, **insansi_dongu(s)}
        if s.animler:
            continue
        for k in sorted(sab.values(), key=lambda x: -len(x.animler)):
            if k is not s and k.animler and k.rol == s.rol:
                yeni = animasyon_aktar(s, k)
                if yeni:
                    s.animler, s.aktarim = yeni, k.id
                    break
        if not s.animler:
            raise SystemExit(f"{s.id}: animasyon yok ve uyumlu iskeletten aktarılamadı (hareketsiz model)")
    for s in sab.values():
        yumusat(s)
        if s.rol == "at":   # Faz-76C: metalik olmayan tüy
            for o in s.mesler:
                for sl in o.material_slots:
                    b = sl.material and sl.material.node_tree and sl.material.node_tree.nodes.get("Principled BSDF")
                    if b:
                        b.inputs["Metallic"].default_value = 0.0
                        b.inputs["Roughness"].default_value = 0.62
    RAPOR["animasyon_aktarimi"] = {s.id: s.aktarim for s in sab.values() if s.aktarim}
    ekipman_tak(sab)
    cesitlilik_golgelendirici(sab)
    return sab


def yumusat(s, aci_derece: float | None = None):
    """Faz-76D: at/insan tüm ağ parçaları Shade Smooth; keskin kenarlar açıdan (auto smooth karşılığı:
    Mesh.set_sharp_from_angle) korunur; Weighted Normal (keep_sharp) büyük yüzlere ağırlık verir."""
    aci_derece = aci_derece or (60.0 if s.rol == "at" else 35.0)   # low-poly at: daha geniş açı
    n = 0
    for o in s.mesler:
        me = o.data
        for pg in me.polygons:
            pg.use_smooth = True
        if hasattr(me, "set_sharp_from_angle"):
            me.set_sharp_from_angle(angle=math.radians(aci_derece))
        if not any(m.type == "WEIGHTED_NORMAL" for m in o.modifiers):
            w = o.modifiers.new("agirlikli_normal", "WEIGHTED_NORMAL")
            w.keep_sharp, w.weight, w.mode = True, 50, "FACE_AREA"
            w.show_viewport = False   # yalnız render'da (kare adımlama / simülasyon pişirme hızlı kalır)
        n += 1
    RAPOR.setdefault("yumusatma", {})[s.id] = n


def animasyon_aktar(hedef, kaynak, adlar=("idle", "walk", "run")) -> dict:
    """Rest-pozu duyarlı aktarım (dünya uzayı delta): kaynak kemiğin dinlenmeden poza dünya dönüşü, aynı adlı hedef
    kemiğe uygulanır (Quaternius adlandırması ortak: Hips/Torso/UpperArm.L/…; Palm↔Hand). Yerel dönüş:
    L = R_c⁻¹ · R_p · P_p⁻¹ · P_c. Kök hareketi yok (yerinde döngüler)."""
    ta, sa = hedef.arm, kaynak.arm
    if ta is None or sa is None:
        return {}
    esle = {b.name: b.name for b in ta.data.bones if b.name in sa.data.bones}
    for t_, s_ in (("Hand.L", "Palm.L"), ("Hand.R", "Palm.R")):
        if t_ in ta.data.bones and s_ in sa.data.bones:
            esle[t_] = s_
    if len(esle) < 8:
        return {}
    bpy.context.view_layer.update()
    aq_t, aq_s = ta.matrix_world.to_quaternion(), sa.matrix_world.to_quaternion()
    Rt = {b.name: b.matrix_local.to_quaternion() for b in ta.data.bones}
    Rs = {b.name: b.matrix_local.to_quaternion() for b in sa.data.bones}
    gizli = (sa.hide_viewport, kaynak.kok.hide_viewport)
    sa.hide_viewport = kaynak.kok.hide_viewport = False
    sad = sa.animation_data or sa.animation_data_create()
    eski = sad.action
    ta.animation_data_create()
    for pb in ta.pose.bones:
        pb.rotation_mode = "QUATERNION"
    out = {}
    for ad in adlar:
        act_s = kaynak.anim_bul(ad, kati=True)
        if act_s is None:
            continue
        sad.action = act_s
        sl = _slot(act_s, "OBJECT", sa.name)
        if sl:
            sad.action_slot = sl
        kisa = act_s.name.split("|")[-1]
        yeni = bpy.data.actions.new(f"{hedef.id}|{kisa}")
        ta.animation_data.action = yeni
        f0, f1 = int(act_s.frame_range[0]), int(act_s.frame_range[1])
        for f in sorted(set(list(range(f0, f1 + 1, 2)) + [f1])):
            SC.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            ev = sa.evaluated_get(dg)
            P: dict = {}
            for b in ta.data.bones:   # ebeveynler önce
                ebe = b.parent.name if b.parent else None
                if b.name in esle:
                    sn = esle[b.name]
                    D = (aq_s @ ev.pose.bones[sn].matrix.to_quaternion()) @ (aq_s @ Rs[sn]).inverted()
                    P[b.name] = aq_t.inverted() @ D @ aq_t @ Rt[b.name]
                    L = (Rt[b.name].inverted() @ Rt[ebe] @ P[ebe].inverted() @ P[b.name]) if ebe \
                        else Rt[b.name].inverted() @ P[b.name]
                    pb = ta.pose.bones[b.name]
                    pb.rotation_quaternion = L
                    pb.keyframe_insert("rotation_quaternion", frame=f)
                else:
                    P[b.name] = (P[ebe] @ Rt[ebe].inverted() @ Rt[b.name]) if ebe else Rt[b.name]
        out[yeni.name] = yeni
    sad.action = eski
    ta.animation_data.action = None
    for pb in ta.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
    sa.hide_viewport, kaynak.kok.hide_viewport = gizli
    return out


def _ekipman_ice_aktar(v, uzun_m, kol, tur="uzun"):
    """tur='uzun': en uzun eksen → Z (mızrak/kılıç); tur='yuz': en ince eksen → X (kalkan yüzü ±X)."""
    objs = [o for o in model_ice_aktar(v["yol"]) if o.type == "MESH"]
    if not objs:
        return None
    for o in objs:
        for k in o.users_collection:
            k.objects.unlink(o)
        kol.objects.link(o)
    bpy.context.view_layer.update()
    mn, mx = _dunya_kutusu(objs)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.parent = None
    ana = objs[0]
    if len(objs) > 1:   # tek nesneye birleştir
        with bpy.context.temp_override(active_object=ana, selected_editable_objects=objs, object=ana):
            bpy.ops.object.join()
    ana = bpy.data.objects[ana.name]
    me = ana.data
    ana.data.transform(ana.matrix_world)
    ana.matrix_world = Matrix.Identity(4)
    boy = mx - mn
    merkez = (mn + mx) / 2
    me.transform(Matrix.Translation(-merkez))
    if tur == "uzun":
        eks = max(range(3), key=lambda i: boy[i])
        if eks != 2:   # uzun ekseni Z'ye çevir
            me.transform((Euler((math.pi / 2, 0, 0)) if eks == 1 else Euler((0, -math.pi / 2, 0))).to_matrix().to_4x4())
    else:
        ince = min(range(3), key=lambda i: boy[i])
        if ince != 0:   # ince ekseni X'e çevir
            me.transform((Euler((0, 0, math.pi / 2)) if ince == 1 else Euler((0, math.pi / 2, 0))).to_matrix().to_4x4())
        eks = max(range(3), key=lambda i: boy[i])
    me.transform(Matrix.Scale(uzun_m / max(1e-6, boy[eks]), 4))
    ana.hide_render = ana.hide_viewport = True
    return ana


def ekipman_tak(sab):
    """Faz-76C: savaş setlerinde piyadeye mızrak (sağ el) ve kalkan (sol ön kol) — dinlenme pozunda bağlanır,
    kopyalarla birlikte çoğalır. Kütüphanede yoksa atlanır (rapora yazılır)."""
    eq = IS["varliklar"].get("mizrak", []) + IS["varliklar"].get("kalkan", [])
    if TARIF["set"] == "saray_salonu" or not eq:
        RAPOR["ekipman"] = {"takilan": 0, "neden": "saray seti ya da ekipman yok" if eq else "ekipman yok"}
        return
    mizrak_v = next((v for v in eq if re.search(r"mizrak|spear|pike|lance", v["id"], re.I)), None)
    kalkan_v = [v for v in eq if re.search(r"kalkan|shield", v["id"], re.I)]
    mizrak = _ekipman_ice_aktar(mizrak_v, 2.5, SABLON_KOL) if mizrak_v else None
    kalkanlar = [x for x in (_ekipman_ice_aktar(v, 0.7, SABLON_KOL, "yuz") for v in kalkan_v) if x]
    takilan = 0
    for i, s in enumerate(x for x in sab.values() if x.rol == "insan" and x.arm):
        if re.search(r"kral|king|kadin|woman|medieval", s.id, re.I):
            continue
        arm = s.arm
        gizli = [(o, o.hide_viewport) for o in [s.kok, *s.kok.children_recursive]]
        for o, _ in gizli:   # gizli şablon değerlendirilmez: poz matrisleri için geçici görünür
            o.hide_viewport = False
        bpy.context.view_layer.update()
        mw = arm.matrix_world
        # T-pozlu rig'lerde el/ön kol yönü yürüyüşte 90° değişir: mızrak gövdeyle (iskelet nesnesi) dik taşınır,
        # kalkan göğüs/gövde kemiğine (dinlenmede de yürüyüşte de dik) bağlanır
        el = next((b for b in ("Hand.R", "Palm.R", "hand_r", "mixamorig:RightHand") if b in arm.data.bones), None)
        kol_ = next((b for b in ("Chest", "Torso", "spine_03", "Spine2", "mixamorig:Spine2", "Abdomen")
                     if b in arm.data.bones), None)
        for parca, kemik, konum_fn in ((mizrak, el, "el"), (kalkanlar[i % len(kalkanlar)] if kalkanlar else None,
                                                               kol_, "kol")):
            if parca is None or kemik is None:
                continue
            o = parca.copy()
            SABLON_KOL.objects.link(o)
            b = arm.data.bones[kemik]
            uc_ = mw @ b.tail_local
            bas = mw @ b.head_local
            boy = s.boy
            if konum_fn == "el":   # dik mızrak: sağ yanda, el yüksekliğinde tutulur
                W = Matrix.Translation(Vector((0.32 * boy / 1.78, 0.12, 0.5 * boy + 0.25)))
            else:                  # kalkan: gövdenin sol yanında, yüzü dışa (-X), hafif öne
                W = Matrix.Translation(Vector((-0.26 * boy / 1.78, 0.1, bas.z - 0.05)))
            # Blender'ın ebeveyn matrisini ölç (ebeveyn tersi = birim), sonra yerel = P⁻¹·W
            o.parent = arm
            if konum_fn == "el":
                o.parent_type = "OBJECT"
            else:
                o.parent_type = "BONE"
                o.parent_bone = kemik
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.matrix_basis = Matrix.Identity(4)
            o.hide_viewport = False
            bpy.context.view_layer.update()
            Pm = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
            o.matrix_basis = Pm.inverted() @ W
            o.hide_render = o.hide_viewport = True
            takilan += 1
        for o, h in gizli:
            o.hide_viewport = h
    RAPOR["ekipman"] = {"takilan": takilan, "mizrak": mizrak_v and mizrak_v["id"], "kalkan": [v["id"] for v in kalkan_v]}


# ------------------------------------------------------------------ Faz-76C: Object Info → Random çeşitlemesi
SIVIL_RE = r"kral|king|kadin|woman|queen|medieval"
METAL = r"armor|metal|steel|iron|chain|helmet|gold|silver|grey|gray|zirh"
ATLA = r"skin|eye|brow|hair|teeth|mouth|hoove|muzzle|lash|tongue|black"


def _rastgele(nt):
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    return oi.outputs["Random"]


def _rampa(nt, girdi, renkler, sabit=True):
    r = nt.nodes.new("ShaderNodeValToRGB")
    cr = r.color_ramp
    cr.interpolation = "CONSTANT" if sabit else "LINEAR"
    while len(cr.elements) < len(renkler):
        cr.elements.new(0.5)
    for i, (e, c) in enumerate(zip(cr.elements, renkler)):
        e.position = i / len(renkler)
        e.color = (*c, 1.0)
    nt.links.new(girdi, r.inputs["Fac"])
    return r.outputs["Color"]


def cesitlilik_golgelendirici(sab):
    """At tüyü (yağız/kır/doru/al), giysi/pelerin tonu ve zırh yıpranması — her kopya nesnede farklı (Object Info
    Random; malzemeler paylaşılır, rastgele değer nesne başınadır)."""
    cv = TARIF["cesitlilik"]
    say = {"at_tuyu": 0, "kumas": 0, "zirh": 0}
    gorulen = set()
    for s in sab.values():
        for o in s.mesler:
            for sl in o.material_slots:
                m = sl.material
                if m is None or m.name in gorulen or not m.node_tree:
                    continue
                gorulen.add(m.name)
                nt = m.node_tree
                b = nt.nodes.get("Principled BSDF")
                if b is None:
                    continue
                ad = m.name.lower()
                temel = b.inputs["Base Color"]
                kaynak = temel.links[0].from_socket if temel.links else None
                if s.rol == "at" and not s.v.get("stilize"):
                    # Faz-76E gerçekçi at: dokunun ayrıntısı korunur, tüy rengi dokuyla çarpılır (yağız/kır/doru/al)
                    if kaynak is None or re.search(r"eye|goz|hoof|toynak|tack|saddle|eyer|rein|dizgin", ad):
                        continue
                    tuy = _rampa(nt, _rastgele(nt), list(cv["at_tuy_renkleri"].values()))
                    kz = nt.nodes.new("ShaderNodeMix")
                    kz.data_type, kz.blend_type = "RGBA", "MULTIPLY"
                    kz.inputs["Factor"].default_value = 1.0
                    nt.links.new(tuy, kz.inputs["A"])
                    kz.inputs["B"].default_value = (2.2, 2.2, 2.2, 1)
                    mx = nt.nodes.new("ShaderNodeMix")
                    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
                    mx.inputs["Factor"].default_value = 0.85
                    nt.links.new(kaynak, mx.inputs["A"])
                    nt.links.new(kz.outputs["Result"], mx.inputs["B"])
                    nt.links.new(mx.outputs["Result"], temel)
                    say["at_tuyu"] += 1
                    continue
                if s.rol == "at":
                    if not ad.startswith("main"):
                        continue
                    kat = 0.6 if "dark" in ad else 1.35 if "light" in ad else 1.0
                    tuy = _rampa(nt, _rastgele(nt), list(cv["at_tuy_renkleri"].values()))
                    mx = nt.nodes.new("ShaderNodeMix")
                    mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
                    mx.inputs["Factor"].default_value = 1.0
                    nt.links.new(tuy, mx.inputs["A"])
                    mx.inputs["B"].default_value = (kat, kat, kat, 1)
                    nt.links.new(mx.outputs["Result"], temel)
                    say["at_tuyu"] += 1
                elif re.search(ATLA, ad):
                    continue
                elif re.search(METAL, ad):   # zırh yıpranması: pas/kir karışımı + pürüz
                    w0, w1 = cv["zirh_yipranma"]
                    rnd = _rastgele(nt)
                    ml = nt.nodes.new("ShaderNodeMapRange")
                    ml.inputs["To Min"].default_value, ml.inputs["To Max"].default_value = w0, w1
                    nt.links.new(rnd, ml.inputs["Value"])
                    nz = nt.nodes.new("ShaderNodeTexNoise")
                    nz.inputs["Scale"].default_value = 18.0
                    carp = nt.nodes.new("ShaderNodeMath")
                    carp.operation = "MULTIPLY"
                    nt.links.new(ml.outputs["Result"], carp.inputs[0])
                    nt.links.new(nz.outputs["Fac"], carp.inputs[1])
                    mx = nt.nodes.new("ShaderNodeMix")
                    mx.data_type = "RGBA"
                    nt.links.new(carp.outputs[0], mx.inputs["Factor"])
                    if kaynak:
                        nt.links.new(kaynak, mx.inputs["A"])
                    else:
                        mx.inputs["A"].default_value = temel.default_value
                    mx.inputs["B"].default_value = (0.11, 0.065, 0.035, 1)
                    nt.links.new(mx.outputs["Result"], temel)
                    pr = nt.nodes.new("ShaderNodeMapRange")
                    nt.links.new(carp.outputs[0], pr.inputs["Value"])
                    pr.inputs["To Min"].default_value, pr.inputs["To Max"].default_value = 0.35, 0.9
                    nt.links.new(pr.outputs["Result"], b.inputs["Roughness"])
                    say["zirh"] += 1
                else:   # kumaş / pelerin: ton kayması + parlaklık (nesne başına)
                    rnd = _rastgele(nt)
                    hs = nt.nodes.new("ShaderNodeHueSaturation")
                    hm = nt.nodes.new("ShaderNodeMapRange")
                    k_ = cv["kumas_ton_kaymasi"]
                    hm.inputs["To Min"].default_value, hm.inputs["To Max"].default_value = 0.5 - k_, 0.5 + k_
                    nt.links.new(rnd, hm.inputs["Value"])
                    nt.links.new(hm.outputs["Result"], hs.inputs["Hue"])
                    vm = nt.nodes.new("ShaderNodeMapRange")
                    vm.inputs["To Min"].default_value, vm.inputs["To Max"].default_value = cv["kumas_parlaklik"]
                    ters = nt.nodes.new("ShaderNodeMath")
                    ters.operation = "SUBTRACT"
                    ters.inputs[0].default_value = 1.0
                    nt.links.new(rnd, ters.inputs[1])
                    nt.links.new(ters.outputs[0], vm.inputs["Value"])
                    nt.links.new(vm.outputs["Result"], hs.inputs["Value"])
                    if kaynak:
                        nt.links.new(kaynak, hs.inputs["Color"])
                    else:
                        hs.inputs["Color"].default_value = temel.default_value
                    nt.links.new(hs.outputs["Color"], temel)
                    say["kumas"] += 1
    RAPOR["cesitlilik_golgelendirici"] = say


def kamera_yonetmeni(ozne: Ozne, arazi):
    """Her çekim: telefoto kamera + DOF odak boşluğu (özne) + nişan boşluğu (el kamerası gürültüsü) + marker."""
    kol = koleksiyon("kameralar")
    odak = nesne("odak", None, kol)
    for f in list(range(1, N + 1, 2)) + [N]:
        odak.location = ozne.konum(f) + Vector((0, 0, ozne.boy * 0.6))
        odak.keyframe_insert("location", frame=f)
    ro = bpy.data.objects.get("kenar_isik")
    if ro is not None:   # kenar ışığı özneyi izler: arkasında ve yukarıda, özneye (kameraya doğru) bakar
        ro.parent = odak
        ro.location = (0.0, 9.0, 5.0)
        ro.rotation_euler = Vector((0.0, -9.0, -5.0)).to_track_quat("-Z", "Y").to_euler()
    for c in TARIF["cekimler"]:
        cd = bpy.data.cameras.new(f"kamera_{c['no']}")
        cd.lens, cd.sensor_width, cd.sensor_fit = c["lens_mm"], 36.0, "AUTO"
        cd.clip_start, cd.clip_end = 0.3, 600
        hedef_k = KIRILMA_HEDEF.get("konum") if c["tur"] == "kirilma_genis" else None
        odak_c = odak
        if hedef_k is not None:   # kırılma çekimi: odak darbe noktasında (özne ile darbe arası kadraj)
            odak_c = nesne(f"odak_{c['no']}", None, kol)
            odak_c.location = hedef_k
        cd.dof.use_dof, cd.dof.aperture_fstop, cd.dof.focus_object = True, c["f_stop"], odak_c
        cam = nesne(f"kamera_{c['no']}_{c['tur']}", cd, kol)
        nis = nesne(f"nisan_{c['no']}", None, kol)
        bx, by = c["bakis"]
        bak = Vector((bx, by, 0))
        yan = Vector((by, -bx, 0)) * (0.9 if c["tur"] == "omuz_ustu" else 0.0)
        bas, son = c["bas_kare"], c["son_kare"]
        orta = ozne.konum((bas + son) // 2)
        for f in range(max(1, bas - 2), min(N, son + 2) + 1):
            p = ozne.konum(f) if c["takip"] else orta
            kp = p - bak * c["mesafe_m"] + yan
            sinir = TARIF.get("kamera_sinir")
            if sinir:   # iç mekân: kamerayı kutuya kırp (bakış ekseninde yaklaştır)
                d = c["mesafe_m"]
                while d > 6.0 and not (sinir["y"][0] <= kp.y <= sinir["y"][1]):   # X aşağıda sert kırpılır
                    d -= 0.25
                    kp = p - bak * d + yan
                # Faz-76E: gerçek mimari modelde sert kırpma (kamera duvar/sütun içine girmesin)
                kp.x = min(max(kp.x, sinir["x"][0]), sinir["x"][1])
                kp.y = min(max(kp.y, sinir["y"][0]), sinir["y"][1])
            zt = arazi.yukseklik(kp.x, kp.y)[0] if arazi else 0.0
            kz = max(zt, p.z) + c["yukseklik_m"]
            if sinir and "z" in sinir:
                kz = min(max(kz, sinir["z"][0]), sinir["z"][1])
            cam.location = (kp.x, kp.y, kz)
            cam.keyframe_insert("location", frame=f)
            hedef = ozne.konum(f) + Vector((0, 0, ozne.boy * NISAN_ORANI))
            if c["tur"] == "omuz_ustu":
                hedef += bak * 4.0
            if hedef_k is not None:
                hedef = hedef.lerp(hedef_k, 0.55)
            nis.location = hedef
            nis.keyframe_insert("location", frame=f)
        ct = cam.constraints.new("TRACK_TO")
        ct.target, ct.track_axis, ct.up_axis = nis, "TRACK_NEGATIVE_Z", "UP_Y"
        genlik_m = c["mesafe_m"] * math.tan(math.radians(c["el_kamerasi"]["genlik_derece"]))
        gurultu_ekle(nis, "location", 2 * genlik_m, FPS / c["el_kamerasi"]["frekans_hz"])
        m = SC.timeline_markers.new(f"C{c['no']}_{c['tur']}", frame=bas)
        m.camera = cam
        if c["no"] == 1:
            SC.camera = cam
        RAPOR["kameralar"].append({"ad": cam.name, "tur": c["tur"], "lens_mm": cd.lens, "f_stop": cd.dof.aperture_fstop,
                                   "dof": cd.dof.use_dof, "odak": odak_c.name, "kare": [bas, son],
                                   "el_kamerasi_m": round(genlik_m, 4), "match_on_action": c["match_on_action"],
                                   "kesme_olayi": c["kesme_olayi"]})


def suvari_hucum_mesafesi(t, t_kirilma, hiz_giris, hiz_cikis=2.0, fren_suresi=0.3):
    """Kırılma sonrası yumuşak frenleme; bağımsız Blender betiği için yerel yardımcı."""
    if t <= t_kirilma:
        return hiz_giris * max(0.0, t)
    if hiz_giris < 0 or hiz_cikis < 0 or fren_suresi <= 0:
        return 0.0
    dt = t - t_kirilma
    fren = min(dt, fren_suresi)
    fren_mesafesi = hiz_giris * fren + 0.5 * (hiz_cikis - hiz_giris) * fren * fren / fren_suresi
    return hiz_giris * t_kirilma + fren_mesafesi + hiz_cikis * max(0.0, dt - fren_suresi)


def set_acik_arazi(sab):
    ol = TARIF["olaylar"]
    kir = ol["kirilma"]

    def h(x, y):
        # yan tepeler ve uzak sırt: alçak güneşi (≈9°) KESMEZ (sırt eğimi < tan 9°), yalnız silüet verir
        k = max(0.0, abs(x) - 30) / 60
        uzak = max(0.0, y - 110) / 80
        return 0.9 * perlin(x, y, 28, 1.0) + 6 * k * k + 10 * uzak * uzak + 3 * k * perlin(x, y, 18, 4.0)
    ar = Arazi("arazi", 300, 1.0 if FINAL else (6.0 if HAFIF else 2.5), h, MALZ["zemin"])   # final: 1 m alt bölüm
    yesillik_dagit(ar)
    v_at = TARIF["ozne"]["hiz_m_sn"]
    v_ord = 1.5
    t_k = (kir - 1) / FPS
    y_cephe0 = 34.0
    y_suv0 = y_cephe0 - (v_at + v_ord) * t_k

    def suv_fn(f):
        t = (f - 1) / FPS
        return 0.0, y_suv0 + suvari_hucum_mesafesi(t, t_k, v_at, 2.0, 0.3)
    atlar = [s for s in sab.values() if s.rol == "at"]
    gercek = [s for s in atlar if not s.v.get("stilize")]
    atlar = gercek or atlar   # Faz-76E: gerçekçi at varsa yalnız o (stilize ile karışık sürü yok)
    if not atlar:
        raise SystemExit("süvari hücumu için kullanılabilir at modeli bulunamadı")
    insanlar = [s for s in sab.values() if s.rol == "insan"]
    kol = koleksiyon("suvari")
    kama = [(0, 0), (-2.6, -3.2), (2.6, -3.4), (-5.1, -6.5), (5.3, -6.6)]
    lider = None
    for i, (dx, dy) in enumerate(kama):
        sa = atlar[i % len(atlar)]
        kok, arm, km = sa.kopya(f"at_{i}", kol)
        tas = nesne(f"at_tasiyici_{i}", None, kol)
        kok.parent = tas

        def fn(f, dx=dx, dy=dy):
            x, y = suv_fn(f)
            return x + dx, y + dy, 0.0
        yol_anahtarla(tas, fn, ar, adim=2, egim=True)
        istenen_at_eylemi = ("gallop", "run", "horse")
        act = sa.anim_bul(*istenen_at_eylemi)
        if act is None:
            raise SystemExit(f"{sa.id}: süvari hücumu için at animasyonu bulunamadı")
        kay = (i * 5) % 11
        if arm:
            nla_ata(arm, act, kay, 1.0, sa.arm.name)
        if km:
            nla_ata(km.data.shape_keys, act, kay, 1.0)
        binici_ok = [x for x in insanlar if x.arm and not re.search(SIVIL_RE, x.id, re.I)] or \
            [x for x in insanlar if x.arm]
        if not binici_ok:
            raise SystemExit("süvari için rig'li binici insan modeli bulunamadı")
        bi = binici_ok[(i + 1) % len(binici_ok)]
        rk, rarm, _ = bi.kopya(f"binici_{i}", kol)
        for o in rk.children_recursive:   # piyade ekipmanı (dik mızrak/kalkan) binicide yok; süvari sancak taşır
            if o.parent_type == "BONE" or (o.parent and o.parent.type == "ARMATURE" and o.type == "MESH"
                                            and not o.modifiers):
                o.hide_render = o.hide_viewport = True
        rk.parent = tas
        # Faz-76E: binici kalçası atın eyer noktasına (sırt geometrisinden) + 4 cm eyer kalınlığı
        rk.location = (sa.eyer.x, sa.eyer.y - bi.kalca_y, sa.eyer.z + 0.04 - bi.kalca_z)
        RAPOR.setdefault("binici_eyer", []).append({"at": sa.id, "binici": bi.id, "tasiyici": tas.name,
                                                    "rig": rarm.name if rarm else None, "eyer_z": round(sa.eyer.z, 3),
                                                    "kalca_z_hedef": round(sa.eyer.z + 0.04, 3)})
        binici_idle = bi.anim_bul("idle", "stand")
        binici_pozu = binici_aksiyonu(bi) if rarm else None
        if rarm:
            if binici_idle is None or binici_pozu is None:
                raise SystemExit(f"{bi.id}: binici için güvenli Idle ve geometriden doğrulanmış oturuş pozu üretilemedi")
            nla_ata(rarm, binici_idle, (i * 7) % 13, 1.0, bi.arm.name, ust=binici_pozu)
        if i in (1, 2):
            sancak(f"suvari_sancak_{i}", tas, (0.5, -0.2 * sa.boy, sa.boy * 0.6), (0.45, 0.06, 0.04), kol)
        if i == 0:
            lider = tas
        RAPOR["kalabalik"].append({"id": sa.id, "binici": bi.id, "anim": act.name,
                                   "istenen_anim": list(istenen_at_eylemi),
                                   "anim_yedegi_kullanildi": not any(
                                       act.name.split("|")[-1].casefold().startswith(x) for x in istenen_at_eylemi),
                                   "binici_anim": binici_idle.name if binici_idle else None,
                                   "binici_oturus_pozu": binici_pozu.name if binici_pozu else None,
                                   "zaman_kaydirma": kay, "suvari": True, "tasiyici": tas.name})
    toz_y = yayici("toynak_tozu_yayici", (11, 9), lider, (0, -3.5, 0.05))
    t = FIZ["toz"]
    parcacik("toynak_tozu", toz_y, t["adet"], 1, N, t["omur_kare"], t["boyut_m"], kure("tz", 1.0, MALZ["toz"]),
             hiz_normal=t["yukselme_m_sn"], rastgele=1.4, yercekimi=-0.01, surtunme=0.5)
    # karşıdan yürüyen ordu (yüz -Y): kalabalık planı
    kol2 = koleksiyon("ordu")
    plan = IS["kalabalik"]

    def ordu_fn(f):
        t = (f - 1) / FPS
        return 0.0, -v_ord * min(t, t_k)
    kalabalik_kur(plan, sab, kol2, ar, ordu_fn, ("Walk",), yon=-1, bitis=kir - 1,
                  sonra=("Idle", "Run"), tepki_kare=kir, tepki_mesafe=0.7, tepki_sure_kare=14)
    for j, x in enumerate((-4.5, 3.8)):
        sancak(f"ordu_sancak_{j}", None, (x, y_cephe0 + 3.5, ar.yukseklik(x, y_cephe0 + 3.5)[0]), (0.12, 0.16, 0.32),
               kol2, direk_h=4.8)
    ay = yayici("ayak_tozu_yayici", (12, 6), None, (0, y_cephe0 + 2.5, ar.yukseklik(0, y_cephe0 + 2.5)[0] + 0.05))
    parcacik("ayak_tozu", ay, t["adet"] // 3, 1, N, t["omur_kare"], t["boyut_m"] * 0.8, kure("tz2", 1.0, MALZ["toz"]),
             hiz_normal=0.5, rastgele=0.6, yercekimi=-0.01, surtunme=0.6)
    yc = suv_fn(kir)[1] + 1.5
    KIRILMA_HEDEF["konum"] = Vector((0.0, yc, ar.yukseklik(0, yc)[0] + 1.3))
    darbe("carpisma", (0.0, yc, ar.yukseklik(0, yc)[0] + 1.3), kir, kivilcim=True, toz=True, nor=(0, -1, 0.5))
    RAPOR["ozne"] = {"tur": "at", "lider": lider.name}
    return Ozne(lambda f: suv_fn(f), 2.5, ar), ar


def set_kale_surlari(sab):
    ol = TARIF["olaylar"]
    kir, atis = ol["kirilma"], ol.get("atis", 40)

    def h(x, y):
        hendek = -1.6 * math.exp(-((y - 41.0) ** 2) / 3.0)
        k = max(0.0, abs(x) - 40) / 50
        return 0.45 * perlin(x, y, 22, 2.0) + hendek + 6 * k * k
    ar = Arazi("arazi", 260, 1.0 if FINAL else (6.0 if HAFIF else 2.0), h, MALZ["zemin"])
    yesillik_dagit(ar, koridor_x=18.0)
    kol = koleksiyon("sur")
    y_sur, sur_h = 46.0, 9.0
    sur_m = statik("sur", "mimari")          # FINAL: yoksa açık hata (ilkel blok yok)
    kule_m = statik("kule", "mimari", zorunlu_final=False)
    kapi_m = statik("kapi", "mimari", zorunlu_final=False)
    if sur_m is not None:   # Faz-76E: gerçek sur modülleri X boyunca dizilir, tabanı araziye oturur
        w = max(4.0, sur_m.boyut.x)
        n = int(math.ceil(90 / w))
        for i in range(n):
            x = -45 + (i + 0.5) * w
            sur_m.yerlestir(f"sur_{i:02d}", kol, (x, y_sur, ar.yukseklik(x, y_sur - 2)[0] - 0.3))
        sur_h = max(4.0, sur_m.boyut.z)
        for x in (-24.0, 24.0):
            if kule_m is not None:
                kule_m.yerlestir(f"kule_{x:+.0f}", kol, (x, y_sur, ar.yukseklik(x, y_sur - 3)[0] - 0.3))
                ust_z = ar.yukseklik(x, y_sur - 3)[0] + kule_m.boyut.z
            else:
                ust_z = sur_h + 1.0
            sancak(f"kule_sancak_{x:+.0f}", None, (x, y_sur, ust_z + 0.3), (0.5, 0.08, 0.05), kol, direk_h=3.0)
        if kapi_m is not None:
            kapi_m.yerlestir("kapi", kol, (0, y_sur - sur_m.boyut.y / 2 - 0.2, ar.yukseklik(0, y_sur - 3)[0]),
                             olcek=min(1.0, 0.8 * sur_h / max(1e-3, kapi_m.boyut.z)))
        RAPOR.setdefault("yapi_modelleri", []).extend(x.id for x in (sur_m, kule_m, kapi_m) if x)
    else:   # yalnız ÖNİZLEME: kütüphanede sur yoksa yer tutucu sur
        kutu("sur_govde", (0, y_sur, sur_h / 2 - 1), (90, 3.2, sur_h + 2), MALZ["tas"], kol)
        for i in range(-22, 23):
            kutu(f"mazgal_{i}", (i * 2.0, y_sur - 1.2, sur_h + 0.6), (1.1, 0.8, 1.2), MALZ["tas"], kol)
        for x in (-24.0, 24.0):
            silindir(f"kule_{x:+.0f}", (x, y_sur, -1), 4.2, sur_h + 6, MALZ["tas"], kol, seg=20)
            sancak(f"kule_sancak_{x:+.0f}", None, (x, y_sur, sur_h + 8.8), (0.5, 0.08, 0.05), kol, direk_h=3.0)
        RAPOR.setdefault("ilkel_yer_tutucu", []).append("sur/kule (önizleme)")
    # kuşatma makinesi: kütüphaneden mancınık ya da top (FINAL: zorunlu); önizlemede yoksa yer tutucu mancınık
    mk = koleksiyon("mancinik")
    mx_, my_ = 5.5, 10.0   # kolun önünde, geniş çekimin bakış ekseninde: kadrajda; mermi yolu sura doğru
    zm = ar.yukseklik(mx_, my_)[0]
    makine = statik("mancinik", "silah_kusatma", zorunlu_final=False) or \
        statik("top", "silah_kusatma", zorunlu_final=False)
    if makine is None and FINAL:
        ilkel_yasak("mancınık/top", "silah_kusatma")
    if makine is not None:
        makine.yerlestir("kusatma_makinesi", mk, (mx_, my_, zm))
        pivot = Vector((mx_, my_ + 0.3 * makine.boyut.y, zm + 0.85 * makine.boyut.z))
        RAPOR.setdefault("yapi_modelleri", []).append(makine.id)
    else:
        for dx in (-1.2, 1.2):
            kutu(f"mancinik_ray_{dx:+.0f}", (mx_ + dx, my_, zm + 0.35), (0.35, 5.5, 0.35), MALZ["ahsap"], mk)
            kutu(f"mancinik_dikme_{dx:+.0f}", (mx_ + dx, my_ + 0.6, zm + 1.9), (0.3, 0.3, 3.2), MALZ["ahsap"], mk)
        kutu("mancinik_mil", (mx_, my_ + 0.6, zm + 3.3), (2.8, 0.25, 0.25), MALZ["ahsap"], mk)
        kol_pivot = nesne("mancinik_kol_pivot", None, mk)
        kol_pivot.location = (mx_, my_ + 0.6, zm + 3.3)
        kol_ = kutu("mancinik_kol", (0, -3.0, 0), (0.28, 7.0, 0.28), MALZ["ahsap"], mk)
        kol_.parent = kol_pivot
        agirlik = kutu("mancinik_agirlik", (0, 0.9, -0.6), (1.4, 1.2, 1.2), MALZ["koyu"], mk)
        agirlik.parent = kol_pivot
        # kol: atış ucu geride yere çekili (+30°) → bırakınca yukarı-öne savrulur (-115…-128°) → geri salınım
        for f, a in ((1, 30), (atis - 1, 30), (atis + 3, -115), (atis + 6, -128), (atis + 12, -112)):
            kol_pivot.rotation_euler = (math.radians(a), 0, 0)
            kol_pivot.keyframe_insert("rotation_euler", frame=f)
        pivot = Vector((mx_, my_ + 0.6, zm + 3.3))
        RAPOR.setdefault("ilkel_yer_tutucu", []).append("mancınık (önizleme)")
    # mermi: kol ucundan sur yüzüne balistik yörünge (atış → kırılma)
    kaya_m = statik("kaya", "doga", zorunlu_final=False)
    if kaya_m is not None:   # gerçek taş gülle (kaya modeli, 0.9 m)
        mermi = kaya_m.yerlestir("mermi", mk, olcek=0.9 / max(1e-3, max(kaya_m.boyut)))
    elif FINAL:
        ilkel_yasak("mancınık güllesi (kaya)", "doga")
    else:
        mermi = nesne("mermi", kure("mermi", 0.45, MALZ["tas"], seg=12), mk)
    p0 = pivot + Euler((math.radians(-100), 0, 0)).to_matrix() @ Vector((0, -6.5, 0))
    p1 = Vector((1.5, y_sur - 1.75, 6.2))
    T = max(1, kir - atis)
    for f in range(1, N + 1):
        if f <= atis:
            q = pivot + (Euler((math.radians(30), 0, 0)).to_matrix() @ Vector((0, -6.2, 0.4)) if makine is None
                         else Vector((0, -0.5, 0.2)))
        elif f <= kir:
            u = (f - atis) / T
            q = p0.lerp(p1, u) + Vector((0, 0, 18.0 * 4 * u * (1 - u)))
        else:
            q = p1 + Vector((0, -0.4, -0.15 * (f - kir)))
        mermi.location = q
        mermi.keyframe_insert("location", frame=f)
    darbe("sur_darbesi", tuple(p1), kir, kivilcim=True, kirpinti=True, toz=True, nor=(0, -1, 0.3))
    KIRILMA_HEDEF["konum"] = p1.copy()
    duman_y = yayici("duman_yayici", (3, 3), None, (12, y_sur - 2.5, sur_h + 0.5))
    parcacik("duman", duman_y, 160, -40, N, 90, 0.9, kure("dm", 1.0, puf_malzeme("duman", (0.12, 0.11, 0.1), 0.35)),
             hiz_normal=0.6, rastgele=0.4, yercekimi=-0.03, surtunme=0.4)
    # sura yaklaşan kol (kalabalık, +Y)
    kol2 = koleksiyon("kol")
    v = TARIF["ozne"]["hiz_m_sn"]
    kalabalik_kur(IS["kalabalik"], sab, kol2, ar, lambda f: (0.0, v * (f - 1) / FPS), ("Walk",), yon=1)
    lider = IS["kalabalik"][0]
    ay = yayici("ayak_tozu_yayici", (9, 7), None, (0, -2, 0.05))
    for f in (1, N):
        ay.location = (0, -2 + v * (f - 1) / FPS, ar.yukseklik(0, -2 + v * (f - 1) / FPS)[0] + 0.05)
        ay.keyframe_insert("location", frame=f)
    t = FIZ["toz"]
    parcacik("ayak_tozu", ay, t["adet"] // 2, 1, N, t["omur_kare"], t["boyut_m"] * 0.7, kure("tz", 1.0, MALZ["toz"]),
             hiz_normal=0.5, rastgele=0.6, yercekimi=-0.01, surtunme=0.6)
    RAPOR["ozne"] = {"tur": "insan", "lider": "kol_onu"}
    x0, y0 = lider["x"], lider["y"]
    return Ozne(lambda f: (x0, y0 + v * (f - 1) / FPS), 1.8, ar), ar


def set_saray_salonu(sab):
    ol = TARIF["olaylar"]
    kir = ol["kirilma"]
    kol = koleksiyon("salon")
    saray_m = statik("saray", "mimari")   # FINAL: yoksa açık hata
    if saray_m is not None:   # Faz-76E: gerçek saray/avlu modeli (ör. Sponza): salon sınırları modelden
        sb = saray_m.boyut
        # avlu içi: yan revaklar ve uç duvarlar dışarıda kalır (kamera duvar/sütun içine girmesin)
        G, H = sb.x / 2 * 0.26, sb.z * 0.62
        Y0, Y1 = -sb.y / 2 * 0.72 + 9.0, sb.y / 2 * 0.72 + 9.0
        sk = saray_m.yerlestir("saray", kol, (0, (Y0 + Y1) / 2, 0))
        # avlu zemini modelin en alt noktası olmayabilir (temel/basamak): aşağı ışınla zemini bul, Z=0'a oturt
        dg = bpy.context.evaluated_depsgraph_get()
        ust = Vector((0, (Y0 + Y1) / 2, sb.z * 0.5))
        vur, yer, *_ = SC.ray_cast(dg, ust, Vector((0, 0, -1)), distance=sb.z)
        if vur and abs(yer.z) > 0.02:
            sk.location.z -= yer.z
            RAPOR["saray_zemin_duzeltme_m"] = round(-yer.z, 3)
        # 85 mm telefoto mesafesi için kamera uç revakların altına girebilir; kemer altında kalsın diye alçak tavan
        TARIF["kamera_sinir"] = {"x": [-G + 0.8, G - 0.8], "y": [Y0 + 0.6, Y1 - 0.6], "z": [0.6, min(2.3, H - 0.5)]}
        RAPOR.setdefault("yapi_modelleri", []).append(saray_m.id)
    else:   # yalnız ÖNİZLEME: yer tutucu salon
        G, Y0, Y1, H = 8.0, -14.0, 32.0, 15.0
        kutu("zemin", (0, (Y0 + Y1) / 2, -0.25), (2 * G, Y1 - Y0, 0.5), MALZ["tas"], kol)
        kutu("tavan", (0, (Y0 + Y1) / 2, H + 0.3), (2 * G + 1, Y1 - Y0 + 1, 0.6), MALZ["ahsap"], kol)
        for s_ in (-1, 1):
            kutu(f"yan_duvar_{s_}", (s_ * (G + 0.4), (Y0 + Y1) / 2, H / 2), (0.8, Y1 - Y0, H), MALZ["tas"], kol)
        kutu("arka_duvar", (0, Y0 - 0.4, H / 2), (2 * G, 0.8, H), MALZ["tas"], kol)
        pen = [(-4.6, 2.0), (0.0, 2.4), (4.6, 2.0)]
        alt, ust = 8.0, 13.0
        kutu("on_duvar_alt", (0, Y1 + 0.4, alt / 2), (2 * G, 0.8, alt), MALZ["tas"], kol)
        kutu("on_duvar_ust", (0, Y1 + 0.4, (ust + H) / 2), (2 * G, 0.8, H - ust), MALZ["tas"], kol)
        kenarlar = sorted([-G] + [x - w / 2 for x, w in pen] + [x + w / 2 for x, w in pen] + [G])
        for a_, b_ in zip(kenarlar[0::2], kenarlar[1::2]):
            kutu(f"pencere_ara_{a_:+.1f}", ((a_ + b_) / 2, Y1 + 0.4, (alt + ust) / 2), (b_ - a_, 0.8, ust - alt),
                 MALZ["tas"], kol)
        for i, y in enumerate(range(int(Y0) + 4, int(Y1) - 4, 6)):
            for s_ in (-1, 1):
                silindir(f"sutun_{i}_{s_}", (s_ * 5.2, y, 0), 0.55, H, MALZ["tas"], kol, seg=18)
        kutu("kursu", (0, Y1 - 4.5, 0.4), (7, 5, 0.8), MALZ["tas"], kol)
        kutu("taht_oturak", (0, Y1 - 4.2, 1.3), (1.6, 1.2, 1.0), MALZ["ahsap"], kol)
        kutu("taht_sirt", (0, Y1 - 3.7, 2.6), (1.7, 0.3, 2.8), MALZ["ahsap"], kol)
        kutu("hali", (0, (Y0 + Y1) / 2 - 3, 0.02), (2.6, Y1 - Y0 - 10, 0.04),
             duz_malzeme("hali", (0.32, 0.03, 0.03), 0.95), kol)
        RAPOR.setdefault("ilkel_yer_tutucu", []).append("saray salonu (önizleme)")
    # meşaleler (sıcak, titrek pratik ışık); alev ağı yalnız önizlemede (final: ışık, ilkel ağ yok)
    for i, (x, y) in enumerate(((-0.55, 0.3), (0.55, 0.3), (-0.55, 0.62), (0.55, 0.62))):
        x, y = x * 2 * G * 0.5, Y0 + y * (Y1 - Y0)
        if not FINAL:
            silindir(f"mesale_{i}", (x, y, 3.0), 0.06, 0.6, MALZ["ahsap"], kol, seg=6)
            silindir(f"alev_{i}", (x, y, 3.6), 0.1, 0.35, duz_malzeme("alev", (1.0, 0.5, 0.15), 1, isima=25),
                     kol, seg=8, r2=0.0)
        d = bpy.data.lights.new(f"mesale_isik_{i}", "POINT")
        d.energy, d.color, d.shadow_soft_size = (650.0 if GECE else 450.0), (1.0, 0.55, 0.25), 0.15
        d.use_shadow = FINAL   # önizlemede meşale gölgesi kapalı (hız)
        lo = nesne(d.name, d, kol)
        lo.location = (x, y, 3.9)
        d.keyframe_insert("energy", frame=1)
        d.keyframe_insert("energy", frame=N)
        gurultu_ekle(d, "energy", 160.0, 3.0)
    # perdeler (rüzgârda kumaş)
    for x in (-0.85 * G, 0.85 * G):
        sancak(f"perde_{x:+.0f}", None, (x, Y1 - 1.0, min(9.0, H - 5.0)), (0.35, 0.05, 0.05), kol, direk_h=4.2)
    hv = FIZ["hava_tozu"]
    hy = yayici("hava_tozu_yayici", (2 * G - 2, Y1 - Y0 - 6), None, (0, (Y0 + Y1) / 2, 6.0))
    hy.scale = (1, 1, 1)
    parcacik("hava_tozu", hy, hv["adet"], -200, N, 400, hv["boyut_m"],
             kure("hz", 1.0, duz_malzeme("hava_tozu", (1.0, 0.9, 0.75), 0.5, isima=0.4)), hiz_normal=0.0,
             rastgele=0.05, yercekimi=0.0, surtunme=0.9, brown=0.04)
    hk = kutu("salon_hacmi", (0, (Y0 + Y1) / 2, H / 2), (2 * G - 0.2, Y1 - Y0 - 0.2, H - 0.2),
              hacim_malzeme("salon_hacmi", TARIF["atmosfer"]["hacim_yogunluk"] * (0.45 if GECE else 1.0),
                            TARIF["atmosfer"]["anizotropi"]), kol)
    RAPOR["hacim_kutusu"] = {"ad": hk.name, "yogunluk": TARIF["atmosfer"]["hacim_yogunluk"]}
    # yürüyen kişi (+Y, tahta doğru) → karar anında durur; iki yanda muhafızlar (kalabalık, Idle)
    v = TARIF["ozne"]["hiz_m_sn"]
    y_bas = Y1 - 9.0 - v * (kir - 1) / FPS
    if saray_m is not None:   # Faz-76E: gerçek avluda telefoto mesafesi (kamera Y0 tarafında, özne ileride)
        y_bas = max(y_bas, Y0 + 15.0)

    def yuru_fn(f):
        t = min((f - 1) / FPS, (kir - 1) / FPS)
        return 0.0, y_bas + v * t
    insan = [s for s in sab.values() if s.rol == "insan"]
    ys = next((x for x in insan if re.search(r"kadin|woman|medieval|maceraci", x.id, re.I)), insan[0])
    kok, arm, _ = ys.kopya("yuruyen", kol)
    tas = nesne("yuruyen_tasiyici", None, kol)
    kok.parent = tas
    yol_anahtarla(tas, lambda f: (*yuru_fn(f), 0.0), None, adim=2)
    if arm:
        nla_ata(arm, ys.anim_bul("walk"), 0, 1.0, ys.arm.name, bitis=kir, sonra=ys.anim_bul("idle"))
    hukumdar = next((x for x in insan if re.search(r"kral|king|sultan", x.id, re.I)), insan[1 % len(insan)])
    hk_kok, harm, _ = hukumdar.kopya("hukumdar", kol)
    hk_kok.location = (0, Y1 - 5.2, 0.0 if saray_m is not None else 0.8)
    hk_kok.rotation_euler.z += math.pi
    if harm:
        nla_ata(harm, hukumdar.anim_bul("idle"), 9, 1.0, hukumdar.arm.name)
    kalabalik_kur(IS["kalabalik"], sab, koleksiyon("muhafizlar"), None, lambda f: (0.0, 0.0), ("Idle",), yon=1)
    RAPOR["ozne"] = {"tur": "insan", "lider": "yuruyen"}
    return Ozne(yuru_fn, 1.8, None), None


def set_deniz_savasi(sab):
    """Faz-76E deniz sahnesi: Ocean modifier dalgaları + fiziksel su; kütüphaneden gemiler (+Y yönünde filo),
    dalga üstünde yalpa/baş-kıç vurma; kırılmada top ateşi (kıvılcım + duman + ışık çakması)."""
    ol = TARIF["olaylar"]
    kir = ol["kirilma"]
    v = TARIF["ozne"]["hiz_m_sn"]
    dalga = 2.4 if CV["profil"] == "kusatma_firtina" else 1.0
    deniz_kur(30.0, dalga)
    gemi_m = statik("gemi", "deniz_gemi")
    if gemi_m is None:   # önizlemede de ilkel gemi YOK (kütüphane zorunlu)
        raise SystemExit("deniz sahnesi için kütüphanede gemi modeli yok — assets/3d_library/deniz_gemi/")
    kol = koleksiyon("filo")
    L = max(gemi_m.boyut.y, 1.0)
    taslak = 0.07 * L   # Faz-76F: su çekimi boydan (direk yüksekliği karene katılmaz; tekne suyun üstünde görünür)
    k = max(1.0, gemi_m.boyut.z / 22.0)   # gerçek gemi büyükse (direkler 30 m+) kameralar orantılı uzaklaşır
    for c in TARIF["cekimler"]:
        c["mesafe_m"] *= k
        c["yukseklik_m"] *= k
    RAPOR["deniz_kamera_olcegi"] = round(k, 2)
    filo = [(0.0, 0.0), (-1.6 * L * 0.45, -1.1 * L), (1.7 * L * 0.45, -1.25 * L)]
    lider = None
    for i, (dx, dy) in enumerate(filo):
        g = gemi_m.yerlestir(f"gemi_{i}", kol)
        tas = nesne(f"gemi_tasiyici_{i}", None, kol)
        g.parent = tas
        g.location = (0, 0, -taslak)
        for f in range(1, N + 1, 2):
            t = (f - 1) / FPS
            tas.location = (dx, dy + v * t, 0.35 * dalga * math.sin(1.3 * t + i))
            tas.rotation_euler = (math.radians(2.0 * dalga) * math.sin(0.9 * t + i),
                                  math.radians(3.0 * dalga) * math.sin(0.7 * t + 1.7 * i), 0)
            tas.keyframe_insert("location", frame=f)
            tas.keyframe_insert("rotation_euler", frame=f)
        if i == 0:
            lider = tas
    yc = v * (kir - 1) / FPS
    hedef = Vector((0.55 * gemi_m.boyut.x, yc + 0.1 * L, 0.45 * gemi_m.boyut.z))
    darbe("top_atesi", tuple(hedef), kir, kivilcim=True, toz=False, nor=(1, 0, 0.15))
    dy = yayici("top_dumani_yayici", (2, 4), lider, (0.55 * gemi_m.boyut.x, 0.1 * L, 0.45 * gemi_m.boyut.z))
    parcacik("top_dumani", dy, 220, kir - 1, kir + 6, 110, 1.6,
             kure("td", 1.0, puf_malzeme("top_dumani", (0.72, 0.7, 0.68), 0.4)), hiz_normal=2.0, rastgele=1.2,
             yercekimi=-0.02, surtunme=0.5)
    kp = yayici("kopuk_yayici", (0.6 * gemi_m.boyut.x, 2.0), lider, (0, 0.5 * L, 0.1))
    parcacik("pruva_kopugu", kp, 400, 1, N, 30, 0.25, kure("kp", 1.0, puf_malzeme("kopuk", (0.9, 0.92, 0.95), 0.5)),
             hiz_normal=1.5, rastgele=1.5, yercekimi=0.6, surtunme=0.2)
    KIRILMA_HEDEF["konum"] = hedef
    RAPOR["ozne"] = {"tur": "gemi", "lider": lider.name, "gemi": gemi_m.id}
    RAPOR.setdefault("yapi_modelleri", []).append(gemi_m.id)
    return Ozne(lambda f: (0.0, v * (f - 1) / FPS), max(4.0, gemi_m.boyut.z * 0.6), None), None


def binici_dogrula():
    """Binicilerin eyere oturduğunu ölç: 1. karede binici kalça kemiğinin dünya yüksekliği ↔ atın eyer noktası."""
    SC.frame_set(1)
    dg = bpy.context.evaluated_depsgraph_get()
    for k in RAPOR.get("binici_eyer", []):
        tas = bpy.data.objects.get(k["tasiyici"])
        arm = bpy.data.objects.get(k["rig"] or "")
        if tas is None or arm is None:
            continue
        ev = arm.evaluated_get(dg)
        kb = next((b for b in ev.pose.bones if re.search(r"hips?$|pelvis", b.name, re.I)), None)
        if kb is None:
            continue
        olc = (ev.matrix_world @ kb.head).z - tas.matrix_world.translation.z
        k["kalca_z_olculen"] = round(olc, 3)
        k["fark_m"] = round(olc - k["kalca_z_hedef"], 3)


# ================================================================== ana akış
def isik_atmosfer():
    i = TARIF["isiklar"]
    a = i["anahtar"]
    renk = tuple(a.get("renk") or (1.0, 0.68, 0.42))
    gece = CV["anahtar"]["tur"] == "ay"
    if TARIF["set"] == "saray_salonu":
        g = gunes(a["yon"], a["enerji"], renk, 0.8)
        dunya(False, 0.12, a["yon"], None, (0.035, 0.03, 0.03) if not gece else (0.01, 0.012, 0.02))
        d = bpy.data.lights.new("dolgu", "AREA")   # soğuk, zayıf dolgu (kamera tarafı)
        d.energy, d.size, d.color = 2500.0 * i["dolgu"]["enerji"] * (0.4 if gece else 1.0), 10.0, (0.55, 0.62, 0.8)
        o = nesne("dolgu", d)
        o.location, o.rotation_euler = (0, -12, 11), (math.radians(70), 0, 0)
        y = bpy.data.lights.new("sekme", "AREA")   # pencere ışığının zeminden sekmesi (ışın izleme kapalıyken)
        y.energy, y.size = 1500.0 * min(1.0, a["enerji"] / 10.0) * (0.3 if gece else 1.0), 7.0
        y.color = tuple(0.5 + 0.5 * c for c in renk)
        yo = nesne("sekme", y)
        yo.location, yo.rotation_euler = (0, 17, 0.4), (math.radians(180), 0, 0)
        for f, k in ((1, 1.0), (TARIF["olaylar"]["kirilma"] - 3, 1.0), (TARIF["olaylar"]["kirilma"] + 4, 1.6)):
            g.data.energy = a["enerji"] * k
            g.data.keyframe_insert("energy", frame=f)
    else:
        g = gunes(a["yon"], a["enerji"], renk, 0.6 if not gece else 0.5)
        gk = CV["gok"]
        if gk.get("tur") == "gece":
            dunya(False, gk["guc"] * 60, a["yon"], None, tuple(gk.get("renk", (0.02, 0.03, 0.06))))
        else:
            dunya(True, gk["guc"], a["yon"], None, gok_ayar=gk)
        # dış mekân sisi: büyük hacim kutusu (EEVEE'de dünya hacmi güneşi tamamen yutar → kutu kullanılır)
        deniz = TARIF["set"] == "deniz_savasi"   # deniz: kameralar 140 m'ye kadar uzakta → büyük sis kutusu
        if HAFIF:   # Faz-76B.2: hacim sisi yok
            RAPOR.setdefault("hafif_kapali", []).append("hacim_sisi")
        else:
            hk = kutu("atmosfer_hacmi", (0, 0 if deniz else 30, 30 if deniz else 22),
                      (700, 800, 80) if deniz else (280, 300, 60), hacim_malzeme(
                "atmosfer_hacmi", TARIF["atmosfer"]["hacim_yogunluk"] * (0.4 if deniz else 1.0),
                TARIF["atmosfer"]["anizotropi"], tuple(TARIF["atmosfer"].get("renk") or (0.95, 0.88, 0.78))))
            # deniz: kamera 80–200 m uzakta; aynı yoğunluk sis duvarı yapar → 0.4×
            RAPOR["hacim_kutusu"] = {"ad": hk.name,
                                     "yogunluk": TARIF["atmosfer"]["hacim_yogunluk"] * (0.4 if deniz else 1.0)}
    if TARIF["set"] != "saray_salonu":
        anahtar_ve_kenar_isigi(a, gece)
    RAPOR["gunes"] = {"yon": list(a["yon"]), "enerji": a["enerji"], "tur": CV["anahtar"]["tur"], "renk": list(renk),
                      "rol": "kenar (ters) ışık — aksiyonun gittiği yönden kameraya karşı"}
    RAPOR["atmosfer_profili"] = {"profil": CV["profil"], "aciklama": CV["aciklama"],
                                 "zemin_donusum": CV.get("zemin_donusum"), "yagis": CV["parcacik"].get("yagis")}
    r = FIZ["ruzgar"]
    ruzgar(r["guc"] * CV.get("ruzgar_carpan", 1.0), r["akis"], r["gurultu"],
           r["yon_derece"] + CV.get("ruzgar_sapma_derece", 0.0))
    return g


def anahtar_ve_kenar_isigi(a, gece: bool):
    """Faz-76D: karakterleri arka plandan ayırmak için
    * sıcak ana ışık (key): kamera tarafından 50° yandan, 24° yüksekten; ters güneşin profil oranı kadarı
      (varsayılan %38; karda %15 — düz/high-key ışık değil),
    * kenar ışığı (rim): öznenin arkasından (+Y) kameraya doğru vuran geniş alan ışığı; özneyi izler (odak boşluğu).
    Ters güneş (gunes) ana kenar/kontur ışığı olarak kalır; QA'daki ters ışık açısı onunla ölçülür."""
    k = bpy.data.lights.new("anahtar_isik", "SUN")
    k.energy = a["enerji"] * float(CV.get("anahtar_isik_orani", 0.38))
    k.color = (0.62, 0.7, 1.0) if gece else (1.0, 0.72, 0.48)
    k.angle = math.radians(2.0)
    ko = nesne("anahtar_isik", k)
    az, el = math.radians(50), math.radians(24)
    yon = Vector((-math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), -math.sin(el)))   # kameradan özneye
    ko.rotation_euler = yon.to_track_quat("-Z", "Y").to_euler()
    r = bpy.data.lights.new("kenar_isik", "AREA")
    r.shape, r.size, r.size_y = "RECTANGLE", 10.0, 4.0
    r.energy = (2600.0 if not gece else 1400.0) * max(0.5, a["enerji"] / 7.0) \
        * min(1.0, float(CV.get("anahtar_isik_orani", 0.38)) / 0.38)   # karda zemin yansıması: kenar ışığı da zayıf
    r.color = (0.72, 0.8, 1.0) if gece else (1.0, 0.82, 0.6)
    ro = nesne("kenar_isik", r)
    RAPOR["isik_duzeni"] = {"anahtar": {"enerji": round(k.energy, 2), "azimut": 50, "yukseklik": 24,
                                        "renk": list(k.color)},
                            "kenar": {"enerji": round(r.energy, 1), "konum": "öznenin 9 m arkası, 5 m yukarı"},
                            "ters_gunes": {"enerji": a["enerji"]}}
    return ro


def yagis_kur(merkez_y: float):
    """Profil yağışı: yağmur (ince uzun, hızlı) ya da kar (yumuşak, yavaş, Brown hareketli). Sahne üstünde yayıcı."""
    tur = CV["parcacik"].get("yagis")
    if not tur or HAFIF:
        return
    e = yayici("yagis_yayici", (90, 110), konum=(0, merkez_y, 28))
    e.rotation_euler = (math.pi, 0, 0)   # normal aşağı
    if tur == "yagmur":
        me = bpy.data.meshes.new("damla")
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.012, radius2=0.004, depth=0.9)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(duz_malzeme("damla", (0.75, 0.8, 0.88), 0.1, alfa=0.35))
        parcacik("yagmur", e, 2600, -30, N, 40, 1.0, me, hiz_normal=14.0, rastgele=0.6, yercekimi=1.0, surtunme=0.0)
        ps = e.particle_systems["yagmur"].settings
        ps.use_rotations, ps.rotation_mode, ps.rotation_factor_random = True, "VEL", 0.0
        ps.size_random = 0.3
    else:
        parcacik("kar", e, 2200, -200, N, 260, 0.035, kure("kar_tanesi", 1.0, duz_malzeme("kar", (0.95, 0.97, 1.0), 0.6)),
                 hiz_normal=1.2, rastgele=0.4, yercekimi=0.12, surtunme=0.7, brown=0.6)
    RAPOR.setdefault("yagis", tur)


def kamera_ileri(cam):
    return (cam.matrix_world.to_quaternion() @ Vector((0, 0, -1))).normalized()


def kadraj_orani(cam, ozne: Ozne, f):
    from bpy_extras.object_utils import world_to_camera_view
    p = ozne.konum(f)
    a = world_to_camera_view(SC, cam, p)
    b = world_to_camera_view(SC, cam, p + Vector((0, 0, ozne.boy)))
    return round(abs(b.y - a.y), 3), round(a.z, 2)


def _yaz_atomik(yol: Path, veri) -> None:
    g = yol.with_name(yol.name + ".tmp")
    g.write_text(json.dumps(veri, ensure_ascii=False))
    os.replace(g, yol)


def workbench_hazirla():
    """Faz-76B.2 (cpu_onizleme): Workbench dokuyu malzemenin AKTİF görüntü düğümünden okur → renk (albedo)
    dokusu aktif yapılır; dokusuz malzemede görüntü rengi = Base Color. Yarı saydam toz/duman parçacıkları
    Workbench'te opak küre görünür → simüle edilir ama çizilmez."""
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        nt = m.node_tree
        imgs = [n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image]
        renk = [n for n in imgs if re.search(r"diff|albedo|col|base|renk", (n.image.name + n.name).lower())
                and n.image.colorspace_settings.name != "Non-Color"]
        if renk or imgs:
            nt.nodes.active = (renk or imgs)[0]
        b = nt.nodes.get("Principled BSDF")
        if b is not None and not b.inputs["Base Color"].is_linked:
            m.diffuse_color = tuple(b.inputs["Base Color"].default_value)
    for ps in bpy.data.particles:
        io = ps.instance_object
        if io is not None and any(ms and ms.material and ms.material.name.startswith(("toz", "duman", "puf"))
                                  for ms in io.material_slots):
            ps.render_type = "NONE"
    _md("Workbench: albedo dokuları etkin, toz/duman parçacıkları çizilmiyor")


def calistir():
    sahne_hazirla()
    malzemeler()
    sab = sablonlari_yukle()
    for s in sab.values():
        if s.rol == "insan":
            BINICI[s.id] = binici_aksiyonu(s)
    isik_atmosfer()
    ozne, ar = {"acik_arazi": set_acik_arazi, "kale_surlari": set_kale_surlari,
                "saray_salonu": set_saray_salonu, "deniz_savasi": set_deniz_savasi}[TARIF["set"]](sab)
    yagis_kur(ozne.konum(N // 2).y)
    kamera_yonetmeni(ozne, ar)
    binici_dogrula()
    RAPOR["kurulum_sn"] = round(time.time() - T0, 2)
    cikti = Path(IS["cikti"])
    cikti.mkdir(parents=True, exist_ok=True)
    if IS.get("yalniz_kurulum"):   # Faz-76F: final sahne kurulumu doğrulaması (varlık/ilkel/eyer) — render yok
        RAPOR["yalniz_kurulum"] = True
        RAPOR["toplam_sn"] = round(time.time() - T0, 2)
        (cikti / "rapor.json").write_text(json.dumps(RAPOR, ensure_ascii=False, indent=1))
        print("RAPOR", cikti / "rapor.json", flush=True)
        return
    kareler = sorted(set(int(k) for k in IS["kareler"]))
    if SC.render.engine == "BLENDER_WORKBENCH":
        workbench_hazirla()
    gunes_o = bpy.data.objects["gunes"]
    t1 = time.time()
    _md(f"sahne kuruldu ({RAPOR['kurulum_sn']} sn) — simülasyon (kumaş/parçacık) hesaplanıyor")
    with bpy.context.temp_override(scene=SC):
        SC.frame_end = max(kareler)
        bpy.ops.ptcache.bake_all(bake=True)   # kumaş + parçacıklar sırayla (anahtar karede doğru durum)
        SC.frame_end = N
    RAPOR["simulasyon_sn"] = round(time.time() - t1, 2)
    _md(f"simülasyon bitti ({RAPOR['simulasyon_sn']} sn) — {len(kareler)} kare render ediliyor")
    # Faz-77c (1): geometri ön ölçümü — render'dan ÖNCE tüm karelerin ışık/kadraj/derinlik ölçümü (ucuz). Orkestratör
    # olcum.json'u görür görmez geometri QA'sını uygular: kural ihlali varsa 49 dk render beklenmeden durdurulur.
    olcum = {}
    for f in kareler:
        SC.frame_set(f)
        cam = SC.camera
        ld = (gunes_o.matrix_world.to_quaternion() @ Vector((0, 0, -1))).normalized()
        ko, der = kadraj_orani(cam, ozne, f)
        olcum[f] = {"kare": f, "kamera": cam.name, "lens_mm": cam.data.lens, "f_stop": cam.data.dof.aperture_fstop,
                    "gunes_kamera_aci": round(math.degrees(ld.angle(kamera_ileri(cam))), 1),
                    "ozne_kadraj_orani": ko, "ozne_derinlik_m": der}
    _yaz_atomik(cikti / "olcum.json", list(olcum.values()))
    # Faz-77c (2): kare bazlı checkpoint — her kare önce geçici adla yazılır, tamamlanınca yeniden adlandırılır ve
    # kare_NNNN.json (ölçüm + süre) yazılır. İkisi de varsa kare TAMAM sayılır; yeniden denemede/Colab yeniden
    # başlatıldığında render edilmez (IS["devam"]).
    devam = bool(IS.get("devam", True))
    kayit, atlanan = [], 0
    for f in kareler:
        png, js = cikti / f"kare_{f:04d}.png", cikti / f"kare_{f:04d}.json"
        if devam and png.exists() and png.stat().st_size > 0 and js.exists():
            try:
                kayit.append(json.loads(js.read_text()))
                atlanan += 1
                continue
            except (OSError, ValueError):
                pass
        SC.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        par = sum(len(o.evaluated_get(dg).particle_systems[0].particles) if o.particle_systems else 0
                  for o in SC.objects if o.particle_systems)
        gecici = cikti / f"yaziliyor_{f:04d}.png"
        SC.render.filepath = str(gecici)
        t = time.time()
        bpy.ops.render.render(write_still=True)
        os.replace(gecici, png)
        k = dict(olcum[f], parcacik_canli=par, render_sn=round(time.time() - t, 2))
        _yaz_atomik(js, k)
        kayit.append(k)
        print(f"KARE {f} {k['kamera']} {k['render_sn']} sn", flush=True)
    if atlanan:
        RAPOR["devam_edilen_kare"] = atlanan
        _md(f"{atlanan} kare önceki denemeden alındı (yeniden render edilmedi)")
    RAPOR["kareler"] = kayit
    RAPOR["render"] = {"motor": SC.render.engine, "view_transform": SC.view_settings.view_transform,
                       "look": SC.view_settings.look, "pozlama_ev": SC.view_settings.exposure,
                       "cozunurluk": [SC.render.resolution_x, SC.render.resolution_y], "fps": FPS,
                       "hareket_bulanikligi": SC.render.use_motion_blur, "deklansor": SC.render.motion_blur_shutter,
                       "ornek": SC.eevee.taa_render_samples, "hacim_karo": SC.eevee.volumetric_tile_size,
                       "hacim_golge": SC.eevee.use_volumetric_shadows, "isin_izleme": SC.eevee.use_raytracing,
                       "blender": bpy.app.version_string}
    RAPOR["markerlar"] = [{"kare": m.frame, "kamera": m.camera.name} for m in SC.timeline_markers]
    RAPOR["toplam_sn"] = round(time.time() - T0, 2)
    (cikti / "rapor.json").write_text(json.dumps(RAPOR, ensure_ascii=False, indent=1))
    print("RAPOR", cikti / "rapor.json", flush=True)


BINICI: dict = {}
KIRILMA_HEDEF: dict = {}   # set kurucu doldurur: kırılma çekimi bu noktayı (darbe) kadraja alır ve oraya odaklanır

if __name__ == "__main__":
    calistir()
