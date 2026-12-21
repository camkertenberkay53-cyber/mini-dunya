"""Ortak çevre katmanı (Blender): biyom tanımları, PBR zemin malzemesi, Geometry Nodes ile bitki/kaya serpiştirme,
HDRI gökyüzü. Her savaş sahnesi biyomunu seçer; aynı kod Malazgirt, İstanbul, Mohaç, Avrupa sahnelerinde kullanılır."""
import math, random

import bpy

import varlik

BIYOM = {
    "bozkir": {   # Doğu Anadolu yaz sonu: kuru ot, çakıl, seyrek kaya
        "dokular": [("aerial_grass_rock", 1 / 30.0), ("brown_mud_dry", 1 / 5.0), ("rocky_terrain_02", 1 / 8.0)],
        "renk_ayar": (1.05, 0.88),   # (doygunluk, parlaklık)
        "serpinti": [("grass_medium_02", 0.35, (0.8, 1.6)), ("dry_branches_medium_01", 0.01, (0.6, 1.2)),
                     ("boulder_01", 0.00015, (0.12, 0.45)), ("namaqualand_boulder_02", 0.0002, (0.15, 0.5))],
        "hdri": ["kloofendal_48d_partly_cloudy_puresky", "qwantani_late_afternoon_puresky"],
    },
    "kiyi": {     # İstanbul / Akdeniz kıyısı
        "dokular": [("coast_sand_rocks_02", 1 / 25.0), ("forest_ground_04", 1 / 6.0), ("rocky_trail", 1 / 6.0)],
        "renk_ayar": (1.0, 0.9),
        "serpinti": [("grass_bermuda_01", 0.6, (0.8, 1.4)), ("boulder_01", 0.004, (0.3, 1.2)),
                     ("island_tree_02", 0.0015, (0.7, 1.2))],
        "hdri": ["qwantani_puresky", "kloofendal_43d_clear_puresky"],
    },
    "nehir_bataklik": {   # Mohaç: Tuna kıyısı, sazlık, çamur
        "dokular": [("aerial_grass_rock", 1 / 30.0), ("brown_mud_leaves_01", 1 / 5.0), ("forrest_ground_01", 1 / 6.0)],
        "renk_ayar": (1.1, 0.85),
        "serpinti": [("grass_medium_01", 1.2, (0.9, 1.7)), ("dead_tree_trunk", 0.001, (0.8, 1.2)),
                     ("fir_sapling_medium", 0.002, (0.6, 1.0))],
        "hdri": ["kloofendal_48d_partly_cloudy_puresky"],
    },
    "avrupa_tarla": {     # Yedi Yıl Savaşları: tarla, çayır, orman kenarı
        "dokular": [("aerial_grass_rock", 1 / 30.0), ("forest_ground_04", 1 / 6.0), ("brown_mud_leaves_01", 1 / 5.0)],
        "renk_ayar": (1.15, 0.9),
        "serpinti": [("grass_medium_01", 1.4, (0.9, 1.6)), ("fir_tree_01", 0.0015, (0.8, 1.3)),
                     ("boulder_01", 0.002, (0.3, 1.0))],
        "hdri": ["kloofendal_48d_partly_cloudy_puresky"],
    },
}


