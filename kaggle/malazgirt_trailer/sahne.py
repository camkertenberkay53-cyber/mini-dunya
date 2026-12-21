"""Malazgirt 1071 — 5 sn sinematik kalite testi (Blender 4.2, Cycles).
Gerçek arazi: AWS Terrain Tiles (terrarium, açık veri). Ordular: örneklenmiş asker/atlı vekilleri (temsili diziliş).
Atmosfer: Nishita gökyüzü + mist geçişiyle hava perspektifi (hacim yok → hızlı). Çıktı: kareler + sonuc.json.
Argümanlar: -- CIKTI [kare_say] [olcek_yuzde] [ornek]"""
import bpy, bmesh, io, json, math, os, random, sys, time, urllib.request
sys.path.insert(0, os.environ.get("ORTAK", "/tmp/ortak"))
import birlik as birlik_kut, cevre, varlik  # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
CIKTI = A[0]; CEKIM = A[1]; KARE = int(A[2]); OLCEK = int(A[3]); ORNEK = int(A[4])
TEK = [int(x) for x in A[5].split(",")] if len(A) > 5 and A[5] else None   # yalnız bu kareler (önizleme)
os.makedirs(CIKTI, exist_ok=True)
sonuc = {"blender": bpy.app.version_string, "cekim": CEKIM, "kare": KARE, "olcek": OLCEK, "ornek": ORNEK}
T0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------------------------------------------------------------- 1. ARAZİ (gerçek yükseklik)
LAT0, LON0 = 39.10, 42.53          # Malazgirt ovası (temsili savaş alanı merkezi)
Z = 11                              # ~15 km'lik karolar
def karo(lon, lat, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y
def karo_lonlat(x, y, z):
    n = 2 ** z
    lon = x / n * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lon, lat

N = 4                                # 4×4 karo ≈ 55 km
cx, cy = karo(LON0, LAT0, Z)
x0, y0 = int(cx) - N // 2, int(cy) - N // 2
yukseklik = None
try:
    import numpy as np
    buyuk = np.zeros((256 * N, 256 * N), np.float32)
    for i in range(N):
        for j in range(N):
            url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x0 + i}/{y0 + j}.png"
            yol = f"/tmp/karo_{Z}_{x0 + i}_{y0 + j}.png"
            open(yol, "wb").write(urllib.request.urlopen(url, timeout=30).read())
            img = bpy.data.images.load(yol); img.colorspace_settings.name = "Non-Color"
            px = np.empty(256 * 256 * 4, np.float32); img.pixels.foreach_get(px)
            im = np.round(px.reshape(256, 256, 4)[::-1, :, :3] * 255.0)   # Blender satırları alttan üste
            bpy.data.images.remove(img)
            buyuk[j * 256:(j + 1) * 256, i * 256:(i + 1) * 256] = im[..., 0] * 256 + im[..., 1] + im[..., 2] / 256 - 32768
    yukseklik = buyuk
    sonuc["arazi"] = "gercek (AWS terrarium z11)"
except Exception as e:  # noqa: BLE001 — çevrimdışı deneme: sentetik ova + dağlar
    import numpy as np
    sonuc["arazi"] = f"sentetik ({str(e)[:80]})"
    g = np.linspace(-1, 1, 256 * N)
    X, Y = np.meshgrid(g, g)
    yukseklik = (1500 + 120 * np.sin(X * 7) * np.cos(Y * 5) + 900 * np.exp(-((X - 0.55) ** 2 + (Y + 0.6) ** 2) / 0.04)
                 + 500 * np.clip(np.abs(Y) - 0.6, 0, 1) * 4).astype(np.float32)

lon_a, lat_u = karo_lonlat(x0, y0, Z); lon_b, lat_a = karo_lonlat(x0 + N, y0 + N, Z)
km_x = (lon_b - lon_a) * 111.32 * math.cos(math.radians(LAT0)); km_y = (lat_u - lat_a) * 110.57
def yerel(lon, lat):   # metre, merkez = savaş alanı
    return ((lon - LON0) * 111320 * math.cos(math.radians(LAT0)), (lat - LAT0) * 110570)
