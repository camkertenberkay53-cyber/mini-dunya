"""Ortak birlik katmanı (Blender): uzak/orta plan kalabalıkları için insan oranlı asker ve atlı modelleri.
Kutu yerine yuvarlatılmış gövde parçaları (bacak, gövde, kol, baş, miğfer, kalkan, silah); renk/ölçek çeşitliliği
örnek başına (Object Info › Random). Dönem/ordu seçenekleri: 'orta_cag_piyade', 'orta_cag_atli', 'okcu'."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


def malzeme(ad, renk, puruz=0.7, metal=0.0, cesit=0.25):
    m = bpy.data.materials.get(ad)
    if m:
        return m
    m = bpy.data.materials.new(ad); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = puruz; b.inputs["Metallic"].default_value = metal
    oi = t.nodes.new("ShaderNodeObjectInfo"); hsv = t.nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Color"].default_value = (*renk, 1)
    mr = t.nodes.new("ShaderNodeMapRange"); mr.inputs[3].default_value = 1 - cesit; mr.inputs[4].default_value = 1 + cesit
    t.links.new(oi.outputs["Random"], mr.inputs[0]); t.links.new(mr.outputs[0], hsv.inputs["Value"])
    mh = t.nodes.new("ShaderNodeMapRange"); mh.inputs[3].default_value = 0.48; mh.inputs[4].default_value = 0.52
    t.links.new(oi.outputs["Random"], mh.inputs[0]); t.links.new(mh.outputs[0], hsv.inputs["Hue"])
    # kumaş/deri hissi: ince gürültü ile pürüz ve ton dalgası
    nz = t.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 40
    mx = t.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 0.25
    t.links.new(hsv.outputs["Color"], mx.inputs[6]); t.links.new(nz.outputs["Color"], mx.inputs[7])
    t.links.new(mx.outputs[2], b.inputs["Base Color"])
    return m


class _Insa:
    def __init__(self):
        self.bm = bmesh.new(); self.mat = []

    def _mi(self, m):
        if m not in self.mat:
            self.mat.append(m)
        return self.mat.index(m)

    def kure(self, m, merkez, olcek, seg=10, halka=7):
        r = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=halka, radius=1.0)
        M = Matrix.Translation(Vector(merkez)) @ Matrix.Diagonal((*olcek, 1.0))
        bmesh.ops.transform(self.bm, matrix=M, verts=r["verts"])
        for f in {f for v in r["verts"] for f in v.link_faces}:
            f.material_index = self._mi(m); f.smooth = True

    def silindir(self, m, a, b, r1, r2=None, seg=8):
        a, b = Vector(a), Vector(b); d = b - a; uz = d.length
        r = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2 if r2 is not None else r1, depth=uz)
        rot = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation((a + b) / 2) @ rot, verts=r["verts"])
        for f in {f for v in r["verts"] for f in v.link_faces}:
            f.material_index = self._mi(m); f.smooth = True

    def kutu(self, m, merkez, boyut):
        r = bmesh.ops.create_cube(self.bm, size=1)
        bmesh.ops.transform(self.bm, matrix=Matrix.Translation(Vector(merkez)) @ Matrix.Diagonal((*boyut, 1)), verts=r["verts"])
        for f in {f for v in r["verts"] for f in v.link_faces}:
            f.material_index = self._mi(m)

    def nesne(self, ad):
        me = bpy.data.meshes.new(ad); self.bm.to_mesh(me); self.bm.free()
        for m in self.mat:
            me.materials.append(m)
        o = bpy.data.objects.new(ad, me); bpy.context.scene.collection.objects.link(o)
        return o


def insan(I, renkler, x=0.0, z0=0.0, kalkan=True, silah="mizrak", miğfer=True, pelerin=False):
    """~1,75 m insan; +Y ileri. renkler: {'giysi','zirh','ten','kalkan','metal','ahsap'} malzemeleri."""
    g, zr, t = renkler["giysi"], renkler["zirh"], renkler["ten"]
    for s in (-1, 1):   # bacaklar (hafif adım duruşu)
        I.silindir(g, (x + s * 0.11, 0.03 * s, z0 + 0.05), (x + s * 0.10, 0.0, z0 + 0.88), 0.075, 0.095)
        I.kure(renkler["ahsap"], (x + s * 0.11, 0.06 + 0.03 * s, z0 + 0.05), (0.07, 0.13, 0.05))   # çizme
    I.kure(g, (x, 0, z0 + 0.98), (0.19, 0.13, 0.14))                       # kalça/etek
    I.silindir(zr, (x, 0, z0 + 0.95), (x, 0, z0 + 1.42), 0.17, 0.2)        # gövde (zırh/yelek)
    for s in (-1, 1):   # kollar
        I.silindir(g, (x + s * 0.22, 0, z0 + 1.40), (x + s * 0.26, 0.05, z0 + 1.08), 0.055, 0.05)
        I.silindir(g, (x + s * 0.26, 0.05, z0 + 1.08), (x + s * 0.22, 0.20, z0 + 1.0), 0.048, 0.042)
    I.silindir(t, (x, 0, z0 + 1.42), (x, 0, z0 + 1.50), 0.05)              # boyun
    I.kure(t, (x, 0.01, z0 + 1.60), (0.095, 0.105, 0.12))                   # baş
    if miğfer:
        I.kure(renkler["metal"], (x, 0.0, z0 + 1.66), (0.105, 0.115, 0.09))
        I.silindir(renkler["metal"], (x, 0.0, z0 + 1.74), (x, 0.0, z0 + 1.80), 0.012, 0.004, seg=5)
    if pelerin:
        I.kutu(g, (x, -0.16, z0 + 1.0), (0.42, 0.03, 0.85))
    if kalkan:
        I.kure(renkler["kalkan"], (x - 0.30, 0.17, z0 + 1.12), (0.04, 0.27, 0.36), seg=12, halka=8)
    if silah == "mizrak":
        I.silindir(renkler["ahsap"], (x + 0.23, 0.22, z0 + 0.2), (x + 0.23, 0.30, z0 + 3.4), 0.018, seg=5)
        I.silindir(renkler["metal"], (x + 0.23, 0.30, z0 + 3.4), (x + 0.23, 0.31, z0 + 3.62), 0.03, 0.0, seg=5)
    elif silah == "yay":
        I.silindir(renkler["ahsap"], (x + 0.26, 0.28, z0 + 0.75), (x + 0.26, 0.30, z0 + 1.75), 0.015, seg=5)


def at(I, renkler, z0=0.0):
    """~1,6 m omuz yüksekliğinde at; +Y ileri."""
    a = renkler["at"]
    I.kure(a, (0, 0.0, z0 + 1.32), (0.33, 0.95, 0.40))                       # gövde
    I.kure(a, (0, 0.55, z0 + 1.38), (0.30, 0.45, 0.42))                      # göğüs
    I.silindir(a, (0, 0.80, z0 + 1.50), (0, 1.25, z0 + 1.95), 0.13, 0.09)   # boyun
    I.kure(a, (0, 1.35, z0 + 2.02), (0.12, 0.32, 0.13))                      # baş
    for sx in (-0.17, 0.17):
        for sy, faz in ((0.62, 0.08), (-0.62, -0.06)):
            I.silindir(a, (sx, sy, z0 + 1.15), (sx, sy + faz, z0 + 0.55), 0.075, 0.05)
            I.silindir(a, (sx, sy + faz, z0 + 0.55), (sx, sy + faz * 0.5, z0 + 0.05), 0.045, 0.04)
    I.silindir(renkler["kuyruk"], (0, -0.92, z0 + 1.45), (0, -1.15, z0 + 0.75), 0.05, 0.08, seg=6)
    I.kutu(renkler["giysi"], (0, 0.05, z0 + 1.62), (0.7, 0.8, 0.06))         # eyer örtüsü


def asker_modeli(ad, ordu_renk, tur="piyade", kalkan_renk=(0.5, 0.4, 0.2), zirh_renk=None):
    """Tek örnek (şablon) nesne; birlik bloğu bunu örnekler."""
    R = {"giysi": malzeme(ad + "_giysi", ordu_renk, 0.9),
         "zirh": malzeme(ad + "_zirh", zirh_renk or tuple(c * 0.6 for c in ordu_renk), 0.55, 0.3, 0.15),
         "ten": malzeme("ten", (0.55, 0.38, 0.28), 0.6, cesit=0.18),
         "kalkan": malzeme(ad + "_kalkan", kalkan_renk, 0.6, 0.1),
         "metal": malzeme("metal", (0.55, 0.55, 0.57), 0.35, 0.9, 0.1),
         "ahsap": malzeme("ahsap", (0.25, 0.16, 0.08), 0.8, cesit=0.2),
         "at": malzeme("at", (0.24, 0.15, 0.09), 0.7, cesit=0.4),
         "kuyruk": malzeme("kuyruk", (0.08, 0.06, 0.05), 0.9, cesit=0.3)}
    I = _Insa()
    if tur == "atli":
        at(I, R)
        insan(I, R, z0=0.72, kalkan=False, silah="mizrak", miğfer=True)
    elif tur == "okcu":
        insan(I, R, kalkan=False, silah="yay", miğfer=False)
    else:
        insan(I, R)
    o = I.nesne(ad)
    o.location = (0, 0, -5000)
    return o


# ---------------------------------------------------------------- gerçek modeller (kütüphaneden seçilen glTF/GLB)
import os as _os, math as _math, urllib.request as _ur

SECIM_URL = "https://raw.githubusercontent.com/camkertenberkay53-cyber/mini-dunya/varlik-secim/secim/{uid}/model.glb"
_YER = {"+X": Matrix.Rotation(_math.pi / 2, 4, "Z"), "-X": Matrix.Rotation(-_math.pi / 2, 4, "Z"),
        "+Y": Matrix.Identity(4), "-Y": Matrix.Rotation(_math.pi, 4, "Z")}   # modelin ileri yönünü +Y'ye çevirir
KUNYE = []


def glb_yol(uid):
    d = _os.environ.get("SECIM_DIZIN", "/tmp/secim/secim")
    p = f"{d}/{uid}/model.glb"
    if not _os.path.exists(p):
        _os.makedirs(_os.path.dirname(p), exist_ok=True)
        with _ur.urlopen(SECIM_URL.format(uid=uid), timeout=300) as r, open(p, "wb") as f:
            f.write(r.read())
    return p


def _ice_al(uid):
    once = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb_yol(uid))
    yeni = [o for o in bpy.data.objects if o not in once]
    agler = []
    for o in yeni:
        if o.type == "MESH" and not any(k in o.name.lower() for k in ("ground", "disc", "floor", "zemin", "pedestal")):
            agler.append(o)
    KUNYE.append(uid)
    return yeni, agler


def _birlestir(parcalar, ad):
    """[(mesh_data, dünya_matrisi)] → tek bmesh ağı (malzemeler korunur)."""
    me = bpy.data.meshes.new(ad); bm = bmesh.new(); mats = []
    for m, M in parcalar:
        tmp = bmesh.new(); tmp.from_mesh(m); bmesh.ops.transform(tmp, matrix=M, verts=tmp.verts)
        es = {}
        for i, mt in enumerate(m.materials):
            if mt not in mats: mats.append(mt)
            es[i] = mats.index(mt)
        for f in tmp.faces: f.material_index = es.get(f.material_index, 0)
        t2 = bpy.data.meshes.new("_t"); tmp.to_mesh(t2); tmp.free(); bm.from_mesh(t2); bpy.data.meshes.remove(t2)
    bm.to_mesh(me); bm.free()
    for mt in mats: me.materials.append(mt)
    return me


def _olcekle(me, boy, ileri):
    """İleri yönü +Y'ye çevir, yüksekliği 'boy' metreye ölçekle, tabanı z=0 ve merkez xy=0."""
    me.transform(_YER[ileri])
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    s = boy / max(1e-6, max(zs) - min(zs))
    me.transform(Matrix.Diagonal((s, s, s, 1)) @ Matrix.Translation((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs))))
    return s


