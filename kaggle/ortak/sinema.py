"""Görsel yönetmen: ışık profili (altın saat / kasvetli / sisli sabah), hacimsel atmosfer (ışık huzmeleri),
sinematik renk düzenlemesi (turuncu-camgöbeği ayrımı, S eğrisi, parlama, vinyet, hafif kromatik sapma).
Her sahne tek çağrıyla aynı film görünümünü alır: sinema.uygula(sc, "altin_saat", kamera_merkezi)."""
import math

import bpy

import varlik

PROFIL = {
    # güneş yüksekliği(°), güneş rengi, güneş gücü, gökyüzü gücü, HDRI adayları, sis rengi, sis yoğunluğu, renk dengesi (gölge, orta, ışık)
    "altin_saat": {"yuk": 14, "renk": (1.0, 0.74, 0.48), "guc": 6.5, "gok": 0.45,
                   "hdri": ["qwantani_late_afternoon_puresky", "kloofendal_48d_partly_cloudy_puresky"], "hdri_kat": "sunrise-sunset",
                   "sis": (0.95, 0.80, 0.62), "sis_yog": 0.00028, "golge": (0.88, 0.98, 1.10), "orta": (1.0, 0.98, 0.95), "isik": (1.12, 1.0, 0.86),
                   "doyma": 1.15, "pus": 0.25},
    "kasvetli": {"yuk": 22, "renk": (0.92, 0.95, 1.0), "guc": 2.5, "gok": 0.9,
                 "hdri": ["kloofendal_overcast_puresky", "overcast_soil_puresky"], "hdri_kat": "overcast",
                 "sis": (0.70, 0.74, 0.78), "sis_yog": 0.0014, "golge": (0.92, 0.98, 1.08), "orta": (0.98, 0.99, 1.0), "isik": (1.0, 1.0, 1.02),
                 "doyma": 0.85, "pus": 0.6},
    "sisli_sabah": {"yuk": 6, "renk": (1.0, 0.82, 0.62), "guc": 4.5, "gok": 0.6,
                    "hdri": ["kloofendal_misty_morning_puresky", "qwantani_dawn_puresky"], "hdri_kat": "sunrise-sunset",
                    "sis": (0.85, 0.82, 0.78), "sis_yog": 0.0022, "golge": (0.90, 0.97, 1.08), "orta": (1.0, 0.98, 0.96), "isik": (1.08, 1.0, 0.90),
                    "doyma": 0.95, "pus": 0.7},
}


def isik(sc, profil, yon_derece=250):
    p = PROFIL[profil]
    w = bpy.data.worlds.new("dunya_" + profil); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes["Background"]
    yol = None
    try:
        yol = varlik.hdri_sec(p["hdri"], kategori=p["hdri_kat"])
    except Exception:
        yol = None
    if yol:
        env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(yol)
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, math.radians(yon_derece))
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    else:
        sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "NISHITA"
        sky.sun_elevation = math.radians(p["yuk"]); sky.sun_rotation = math.radians(yon_derece); sky.air_density = 1.6; sky.dust_density = 2.5
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = p["gok"] if yol else p["gok"] * 0.35
    bpy.ops.object.light_add(type="SUN"); g = bpy.context.active_object; g.name = "gunes"
    g.rotation_euler = (math.radians(90 - p["yuk"]), 0, math.radians(yon_derece + 90))
    g.data.energy = p["guc"]; g.data.angle = math.radians(0.8); g.data.color = p["renk"]
    return {"hdri": bool(yol), "profil": profil}