ORTA_Z = float(yukseklik[yukseklik.shape[0] // 2, yukseklik.shape[1] // 2])
R = 512 if OLCEK < 100 else 768                       # ağ çözünürlüğü
import numpy as np
iy = np.linspace(0, yukseklik.shape[0] - 1, R).astype(int)
h = yukseklik[np.ix_(iy, iy)] - ORTA_Z
me = bpy.data.meshes.new("arazi"); bm = bmesh.new()
ox, oy = yerel(lon_a, lat_u)
dx, dy = km_x * 1000 / (R - 1), km_y * 1000 / (R - 1)
vs = [[bm.verts.new((ox + c * dx, oy - r * dy, float(h[r, c]))) for c in range(R)] for r in range(R)]
for r in range(R - 1):
    for c in range(R - 1):
        bm.faces.new((vs[r][c], vs[r + 1][c], vs[r + 1][c + 1], vs[r][c + 1]))
bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth = True
arazi = bpy.data.objects.new("arazi", me); sc.collection.objects.link(arazi)

def zemin_z(x, y):
    c = (x - ox) / dx; r = (oy - y) / dy
    c = min(max(c, 0), R - 1.001); r = min(max(r, 0), R - 1.001)
    c0, r0 = int(c), int(r); fc, fr = c - c0, r - r0
    return float(h[r0, c0] * (1 - fc) * (1 - fr) + h[r0, c0 + 1] * fc * (1 - fr) + h[r0 + 1, c0] * (1 - fc) * fr
                 + h[r0 + 1, c0 + 1] * fc * fr)

# bozkır malzemesi: Ağustos sonu kuru ot — eğime göre kaya, gürültüyle renk ve doku çeşitliliği
mat = bpy.data.materials.new("bozkir"); mat.use_nodes = True; nt = mat.node_tree; N_ = nt.nodes; L = nt.links
bsdf = N_["Principled BSDF"]; bsdf.inputs["Roughness"].default_value = 0.92
tc = N_.new("ShaderNodeTexCoord")
def gurultu(olcek, detay=6):
    n = N_.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = olcek; n.inputs["Detail"].default_value = detay
    L.new(tc.outputs["Object"], n.inputs["Vector"]); return n
g1, g2, g3 = gurultu(0.0009), gurultu(0.012), gurultu(0.15, 10)
ot = N_.new("ShaderNodeValToRGB")
ot.color_ramp.elements[0].color = (0.13, 0.11, 0.05, 1); ot.color_ramp.elements[1].color = (0.38, 0.31, 0.16, 1)
ot.color_ramp.elements.new(0.55).color = (0.24, 0.22, 0.10, 1)
L.new(g1.outputs["Fac"], ot.inputs["Fac"])
karis = N_.new("ShaderNodeMix"); karis.data_type = "RGBA"; karis.blend_type = "MULTIPLY"
karis.inputs[0].default_value = 0.55
L.new(ot.outputs["Color"], karis.inputs[6]); L.new(g2.outputs["Fac"], karis.inputs[7])
geo = N_.new("ShaderNodeNewGeometry"); sep = N_.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sep.inputs[0])
egim = N_.new("ShaderNodeMapRange"); egim.inputs[1].default_value = 0.93; egim.inputs[2].default_value = 0.80
L.new(sep.outputs["Z"], egim.inputs[0])
kaya = N_.new("ShaderNodeMix"); kaya.data_type = "RGBA"
kaya.inputs[7].default_value = (0.36, 0.33, 0.30, 1)
L.new(egim.outputs[0], kaya.inputs[0]); L.new(karis.outputs[2], kaya.inputs[6])
L.new(kaya.outputs[2], bsdf.inputs["Base Color"])
bump = N_.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35
L.new(g3.outputs["Fac"], bump.inputs["Height"]); L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
me.materials.append(mat)
BIYOM = os.environ.get("BIYOM", "bozkir")
_pbr, _katman = cevre.zemin_malzemesi(BIYOM)
if _katman:
    me.materials.clear(); me.materials.append(_pbr)
sonuc["zemin_doku_katmani"] = _katman

# ---------------------------------------------------------------- 2. GÖKYÜZÜ + GÜNEŞ (26 Ağustos, ikindi)
sonuc.update(cevre.gokyuzu(sc, BIYOM, 17, 285))
w = sc.world
# ---------------------------------------------------------------- 3. ORDULAR (temsili diziliş)
def malzeme(ad, renk, puruz=0.7, metal=0.0, cesit=0.35):
    m = bpy.data.materials.new(ad); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = puruz; b.inputs["Metallic"].default_value = metal
    oi = t.nodes.new("ShaderNodeObjectInfo"); hsv = t.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Color"].default_value = (*renk, 1)
    mr = t.nodes.new("ShaderNodeMapRange"); mr.inputs[3].default_value = 1 - cesit; mr.inputs[4].default_value = 1 + cesit
    t.links.new(oi.outputs["Random"], mr.inputs[0]); t.links.new(mr.outputs[0], hsv.inputs["Value"])
    mh = t.nodes.new("ShaderNodeMapRange"); mh.inputs[3].default_value = 0.47; mh.inputs[4].default_value = 0.53
    t.links.new(oi.outputs["Random"], mh.inputs[0]); t.links.new(mh.outputs[0], hsv.inputs["Hue"])
    t.links.new(hsv.outputs["Color"], b.inputs["Base Color"]); return m

def piyade(ad, govde, kalkan):
    bm = bmesh.new()
    def kutu(cx, cy, cz, sx, sy, sz, mi):
        r = bmesh.ops.create_cube(bm, size=1)
        for v in r["verts"]:
            v.co.x = v.co.x * sx + cx; v.co.y = v.co.y * sy + cy; v.co.z = v.co.z * sz + cz
        for f in {f for v in r["verts"] for f in v.link_faces}: f.material_index = mi
    kutu(0, 0, 0.55, 0.42, 0.30, 1.1, 0)       # bacak+gövde
    kutu(0, 0, 1.30, 0.50, 0.34, 0.55, 0)      # omuz
    kutu(0, 0, 1.72, 0.24, 0.24, 0.28, 2)      # baş/miğfer
    kutu(0.08, -0.25, 1.0, 0.55, 0.06, 0.75, 1)  # kalkan
    kutu(-0.30, 0, 1.9, 0.04, 0.04, 3.4, 2)    # mızrak
    me = bpy.data.meshes.new(ad); bm.to_mesh(me); bm.free()
    for m in (govde, kalkan, malzeme(ad + "_metal", (0.45, 0.45, 0.47), 0.35, 0.8)): me.materials.append(m)
    o = bpy.data.objects.new(ad, me); sc.collection.objects.link(o); return o

def atli(ad, govde, at_renk):
    bm = bmesh.new()
    def kutu(cx, cy, cz, sx, sy, sz, mi):
        r = bmesh.ops.create_cube(bm, size=1)
        for v in r["verts"]:
            v.co.x = v.co.x * sx + cx; v.co.y = v.co.y * sy + cy; v.co.z = v.co.z * sz + cz
        for f in {f for v in r["verts"] for f in v.link_faces}: f.material_index = mi
    kutu(0, 0, 1.25, 0.55, 1.9, 0.75, 1)       # at gövdesi
    kutu(0, 1.05, 1.75, 0.30, 0.70, 0.45, 1)   # boyun/baş
    for lx in (-0.18, 0.18):
        for ly in (-0.7, 0.7): kutu(lx, ly, 0.45, 0.14, 0.14, 0.9, 1)
    kutu(0, -0.1, 2.05, 0.40, 0.34, 0.85, 0)   # süvari
    kutu(0, -0.1, 2.65, 0.22, 0.22, 0.28, 0)
    me = bpy.data.meshes.new(ad); bm.to_mesh(me); bm.free()
    me.materials.append(govde); me.materials.append(at_renk)
    o = bpy.data.objects.new(ad, me); sc.collection.objects.link(o); return o

biz_k = malzeme("bizans_kirmizi", (0.42, 0.06, 0.05)); biz_kal = malzeme("bizans_kalkan", (0.55, 0.42, 0.15), 0.5, 0.3)
sel_g = malzeme("selcuklu_mavi", (0.10, 0.14, 0.24)); sel_kal = malzeme("selcuklu_kalkan", (0.35, 0.30, 0.22))
at_r = malzeme("at", (0.22, 0.14, 0.08), 0.8)
# Kütüphaneden gerçek modeller (künyeler sonuc.json'a yazılır). GERCEK=0 ile eski prosedürel şablonlar.
if os.environ.get("GERCEK", "1") == "1":
    _sel_b = birlik_kut.binici("sel_binici", (0.10, 0.14, 0.24), "yay")
    _biz_b = birlik_kut.binici("biz_binici", (0.42, 0.06, 0.05), "mizrak")
    SABLON = {"biz_piyade": birlik_kut.gercek_sablon("biz_piyade", "5c29ca5803ad475eaaae12714e8f1dab", 1.78, "-Y", cesit=(0.45, 0.7)),
              "sel_atli": birlik_kut.gercek_sablon("sel_atli", "8451f03cb1564436bfaa3964dd619a86", 2.3, "+X", ek=_sel_b, poz=8, ek_z=1.45, cesit=(0.25, 0.75)),
              "biz_atli": birlik_kut.gercek_sablon("biz_atli", "7e24b8c46d284b519d416035e6445903", 2.3, "-Y", ek=_biz_b, poz=8, ek_z=1.45, cesit=(0.3, 0.8))}
    for _b in (_sel_b, _biz_b): bpy.data.objects.remove(_b, do_unlink=True)
else:
    SABLON = {"biz_piyade": birlik_kut.asker_modeli("biz_piyade", (0.42, 0.06, 0.05), "piyade", (0.55, 0.42, 0.15)),
              "sel_atli": birlik_kut.asker_modeli("sel_atli", (0.10, 0.14, 0.24), "atli"),
              "biz_atli": birlik_kut.asker_modeli("biz_atli", (0.42, 0.06, 0.05), "atli")}
HIZ = {"sel_atli_kol": 0.55, "biz_atli_kol": 0.4, "biz_piyade_kol": 0.0}
for o in SABLON.values():
    if not isinstance(o, bpy.types.Collection): o.location = (0, 0, -5000)   # şablonlar görünmez yerde (örnekleme kopyaları kullanılır)

BLOKLAR = []
SEL_Y = -220   # Selçuklu hilalinin merkezi (iki ordu arası ~550 m: kadrajda boş ova kalmasın)


def birlik(sablon, cx, cy, sira, kolon, ara=1.5, aci=0.0, hareket=(0, 0), sancak=None, dagin=0.18, bosluk=0.04):
    BLOKLAR.append((cx + hareket[0] / 2, cy + hareket[1] / 2, max(sira, kolon) * ara * 0.6 + abs(hareket[1]) / 2 + 6))
    """Blok: vertex örnekleme. Her asker araziye oturur; hafif rastgele sapma (mekanik ızgara görünmesin)."""
    me = bpy.data.meshes.new("blok"); bm = bmesh.new(); rnd = random.Random(int(cx * 13 + cy * 7))
    ca, sa = math.cos(aci), math.sin(aci)
    for i in range(sira):
        for j in range(kolon):
            x = (j - kolon / 2) * ara + rnd.gauss(0, ara * dagin); y = (i - sira / 2) * ara + rnd.gauss(0, ara * dagin)
            if rnd.random() < bosluk: continue      # seyrek boşluklar
            gx, gy = cx + x * ca - y * sa, cy + x * sa + y * ca
            bm.verts.new((x * ca - y * sa, x * sa + y * ca, zemin_z(gx, gy) - zemin_z(cx, cy)))
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("blok", me); sc.collection.objects.link(o)
    o.location = (cx, cy, zemin_z(cx, cy))
    if isinstance(sablon, bpy.types.Collection):   # kütüphaneden gerçek model (pozlu koşu döngüsü)
        birlik_kut.gn_ornekle(o, sablon, hiz=HIZ.get(sablon.name, 0.5), yon=aci)
    else:
        o.instance_type = "VERTS"; o.rotation_euler.z = 0
        k = sablon.copy(); sc.collection.objects.link(k); k.parent = o; k.location = (0, 0, 0)
        k.rotation_euler.z = aci + math.pi
    if hareket != (0, 0):
        o.keyframe_insert("location", frame=1)
        o.location = (cx + hareket[0], cy + hareket[1], zemin_z(cx + hareket[0], cy + hareket[1]))
        o.keyframe_insert("location", frame=KARE)
        for fc in o.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    if sancak is not None:   # sancaklar örneklenmesin diye ayrı taşıyıcıya bağlı (bloğun hareketini kopyalar)
        tas = bpy.data.objects.new("sancak_tasiyici", None); sc.collection.objects.link(tas)
        tas.location = (cx, cy, zemin_z(cx, cy))
        for sx in (-kolon * ara * 0.3, kolon * ara * 0.3):
            px, py = sx * ca, sx * sa
            bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=7, location=(px, py, 3.5))
            d = bpy.context.active_object; d.data.materials.append(direk_m); d.parent = tas
            bpy.ops.mesh.primitive_plane_add(size=1, location=(px + 1.2 * ca, py + 1.2 * sa, 6.2))
            bf = bpy.context.active_object; bf.scale = (1.2, 1, 0.8); bf.rotation_euler = (math.pi / 2, 0, aci)
            bf.data.materials.append(sancak); bf.parent = tas
        if hareket != (0, 0):
            tas.keyframe_insert("location", frame=1)
            tas.location = (cx + hareket[0], cy + hareket[1], zemin_z(cx + hareket[0], cy + hareket[1]))
            tas.keyframe_insert("location", frame=KARE)
            for fc in tas.animation_data.action.fcurves:
                for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    return len(me.vertices)