def _gizli_kol(ad):
    kol = bpy.data.collections.new(ad); bpy.context.scene.collection.children.link(kol)
    bpy.context.view_layer.layer_collection.children[kol.name].exclude = True
    return kol


def renk_cesitle(mt, deger=(0.35, 0.85), doyma=1.25):
    """Doku rengini örnek başına rastgele koyulaştırır (aynı at/asker kopyası seçilmesin)."""
    if not mt or not mt.node_tree or mt.get("_cesit"): return
    nt = mt.node_tree; b = nt.nodes.get("Principled BSDF")
    if not b or not b.inputs["Base Color"].is_linked: return
    kay = b.inputs["Base Color"].links[0].from_socket
    oi = nt.nodes.new("ShaderNodeObjectInfo"); mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs[3].default_value, mr.inputs[4].default_value = deger
    hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = doyma
    nt.links.new(oi.outputs["Random"], mr.inputs[0]); nt.links.new(mr.outputs[0], hsv.inputs["Value"])
    nt.links.new(kay, hsv.inputs["Color"]); nt.links.new(hsv.outputs["Color"], b.inputs["Base Color"])
    mt["_cesit"] = 1


def gercek_sablon(ad, uid, boy, ileri="+Y", ek=None, poz=1, ek_z=None, cesit=None):
    """Kütüphane modelinden örnekleme şablonu (koleksiyon). Animasyonlu modelde 'poz' kare yakalanır
    (şekil anahtarı/iskelet hareketi pişirilir) → koşu döngüsü. ek: üstüne eklenecek nesne (ör. binici), ek_z: binici yüksekliği."""
    yeni, agler = _ice_al(uid)
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()
    aralik = None
    for a in bpy.data.actions:
        if any(a.name.endswith(o.name) or o.name in a.name for o in agler) or len(bpy.data.actions) == 1:
            aralik = a.frame_range
    kol = _gizli_kol(ad + "_kol")
    poz = poz if aralik else 1
    for i in range(poz):
        if aralik:
            sc.frame_set(int(round(aralik[0] + (aralik[1] - aralik[0]) * i / poz)))
        dg = bpy.context.evaluated_depsgraph_get()
        parcalar = []
        for o in agler:
            e = o.evaluated_get(dg); m = bpy.data.meshes.new_from_object(e)
            parcalar.append((m, o.matrix_world.copy()))
        me = _birlestir(parcalar, f"{ad}_{i:02d}")
        for m, _ in parcalar: bpy.data.meshes.remove(m)
        s = _olcekle(me, boy, ileri)
        if cesit:
            for mt in me.materials: renk_cesitle(mt, cesit)
        if ek is not None:
            bm = bmesh.new(); bm.from_mesh(me); tmp = ek.data.copy()
            tmp.transform(Matrix.Translation((0, 0.05, (ek_z if ek_z is not None else 0.0))))
            n0 = len(me.materials)
            for mt in tmp.materials: me.materials.append(mt)
            b2 = bmesh.new(); b2.from_mesh(tmp)
            for f in b2.faces: f.material_index += n0
            t3 = bpy.data.meshes.new("_t"); b2.to_mesh(t3); b2.free(); bm.from_mesh(t3); bm.to_mesh(me); bm.free()
            bpy.data.meshes.remove(t3); bpy.data.meshes.remove(tmp)
        o = bpy.data.objects.new(f"{ad}_{i:02d}", me); kol.objects.link(o)
    sc.frame_set(1)
    for o in yeni:
        if o.name in bpy.data.objects: bpy.data.objects.remove(o, do_unlink=True)
    kol["poz"] = poz
    return kol


