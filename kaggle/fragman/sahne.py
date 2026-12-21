"""Fragman (4 çekim: A önden yürüyüş, B yandan takip, C hücum, D geniş plan). Temel: Yürüyüş testi: CMU hareket yakalamasıyla canlandırılmış asker safları (her asker farklı adım fazında),
alçak geri çekilen takip kamerası, alan derinliği, HDRI + PBR zemin, toz. Argümanlar: -- CIKTI KARE OLCEK ORNEK [TEK]"""
import bpy, bmesh, json, math, os, random, sys, time
sys.path.insert(0, os.environ.get("ORTAK", "/tmp/ortak"))
import birlik, cevre, hareket, varlik  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
CIKTI, CEKIM, KARE, OLCEK, ORNEK = A[0], A[1], int(A[2]), int(A[3]), int(A[4])
TEK = [int(x) for x in A[5].split(",")] if len(A) > 5 and A[5] else None
os.makedirs(CIKTI, exist_ok=True); T0 = time.time(); sonuc = {}
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
BIYOM = os.environ.get("BIYOM", "avrupa_tarla")

bpy.ops.mesh.primitive_plane_add(size=900); zemin = bpy.context.active_object
m, k = cevre.zemin_malzemesi(BIYOM); zemin.data.materials.append(m); sonuc["zemin_katman"] = k
sonuc.update(cevre.gokyuzu(sc, BIYOM, 13, 230))

FPS = 24
ASKER = [("asker_a", "6e8a032cedf9426fbc31ee3a49a4300d"), ("asker_b", "e318f536fd0249efae3b5e30c2a13159")]
HIZ_MS = 1.45                                  # yürüyüş hızı (m/sn)
kol = {}
for ad, uid in ASKER:
    kol[ad] = hareket.yuruyen_sablon(ad, uid, 1.8, "-Y", "yuru", poz=12, cesit=(0.5, 1.0))
# adım döngüsü: CMU 120 kare/sn → sahne 24 kare/sn; poz/kare = poz / (döngü_kare/120*24)
def poz_hizi(k_):
    return k_["poz"] / (k_["dongu_kare"] / 120.0 * FPS)


def blok(kol_, cx, cy, sira, kolon, ara=1.25):
    me = bpy.data.meshes.new("blok"); bm = bmesh.new(); r = random.Random(int(cx * 7 + cy))
    for i in range(sira):
        for j in range(kolon):
            bm.verts.new(((j - kolon / 2) * ara + r.gauss(0, 0.12), (i - sira / 2) * ara * 1.2 + r.gauss(0, 0.12), 0))
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("blok", me); sc.collection.objects.link(o); o.location = (cx, cy, 0)
    birlik.gn_ornekle(o, kol_, hiz=poz_hizi(kol_), yon=math.pi, sapma=0.04, olcek=(0.95, 1.06))
    sure = KARE / FPS
    o.keyframe_insert("location", frame=1); o.location = (cx, cy - HIZ_MS * sure, 0); o.keyframe_insert("location", frame=KARE)
    for fc in o.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    return len(me.vertices)


_r = random.Random(3)


def hareketli(o, dx, dy):
    o.keyframe_insert("location", frame=1)
    o.location = (o.location.x + dx, o.location.y + dy, o.location.z); o.keyframe_insert("location", frame=KARE)
    for fc in o.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"


SANCAK = birlik.gercek_sablon("sancak", "b807b00647a7417da3e8654c85f78d87", 5.2, cesit=(0.6, 1.0))


def sancakli(o, kolon, ara=1.25, n=2):
    """Bloğun ön sırasında taşınan sancaklar (bloğa bağlı, onunla hareket eder)."""
    me = bpy.data.meshes.new("sn"); bm = bmesh.new()
    for j in range(n):
        bm.verts.new(((j - (n - 1) / 2) * kolon * ara / max(n, 1), -0.6, 0))
    bm.to_mesh(me); bm.free()
    so = bpy.data.objects.new("sancaklar", me); sc.collection.objects.link(so); so.parent = o
    birlik.gn_ornekle(so, SANCAK, hiz=0.0, yon=math.pi, sapma=0.05, olcek=(0.95, 1.05))