direk_m = malzeme("direk", (0.25, 0.17, 0.09), 0.8, cesit=0.05)
sancak_biz = malzeme("sancak_biz", (0.55, 0.05, 0.05), 0.85, cesit=0.1)
sancak_sel = malzeme("sancak_sel", (0.08, 0.10, 0.12), 0.85, cesit=0.1)
for m_ in (sancak_biz, sancak_sel):
    m_.node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"].default_value = 0.0

adet = 0
# ---- kamplar ve ordu artçısı (kütüphane modelleri): boş ova kalmasın
KAMP = {}
if os.environ.get("GERCEK", "1") == "1":
    G = birlik_kut.gercek_sablon
    _k = {"cadir": G("cadir", "acb06bbe35f44700800638b2ff657c24", 4.2), "otag": G("otag", "6003a17f60a04a4caa6f619edbe5e91a", 7.5),
          "ates": G("ates", "abff5851ea734cbfa2d9a025425ae5b9", 0.7), "ates_kazan": G("ates_kazan", "9ef57c8f32f04576990a3b9f145249b5", 1.6),
          "araba": G("araba", "c06d6248b9d64173b376926ee212fd6f", 1.9), "araba2": G("araba2", "47288f6859c4445bb787f78e76e64e37", 2.2),
          "sancak": G("sancak_m", "b807b00647a7417da3e8654c85f78d87", 5.5), "lejyon": G("lejyon", "4ba4f2e92c8148f29e4ef30bb035e1ab", 3.6),
          "yurt": G("yurt", "441936f01497461cb226624da9a168db", 5.5, cesit=(0.35, 0.7)),
          "at1": G("at1", "29a679df4a014b55a9476b520b430895", 2.2, "-X", cesit=(0.4, 1.0)), "at2": G("at2", "527c570af430404ba8458d473db8cc20", 2.2, "-X", cesit=(0.4, 1.0)),
          "at3": G("at3", "725065392aad4b04b7a172f8cd965497", 2.3, "-X", cesit=(0.4, 1.0)),
          "biz_adam": G("biz_adam", "5c29ca5803ad475eaaae12714e8f1dab", 1.78, "-Y", cesit=(0.45, 0.8)),
          "sel_adam": G("sel_adam", "5bfda9b6193c434db40b4435b822b8c3", 1.78, "+Y", cesit=(0.5, 0.9))}
    _r = random.Random(71)
    def _nokta(x, y): return (x, y, zemin_z(x, y))
    # Bizans ordugâhı: piyadenin arkasında (kuzey) sıra sıra çadırlar, aralarda ateşler, kenarda ikmal arabaları
    def kume(n, merkezler, yaricap):   # kümelenmiş (doğal) yerleşim: ordugâh sokakları + öbekler
        out = []
        for _ in range(n):
            cx_, cy_ = _r.choice(merkezler); a_ = _r.uniform(0, 6.283); r_ = abs(_r.gauss(0, yaricap))
            out.append(_nokta(cx_ + r_ * math.cos(a_), cy_ + r_ * math.sin(a_)))
        return out
    # Bizans ordugâhı: sokak düzeninde sık çadırlar (8 m ara), merkezde imparator otağı, her öbekte ateş + kazan + askerler
    cad = [_nokta(x + _r.uniform(-2, 2), y + _r.uniform(-2, 2)) for x in range(-560, 561, 9) for y in range(560, 790, 11)
           if _r.random() < 0.82 and abs(x) % 90 > 12 and not (abs(x) < 40 and y > 660)]
    birlik_kut.dagit("biz_cadir", _k["cadir"], cad, sapma=0.2, olcek=(0.85, 1.25))
    birlik_kut.dagit("biz_otag", _k["otag"], [_nokta(0, 705), _nokta(-22, 690), _nokta(22, 690)], sapma=0.0)
    sokak = [(x, y) for x in range(-540, 541, 90) for y in (600, 680, 760)]
    birlik_kut.dagit("biz_ates", _k["ates"], kume(140, sokak, 6))
    birlik_kut.dagit("biz_kazan", _k["ates_kazan"], kume(60, sokak, 6))
    birlik_kut.dagit("biz_adam", _k["biz_adam"], kume(900, sokak, 9))
    birlik_kut.dagit("biz_at1", _k["at1"], kume(160, [(x, 805) for x in range(-560, 561, 70)], 12), sapma=0.6)
    birlik_kut.dagit("biz_at2", _k["at2"], kume(160, [(x, 812) for x in range(-560, 561, 70)], 12), sapma=0.6)
    birlik_kut.dagit("biz_araba", _k["araba"], kume(90, [(x, 840) for x in range(-600, 601, 100)], 15))
    birlik_kut.dagit("biz_araba2", _k["araba2"], kume(70, [(x, 845) for x in range(-600, 601, 100)], 15))
    birlik_kut.dagit("biz_sancak", _k["sancak"], [_nokta(x, 552) for x in range(-540, 541, 45)] + kume(40, sokak, 4), sapma=0.1)
    birlik_kut.dagit("biz_lejyon", _k["lejyon"], [_nokta(k * 95 + s_ * 20, 398) for k in range(-5, 6) for s_ in (-1, 0, 1)], sapma=0.15)
    # Selçuklu ordugâhı: obalar halinde keçe çadırlar, at sürüleri, ateş başında askerler
    oba = [(_r.uniform(-700, 700), _r.uniform(-920, -640)) for _ in range(28)]
    birlik_kut.dagit("sel_yurt", _k["yurt"], kume(420, oba, 18), olcek=(0.8, 1.2))
    birlik_kut.dagit("sel_ates", _k["ates"], kume(120, oba, 8))
    birlik_kut.dagit("sel_kazan", _k["ates_kazan"], kume(50, oba, 8))
    birlik_kut.dagit("sel_adam", _k["sel_adam"], kume(700, oba, 12))
    suru = [(_r.uniform(-750, 750), _r.uniform(-980, -600)) for _ in range(14)]
    for i_, t_ in enumerate(("at1", "at2", "at3")):
        birlik_kut.dagit(f"sel_suru{i_}", _k[t_], kume(260, suru, 22))
    BLOKLAR.extend([(x, 700, 140) for x in range(-480, 481, 160)])   # bitki serpintisi kamp alanlarına düşmesin