def gokyuzu(sc, biyom, gunes_yukseklik, gunes_yon_derece, guc=1.0):
    """HDRI varsa fotoğraf gökyüzü (+ yön döndürme), yoksa Nishita. Güneş lambası her durumda eklenir."""
    w = bpy.data.worlds.new("dunya"); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes["Background"]
    yol = varlik.hdri_sec(BIYOM[biyom]["hdri"])
    if yol:
        env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(yol)
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, 0, math.radians(gunes_yon_derece))
        nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
        nt.links.new(env.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.9 * guc
    else:
        sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = "NISHITA"
        sky.sun_elevation = math.radians(gunes_yukseklik); sky.sun_rotation = math.radians(gunes_yon_derece)
        nt.links.new(sky.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.25 * guc
    bpy.ops.object.light_add(type="SUN"); g = bpy.context.active_object
    g.rotation_euler = (math.radians(90 - gunes_yukseklik), 0, math.radians(gunes_yon_derece + 90))
    g.data.energy = 4.5 * guc; g.data.angle = math.radians(1.0); g.data.color = (1.0, 0.92, 0.80)
    return {"hdri": bool(yol)}


def zemin_malzemesi(biyom, ad="zemin"):
    """3 PBR dokuyu gürültü maskeleriyle karıştırır + eğimde kaya + büyük ölçekli renk lekeleri. Doku yoksa prosedürel."""
    b = BIYOM[biyom]; m = bpy.data.materials.new(ad); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links; bsdf = N["Principled BSDF"]
    katman = []
    for kimlik, olcek in b["dokular"]:
        y = varlik.doku(kimlik)
        if y:
            katman.append(varlik.pbr_dugum(nt, y, olcek))
    tc = N.new("ShaderNodeTexCoord")
    def gur(s, d=5):
        n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = s; n.inputs["Detail"].default_value = d
        L.new(tc.outputs["Object"], n.inputs["Vector"]); return n
    if not katman:   # prosedürel yedek
        cr = N.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].color = (0.13, 0.11, 0.05, 1); cr.color_ramp.elements[1].color = (0.38, 0.31, 0.16, 1)
        L.new(gur(0.001).outputs["Fac"], cr.inputs["Fac"]); L.new(cr.outputs["Color"], bsdf.inputs["Base Color"])
        return m, 0
    renk, puruz, normal = katman[0]["renk"], katman[0].get("puruz"), katman[0].get("normal")
    # döşeme tekrarını kır: taban dokusu iki farklı ölçekte (x1 ve x0,37) gürültüyle karışır → havadan kareli desen görünmez
    y0 = varlik.doku(b["dokular"][0][0])
    if y0:
        k2 = varlik.pbr_dugum(nt, y0, b["dokular"][0][1] * 0.37)
        m0 = N.new("ShaderNodeMapRange"); m0.inputs[1].default_value = 0.35; m0.inputs[2].default_value = 0.65
        L.new(gur(0.011, 6).outputs["Fac"], m0.inputs[0])
        mx0 = N.new("ShaderNodeMix"); mx0.data_type = "RGBA"; L.new(m0.outputs[0], mx0.inputs[0])
        L.new(renk, mx0.inputs[6]); L.new(k2["renk"], mx0.inputs[7]); renk = mx0.outputs[2]
    for i, k in enumerate(katman[1:], 1):
        maske = N.new("ShaderNodeMapRange"); maske.inputs[1].default_value = 0.45; maske.inputs[2].default_value = 0.6
        L.new(gur(0.004 * i + 0.002, 8).outputs["Fac"], maske.inputs[0])
        mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; L.new(maske.outputs[0], mx.inputs[0])
        L.new(renk, mx.inputs[6]); L.new(k["renk"], mx.inputs[7]); renk = mx.outputs[2]
        if puruz is not None and k.get("puruz") is not None:
            mf = N.new("ShaderNodeMix"); L.new(maske.outputs[0], mf.inputs[0])
            L.new(puruz, mf.inputs[2]); L.new(k["puruz"], mf.inputs[3]); puruz = mf.outputs[0]
    # büyük ölçekli parlaklık lekeleri (bulut gölgesi / nem farkı hissi)
    lk = N.new("ShaderNodeMapRange"); lk.inputs[3].default_value = 0.75; lk.inputs[4].default_value = 1.15
    L.new(gur(0.0006, 3).outputs["Fac"], lk.inputs[0])
    hsv = N.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = b["renk_ayar"][0]
    L.new(renk, hsv.inputs["Color"])
    vc = N.new("ShaderNodeMath"); vc.operation = "MULTIPLY"; vc.inputs[1].default_value = b["renk_ayar"][1]
    L.new(lk.outputs[0], vc.inputs[0]); L.new(vc.outputs[0], hsv.inputs["Value"])
    L.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    if puruz is not None:   # kuru bozkır: asla ıslak/parlak görünmesin (pürüzlülük en az 0,85)
        pr = N.new("ShaderNodeMapRange"); pr.inputs[3].default_value = 0.85; pr.inputs[4].default_value = 1.0
        L.new(puruz, pr.inputs[0]); L.new(pr.outputs[0], bsdf.inputs["Roughness"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.95
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    if normal is not None:
        L.new(normal, bsdf.inputs["Normal"])
    return m, len(katman)


def serpistir(sc, arazi, biyom, merkez, yaricap, yogunluk_carpani=1.0, tohum=0, dislama=()):
    """Arazinin merkez çevresindeki dairesel bölgesine biyomun bitki/kayalarını Geometry Nodes ile örnekler.
    Yoğunluk merkezden dışa doğru azalır (uzak alan zaten ayrıntı göstermez). dislama: [(x, y, r)] boş bırakılacak
    alanlar (ordu blokları). Dönen: kaç tür yüklendi."""
    b = BIYOM[biyom]; kol = bpy.data.collections.new(f"serpinti_{biyom}_{tohum}")
    sc.collection.children.link(kol); bpy.context.view_layer.layer_collection.children[kol.name].exclude = True
    turler = []
    for kimlik, yog, (smin, smax) in b["serpinti"]:
        o = varlik.model(kimlik)
        if o:
            turler.append((o, yog, smin, smax))
    if not turler:
        return 0
    # bölge: arazi ağından dairesel parça kopyası
    me = arazi.data
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    mx, my = merkez
    sil = [f for f in bm.faces if math.hypot(f.calc_center_median().x - mx, f.calc_center_median().y - my) > yaricap]
    bmesh.ops.delete(bm, geom=sil, context="FACES")
    yeni = bpy.data.meshes.new("serpinti_alan"); bm.to_mesh(yeni); bm.free()
    # yoğunluk ağırlığı (köşe niteliği): merkezde 1, kenarda 0,15; dışlama alanlarında 0
    w = yeni.attributes.new("yog", "FLOAT", "POINT")
    for i, v in enumerate(yeni.vertices):
        d = math.hypot(v.co.x - mx, v.co.y - my) / yaricap
        val = max(0.15, 1 - d) ** 1.5
        for (ex, ey, er) in dislama:
            if math.hypot(v.co.x - ex, v.co.y - ey) < er:
                val = 0.0
        w.data[i].value = val
    alan = bpy.data.objects.new(f"serpinti_{tohum}", yeni); sc.collection.objects.link(alan)
    alan.matrix_world = arazi.matrix_world
    mod = alan.modifiers.new("serpinti", "NODES"); g = bpy.data.node_groups.new(f"serpinti_gn_{tohum}", "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = g.nodes, g.links
    gi = N.new("NodeGroupInput"); go = N.new("NodeGroupOutput"); birles = N.new("GeometryNodeJoinGeometry")
    at = N.new("GeometryNodeInputNamedAttribute"); at.data_type = "FLOAT"; at.inputs["Name"].default_value = "yog"
    for j, (o, yog, smin, smax) in enumerate(turler):
        dag = N.new("GeometryNodeDistributePointsOnFaces"); dag.distribute_method = "RANDOM"
        [x for x in dag.inputs if x.name == "Density"][0].default_value = yog * yogunluk_carpani
        dag.inputs["Seed"].default_value = tohum * 17 + j
        L.new(gi.outputs[0], dag.inputs["Mesh"]); L.new(at.outputs["Attribute"], [x for x in dag.inputs if x.name == "Density Factor"][0])
        oi = N.new("GeometryNodeObjectInfo"); oi.inputs["Object"].default_value = o
        rs = N.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"
        rs.inputs[2].default_value = smin; rs.inputs[3].default_value = smax; rs.inputs["Seed"].default_value = j
        rr = N.new("FunctionNodeRandomValue"); rr.data_type = "FLOAT_VECTOR"
        rr.inputs[0].default_value = (0, 0, 0); rr.inputs[1].default_value = (0.08, 0.08, 6.283)
        rr.inputs["Seed"].default_value = j + 50
        ins = N.new("GeometryNodeInstanceOnPoints")
        L.new(dag.outputs["Points"], ins.inputs["Points"]); L.new(oi.outputs["Geometry"], ins.inputs["Instance"])
        L.new(rs.outputs[1], ins.inputs["Scale"]); L.new(rr.outputs[0], ins.inputs["Rotation"])
        L.new(ins.outputs[0], birles.inputs[0])
    L.new(birles.outputs[0], go.inputs[0])
    mod.node_group = g
    return len(turler)
