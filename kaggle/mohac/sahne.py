"""Mohaç 1526 — 3 çekimlik sinematik sahne (Blender 4.2, Cycles). Modeller yapay zekâ seçicisinden (varlik-secim/secici/mohac).
(eski başlık) Malazgirt 1071 — 5 sn sinematik kalite testi (Blender 4.2, Cycles).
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
LAT0, LON0 = 45.955, 18.695        # Mohaç ovası (Tuna batısı, temsili savaş alanı merkezi)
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

# ---------------------------------------------------------------- 2. GÖKYÜZÜ + GÜNEŞ (29 Ağustos 1526, ikindi; savaş öğleden sonra başladı)
sonuc.update(cevre.gokyuzu(sc, BIYOM, 16, 250))
w = sc.world
# ---------------------------------------------------------------- 3. MODELLER: yapay zekâ seçicisinin kararı
SECIM_URL = "https://raw.githubusercontent.com/camkertenberkay53-cyber/mini-dunya/varlik-secim/secici/mohac/secim.json"
try:
    SECIM = json.loads(urllib.request.urlopen(SECIM_URL, timeout=60).read())["secim"]
except Exception:
    SECIM = json.load(open(os.environ["SECIM_JSON"]))["secim"] if os.environ.get("SECIM_JSON") else {}
YEDEK = {"macar_sovalye": ["faca2ad557f64809b598c3a646a8804f"], "at": ["29a679df4a014b55a9476b520b430895"],
         "cadir": ["acb06bbe35f44700800638b2ff657c24"], "sancak": ["b807b00647a7417da3e8654c85f78d87"],
         "araba": ["c06d6248b9d64173b376926ee212fd6f"], "avrupa_piyade": ["5c29ca5803ad475eaaae12714e8f1dab"],
         "yeniceri": ["5bfda9b6193c434db40b4435b822b8c3"], "osmanli_atli": ["8530cf6caf234e61a71f85dec5d3a467"]}
def rol(ad, i=0):
    l = SECIM.get(ad) or YEDEK.get(ad) or []
    return l[min(i, len(l) - 1)] if l else None
YON = {"top": "+X", "macar_sovalye": "+X", "yeniceri": "-Y", "avrupa_piyade": "-Y", "araba": "+Y"}   # modellerin ileri ekseni (görsel kontrolle)
YON.update(json.loads(os.environ.get("YON_JSON", "{}")))
# Yönetmen düzeltmesi: kütüphanede yeniçeri modeli yok (seçici Roma askeri buldu) → doğulu (sarıklı, kaftanlı) savaşçı;
# Osmanlı atlısı için seçicinin bulduğu oyuncak figür elendi → koşu döngülü at + sarıklı binici kullanılır.
SECIM.update({"yeniceri": ["5bfda9b6193c434db40b4435b822b8c3"], "avrupa_piyade": ["2343cc4a52be4f1eaa64c995886f8273"],
              "cadir": ["acb06bbe35f44700800638b2ff657c24", "6003a17f60a04a4caa6f619edbe5e91a"],
              "at": ["29a679df4a014b55a9476b520b430895", "725065392aad4b04b7a172f8cd965497"]})
G = birlik_kut.gercek_sablon
sonuc["secim"] = {k: v[:3] for k, v in SECIM.items()}

BLOKLAR = []
def blok(sablon, cx, cy, sira, kolon, ara=1.5, yon=0.0, hareket=(0, 0), dagin=0.2, bosluk=0.05, hiz=0.0):
    """Örnekleme bloğu: her nokta araziye oturur, hafif dağınık; hareket varsa doğrusal ilerler."""
    BLOKLAR.append((cx + hareket[0] / 2, cy + hareket[1] / 2, max(sira, kolon) * ara * 0.6 + abs(hareket[1]) / 2 + 6))
    me = bpy.data.meshes.new("blok"); bm = bmesh.new(); rnd = random.Random(int(cx * 13 + cy * 7))
    for i in range(sira):
        for j in range(kolon):
            if rnd.random() < bosluk: continue
            x = (j - kolon / 2) * ara + rnd.gauss(0, ara * dagin); y = (i - sira / 2) * ara + rnd.gauss(0, ara * dagin)
            bm.verts.new((x, y, zemin_z(cx + x, cy + y) - zemin_z(cx, cy)))
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("blok", me); sc.collection.objects.link(o); o.location = (cx, cy, zemin_z(cx, cy))
    birlik_kut.gn_ornekle(o, sablon, hiz=hiz, yon=yon, sapma=0.1)
    if hareket != (0, 0):
        o.keyframe_insert("location", frame=1)
        o.location = (cx + hareket[0], cy + hareket[1], zemin_z(cx + hareket[0], cy + hareket[1])); o.keyframe_insert("location", frame=KARE)
        for fc in o.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    return len(me.vertices)
_r = random.Random(29)
def _n(x, y, ust=0.0): return (x, y, zemin_z(x, y) + ust)
def kume(n, merkezler, yaricap):
    out = []
    for _ in range(n):
        cx_, cy_ = _r.choice(merkezler); a_ = _r.uniform(0, 6.283); r_ = abs(_r.gauss(0, yaricap))
        out.append(_n(cx_ + r_ * math.cos(a_), cy_ + r_ * math.sin(a_)))
    return out

# --- Macar ordusu (kuzey, güneye hücum eder): ağır süvari (dörtnala koşu döngüsü + zırhlı binici), arkada piyade
_sov_b = birlik_kut.binici("sov_binici", (0.62, 0.62, 0.66), "mizrak")
for mt in _sov_b.data.materials:
    if "zirh" in mt.name or "giysi" in mt.name:
        b_ = mt.node_tree.nodes["Principled BSDF"]; b_.inputs["Metallic"].default_value = 0.85; b_.inputs["Roughness"].default_value = 0.35
SOV = G("sovalye_kos", "8451f03cb1564436bfaa3964dd619a86", 2.3, "+X", ek=_sov_b, poz=8, ek_z=1.45, cesit=(0.2, 0.7))
bpy.data.objects.remove(_sov_b, do_unlink=True)
SOV_DUR = G("sovalye_dur", rol("macar_sovalye"), 2.9, YON.get("macar_sovalye", "+Y"))
PIY = G("macar_piyade", rol("avrupa_piyade"), 1.8, YON.get("avrupa_piyade", "+Y"), cesit=(0.5, 0.9))
adet = 0
for k in range(-3, 4):    # hücum: 7 süvari bloğu 6 sn'de ~70 m ilerler
    adet += blok(SOV, k * 165, 330, 7, 28, ara=3.0, yon=math.pi, hareket=(0, -70), dagin=0.35, hiz=0.55)
adet += blok(SOV_DUR, -40, 470, 3, 10, ara=4.0, yon=math.pi)          # kraliyet muhafızı (müze zırhı taraması)
for k in range(-4, 5):
    adet += blok(PIY, k * 120, 520, 12, 40, ara=1.4, yon=math.pi)
SANCAK = G("sancak", rol("sancak"), 5.5, YON.get("sancak", "+Y"))
birlik_kut.dagit("macar_sancak", SANCAK, [_n(k * 120 + s * 18, 505) for k in range(-4, 5) for s in (-1, 1)], sapma=0.1)

# --- Osmanlı ordusu (güney): top hattı (zincirli arabalar), arkasında yeniçeri, kanatlarda sipahi, en arkada ordugâh
TOP = G("top", rol("top"), 1.7, YON.get("top", "+Y"))
TOPLAR = [(x + _r.uniform(-1.5, 1.5), -150 + _r.uniform(-2, 2)) for x in range(-520, 521, 14)]
birlik_kut.dagit("osm_top", TOP, [_n(x, y) for x, y in TOPLAR], sapma=0.06, olcek=(0.95, 1.05))
ARABA = G("araba", rol("araba"), 2.0, YON.get("araba", "+Y"))
birlik_kut.dagit("osm_araba", ARABA, [_n(x + 7, -132) for x, _ in TOPLAR[:-1:2]], sapma=0.2)   # zincirli araba siperi (topların önünde)
YEN = G("yeniceri", rol("yeniceri"), 1.8, YON.get("yeniceri", "+Y"), cesit=(0.55, 0.95))
for k in range(-4, 5):
    adet += blok(YEN, k * 120, -205, 14, 60, ara=1.3, yon=0.0, dagin=0.22)
_sip_b = birlik_kut.binici("sip_binici", (0.55, 0.08, 0.06), "yay")
SIP = G("sipahi_kos", "8451f03cb1564436bfaa3964dd619a86", 2.3, "+X", ek=_sip_b, poz=8, ek_z=1.45, cesit=(0.25, 0.8))
bpy.data.objects.remove(_sip_b, do_unlink=True)
for s in (-1, 1):    # süvari manevrası: sipahiler kanatlardan kuzeye kıvrılarak çevirme hareketi yapar
    for j in range(3):
        adet += blok(SIP, s * (700 + j * 110), -260 - j * 40, 8, 22, ara=3.0, yon=-s * 0.5, hareket=(-s * 30, 60), dagin=0.4, hiz=0.55)
sonuc["asker"] = adet
CAD = G("cadir", rol("cadir"), 4.5, YON.get("cadir", "+Y"), cesit=(0.6, 1.0))
CAD2 = G("cadir2", rol("cadir", 1), 4.0, YON.get("cadir", "+Y"), cesit=(0.6, 1.0))
oba = [(x, y) for x in range(-560, 561, 55) for y in (-520, -580, -640, -700, -760)]
birlik_kut.dagit("osm_cadir", CAD, kume(1100, oba, 13), sapma=0.4, olcek=(0.85, 1.3))
birlik_kut.dagit("osm_cadir2", CAD2, kume(500, oba, 16), sapma=0.4)
birlik_kut.dagit("osm_sancak", SANCAK, [_n(x, -228) for x in range(-480, 481, 60)] + kume(40, oba, 6), sapma=0.1)
AT = G("at", rol("at"), 2.3, YON.get("at", "+Y"), cesit=(0.35, 1.0))
birlik_kut.dagit("osm_at", AT, kume(400, [(x, -790) for x in range(-600, 601, 100)], 18))
AGAC = [G(f"agac{i}", rol("agac", i), _r.uniform(11, 17), YON.get("agac", "+Y"), cesit=(0.6, 1.0)) for i in range(3)]
for i, ag in enumerate(AGAC):   # Tuna kıyısı bataklık kenarı: doğuda kavak/söğüt şeritleri
    birlik_kut.dagit(f"agac_{i}", ag, kume(160, [(900 + j * 60, y) for j in range(3) for y in range(-900, 901, 150)], 40), olcek=(0.7, 1.3))
BLOKLAR.extend([(x, -640, 150) for x in range(-480, 481, 160)])

# ---------------------------------------------------------------- 3b. TOP ATIŞI: namlu alevi + büyüyen barut dumanı (sırayla, gerçek zaman)
dm = bpy.data.materials.new("barut_dumani"); dm.use_nodes = True; dn = dm.node_tree
dn.nodes.remove(dn.nodes["Principled BSDF"])
dv = dn.nodes.new("ShaderNodeVolumePrincipled"); dv.inputs["Color"].default_value = (0.78, 0.77, 0.75, 1)
dz_ = dn.nodes.new("ShaderNodeTexNoise"); dz_.inputs["Scale"].default_value = 2.2; dz_.inputs["Detail"].default_value = 8; dz_.inputs["Distortion"].default_value = 0.8
dg_ = dn.nodes.new("ShaderNodeTexGradient"); dg_.gradient_type = "SPHERICAL"
dt = dn.nodes.new("ShaderNodeTexCoord"); dn.links.new(dt.outputs["Object"], dg_.inputs["Vector"]); dn.links.new(dt.outputs["Object"], dz_.inputs["Vector"])
dmr = dn.nodes.new("ShaderNodeMapRange"); dmr.inputs[1].default_value = 0.38; dmr.inputs[2].default_value = 0.7
dn.links.new(dz_.outputs["Fac"], dmr.inputs[0])
dc = dn.nodes.new("ShaderNodeMath"); dc.operation = "MULTIPLY"; dn.links.new(dmr.outputs[0], dc.inputs[0]); dn.links.new(dg_.outputs["Fac"], dc.inputs[1])
dd = dn.nodes.new("ShaderNodeMath"); dd.operation = "MULTIPLY"; dd.inputs[1].default_value = 0.22
dn.links.new(dc.outputs[0], dd.inputs[0]); dn.links.new(dd.outputs[0], dv.inputs["Density"])
dn.links.new(dv.outputs[0], dn.nodes["Material Output"].inputs["Volume"])
am = bpy.data.materials.new("namlu_alevi"); am.use_nodes = True; ab = am.node_tree.nodes["Principled BSDF"]
ab.inputs["Emission Color"].default_value = (1.0, 0.55, 0.15, 1); ab.inputs["Emission Strength"].default_value = 60.0
ATIS = []
for i, (x, y) in enumerate(TOPLAR):
    f0 = int(_r.uniform(-60, KARE - 10))                 # bazıları çekimden önce ateşlenmiş: duman zaten var
    if -60 <= x <= 120:                                   # A çekiminin ön planındaki toplar: sırayla, ritmik atış
        f0 = 10 + int((x + 60) / 14) * 11
    z0 = zemin_z(x, y)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=(x, y + 3, z0 + 1.3))
    d = bpy.context.active_object; d.data.materials.append(dm); d.visible_shadow = False
    for f, s_, ileri_, dzz in ((f0, 0.5, 3, 1.3), (f0 + 4, 6, 9, 2.5), (f0 + 30, 11, 18, 6), (f0 + 120, 20, 36, 12)):
        d.scale = (s_, s_ * 0.8, s_ * 0.55); d.location = (x + (f - f0) * 0.05, y + ileri_, z0 + dzz)
        d.keyframe_insert("scale", frame=f); d.keyframe_insert("location", frame=f)
    if 1 <= f0 <= KARE:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.9, location=(x, y + 2.6, z0 + 1.2))
        al = bpy.context.active_object; al.data.materials.append(am); al.visible_shadow = False
        for f, s_ in ((f0 - 1, 0.0), (f0, 0.55), (f0 + 2, 0.2), (f0 + 3, 0.0)):
            al.scale = (s_, s_ * 1.6, s_); al.keyframe_insert("scale", frame=f)
        ATIS.append(f0)
sonuc["top_atis_kareleri"] = sorted(ATIS)
# süvari tozu (hücum eden blokların arkasında, ince)
tm = bpy.data.materials.new("toz"); tm.use_nodes = True; tn = tm.node_tree; tn.nodes.remove(tn.nodes["Principled BSDF"])
tv = tn.nodes.new("ShaderNodeVolumePrincipled"); tv.inputs["Color"].default_value = (0.45, 0.38, 0.28, 1)
tnz = tn.nodes.new("ShaderNodeTexNoise"); tnz.inputs["Scale"].default_value = 4; tnz.inputs["Detail"].default_value = 8
tg = tn.nodes.new("ShaderNodeTexGradient"); tg.gradient_type = "SPHERICAL"; tco = tn.nodes.new("ShaderNodeTexCoord")
tn.links.new(tco.outputs["Object"], tg.inputs["Vector"]); tn.links.new(tco.outputs["Object"], tnz.inputs["Vector"])
tmr = tn.nodes.new("ShaderNodeMapRange"); tmr.inputs[1].default_value = 0.42; tmr.inputs[2].default_value = 0.7; tn.links.new(tnz.outputs["Fac"], tmr.inputs[0])
tm2 = tn.nodes.new("ShaderNodeMath"); tm2.operation = "MULTIPLY"; tn.links.new(tmr.outputs[0], tm2.inputs[0]); tn.links.new(tg.outputs["Fac"], tm2.inputs[1])
tm3 = tn.nodes.new("ShaderNodeMath"); tm3.operation = "MULTIPLY"; tm3.inputs[1].default_value = 0.012
tn.links.new(tm2.outputs[0], tm3.inputs[0]); tn.links.new(tm3.outputs[0], tv.inputs["Density"]); tn.links.new(tv.outputs[0], tn.nodes["Material Output"].inputs["Volume"])
for k in range(-3, 4):
    for _ in range(2):
        x0 = k * 165 + _r.uniform(-40, 40); y0 = 360 + _r.uniform(0, 30)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=(x0, y0, zemin_z(x0, y0) + 6))
        tz = bpy.context.active_object; tz.scale = (_r.uniform(40, 70), _r.uniform(20, 35), _r.uniform(6, 12))
        tz.data.materials.append(tm); tz.visible_shadow = False; tz.keyframe_insert("location", frame=1)
        tz.location = (x0, y0 - 70, zemin_z(x0, y0 - 70) + 8); tz.keyframe_insert("location", frame=KARE)
sc.cycles.volume_step_rate = 3.0; sc.cycles.volume_max_steps = 96

SERP = {"A": ((0, -100), 600, 1.0), "B": ((-200, 250), 450, 1.0), "C": ((0, -300), 900, 0.7)}
_m, _r2, _k = SERP[CEKIM]
sonuc["serpinti_tur"] = cevre.serpistir(sc, arazi, BIYOM, _m, _r2, yogunluk_carpani=_k, tohum=5, dislama=BLOKLAR)
sonuc["varliklar"] = varlik.KAYIT
sonuc["kunye_modeller"] = birlik_kut.KUNYE

# ---------------------------------------------------------------- 4. KAMERA (yönetmen varyantı: KAM_VARYANT ile hafif değişir)
bpy.ops.object.camera_add(); kam = bpy.context.active_object; sc.camera = kam
kam.data.clip_end = 150000; kam.data.sensor_width = 36
hedef = bpy.data.objects.new("hedef", None); sc.collection.objects.link(hedef)
iz = kam.constraints.new("TRACK_TO"); iz.target = hedef; iz.track_axis = "TRACK_NEGATIVE_Z"; iz.up_axis = "UP_Y"
def zz(x, y, ust): return zemin_z(x, y) + ust
VAR = json.loads(os.environ.get("KAM_VARYANT", "{}"))   # {"lens":..,"dz":..,"dx":..}
if CEKIM == "A":     # top hattının hemen arkasından, alçak: toplar ateşlenir, dumanın ardından şövalye hücumu
    kam.data.lens = 24   # top hattı boyunca çapraz: ön planda ateşlenen toplar, dumanın arasından kuzeyde şövalye hücumu
    yollar = [((-75, -163, None, 1.3), (60, -132, None, 0.6)), ((-62, -166, None, 1.6), (90, -112, None, 1.2))]
elif CEKIM == "B":   # hücum eden şövalye bloğunun yanından, alçak takip
    kam.data.lens = 45
    yollar = [((-262, 318, None, 1.8), (-165, 330, None, 2.2)), ((-262, 236, None, 2.2), (-165, 262, None, 2.2))]   # bloğu izler
else:                # C: Osmanlı ordugâhının üstünden ovaya: çadırlar, top dumanı, karşıda hücum
    kam.data.lens = 32
    yollar = [((120, -760, None, 32), (0, -380, None, 0)), ((60, -430, None, 45), (0, 150, None, 0))]
kam.data.lens = VAR.get("lens", kam.data.lens)
for f, ((kx, ky, _, ku), (hx, hy, _, hu)) in zip((1, KARE), yollar):
    kx += VAR.get("dx", 0); ku += VAR.get("dz", 0)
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
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"; sc.view_settings.exposure = float(os.environ.get("POZLAMA", "0.0"))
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
