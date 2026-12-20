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