def blok2(kol_, cx, cy, sira, kolon, ara=1.25, yurur=True, hiz_ms=HIZ_MS, n_sancak=2, yuz=math.pi, ilerle=(0, -1)):
    me = bpy.data.meshes.new("blok"); bm = bmesh.new(); r = random.Random(int(cx * 7 + cy))
    for i in range(sira):
        for j in range(kolon):
            bm.verts.new(((j - kolon / 2) * ara + r.gauss(0, 0.14), (i - sira / 2) * ara * 1.2 + r.gauss(0, 0.14), 0))
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("blok", me); sc.collection.objects.link(o); o.location = (cx, cy, 0)
    birlik.gn_ornekle(o, kol_, hiz=poz_hizi(kol_) if yurur else 0.0, yon=yuz, sapma=0.05, olcek=(0.94, 1.07))
    if n_sancak:
        sancakli(o, kolon, ara, n_sancak)
    if yurur:
        d = hiz_ms * KARE / FPS
        hareketli(o, ilerle[0] * d, ilerle[1] * d)
    return sira * kolon


adet = 0
if CEKIM in ("A", "B", "D"):   # yürüyen ordu: güneye (−Y) ilerleyen bloklar
    for bx, by, ka in ((-4, 14, "asker_a"), (16, 26, "asker_b"), (-24, 30, "asker_a"), (4, 46, "asker_b"), (-14, 62, "asker_a"),
                       (24, 66, "asker_b"), (-34, 80, "asker_b"), (8, 84, "asker_a")):
        adet += blok2(kol[ka], bx, by, 12, 14)
if CEKIM == "C":               # hücum: koşan piyade kameraya, soldan dörtnala süvari
    KOS = hareket.yuruyen_sablon("kosan", ASKER[0][1], 1.8, "-Y", "kos", poz=12, cesit=(0.5, 1.0))
    KOS2 = hareket.yuruyen_sablon("kosan2", ASKER[1][1], 1.8, "-Y", "kos", poz=12, cesit=(0.5, 1.0))
    for bx, by, kk in ((-6, 18, KOS), (10, 24, KOS2), (-20, 28, KOS2), (24, 34, KOS)):
        adet += blok2(kk, bx, by, 8, 12, ara=1.5, hiz_ms=5.0, n_sancak=1)
    _b = birlik.binici("sov_b", (0.45, 0.42, 0.40), "mizrak")
    ATLI = birlik.gercek_sablon("atli", "8451f03cb1564436bfaa3964dd619a86", 2.3, "+X", ek=_b, poz=8, ek_z=1.45, cesit=(0.12, 0.45))
    bpy.data.objects.remove(_b, do_unlink=True)
    me = bpy.data.meshes.new("atli"); bm = bmesh.new()
    for i in range(5):
        for j in range(16):
            bm.verts.new((j * 3.0 + _r.gauss(0, 0.5), i * 3.4 + _r.gauss(0, 0.5), 0))
    bm.to_mesh(me); bm.free()
    ao = bpy.data.objects.new("atli_blok", me); sc.collection.objects.link(ao); ao.location = (-75, 30, 0)
    birlik.gn_ornekle(ao, ATLI, hiz=0.55, yon=-math.pi / 2, sapma=0.08)
    hareketli(ao, 80, -6)
    adet += 80
if CEKIM == "D":               # karşı hat: bekleyen ordu
    for bx in range(-120, 121, 30):
        adet += blok2(kol["asker_b"], bx, -150, 8, 18, yurur=False, n_sancak=1, yuz=0.0)
sonuc["asker"] = adet