# Bizans: merkezde derin piyade hattı (kuzey), kanatlarda atlı
for k in range(-5, 6):
    adet += birlik(SABLON["biz_piyade"], k * 95, 420, 16, 52, hareket=(0, -25), sancak=sancak_biz, dagin=0.24, bosluk=0.06)
for s in (-1, 1):
    adet += birlik(SABLON["biz_atli"], s * 720, 380, 8, 40, ara=3.2, hareket=(0, -30))
# Selçuklu: hilal düzeni — kanatlar ileri kıvrılır, atlılar hareket hâlinde
for k in range(-6, 7):
    aci = -k * 0.11
    yy = SEL_Y + abs(k) ** 1.6 * 22
    adet += birlik(SABLON["sel_atli"], k * 130, yy, 10, 30, ara=3.0, aci=aci, hareket=(k * 6, 40 + abs(k) * 6), sancak=sancak_sel, dagin=0.55, bosluk=0.12)
sonuc["asker"] = adet

# bitki/kaya serpintisi: çekimin baktığı bölgede yoğun, dışa doğru seyrek; ordu bloklarının altı boş
SERP = {"A": ((-100, -450), 900, 0.6), "B": ((-340, -20), 400, 1.0), "C": ((20, 200), 700, 1.0)}
_m, _r, _k = SERP[CEKIM]
sonuc["serpinti_tur"] = cevre.serpistir(sc, arazi, BIYOM, _m, _r, yogunluk_carpani=_k, tohum=3, dislama=BLOKLAR)
sonuc["varliklar"] = varlik.KAYIT
sonuc["kunye_modeller"] = birlik_kut.KUNYE