def atmosfer(sc, profil, merkez=(0, 0, 0), boyut=(2500, 2500, 300)):
    """Kameranın çevresinde ince hacimsel saçılım: ışık huzmeleri ve derinlik pusu (düşük adım sayısıyla ucuz)."""
    p = PROFIL[profil]
    bpy.ops.mesh.primitive_cube_add(size=1, location=(merkez[0], merkez[1], merkez[2] + boyut[2] / 2 - 5))
    k = bpy.context.active_object; k.name = "atmosfer"; k.scale = boyut
    m = bpy.data.materials.new("atmosfer"); m.use_nodes = True; nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    v = nt.nodes.new("ShaderNodeVolumeScatter"); v.inputs["Density"].default_value = p["sis_yog"]
    v.inputs["Anisotropy"].default_value = 0.55; v.inputs["Color"].default_value = (*p["sis"], 1)
    # yükseldikçe incelir (yer pusu)
    tc = nt.nodes.new("ShaderNodeTexCoord"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Generated"], sp.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 0.0; mr.inputs[2].default_value = 0.35
    mr.inputs[3].default_value = 1.0; mr.inputs[4].default_value = 0.15; nt.links.new(sp.outputs["Z"], mr.inputs[0])
    cp = nt.nodes.new("ShaderNodeMath"); cp.operation = "MULTIPLY"; cp.inputs[1].default_value = p["sis_yog"]
    nt.links.new(mr.outputs[0], cp.inputs[0]); nt.links.new(cp.outputs[0], v.inputs["Density"])
    nt.links.new(v.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    k.data.materials.append(m); k.visible_shadow = False
    cy = sc.cycles; cy.volume_step_rate = max(cy.volume_step_rate, 2.0); cy.volume_max_steps = 96
    return k


def renk_duzeni(sc, profil, mist_bas=60, mist_derinlik=3000):
    """Compositor: pus (mist) → renk dengesi (turuncu-camgöbeği) → S eğrisi → doyma → parlama → kromatik sapma → vinyet."""
    p = PROFIL[profil]
    vl = sc.view_layers[0]; vl.use_pass_mist = True
    w = sc.world; w.mist_settings.start = mist_bas; w.mist_settings.depth = mist_derinlik; w.mist_settings.falloff = "QUADRATIC"
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Base Contrast"
    sc.use_nodes = True; ct = sc.node_tree; N, L = ct.nodes, ct.links
    for n in list(N): N.remove(n)
    rl = N.new("CompositorNodeRLayers"); out = N.new("CompositorNodeComposite")
    pus = N.new("CompositorNodeMixRGB"); pus.inputs[2].default_value = (*[c * 0.95 for c in p["sis"]], 1)
    pg = N.new("CompositorNodeMath"); pg.operation = "MULTIPLY"; pg.inputs[1].default_value = p["pus"]
    L.new(rl.outputs["Mist"], pg.inputs[0]); L.new(pg.outputs[0], pus.inputs[0]); L.new(rl.outputs["Image"], pus.inputs[1])
    cb = N.new("CompositorNodeColorBalance"); cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (*p["golge"],); cb.gamma = (*p["orta"],); cb.gain = (*p["isik"],)
    L.new(pus.outputs[0], cb.inputs["Image"])
    eg = N.new("CompositorNodeCurveRGB"); c = eg.mapping.curves[3]
    c.points[0].location = (0.0, 0.0); c.points[1].location = (1.0, 1.0)
    c.points.new(0.25, 0.20); c.points.new(0.75, 0.82); eg.mapping.update()
    L.new(cb.outputs[0], eg.inputs["Image"])
    hs = N.new("CompositorNodeHueSat"); hs.inputs["Saturation"].default_value = p["doyma"]
    L.new(eg.outputs[0], hs.inputs["Image"])
    gl = N.new("CompositorNodeGlare"); gl.glare_type = "FOG_GLOW"; gl.threshold = 0.85; gl.mix = -0.75; gl.size = 8
    L.new(hs.outputs[0], gl.inputs["Image"])
    ld = N.new("CompositorNodeLensdist"); ld.inputs["Dispersion"].default_value = 0.008; ld.use_fit = True
    L.new(gl.outputs[0], ld.inputs["Image"])
    vin = N.new("CompositorNodeEllipseMask"); vin.width = 0.92; vin.height = 0.85
    vb = N.new("CompositorNodeBlur"); vb.size_x = vb.size_y = 260; L.new(vin.outputs[0], vb.inputs[0])
    vk = N.new("CompositorNodeMixRGB"); vk.blend_type = "MULTIPLY"; vk.inputs[0].default_value = 0.42
    L.new(ld.outputs[0], vk.inputs[1]); L.new(vb.outputs[0], vk.inputs[2]); L.new(vk.outputs[0], out.inputs["Image"])


def uygula(sc, profil="altin_saat", merkez=(0, 0, 0), yon_derece=250, atmosfer_ac=True, mist=(60, 3000)):
    s = isik(sc, profil, yon_derece)
    if atmosfer_ac:
        atmosfer(sc, profil, merkez)
    renk_duzeni(sc, profil, *mist)
    return s


def derinlik_cikisi(sc, yakin=5.0, uzak=2500.0):
    """Yapay zekâ kontrolü için DERİNLİK geçişi: yakın = beyaz, uzak = siyah (MiDaS/Depth-Anything biçimi).
    Wan Fun Control bu videoyu alıp sahnenin düzenine (ordunun yeri, formasyon, kamera hareketi) sadık kalarak
    gerçekçi görüntüyü kendisi üretir. Işık/doku/pus gerekmez → 1 örnek, gürültü giderme ve hareket bulanıklığı kapalı."""
    vl = sc.view_layers[0]; vl.use_pass_mist = True
    w = sc.world; w.mist_settings.start = yakin; w.mist_settings.depth = uzak - yakin; w.mist_settings.falloff = "INVERSE_QUADRATIC"
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0
    sc.use_nodes = True; ct = sc.node_tree; N, L = ct.nodes, ct.links
    for n in list(N): N.remove(n)
    rl = N.new("CompositorNodeRLayers"); out = N.new("CompositorNodeComposite")
    ters = N.new("CompositorNodeInvert"); L.new(rl.outputs["Mist"], ters.inputs["Color"])
    L.new(ters.outputs[0], out.inputs["Image"])
    sc.render.use_motion_blur = False
    if sc.render.engine == "CYCLES":
        sc.cycles.samples = 1; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False