def binici(ad, ordu_renk, silah="mizrak"):
    """Yalnız binici (eyerde oturan insan, +Y ileri), z=0 eyer seviyesi."""
    R = {"giysi": malzeme(ad + "_giysi", ordu_renk, 0.9), "zirh": malzeme(ad + "_zirh", tuple(c * 0.6 for c in ordu_renk), 0.55, 0.3, 0.15),
         "ten": malzeme("ten", (0.55, 0.38, 0.28), 0.6, cesit=0.18), "kalkan": malzeme(ad + "_kalkan", (0.45, 0.35, 0.2), 0.6, 0.1),
         "metal": malzeme("metal", (0.55, 0.55, 0.57), 0.35, 0.9, 0.1), "ahsap": malzeme("ahsap", (0.25, 0.16, 0.08), 0.8, cesit=0.2)}
    I = _Insa(); insan(I, R, z0=-0.85, kalkan=False, silah=silah, miğfer=True)
    for s in (-1, 1):   # bacaklar atın iki yanına açık
        I.silindir(R["giysi"], (s * 0.12, 0, 0.05), (s * 0.30, 0.15, -0.45), 0.08, 0.06)
    o = I.nesne(ad); o.location = (0, 0, -5000)
    return o


def gn_ornekle(blok, kol, hiz=0.5, yon=0.0, sapma=0.12, olcek=(0.93, 1.07)):
    """Blok ağının her noktasına koleksiyondaki pozlardan birini yerleştirir: poz = (kimlik + kare*hız) mod poz_sayısı
    → her asker/at farklı fazda koşar. yon: Z dönüşü (rad), sapma: rastgele yön sapması."""
    poz = int(kol.get("poz", 1))
    ng = bpy.data.node_groups.new("ornekle_" + kol.name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi = N.new("NodeGroupInput"); go = N.new("NodeGroupOutput")
    ci = N.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = kol
    ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True
    ip = N.new("GeometryNodeInstanceOnPoints"); ip.inputs["Pick Instance"].default_value = True
    kimlik = N.new("GeometryNodeInputID"); zaman = N.new("GeometryNodeInputSceneTime")
    c1 = N.new("ShaderNodeMath"); c1.operation = "MULTIPLY"; c1.inputs[1].default_value = hiz
    L.new(zaman.outputs["Frame"], c1.inputs[0])
    t1 = N.new("ShaderNodeMath"); t1.operation = "ADD"; L.new(kimlik.outputs["ID"], t1.inputs[0]); L.new(c1.outputs[0], t1.inputs[1])
    fl = N.new("ShaderNodeMath"); fl.operation = "FLOOR"; L.new(t1.outputs[0], fl.inputs[0])
    md = N.new("ShaderNodeMath"); md.operation = "FLOORED_MODULO"; md.inputs[1].default_value = poz; L.new(fl.outputs[0], md.inputs[0])
    rs = N.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"; rs.inputs["Min"].default_value = yon - sapma; rs.inputs["Max"].default_value = yon + sapma
    cv = N.new("ShaderNodeCombineXYZ"); L.new(rs.outputs[1], cv.inputs["Z"])
    ro = N.new("FunctionNodeRandomValue"); ro.data_type = "FLOAT"; ro.inputs["Min"].default_value = olcek[0]; ro.inputs["Max"].default_value = olcek[1]
    ro.inputs["Seed"].default_value = 3
    L.new(gi.outputs[0], ip.inputs["Points"]); L.new(ci.outputs[0], ip.inputs["Instance"])
    L.new(md.outputs[0], ip.inputs["Instance Index"]); L.new(cv.outputs[0], ip.inputs["Rotation"]); L.new(ro.outputs[1], ip.inputs["Scale"])
    L.new(ip.outputs[0], go.inputs[0])
    mod = blok.modifiers.new("ornekle", "NODES"); mod.node_group = ng
    return mod


def dagit(ad, kol, noktalar, sapma=3.1416, olcek=(0.9, 1.1)):
    """Statik şablonu (koleksiyon) verilen dünya noktalarına dağıtır (çadır, ateş, araba, sancak...)."""
    me = bpy.data.meshes.new(ad); bm = bmesh.new()
    for p in noktalar: bm.verts.new(p)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(ad, me); bpy.context.scene.collection.objects.link(o)
    m = gn_ornekle(o, kol, hiz=0.0, yon=0.0, sapma=sapma, olcek=olcek)
    return o