# toz: hareket eden Selçuklu atlılarının arkasında hacimsel toz (gürültülü yoğunluk, düşük adım sayısı)
tm = bpy.data.materials.new("toz"); tm.use_nodes = True; tn = tm.node_tree
tn.nodes.remove(tn.nodes["Principled BSDF"])
tv = tn.nodes.new("ShaderNodeVolumePrincipled"); tv.inputs["Color"].default_value = (0.42, 0.33, 0.22, 1); tv.inputs["Absorption Color"].default_value = (0.75, 0.68, 0.58, 1)
tnz = tn.nodes.new("ShaderNodeTexNoise"); tnz.inputs["Scale"].default_value = 5.0; tnz.inputs["Detail"].default_value = 8; tnz.inputs["Roughness"].default_value = 0.65
tg = tn.nodes.new("ShaderNodeTexGradient"); tg.gradient_type = "SPHERICAL"
tco = tn.nodes.new("ShaderNodeTexCoord"); tn.links.new(tco.outputs["Object"], tg.inputs["Vector"])
tm2 = tn.nodes.new("ShaderNodeMath"); tm2.operation = "MULTIPLY"
tnz.inputs["Distortion"].default_value = 0.6
_nk = tn.nodes.new("ShaderNodeMapRange"); _nk.inputs[1].default_value = 0.42; _nk.inputs[2].default_value = 0.68
tn.links.new(tnz.outputs["Fac"], _nk.inputs[0])   # gürültü eşiklenir → kenarlar yırtık, küme küme toz
tn.links.new(_nk.outputs[0], tm2.inputs[0]); tn.links.new(tg.outputs["Fac"], tm2.inputs[1])
tm3 = tn.nodes.new("ShaderNodeMath"); tm3.operation = "MULTIPLY"; tm3.inputs[1].default_value = 0.014
_kt = tn.nodes.new("ShaderNodeMapRange"); _kt.inputs[1].default_value = 0.0; _kt.inputs[2].default_value = 1.0
tn.links.new(tm2.outputs[0], _kt.inputs[0]); tn.links.new(_kt.outputs[0], tm3.inputs[0]); tn.links.new(tm3.outputs[0], tv.inputs["Density"])
tn.links.new(tv.outputs[0], tn.nodes["Material Output"].inputs["Volume"])
_tr = random.Random(11)
for k in range(-6, 7):
    for _ in range(3):   # her süvari bloğunun arkasında 3 düzensiz toz kümesi (aynı yumurta dizisi görünmesin)
        x0 = k * 130 + _tr.uniform(-55, 55); yy = SEL_Y + abs(k) ** 1.6 * 22 - _tr.uniform(25, 70)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=(x0, yy, zemin_z(x0, yy) + _tr.uniform(4, 14)))
        tz = bpy.context.active_object
        tz.scale = (_tr.uniform(45, 95), _tr.uniform(25, 50), _tr.uniform(8, 18)); tz.rotation_euler.z = _tr.uniform(-0.5, 0.5)
        tz.data.materials.append(tm); tz.visible_shadow = False; tz.keyframe_insert("location", frame=1)
        tz.location = (x0 + k * 6, yy + 40 + abs(k) * 6 + _tr.uniform(-8, 8), tz.location.z + _tr.uniform(2, 8))
        tz.keyframe_insert("location", frame=KARE)
