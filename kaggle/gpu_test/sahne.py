"""Kaggle GPU testi — Blender içinde çalışır. Malazgirt benzeri ova: prosedürel arazi, gökyüzü, sis, iki ordu
(birlik blokları içinde binlerce örneklenmiş asker vekili), toz. Aynı sahne EEVEE ve Cycles ile çizilir; süreler ölçülür.
Amaç sanat değil ALTYAPI: GPU, başsız EEVEE, kare süresi, bellek."""
import bpy, bmesh, json, math, random, sys, time, os

CIKTI = sys.argv[sys.argv.index("--") + 1]
os.makedirs(CIKTI, exist_ok=True)
sonuc = {"blender": bpy.app.version_string}
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080

# --- arazi: 6 km × 6 km, yumuşak tepeler (gürültü yer değiştirmesi)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=400, y_subdivisions=400, size=6000)
ar = bpy.context.active_object
tex = bpy.data.textures.new("tepe", "CLOUDS"); tex.noise_scale = 1.6; tex.noise_depth = 4
m = ar.modifiers.new("d", "DISPLACE"); m.texture = tex; m.strength = 140; m.mid_level = 0.5
bpy.ops.object.shade_smooth()
mat = bpy.data.materials.new("toprak"); mat.use_nodes = True
nt = mat.node_tree; b = nt.nodes["Principled BSDF"]
nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.004
cr = nt.nodes.new("ShaderNodeValToRGB")
cr.color_ramp.elements[0].color = (0.33, 0.30, 0.18, 1); cr.color_ramp.elements[1].color = (0.52, 0.47, 0.30, 1)
nt.links.new(nz.outputs["Fac"], cr.inputs["Fac"]); nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
b.inputs["Roughness"].default_value = 0.95
ar.data.materials.append(mat)

# --- gökyüzü + güneş
w = bpy.data.worlds.new("dunya"); sc.world = w; w.use_nodes = True
sky = w.node_tree.nodes.new("ShaderNodeTexSky")
try:
    sky.sky_type = "NISHITA"; sky.sun_elevation = math.radians(18); sky.sun_rotation = math.radians(220)
except Exception:
    pass
w.node_tree.links.new(sky.outputs["Color"], w.node_tree.nodes["Background"].inputs["Color"])
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(72), 0, math.radians(220)))
bpy.context.active_object.data.energy = 4.0

# --- asker vekili (gövde + kalkan + mızrak) → birlik blokları (örnekleme)
def asker(renk):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.35, radius2=0.25, depth=1.7)
    for v in bm.verts: v.co.z += 0.85
    me = bpy.data.meshes.new("asker"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("asker_" + str(renk), me)
    mt = bpy.data.materials.new("m" + str(renk)); mt.use_nodes = True
    mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*renk, 1)
    me.materials.append(mt)
    bpy.context.collection.objects.link(o); o.hide_render = True; o.hide_viewport = True
    return o

def birlik(sablon, cx, cy, sira, kolon, ara=1.6, aci=0.0):
    me = bpy.data.meshes.new("blok"); bm = bmesh.new(); rnd = random.Random(cx * 7 + cy)
    for i in range(sira):
        for j in range(kolon):
            x = (j - kolon / 2) * ara + rnd.uniform(-0.35, 0.35); y = (i - sira / 2) * ara + rnd.uniform(-0.35, 0.35)
            xr = x * math.cos(aci) - y * math.sin(aci); yr = x * math.sin(aci) + y * math.cos(aci)
            bm.verts.new((cx + xr, cy + yr, 0))
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("blok", me); bpy.context.collection.objects.link(o)
    o.instance_type = "VERTS"; sablon.parent = None
    s = sablon.copy(); s.data = sablon.data; bpy.context.collection.objects.link(s); s.parent = o
    s.hide_render = False; s.hide_viewport = False
    return sira * kolon

def z_yukseklik(x, y):
    return 0.0   # vekiller zemin seviyesinde (test: ölçek ve süre)

bizans = asker((0.55, 0.12, 0.10)); selcuk = asker((0.12, 0.22, 0.45))
adet = 0
for k in range(-3, 4):
    adet += birlik(bizans, k * 140, 260, 20, 60)
for k in range(-4, 5):
    adet += birlik(selcuk, k * 120, -260, 12, 50, aci=0.15 * k)
sonuc["asker_vekili"] = adet

# --- atmosfer: hacimsel sis kutusu
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 150)); sis = bpy.context.active_object
sis.scale = (5000, 5000, 300)
sm = bpy.data.materials.new("sis"); sm.use_nodes = True; snt = sm.node_tree
snt.nodes.remove(snt.nodes["Principled BSDF"])
vol = snt.nodes.new("ShaderNodeVolumePrincipled"); vol.inputs["Density"].default_value = 0.00025
snt.links.new(vol.outputs[0], snt.nodes["Material Output"].inputs["Volume"]); sis.data.materials.append(sm)

# --- kamera: havadan, ordulara bakan
bpy.ops.object.camera_add(location=(-900, -1300, 520), rotation=(math.radians(68), 0, math.radians(-34)))
sc.camera = bpy.context.active_object; sc.camera.data.lens = 35

def ciz(motor, ad, **ayar):
    sc.render.engine = motor
    for k, v in ayar.items():
        hedef, alan = k.split("__")
        setattr(getattr(sc, hedef), alan, v)
    sc.render.filepath = os.path.join(CIKTI, ad + ".png")
    t0 = time.time()
    try:
        bpy.ops.render.render(write_still=True)
        sonuc[ad] = {"sn": round(time.time() - t0, 2), "durum": "tamam"}
    except Exception as e:  # noqa: BLE001
        sonuc[ad] = {"sn": round(time.time() - t0, 2), "durum": "hata", "hata": str(e)[:300]}
    print(ad, sonuc[ad], flush=True)

# GPU'yu Cycles için aç
try:
    pr = bpy.context.preferences.addons["cycles"].preferences
    for tur in ("OPTIX", "CUDA"):
        try:
            pr.compute_device_type = tur; pr.get_devices()
            if any(d.type == tur for d in pr.devices):
                for d in pr.devices: d.use = d.type == tur
                sonuc["cycles_aygit"] = tur; break
        except Exception:
            continue
except Exception as e:  # noqa: BLE001
    sonuc["cycles_aygit_hata"] = str(e)[:200]

eevee = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE"
ciz(eevee, "eevee_ilk")          # ilk kare: gölgelendirici derleme dahil
ciz(eevee, "eevee_ikinci")       # gerçek kare süresi
sc.cycles.device = "GPU"; sc.cycles.samples = 64; sc.cycles.use_denoising = True
ciz("CYCLES", "cycles_64")
json.dump(sonuc, open(os.path.join(CIKTI, "sonuc.json"), "w"), ensure_ascii=False, indent=1)
print("SONUC", json.dumps(sonuc, ensure_ascii=False))