# toz / duman hacmi
tm = bpy.data.materials.new("toz"); tm.use_nodes = True; tn = tm.node_tree; tn.nodes.remove(tn.nodes["Principled BSDF"])
tv = tn.nodes.new("ShaderNodeVolumePrincipled"); tv.inputs["Color"].default_value = (0.5, 0.43, 0.33, 1)
if CEKIM == "D":
    tv.inputs["Color"].default_value = (0.16, 0.15, 0.14, 1)
nz = tn.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.5; nz.inputs["Detail"].default_value = 8
gr = tn.nodes.new("ShaderNodeTexGradient"); gr.gradient_type = "SPHERICAL"; tc = tn.nodes.new("ShaderNodeTexCoord")
tn.links.new(tc.outputs["Object"], gr.inputs["Vector"]); tn.links.new(tc.outputs["Object"], nz.inputs["Vector"])
mr = tn.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 0.42; mr.inputs[2].default_value = 0.72
tn.links.new(nz.outputs["Fac"], mr.inputs[0])
c1 = tn.nodes.new("ShaderNodeMath"); c1.operation = "MULTIPLY"; tn.links.new(mr.outputs[0], c1.inputs[0]); tn.links.new(gr.outputs["Fac"], c1.inputs[1])
c2 = tn.nodes.new("ShaderNodeMath"); c2.operation = "MULTIPLY"; c2.inputs[1].default_value = 0.10 if CEKIM == "C" else 0.05
tn.links.new(c1.outputs[0], c2.inputs[0]); tn.links.new(c2.outputs[0], tv.inputs["Density"])
tn.links.new(tv.outputs[0], tn.nodes["Material Output"].inputs["Volume"])


def toz(x, y, z, sx, sy, sz, dx=0, dy=0):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=(x, y, z)); t = bpy.context.active_object
    t.scale = (sx, sy, sz); t.data.materials.append(tm); t.visible_shadow = False
    if dx or dy:
        hareketli(t, dx, dy)


if CEKIM == "C":
    for i in range(7):
        toz(-66 + i * 9, 36 + _r.uniform(-3, 3), 3, 14, 8, 4, 80, -6)
    for bx, by in ((-6, 28), (10, 34), (-20, 38), (24, 44)):
        toz(bx, by, 2.5, 12, 6, 3, 0, -5.0 * KARE / FPS)
if CEKIM == "D":
    for x in (-260, -90, 140, 330):
        toz(x, -420, 60, 25, 25, 80)
sc.cycles.volume_step_rate = 2.0; sc.cycles.volume_max_steps = 128
sonuc["serpinti"] = cevre.serpistir(sc, zemin, BIYOM, (0, 10), 160, yogunluk_carpani=1.0, tohum=2, dislama=[])

# kamera (çekime göre)
bpy.ops.object.camera_add(); kam = bpy.context.active_object; sc.camera = kam
kam.data.dof.use_dof = True; kam.data.clip_end = 20000
hedef = bpy.data.objects.new("hedef", None); sc.collection.objects.link(hedef)
iz = kam.constraints.new("TRACK_TO"); iz.target = hedef; iz.track_axis = "TRACK_NEGATIVE_Z"; iz.up_axis = "UP_Y"
kam.data.dof.focus_object = hedef
sure = KARE / FPS; yol = HIZ_MS * sure
if CEKIM == "A":     # saf önünde alçak, askerlerle geri çekilir
    kam.data.lens = 40; kam.data.dof.aperture_fstop = 2.8
    yollar = [((5.5, -2.0, 1.1), (-1.0, 8.5, 1.5)), ((2.5, -2.0 - yol * 0.8, 1.4), (-2.0, 8.5 - yol, 1.6))]
elif CEKIM == "B":   # yandan uzun odak: kolon yanından akar
    kam.data.lens = 85; kam.data.dof.aperture_fstop = 2.0
    yollar = [((42, 12, 1.6), (16, 26, 1.8)), ((42, 12 - yol, 1.8), (16, 26 - yol, 1.8))]