sc.cycles.volume_step_rate = 4.0; sc.cycles.volume_max_steps = 64

# ---------------------------------------------------------------- 4. KAMERA (çekime göre)
bpy.ops.object.camera_add(); kam = bpy.context.active_object; sc.camera = kam
kam.data.clip_end = 150000; kam.data.sensor_width = 36
hedef = bpy.data.objects.new("hedef", None); sc.collection.objects.link(hedef)
iz = kam.constraints.new("TRACK_TO"); iz.target = hedef; iz.track_axis = "TRACK_NEGATIVE_Z"; iz.up_axis = "UP_Y"
def zz(x, y, ust): return zemin_z(x, y) + ust
if CEKIM == "A":     # geniş hava çekimi: güneyden ovaya alçalarak ilerleyiş
    kam.data.lens = 35
    yollar = [((-180, -1000, None, 55), (-60, -500, None, 0)), ((-110, -430, None, 38), (0, 260, None, 0))]   # yurtların üstünden hilalin arkasına   # hilalin arkasından, hücumu takip
elif CEKIM == "B":   # tele objektif: tozun içinden geçen süvari kanadı (sıkıştırılmış perspektif)
    kam.data.lens = 50   # hücum eden süvari bloğunun önünden, alçak açı; arkasında toz duvarı
    yollar = [((-300, 30, None, 2.5), (-400, -80, None, 3)), ((-315, 55, None, 2.0), (-395, -40, None, 4))]
