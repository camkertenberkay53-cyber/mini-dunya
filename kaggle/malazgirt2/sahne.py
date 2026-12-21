"""Malazgirt 1071 — v2 prototip (hareket yakalamalı ordular, dekor yönetmeni, görsel yönetmen, kamera yönetmeni). Eski: — 5 sn sinematik kalite testi (Blender 4.2, Cycles).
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


# ---------------------------------------------------------------- 2. IŞIK + ATMOSFER + RENK (görsel yönetmen): 26 Ağustos ikindi, altın saat
import mathutils, sinema, hareket  # noqa: E402
sonuc.update(sinema.isik(sc, "altin_saat", yon_derece=255))
w = sc.world
FPS = 24
_r = random.Random(1071)
def _n(x, y, ust=0.0): return (x, y, zemin_z(x, y) + ust)
G = birlik_kut.gercek_sablon
D = birlik_kut.dagit


def kume(n, merkezler, yaricap, haric=()):
    out = []
    while len(out) < n:
        cx_, cy_ = _r.choice(merkezler); a_ = _r.uniform(0, 6.283); r_ = abs(_r.gauss(0, yaricap))
        x, y = cx_ + r_ * math.cos(a_), cy_ + r_ * math.sin(a_)
        if any((x - hx) ** 2 + (y - hy) ** 2 < hr * hr for hx, hy, hr in haric):
            continue
        out.append(_n(x, y))
    return out


# ---------------------------------------------------------------- 3. ORDULAR (hareket yakalamalı piyade, dörtnala süvari)
BIZ_Y, SEL_Y = 260.0, -260.0              # Bizans kuzeyde güneye, Selçuklu hilali güneyde
HIZ_YURU = 1.35
ASKER = {"a": "6e8a032cedf9426fbc31ee3a49a4300d", "b": "e318f536fd0249efae3b5e30c2a13159"}
YURU = {k: hareket.yuruyen_sablon("biz_" + k, u, 1.8, "-Y", "yuru", poz=12, cesit=(0.45, 1.0)) for k, u in ASKER.items()}
def poz_hizi(k_): return k_["poz"] / (k_["dongu_kare"] / 120.0 * FPS)
SANCAK = G("sancak", "b807b00647a7417da3e8654c85f78d87", 5.4, cesit=(0.6, 1.0))
LEJYON = G("lejyon", "4ba4f2e92c8148f29e4ef30bb035e1ab", 3.8)
_bb = birlik_kut.binici("biz_b", (0.45, 0.10, 0.08), "mizrak")
BIZ_ATLI = G("biz_atli", "8451f03cb1564436bfaa3964dd619a86", 2.3, "+X", ek=_bb, poz=8, ek_z=1.45, cesit=(0.1, 0.45))
_sb = birlik_kut.binici("sel_b", (0.12, 0.16, 0.28), "yay")
SEL_ATLI = G("sel_atli", "8451f03cb1564436bfaa3964dd619a86", 2.3, "+X", ek=_sb, poz=8, ek_z=1.45, cesit=(0.08, 0.55))
for _b in (_bb, _sb): bpy.data.objects.remove(_b, do_unlink=True)
BLOKLAR = []


def blok(kol_, cx, cy, sira, kolon, ara=1.3, yuz=math.pi, yol=(), hiz=None, dagin=0.14, sancak=0, z_ust=0.0):
    """Örnekleme bloğu. yol: [(kare, x, y, yön)] ana kareleri → kavisli manevra; araziye oturur."""
    BLOKLAR.append((cx, cy, max(sira, kolon) * ara * 0.7 + 8))
    me = bpy.data.meshes.new("blok"); bm = bmesh.new(); r = random.Random(int(cx * 7 + cy * 3))
    for i in range(sira):
        for j in range(kolon):
            bm.verts.new(((j - kolon / 2) * ara + r.gauss(0, ara * dagin), (i - sira / 2) * ara * 1.15 + r.gauss(0, ara * dagin), 0))
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("blok", me); sc.collection.objects.link(o)
    o.location = _n(cx, cy, z_ust)
    birlik_kut.gn_ornekle(o, kol_, hiz=(poz_hizi(kol_) if hiz is None else hiz), yon=yuz, sapma=0.06, olcek=(0.93, 1.08))
    if sancak:
        sm = bpy.data.meshes.new("sn"); b2 = bmesh.new()
        for j in range(sancak): b2.verts.new(((j - (sancak - 1) / 2) * kolon * ara / sancak, -sira * ara * 0.6, 0))
        b2.to_mesh(sm); b2.free(); so = bpy.data.objects.new("sancak", sm); sc.collection.objects.link(so); so.parent = o
        birlik_kut.gn_ornekle(so, SANCAK, hiz=0, yon=yuz, sapma=0.05)
    for f, x, y, rz in yol:
        o.location = _n(x, y, z_ust); o.rotation_euler.z = rz
        o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", index=2, frame=f)
    return sira * kolon, o


KARE_TOP = int(os.environ.get("TOPLAM_KARE", "600"))   # tüm çekimler aynı zaman çizelgesinde (sürekli savaş)
adet = 0
# Bizans merkez: 9 piyade bloğu güneye yürür; önde lejyon sancakları
for k in range(-4, 5):
    x0 = k * 46; y0 = BIZ_Y + abs(k) * 6; d = HIZ_YURU * KARE_TOP / FPS
    n, _o = blok(YURU["a" if k % 2 else "b"], x0, y0, 10, 26, yuz=math.pi, yol=[(1, x0, y0, 0), (KARE_TOP, x0, y0 - d, 0)], sancak=1)
    adet += n
# Bizans kanatları: ağır süvari, tırıs
for s in (-1, 1):
    x0 = s * 290; y0 = BIZ_Y + 20; d = 4.5 * KARE_TOP / FPS
    n, _o = blok(BIZ_ATLI, x0, y0, 5, 24, ara=3.2, yuz=math.pi, hiz=0.45, yol=[(1, x0, y0, 0), (KARE_TOP, x0 + s * 30, y0 - d, 0)], sancak=1)
    adet += n
# Selçuklu hilali: atlı okçu blokları; kanatlar ileri kıvrılır (çevirme), merkez geri çekilir gibi (sahte ricat)
for k in range(-6, 7):
    x0 = k * 75; y0 = SEL_Y + abs(k) ** 1.5 * 9
    if abs(k) <= 2:      # merkez: ilerler, sonra döner ve geri çekilir
        yol = [(1, x0, y0, 0), (KARE_TOP * 0.45, x0, y0 + 120, 0), (KARE_TOP * 0.6, x0, y0 + 110, math.pi), (KARE_TOP, x0, y0 - 40, math.pi)]
    else:                # kanatlar: dışa açılıp kuzeye kıvrılır
        s = 1 if k > 0 else -1
        yol = [(1, x0, y0, 0), (KARE_TOP * 0.5, x0 + s * 120, y0 + 200, -s * 0.5), (KARE_TOP, x0 + s * 90, y0 + 470, -s * 0.9)]
    n, _o = blok(SEL_ATLI, x0, y0, 5, 12, ara=3.4, yuz=0.0, hiz=0.55, yol=yol, dagin=0.5, sancak=1)
    adet += n
    if k == 4: SEL_TAKIP = _o
sonuc["asker"] = adet

# ---------------------------------------------------------------- 4. DEKOR YÖNETMENİ: ön/orta/arka plan katmanları (kütüphaneden)
SEC = {"kale": "5dbe4dc71d8841339e5e602cdcc3f1fc", "ev1": "d90d79fb6e984c928652885357a84837", "ev2": "fb402b6df697443caa8bcac17b4c8daf",
       "agac1": "caf081828df84d7cbb07b4107991facc", "agac2": "c25e5fc2bfa54d24a165a8a207c0a6d7", "kavak": "ec7c1d301bbc43dca5fe5f0650148d13",
       "cali": "8db54bf299954daa9ee29b233e923672", "kaya1": "91909721747b46679ee641bb1ffe2ee1", "kaya2": "0baa532707d14c06a04a9d8e04e0451c",
       "kaya3": "2a8274b2560c4c679891ff6db496877e", "cit": "bd8afe2fa6c24d238a761bc4751ebb03", "kutuk": "a8196d4889464ab7b5dfdbae60cfd708",
       "cadir": "acb06bbe35f44700800638b2ff657c24", "otag": "6003a17f60a04a4caa6f619edbe5e91a", "yurt": "441936f01497461cb226624da9a168db",
       "araba": "c06d6248b9d64173b376926ee212fd6f", "ates": "abff5851ea734cbfa2d9a025425ae5b9", "at": "29a679df4a014b55a9476b520b430895"}
K = {}
def k_(ad, boy, **kw):
    try:
        K[ad] = G(ad, SEC[ad], boy, **kw)
    except Exception as e:   # bir model gelmezse sahne yine kurulur
        print("dekor eksik", ad, e)
for ad, boy in (("kale", 38), ("ev1", 7), ("ev2", 7.5), ("agac1", 14), ("agac2", 12), ("kavak", 19), ("cali", 1.6), ("kaya1", 2.2),
                ("kaya2", 3.0), ("kaya3", 1.2), ("cit", 1.4), ("kutuk", 0.8), ("cadir", 4.3), ("otag", 7.0), ("yurt", 5.2),
                ("araba", 2.0), ("ates", 0.8), ("at", 2.2)):
    k_(ad, boy, cesit=(0.65, 1.05))
ORDU_HARIC = [(x, y, r) for x, y, r in BLOKLAR]
def dg(ad, noktalar, **kw):
    if ad in K and noktalar: D("d_" + ad, K[ad], noktalar, **kw)
# arka plan: tepede Malazgirt kalesi, kale dibinde köy, kavak sıraları, meyve bahçeleri
dg("kale", [_n(950, 1650)], sapma=0.0)
koy = [(820, 1450), (1080, 1500), (700, 1300)]
dg("ev1", kume(26, koy, 45), olcek=(0.9, 1.15)); dg("ev2", kume(22, koy, 50), olcek=(0.9, 1.15))
dg("kavak", [_n(600 + i * 14 + _r.uniform(-3, 3), 1250 + _r.uniform(-4, 4)) for i in range(40)] +
            [_n(-900 + i * 15, 1100 + _r.uniform(-4, 4)) for i in range(35)], olcek=(0.85, 1.2))
dg("agac1", kume(60, koy + [(-600, 1000), (1300, 900)], 120), olcek=(0.8, 1.3)); dg("agac2", kume(50, [(-1200, 600), (1400, 300), (-300, 1300)], 150), olcek=(0.8, 1.3))
dg("cit", kume(50, koy, 60), sapma=3.14)
# orta plan: ordugâhlar (Bizans kuzey, Selçuklu güney), ateşler, arabalar, bağlı atlar
bc = [(x, 520 + _r.uniform(-20, 20)) for x in range(-480, 481, 60)]
dg("cadir", kume(700, bc, 30), olcek=(0.85, 1.25)); dg("otag", [_n(0, 600), _n(-30, 585), _n(30, 585)], sapma=0)
dg("ates", kume(120, bc, 25)); dg("araba", kume(140, [(x, 640) for x in range(-500, 501, 80)], 25)); dg("at", kume(240, [(x, 660) for x in range(-500, 501, 80)], 20))
sc_ = [(x, -620 + _r.uniform(-40, 40)) for x in range(-650, 651, 80)]
dg("yurt", kume(380, sc_, 25), olcek=(0.8, 1.25)); dg("ates", kume(90, sc_, 18)) if False else None
# ön plan: kayalar, çalılar, kütükler — savaş alanının her yerinde (ordu bloklarının dışında)
alan = [(x, y) for x in range(-900, 901, 150) for y in range(-700, 701, 150)]
dg("kaya1", kume(260, alan, 120, ORDU_HARIC), olcek=(0.5, 1.6)); dg("kaya2", kume(120, alan, 120, ORDU_HARIC), olcek=(0.4, 1.4))
dg("kaya3", kume(500, alan, 120, ORDU_HARIC), olcek=(0.5, 1.8)); dg("cali", kume(1400, alan, 120, ORDU_HARIC), olcek=(0.5, 1.6))
dg("kutuk", kume(120, alan, 120, ORDU_HARIC), olcek=(0.7, 1.3))
on_plan = [(-110 + t * 0.4, -430 + t * 0.85) for t in range(0, 130, 10)]
dg("cali", kume(260, on_plan, 14, ORDU_HARIC), olcek=(0.7, 1.8)); dg("kaya3", kume(160, on_plan, 16, ORDU_HARIC), olcek=(0.6, 2.0))
dg("kaya1", kume(40, on_plan, 20, ORDU_HARIC), olcek=(0.5, 1.4)); dg("kutuk", kume(30, on_plan, 15, ORDU_HARIC))
sonuc["dekor"] = sorted(K)

# ---------------------------------------------------------------- 5. TOZ (atlıların ardında; yerde, ince)
tm = bpy.data.materials.new("toz"); tm.use_nodes = True; tn = tm.node_tree; tn.nodes.remove(tn.nodes["Principled BSDF"])
tv = tn.nodes.new("ShaderNodeVolumePrincipled"); tv.inputs["Color"].default_value = (0.62, 0.50, 0.36, 1)
nz = tn.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; nz.inputs["Detail"].default_value = 9; nz.inputs["Distortion"].default_value = 0.7
gr = tn.nodes.new("ShaderNodeTexGradient"); gr.gradient_type = "SPHERICAL"; tc = tn.nodes.new("ShaderNodeTexCoord")
tn.links.new(tc.outputs["Object"], gr.inputs["Vector"]); tn.links.new(tc.outputs["Object"], nz.inputs["Vector"])
mr = tn.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 0.42; mr.inputs[2].default_value = 0.72; tn.links.new(nz.outputs["Fac"], mr.inputs[0])
c1 = tn.nodes.new("ShaderNodeMath"); c1.operation = "MULTIPLY"; tn.links.new(mr.outputs[0], c1.inputs[0]); tn.links.new(gr.outputs["Fac"], c1.inputs[1])
c2 = tn.nodes.new("ShaderNodeMath"); c2.operation = "MULTIPLY"; c2.inputs[1].default_value = 0.012
tn.links.new(c1.outputs[0], c2.inputs[0]); tn.links.new(c2.outputs[0], tv.inputs["Density"]); tn.links.new(tv.outputs[0], tn.nodes["Material Output"].inputs["Volume"])
for o in [o for o in sc.objects if o.name.startswith("blok") and o.animation_data]:
    if o.modifiers and "biz_atli" in o.modifiers[0].node_group.name:
        for _ in range(2):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1); t = bpy.context.active_object
            t.scale = (_r.uniform(30, 45), _r.uniform(18, 28), _r.uniform(9, 15)); t.data.materials.append(tm); t.visible_shadow = False
            t.parent = o; t.location = (_r.uniform(-10, 10), _r.uniform(-18, -8) if "sel" in o.modifiers[0].node_group.name else _r.uniform(8, 18), 3)
sc.cycles.volume_step_rate = 2.0; sc.cycles.volume_max_steps = 96

# ---------------------------------------------------------------- 6. KAMERA YÖNETMENİ: aynı savaş, farklı ölçekler (kesintisiz zaman çizelgesi)
CEKIMLER = {   # ad: (başlangıç karesi, kare sayısı, lens, f-stop, [(kare_ofset, kamera xyz(yere göre), hedef xyz)])
    "A": (1, 120, 30, 11, [(0, (-110, -430, 42), (0, 120, 0)), (120, (-60, -330, 20), (0, 220, 0))]),                     # geniş vinç: ova, kale, iki ordu
    "B": (150, 120, 40, 2.8, [(0, (-203, 262, 1.5), (-184, 272, 1.6)), (120, (-203, 255, 1.7), (-180, 266, 1.6))]),  # orta: yürüyen saf, uzun odak, sancaklar
    "C": (300, 120, 35, 4.0, "SUVARI"),           # süvari: atlı okçularla birlikte koşan kamera
    "D": (450, 120, 24, 9, [(0, (0, -40, 95), (0, 200, 0)), (120, (0, 60, 140), (0, 120, 0))]),                              # yukarıdan: çevirme manevrası
}
CEKIM_AD = CEKIM
bas_, sayi_, lens_, fst_, yol_ = CEKIMLER[CEKIM_AD]
bpy.ops.object.camera_add(); kam = bpy.context.active_object; sc.camera = kam
kam.data.lens = lens_; kam.data.clip_end = 60000; kam.data.dof.use_dof = True; kam.data.dof.aperture_fstop = fst_
hedef = bpy.data.objects.new("hedef", None); sc.collection.objects.link(hedef); kam.data.dof.focus_object = hedef
iz = kam.constraints.new("TRACK_TO"); iz.target = hedef; iz.track_axis = "TRACK_NEGATIVE_Z"; iz.up_axis = "UP_Y"
if yol_ == "SUVARI":   # kamera Selçuklu sağ kanat bloğuna bağlı: atlarla birlikte dörtnala, yanından alçak
    SEL_TAKIP.animation_data_clear() if False else None
    for of in (0, 40, 80, 120):
        f = bas_ + of; sc.frame_set(f); M = SEL_TAKIP.matrix_world
        kam.location = M @ mathutils.Vector((-26, 6 + of * 0.05, 2.4)); kam.keyframe_insert("location", frame=f)
        hp = M @ mathutils.Vector((0, 10, 1.6)); hedef.location = hp; hedef.keyframe_insert("location", frame=f)
    sc.frame_set(1)
else:
    for of, (kx, ky, ku), (hx, hy, hu) in yol_:
        kam.location = _n(kx, ky, ku); kam.keyframe_insert("location", frame=bas_ + of)
        hedef.location = _n(hx, hy, hu); hedef.keyframe_insert("location", frame=bas_ + of)
for o_ in (kam, hedef):
    for fc in o_.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = "BEZIER"; kp.easing = "EASE_IN_OUT"
# el kamerası titreşimi (orta ve süvari planlarında, çok hafif)
if CEKIM_AD in ("B", "C"):
    for ax in range(3):
        fc = kam.animation_data.action.fcurves.find("location", index=ax)
        m = fc.modifiers.new("NOISE"); m.scale = 18; m.strength = 0.06 if CEKIM_AD == "B" else 0.18; m.phase = ax * 7
KARE_BAS, KARE = bas_, sayi_
sinema.atmosfer(sc, "altin_saat", merkez=tuple(kam.location), boyut=(3000, 3000, 260))
sinema.renk_duzeni(sc, "altin_saat", mist_bas=80, mist_derinlik=4500)
_m, _rr = {"A": ((-200, -300), 1400), "B": ((-150, 250), 260), "C": ((150, -150), 380), "D": ((0, 100), 700)}[CEKIM_AD]
sonuc["serpinti_tur"] = cevre.serpistir(sc, arazi, BIYOM, _m, _rr, yogunluk_carpani=1.4, tohum=7, dislama=BLOKLAR)
sonuc["varliklar"] = varlik.KAYIT; sonuc["kunye_modeller"] = birlik_kut.KUNYE

# ---------------------------------------------------------------- 7. RENDER
sc.frame_start, sc.frame_end = KARE_BAS, KARE_BAS + KARE - 1; sc.render.fps = FPS
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, OLCEK
sc.render.engine = "CYCLES"; cy_ = sc.cycles
cy_.samples = ORNEK; cy_.use_adaptive_sampling = True; cy_.adaptive_threshold = 0.03; cy_.use_denoising = True
cy_.max_bounces = 5; cy_.diffuse_bounces = 2; cy_.glossy_bounces = 2; cy_.transparent_max_bounces = 4
sc.render.use_persistent_data = True; sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.3
sc.view_settings.exposure = float(os.environ.get("POZLAMA", "0.0"))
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
sonuc.setdefault("aygit", "CPU"); sonuc["hazirlik_sn"] = round(time.time() - T0, 1)
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 93
DER = bool(os.environ.get("DERINLIK"))           # 1 → yapay zekâ kontrolü için derinlik videosu (+ ilk kare normal render)
if DER:
    sc.render.filepath = os.path.join(CIKTI, f"{CEKIM}_ilk.jpg"); sc.frame_set(KARE_BAS)
    bpy.ops.render.render(write_still=True)        # başlangıç karesi: tam kalite (yapay zekâya ilk kare)
    sinema.derinlik_cikisi(sc, yakin=5.0, uzak=float(os.environ.get("DERINLIK_UZAK", "2500")))
sureler = []
for i in ([t - 1 for t in TEK] if TEK else range(KARE)):
    f = KARE_BAS + i; sc.frame_set(f); t = time.time()
    sc.render.filepath = os.path.join(CIKTI, f"{'D_' if DER else ''}{CEKIM}_{i + 1:04d}.jpg"); bpy.ops.render.render(write_still=True)
    sureler.append(round(time.time() - t, 2))
    if i % 24 == 0: print(f"kare {i + 1}/{KARE}: {sureler[-1]} sn", flush=True)
sonuc["ort_kare_sn"] = round(sum(sureler) / max(1, len(sureler)), 2); sonuc["toplam_sn"] = round(time.time() - T0, 1)
json.dump(sonuc, open(os.path.join(CIKTI, f"sonuc_{CEKIM}.json"), "w"), ensure_ascii=False, indent=1)
print("SONUC", json.dumps({k: v for k, v in sonuc.items() if k not in ("varliklar", "kunye_modeller")}, ensure_ascii=False))