elif CEKIM == "C":   # hücum: alçak geniş açı
    kam.data.lens = 24; kam.data.dof.aperture_fstop = 4.0
    yollar = [((3, -6, 0.9), (0, 14, 2.0)), ((3, -8, 1.0), (0, 4, 1.6))]
else:                # D: ordunun arkasından yükselen vinç çekimi
    kam.data.lens = 28; kam.data.dof.aperture_fstop = 8.0
    yollar = [((14, 110, 4), (0, 40, 1)), ((10, 108, 26), (0, -150, 2))]
for f, (kp, hp) in zip((1, KARE), yollar):
    kam.location = kp; kam.keyframe_insert("location", frame=f); hedef.location = hp; hedef.keyframe_insert("location", frame=f)
for o_ in (kam, hedef):
    for fc in o_.animation_data.action.fcurves:
        for kp_ in fc.keyframe_points:
            kp_.interpolation = "BEZIER"; kp_.easing = "EASE_IN_OUT"

# hafif toz/pus
w = sc.world
sc.frame_start, sc.frame_end = 1, KARE; sc.render.fps = FPS
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, OLCEK
sc.render.engine = "CYCLES"; cy = sc.cycles; cy.samples = ORNEK; cy.use_denoising = True
cy.max_bounces = 4; cy.diffuse_bounces = 2; sc.render.use_persistent_data = True
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.22
try:
    pr = bpy.context.preferences.addons["cycles"].preferences
    for tur in ("OPTIX", "CUDA"):
        try:
            pr.compute_device_type = tur; pr.get_devices()
            if any(d.type == tur for d in pr.devices):
                for d in pr.devices: d.use = d.type == tur
                cy.device = "GPU"; sonuc["aygit"] = tur; break
        except Exception:
            continue
except Exception:
    pass
sonuc["kunye_modeller"] = birlik.KUNYE
vl = sc.view_layers[0]; vl.use_pass_mist = True
w = sc.world; w.mist_settings.start = 40; w.mist_settings.depth = 2500; w.mist_settings.falloff = "QUADRATIC"
sc.use_nodes = True; ct = sc.node_tree
for n_ in list(ct.nodes): ct.nodes.remove(n_)
rl = ct.nodes.new("CompositorNodeRLayers"); out = ct.nodes.new("CompositorNodeComposite")
pus = ct.nodes.new("CompositorNodeMixRGB"); pus.inputs[2].default_value = (0.78, 0.76, 0.72, 1)
g_ = ct.nodes.new("CompositorNodeMath"); g_.operation = "MULTIPLY"; g_.inputs[1].default_value = 0.55
ct.links.new(rl.outputs["Mist"], g_.inputs[0]); ct.links.new(g_.outputs[0], pus.inputs[0]); ct.links.new(rl.outputs["Image"], pus.inputs[1])
vin = ct.nodes.new("CompositorNodeEllipseMask"); vin.width = 0.95; vin.height = 0.9
vb = ct.nodes.new("CompositorNodeBlur"); vb.size_x = vb.size_y = 200; ct.links.new(vin.outputs[0], vb.inputs[0])
vk = ct.nodes.new("CompositorNodeMixRGB"); vk.blend_type = "MULTIPLY"; vk.inputs[0].default_value = 0.3
ct.links.new(pus.outputs[0], vk.inputs[1]); ct.links.new(vb.outputs[0], vk.inputs[2]); ct.links.new(vk.outputs[0], out.inputs["Image"])
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 93
for f in (TEK or range(1, KARE + 1)):
    sc.frame_set(f); sc.render.filepath = os.path.join(CIKTI, f"{CEKIM}_{f:04d}.jpg"); bpy.ops.render.render(write_still=True)
    if f % 24 == 0: print("kare", f, round(time.time() - T0), flush=True)
sonuc["toplam_sn"] = round(time.time() - T0, 1)
json.dump(sonuc, open(os.path.join(CIKTI, f"sonuc_{CEKIM}.json"), "w"), ensure_ascii=False, indent=1)
print("SONUC", json.dumps(sonuc, ensure_ascii=False))