else:                # C: Bizans saflarının üstünden (diorama açısı) → yukarı kalkıp karşıdaki tozu gösterir
    kam.data.lens = 35
    yollar = [((90, 900, None, 48), (0, 520, None, 0)), ((40, 560, None, 40), (0, -120, None, -10))]   # ordugâhın üstünden saflara
for f, ((kx, ky, _, ku), (hx, hy, _, hu)) in zip((1, KARE), yollar):
    kam.location = (kx, ky, zz(kx, ky, ku)); kam.keyframe_insert("location", frame=f)
    hedef.location = (hx, hy, zz(hx, hy, hu)); hedef.keyframe_insert("location", frame=f)
for o in (kam, hedef):
    for fc in o.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "BEZIER"; kp.easing = "EASE_IN_OUT"

# ---------------------------------------------------------------- 5. RENDER + HAVA PERSPEKTİFİ (mist)
sc.frame_start, sc.frame_end = 1, KARE; sc.render.fps = 24
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, OLCEK
sc.render.engine = "CYCLES"; cy_ = sc.cycles
cy_.samples = ORNEK; cy_.use_adaptive_sampling = True; cy_.adaptive_threshold = 0.04
cy_.use_denoising = True; cy_.max_bounces = 4; cy_.diffuse_bounces = 2; cy_.glossy_bounces = 1
cy_.transparent_max_bounces = 2; sc.render.use_persistent_data = True
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"; sc.view_settings.exposure = 0.0
try:
    pr = bpy.context.preferences.addons["cycles"].preferences
    for tur in ("OPTIX", "CUDA"):
        try:
            pr.compute_device_type = tur; pr.get_devices()
            if any(d.type == tur for d in pr.devices):
                for d in pr.devices: d.use = d.type == tur
                cy_.device = "GPU"; sonuc["aygit"] = tur; break
        except Exception:
            continue
