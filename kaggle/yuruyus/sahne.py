"""Yürüyüş testi: CMU hareket yakalamasıyla canlandırılmış asker safları (her asker farklı adım fazında),
alçak geri çekilen takip kamerası, alan derinliği, HDRI + PBR zemin, toz. Argümanlar: -- CIKTI KARE OLCEK ORNEK [TEK]"""
import bpy, bmesh, json, math, os, random, sys, time
sys.path.insert(0, os.environ.get("ORTAK", "/tmp/ortak"))
import birlik, cevre, hareket, varlik  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
CIKTI, KARE, OLCEK, ORNEK = A[0], int(A[1]), int(A[2]), int(A[3])
TEK = [int(x) for x in A[4].split(",")] if len(A) > 4 and A[4] else None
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


adet = 0
adet += blok(kol["asker_a"], -4, 14, 12, 14)
adet += blok(kol["asker_b"], 16, 26, 12, 14)
adet += blok(kol["asker_a"], -24, 30, 12, 14)
adet += blok(kol["asker_b"], 4, 46, 14, 16)
sonuc["asker"] = adet
sonuc["serpinti"] = cevre.serpistir(sc, zemin, BIYOM, (0, 20), 140, yogunluk_carpani=1.0, tohum=2, dislama=[(0, 30, 2)])

# kamera: saf önünde alçak, askerlerle aynı hızda geri çekilir; 50 mm, alan derinliği
bpy.ops.object.camera_add(); kam = bpy.context.active_object; sc.camera = kam
kam.data.lens = 40; kam.data.dof.use_dof = True; kam.data.dof.aperture_fstop = 2.8
hedef = bpy.data.objects.new("hedef", None); sc.collection.objects.link(hedef)
iz = kam.constraints.new("TRACK_TO"); iz.target = hedef; iz.track_axis = "TRACK_NEGATIVE_Z"; iz.up_axis = "UP_Y"
kam.data.dof.focus_object = hedef
sure = KARE / FPS
for f, (kx, ky, kz), (hx, hy, hz) in ((1, (5.5, -2.0, 1.1), (-1.0, 8.5, 1.5)), (KARE, (2.5, -2.0 - HIZ_MS * sure * 0.8, 1.4), (-2.0, 8.5 - HIZ_MS * sure, 1.6))):
    kam.location = (kx, ky, kz); kam.keyframe_insert("location", frame=f)
    hedef.location = (hx, hy, hz); hedef.keyframe_insert("location", frame=f)

# hafif toz/pus
w = sc.world
sc.frame_start, sc.frame_end = 1, KARE; sc.render.fps = FPS
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, OLCEK
sc.render.engine = "CYCLES"; cy = sc.cycles; cy.samples = ORNEK; cy.use_denoising = True
cy.max_bounces = 4; cy.diffuse_bounces = 2; sc.render.use_persistent_data = True
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.4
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
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 93
for f in (TEK or range(1, KARE + 1)):
    sc.frame_set(f); sc.render.filepath = os.path.join(CIKTI, f"Y_{f:04d}.jpg"); bpy.ops.render.render(write_still=True)
    if f % 24 == 0: print("kare", f, round(time.time() - T0), flush=True)
sonuc["toplam_sn"] = round(time.time() - T0, 1)
json.dump(sonuc, open(os.path.join(CIKTI, "sonuc_Y.json"), "w"), ensure_ascii=False, indent=1)
print("SONUC", json.dumps(sonuc, ensure_ascii=False))