except Exception:
    pass
sonuc.setdefault("aygit", "CPU")
vl = sc.view_layers[0]; vl.use_pass_mist = True
w.mist_settings.start = 3000; w.mist_settings.depth = 50000; w.mist_settings.falloff = "QUADRATIC"
sc.use_nodes = True; ct = sc.node_tree; cn = ct.nodes
for n in list(cn): cn.remove(n)
rl = cn.new("CompositorNodeRLayers"); out = cn.new("CompositorNodeComposite")
pus = cn.new("CompositorNodeMixRGB"); pus.blend_type = "MIX"; pus.inputs[2].default_value = (0.74, 0.76, 0.80, 1)
guc = cn.new("CompositorNodeMath"); guc.operation = "MULTIPLY"; guc.inputs[1].default_value = 0.4
ct.links.new(rl.outputs["Mist"], guc.inputs[0]); ct.links.new(guc.outputs[0], pus.inputs[0])
ct.links.new(rl.outputs["Image"], pus.inputs[1])
bulanik = cn.new("CompositorNodeGlare"); bulanik.glare_type = "FOG_GLOW"; bulanik.mix = -0.85; bulanik.threshold = 0.9
ct.links.new(pus.outputs[0], bulanik.inputs[0]); bulanik.mix = -1.0
vinyet = cn.new("CompositorNodeEllipseMask"); vinyet.width = 0.95; vinyet.height = 0.9
vb = cn.new("CompositorNodeBlur"); vb.size_x = vb.size_y = 200; vb.filter_type = "GAUSS"
ct.links.new(vinyet.outputs[0], vb.inputs[0])
vk = cn.new("CompositorNodeMixRGB"); vk.blend_type = "MULTIPLY"; vk.inputs[0].default_value = 0.35
ct.links.new(bulanik.outputs[0], vk.inputs[1]); ct.links.new(vb.outputs[0], vk.inputs[2])
ct.links.new(vk.outputs[0], out.inputs["Image"])

sonuc["hazirlik_sn"] = round(time.time() - T0, 1)
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 93
sc.render.filepath = os.path.join(CIKTI, "kare_")
sureler = []
for f in (TEK or range(1, KARE + 1)):
    sc.frame_set(f); t = time.time()
    sc.render.filepath = os.path.join(CIKTI, f"{CEKIM}_{f:04d}.jpg")
    bpy.ops.render.render(write_still=True)
    sureler.append(round(time.time() - t, 2))
    if f in (1, 2) or f % 24 == 0:
        print(f"kare {f}/{KARE}: {sureler[-1]} sn", flush=True)
sonuc["kare_sn"] = sureler; sonuc["ort_kare_sn"] = round(sum(sureler[1:]) / max(1, len(sureler) - 1), 2)
sonuc["toplam_sn"] = round(time.time() - T0, 1)
json.dump(sonuc, open(os.path.join(CIKTI, f"sonuc_{CEKIM}.json"), "w"), ensure_ascii=False, indent=1)
print("SONUC", json.dumps({k: v for k, v in sonuc.items() if k != "kare_sn"}, ensure_ascii=False))
