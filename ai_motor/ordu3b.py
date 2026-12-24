"""3B ORDU SAHNESİ (Blender/Cycles): binlerce ayrı canlandırılmış yaya ve atlı, gerçek gölge, toz, uzak dağ ve pus.
Her asker ayrı adım fazında, ayrı boyda, ayrı renk tonunda; konumlar kare kare hesaplanır (duran resim yok).
Kullanım: python ordu3b.py PLAN.json CIKTI_KLASORU [--kare 0,40] [--boy 1280x720] [--ornek 48] [--gpu]
At: Quaternius (CC0). Asker, silah, arazi: bu dosyada üretilir."""
import json, math, os, sys
import bpy, numpy as np
from mathutils import Matrix, Vector

BUR = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.dirname(BUR); FPS = 24
AT = os.path.join(KOK, "assets/3d_library/hayvanlar/at_quaternius.glb"); PH = os.path.join(KOK, "motor/varlik/cc0/polyhaven")
RENK = {"ten": (.33, .17, .10), "celik": (.42, .43, .45), "deri": (.10, .055, .03), "ahsap": (.17, .09, .045), "kece": (.52, .47, .39), "saman": (.42, .33, .20), "siyah": (.015, .013, .012)}
PUS = dict(renk=(.62, .60, .55), mesafe=2600.0)


# ---------- malzeme ----------
def pus_bagla(nt, golge):
    """Uzaklıkla ışık saçılması: uzak dağ ve birlikler havaya karışır (her malzemede aynı)."""
    N, L = nt.nodes, nt.links; cd = N.new("ShaderNodeCameraData"); b = N.new("ShaderNodeMath"); b.operation = "DIVIDE"; b.inputs[1].default_value = -PUS["mesafe"]
    e = N.new("ShaderNodeMath"); e.operation = "EXPONENT"; t = N.new("ShaderNodeMath"); t.operation = "SUBTRACT"; t.inputs[0].default_value = 1
    em = N.new("ShaderNodeEmission"); em.inputs[0].default_value = (*PUS["renk"], 1); em.inputs[1].default_value = PUS.get("guc", 1.0); m = N.new("ShaderNodeMixShader"); o = N.new("ShaderNodeOutputMaterial")
    L.new(cd.outputs["View Distance"], b.inputs[0]); L.new(b.outputs[0], e.inputs[0]); L.new(e.outputs[0], t.inputs[1]); L.new(t.outputs[0], m.inputs[0]); L.new(golge, m.inputs[1]); L.new(em.outputs[0], m.inputs[2]); L.new(m.outputs[0], o.inputs[0])


def malzeme(ad, renk, puruz=.85, metal=0.0, oynama=.35, kir=.45):
    m = bpy.data.materials.new(ad); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear()
    p = N.new("ShaderNodeBsdfPrincipled"); p.inputs["Roughness"].default_value = puruz; p.inputs["Metallic"].default_value = metal
    at = N.new("ShaderNodeAttribute"); at.attribute_type = "INSTANCER"; at.attribute_name = "ton"                     # asker başına ton farkı
    h = N.new("ShaderNodeHueSaturation"); h.inputs["Color"].default_value = (*renk, 1); mr = N.new("ShaderNodeMapRange"); mr.inputs[3].default_value = 1 - oynama; mr.inputs[4].default_value = 1 + oynama
    L.new(at.outputs["Fac"], mr.inputs[0]); L.new(mr.outputs[0], h.inputs["Value"])
    g = N.new("ShaderNodeNewGeometry"); tc = N.new("ShaderNodeTexCoord"); sx = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sx.inputs[0])       # ayaktan yukarı doğru azalan toz
    ns = N.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 7; L.new(tc.outputs["Object"], ns.inputs["Vector"])
    k = N.new("ShaderNodeMapRange"); k.inputs[1].default_value = 0; k.inputs[2].default_value = 1.9; k.inputs[3].default_value = kir * 1.5; k.inputs[4].default_value = kir * .25; L.new(sx.outputs[2], k.inputs[0])
    c = N.new("ShaderNodeMath"); c.operation = "MULTIPLY"; L.new(k.outputs[0], c.inputs[0]); L.new(ns.outputs[0], c.inputs[1])
    x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; x.inputs[7].default_value = (.30, .23, .145, 1); L.new(c.outputs[0], x.inputs[0]); L.new(h.outputs[0], x.inputs[6]); L.new(x.outputs[2], p.inputs["Base Color"])
    pus_bagla(nt, p.outputs[0]); return m


# ---------- asker (prosedürel) ----------
class Govde:
    def __init__(s): s.v, s.f, s.m = [], [], []; s.n = 0
    def ekle(s, v, f, mal): s.v.append(np.asarray(v, float)); s.f += [tuple(i + s.n for i in q) for q in f]; s.m += [mal] * len(f); s.n += len(v)
    def boru(s, noktalar, mal, dilim=8, ez=1.0):
        """noktalar: [(x,y,z,r)] — uçları kapalı, kesiti yumuşak değişen gövde/uzuv."""
        P = np.array(noktalar, float); n = len(P); V = []
        for i in range(n):
            t = P[min(i + 1, n - 1), :3] - P[max(i - 1, 0), :3]; t /= max(1e-6, np.linalg.norm(t)); a = np.array([1., 0, 0]) if abs(t[0]) < .9 else np.array([0, 1., 0]); u = a - t * (a @ t); u /= np.linalg.norm(u); w = np.cross(t, u)
            for k in range(dilim): q = 2 * math.pi * k / dilim; V.append(P[i, :3] + P[i, 3] * (u * math.cos(q) + w * math.sin(q) * ez))
        F = [(i * dilim + k, i * dilim + (k + 1) % dilim, (i + 1) * dilim + (k + 1) % dilim, (i + 1) * dilim + k) for i in range(n - 1) for k in range(dilim)]
        F += [tuple(range(dilim - 1, -1, -1)), tuple((n - 1) * dilim + k for k in range(dilim))]; s.ekle(V, F, mal)
    def kure(s, c, r, mal, z=1.0): s.boru([(c[0], c[1], c[2] + z * r * math.sin(a), max(.004, r * math.cos(a))) for a in np.linspace(-1.5, 1.5, 7)], mal, 9)
    def disk(s, c, yon, r, mal, bombe=.07):
        y = np.array(yon, float); y /= np.linalg.norm(y); c = np.array(c, float); s.boru([(*(c + y * bombe * (1 - (q / r) ** 2)), max(.004, q)) for q in (r, r * .97, r * .7, r * .35, .01)], mal, 14)
    def bas(s, c, bk, tip):
        x, y, z = c; s.boru([(x, y, z - .16, .055), (x, y, z - .07, .062)], "ten"); s.kure((x, y, z), .105, "ten", 1.18); s.boru([(x, y + .07, z - .03, .05), (x, y + .085, z - .12, .012)], "siyah", 7)
        if tip == "sarik":
            s.kure((x, y - .01, z + .075), .125, "kece", .62); s.boru([(x, y - .01, z + .10, .085), (x, y - .01, z + .20, .05), (x, y - .01, z + .23, .01)], "serit", 9)
        elif tip == "bork":                                   # yeniçeri/azap: arkaya dökülen beyaz keçe
            s.boru([(x, y, z + .03, .118), (x, y, z + .11, .112), (x, y - .02, z + .20, .095), (x, y - .07, z + .24, .08), (x, y - .15, z + .18, .07), (x, y - .18, z + .04, .06), (x, y - .18, z - .10, .05)], "kece", 9)
        else:                                               # sivri miğfer + zırh peçe
            s.boru([(x, y - .015, z - .13, .15), (x, y - .015, z + .0, .128)], "zincir", 10); s.boru([(x, y, z + .02, .13), (x, y, z + .09, .118), (x, y, z + .17, .07), (x, y, z + .24, .022), (x, y, z + .33, .008)], "celik", 10)
            s.boru([(x, y, z + .02, .137), (x, y, z + .05, .135)], bk, 10)
    def ag(s, ad, mal):
        me = bpy.data.meshes.new(ad); me.from_pydata(np.vstack(s.v).tolist(), [], s.f); S = sorted(set(s.m)); [me.materials.append(mal[k]) for k in S]; me.polygons.foreach_set("material_index", [S.index(k) for k in s.m]); me.polygons.foreach_set("use_smooth", [True] * len(s.f)); me.update(); return me


def kol(g, omuz, el, mal, bukum=(0, -.05, -.12)):
    o, e = np.array(omuz, float), np.array(el, float); d = (o + e) / 2 + np.array(bukum); g.boru([(*o, .075), (*((o + d) / 2), .066), (*d, .056), (*((d + e) / 2), .05), (*e, .043)], mal, 7); g.kure(e, .05, "ten")


def bayrak(g, el, boy, faz, hiz=.5):
    """Sancak: gönder + rüzgârda dalgalanan kumaş (düz renk; uydurma arma yok)."""
    x, y, z = el; g.boru([(x, y, z - .5, .02), (x, y, z + boy - 1, .017)], "ahsap", 6); ust = z + boy - 1.05; nx, nz = 11, 5; V, F = [], []
    for i in range(nx):
        u = i / (nx - 1)
        for k in range(nz): V.append((x + .16 * u ** .8 * math.sin(2 * math.pi * u * 1.4 - faz) + .10 * u, y - 1.35 * u, ust - .95 * k / (nz - 1) * (1 - .35 * u) - .12 * u - .05 * math.sin(faz + 5 * u)))
    F = [(i * nz + k, (i + 1) * nz + k, (i + 1) * nz + k + 1, i * nz + k + 1) for i in range(nx - 1) for k in range(nz - 1)]; g.ekle(V, F, "sancak")


def yatir(g, yan=False):
    """Yere düşmüş duruş (kan yok): gövde sırtüstü, at yan yatar."""
    for q in g.v:
        x, y, z = q[:, 0].copy(), q[:, 1].copy(), q[:, 2].copy()
        if yan: q[:, 0], q[:, 1], q[:, 2] = z - 1.0, y, np.clip(.42 - x * .75, .02, None)
        else: q[:, 0], q[:, 1], q[:, 2] = x * 1.1, z - .9, np.clip(.20 - y * .55, .02, None)
    return g


def saha(g, u):
    """Atın şaha kalkması: arka ayak çevresinde döner."""
    a = math.radians(34) * u
    for q in g.v: y, z = q[:, 1] + .9, q[:, 2].copy(); q[:, 1], q[:, 2] = y * math.cos(a) - z * math.sin(a) - .9, y * math.sin(a) + z * math.cos(a)
    return g


def yaya(faz, varyant, kumas, yuru=1.0, savas=None):
    """+y ileri bakar. Mızraklı, yuvarlak kalkanlı, kaftanlı yaya; faz: adım açısı."""
    g = Govde(); zp = .025 * abs(math.sin(faz)) * yuru; yal = .03 * math.sin(faz) * yuru
    for t, s_ in ((-1, 1), (1, -1)):
        a = .42 * yuru * math.sin(faz) * s_; diz = max(0, math.cos(faz) * s_) * .75 * yuru; k = np.array([t * .10, 0, .92 + zp]); d = k + .44 * np.array([0, math.sin(a + diz * .35), -math.cos(a + diz * .35)]); b = d + .44 * np.array([0, math.sin(a - diz * .75), -math.cos(a - diz * .75)])
        g.boru([(*k, .10), (*d, .068), (*(d * .6 + b * .4), .07), (*b, .045)], "salvar", 8); g.boru([(*(b + [0, -.05, .02]), .05), (*(b + [0, .06, -.02]), .05), (*(b + [0, .17, -.03]), .025)], "deri", 7)
    sal = .05 * math.sin(faz) * yuru
    g.boru([(0, sal, .52, .27), (0, sal * .5, .75, .215), (yal * .3, 0, 1.0 + zp, .165), (yal * .6, 0, 1.2 + zp, .185), (yal, .01, 1.40 + zp, .19), (yal, 0, 1.49 + zp, .12), (yal, 0, 1.54 + zp, .06)], kumas, 12, .74)
    g.boru([(0, 0, .985 + zp, .182), (0, 0, 1.05 + zp, .182)], "deri", 12, .76); z = zp
    ku = varyant % 3
    if savas is not None and ku < 2:                        # mızrak yatay, ileri saplar; kalkan önde
        s_ = .5 + .5 * math.sin(savas); el = (.26, .12 + .42 * s_, 1.18 + .16 * (varyant % 2)); kol(g, (.20 + yal, 0, 1.42 + z), el, kumas); g.boru([(el[0], el[1] - 1.1, el[2] - .12, .026), (el[0] - .05, el[1] + 1.9, el[2] + .22, .021)], "ahsap", 5); u = np.array([el[0] - .05, el[1] + 1.88, el[2] + .22]); g.boru([(*u, .014), (*(u + [0, .08, .01]), .04), (*(u + [0, .32, .04]), .004)], "celik", 5)
        el = (-.16, .40, 1.20 + z); kol(g, (-.20 + yal, 0, 1.42 + z), el, kumas); g.disk((-.14, .46, 1.18 + z), (-.1, 1, .1), .35, "kalkan")
    elif savas is not None:                                 # kılıç iner kalkar
        s_ = .5 + .5 * math.sin(savas); el = (.30, .20 + .30 * (1 - s_), 1.25 + .62 * s_); kol(g, (.20 + yal, 0, 1.42 + z), el, kumas, (.05, 0, 0)); g.boru([(*el, .016), (el[0], el[1] + .12 + .45 * (1 - s_), el[2] + .15 + .55 * s_, .028), (el[0], el[1] + .18 + .80 * (1 - s_), el[2] + .05 + .85 * s_, .006)], "celik", 5, .3)
        el = (-.18, .36, 1.20 + z); kol(g, (-.20 + yal, 0, 1.42 + z), el, kumas); g.disk((-.16, .42, 1.18 + z), (-.1, 1, .1), .33, "kalkan")
    elif ku < 2:                                            # mızrak dik, kalkan solda
        el = (.27, .16, 1.12 + z); kol(g, (.20 + yal, 0, 1.42 + z), el, kumas); e = .05 * math.sin(faz + 1) + (.08 if ku else 0); g.boru([(el[0] + e * .4, el[1] - e, .12, .031), (el[0] - e * .4, el[1] + e * 1.4, 3.1 + z, .026)], "ahsap", 5); u = np.array([el[0] - e * .4, el[1] + e * 1.4, 3.07 + z]); g.boru([(*u, .012), (*(u + [0, 0, .07]), .035), (*(u + [0, 0, .28]), .004)], "celik", 5)
        el = (-.27, .20, 1.16 + z); kol(g, (-.20 + yal, 0, 1.42 + z), el, kumas); g.disk((-.29, .25, 1.12 + z), (-.55, 1, .1), .33, "kalkan"); g.disk((-.31, .31, 1.12 + z), (-.55, 1, .1), .07, "celik", .05)
    else:                                                   # okçu: yay ve sadak
        el = (-.30, .30, 1.10 + z); kol(g, (-.20 + yal, 0, 1.42 + z), el, kumas); g.boru([(el[0], el[1] - .16 + .22 * (1 - q * q), el[2] + .62 * q, .014) for q in np.linspace(-1, 1, 9)], "ahsap", 5); kol(g, (.20 + yal, 0, 1.42 + z), (.26, -.06 - .2 * math.sin(faz) * yuru, 1.02 + z), kumas); g.boru([(.12, -.16, .85 + z, .06), (.18, -.22, 1.35 + z, .075)], "deri", 7)
    g.bas((yal, .02, 1.66 + z), "serit", ("bork", "migfer", "sarik")[(varyant // 3) % 3])
    if varyant >= 9: bayrak(g, (.27, .16, 1.12 + z), 3.9, faz)
    return g


def binici(faz, varyant, kumas, z0, y0, savas=None):
    """Atın sırtındaki süvari; z0/y0: eyer noktası (at fazına göre iner çıkar)."""
    g = Govde(); eg = .16 + .05 * math.sin(faz + .6); z = z0; ileri = lambda h: y0 + eg * h
    for t in (-1, 1):
        g.boru([(t * .13, y0 + .02, z + .05, .11), (t * .34, y0 + .26, z - .06, .09), (t * .36, y0 + .20, z - .34, .07), (t * .35, y0 + .10, z - .56, .05)], "salvar", 8); g.boru([(t * .35, y0 + .06, z - .58, .05), (t * .35, y0 + .28, z - .60, .03)], "deri", 7)
    g.boru([(0, y0 - .08, z - .20, .33), (0, y0 - .03, z + .02, .24), (0, ileri(.2), z + .22, .175), (0, ileri(.45), z + .45, .20), (0, ileri(.62), z + .62, .195), (0, ileri(.70), z + .70, .12), (0, ileri(.75), z + .75, .06)], kumas, 12, .78)
    if varyant % 2 == 0: g.boru([(0, ileri(.24), z + .24, .186), (0, ileri(.45), z + .45, .212), (0, ileri(.61), z + .61, .20)], "zincir", 12, .80)
    g.boru([(0, y0 - .30, z - .03, .20), (0, y0 - .05, z - .02, .24), (0, y0 + .24, z - .0, .20)], "eyer", 9, .55)
    om = z + .62; ku = varyant % 3
    kol(g, (-.20, ileri(.6), om), (-.12, y0 + .48, z + .30), kumas)
    if savas is not None:
        s_ = .5 + .5 * math.sin(savas); el = (.44, y0 + .20 + .25 * (1 - s_), z + .55 + .55 * s_); kol(g, (.20, ileri(.6), om), el, kumas, (.06, 0, 0)); g.boru([(*el, .017), (el[0] + .06, el[1] + .10 + .35 * (1 - s_), el[2] + .15 + .42 * s_, .03), (el[0] + .10, el[1] + .15 + .65 * (1 - s_), el[2] - .05 + .75 * s_, .007)], "celik", 5, .3)
    elif ku == 0:
        el = (.30, y0 + .34, z + .34); kol(g, (.20, ileri(.6), om), el, kumas); g.boru([(el[0] + .05, el[1] - 1.1, el[2] - .25, .018), (el[0] - .06, el[1] + 1.9, el[2] + .55, .015)], "ahsap", 5); u = np.array([el[0] - .06, el[1] + 1.9, el[2] + .55]); g.boru([(*u, .014), (*(u + [0, .08, .02]), .036), (*(u + [0, .3, .08]), .004)], "celik", 5)
    elif ku == 1:
        el = (.36, y0 + .10, z + .98 + .06 * math.sin(faz)); kol(g, (.20, ileri(.6), om), el, kumas, (.06, 0, 0)); g.boru([(*el, .014), (el[0] + .03, el[1] - .22, el[2] + .42, .024), (el[0] + .04, el[1] - .62, el[2] + .68, .008)], "celik", 5, .35)
    else:
        el = (.32, y0 + .30, z + .40); kol(g, (.20, ileri(.6), om), el, kumas); g.boru([(el[0], el[1] - .14 + .20 * (1 - q * q), el[2] + .55 * q, .014) for q in np.linspace(-1, 1, 9)], "ahsap", 5)
    g.disk((-.30, ileri(.42) - .02, z + .40), (-1, .25, .05), .27, "kalkan"); g.boru([(.16, y0 - .20, z - .10, .06), (.24, y0 - .30, z + .30, .075)], "deri", 7)
    g.bas((0, ileri(.88) + .02, z + .87), "serit", "migfer" if varyant % 3 != 2 or varyant >= 9 else "sarik")
    if varyant >= 9: bayrak(g, (.30, y0 + .20, z + .40), 3.4, faz, 1.0)
    return g


def tek_parca(h, vox=.05, tur=7):
    """Ayrı parçalardan kesintisiz, organik tek deri: voksel birleştirme + yumuşatma."""
    me = bpy.data.meshes.new("_g"); me.from_pydata(np.vstack(h.v).tolist(), [], h.f); o = bpy.data.objects.new("_g", me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = vox; q = o.modifiers.new("s", "SMOOTH"); q.factor = .5; q.iterations = tur
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); e = ev.to_mesh(); V = np.empty(len(e.vertices) * 3); e.vertices.foreach_get("co", V); F = [tuple(p.vertices) for p in e.polygons]; ev.to_mesh_clear(); bpy.data.objects.remove(o, do_unlink=True); bpy.data.meshes.remove(me); return V.reshape(-1, 3), F


def fil(faz, varyant, kumas, savas=None):
    """Timur'un savaş fili (Asya fili oranları): tek parça gövde, alın kubbesi, sarkık karın, dökümlü örtü, kule ve iki okçu, sürücü."""
    g = Govde(); zb = .05 * math.sin(2 * faz); sv = math.sin(savas) if savas is not None else 0; et = Govde(); S, C = math.sin, math.cos
    def kat(h): g.f += [tuple(i + g.n for i in f) for f in h.f]; g.v += h.v; g.m += h.m; g.n += h.n
    def halka(h, R, dilim=20, mal="fil"):                    # R: (y, z, yarı en, yarı boy)
        n = len(R); V = [(rx * C(2 * math.pi * k / dilim), y, z + rz * S(2 * math.pi * k / dilim)) for y, z, rx, rz in R for k in range(dilim)]; h.ekle(V, [(a * dilim + k, a * dilim + (k + 1) % dilim, (a + 1) * dilim + (k + 1) % dilim, (a + 1) * dilim + k) for a in range(n - 1) for k in range(dilim)] + [tuple(range(dilim - 1, -1, -1)), tuple((n - 1) * dilim + k for k in range(dilim))], mal)
    GOV = [(-1.80, 1.95, .26, .40), (-1.55, 1.97, .60, .72), (-1.15, 1.98, .80, .90), (-.6, 1.95, .93, .97), (0, 1.94, .97, 1.0), (.55, 1.98, .90, .96), (1.0, 2.08, .74, .86), (1.4, 2.28, .54, .66), (1.75, 2.46, .44, .52)]
    halka(et, [(y, z + zb, a, b) for y, z, a, b in GOV])
    AYAK = []
    for t, on, f in ((-1, 1, 0), (1, 1, math.pi), (-1, 0, math.pi * .5), (1, 0, math.pi * 1.5)):
        a = .34 * S(faz + f); k = max(0, C(faz + f)) * .34; y = .98 if on else -1.18; x = t * .52; kl = np.array([x * .92, y, 2.0 + zb]); L1, L2 = .88, .82
        d = kl + [0, L1 * S(a + (k * .5 if on else k * .7)), -L1 * C(a + (k * .5 if on else k * .7))]; b = d + [0, L2 * S(a - k * 1.3), -L2 * C(a - k * 1.3)]; b[2] = max(.20, b[2]); r = (.47, .36, .27, .25, .225, .27) if on else (.56, .43, .30, .255, .215, .265); o_ = d * .5 + b * .5
        et.boru([(*(kl + [0, 0, .25]), r[0] * .8), (*kl, r[0]), (*(kl * .5 + d * .5), r[1]), (*d, r[2]), (*o_, r[3]), (*(b + [0, 0, .06]), r[4]), (b[0], b[1] + .03, b[2] - .10, r[5]), (b[0], b[1] + .03, b[2] - .19, r[5] * .97)], "fil", 14); AYAK.append(b)
    bk = .08 * S(faz) + .32 * sv; yn = .10 * S(faz + .8); bb = lambda x, y, z: (x + yn * (y - 1.6) * .5, y - .10 * bk * (z - 2.4), z + zb + bk * (y - 1.55) * .62)
    for x, y, z, r in ((-.21, 1.98, 2.96, .37), (.21, 1.98, 2.96, .37), (0, 1.95, 2.72, .52), (0, 2.22, 2.62, .43), (-.30, 2.18, 2.40, .29), (.30, 2.18, 2.40, .29), (0, 2.42, 2.42, .34), (0, 2.12, 2.10, .22)): et.kure(bb(x, y, z), r, "fil")
    kal = .95 * max(0, sv) if savas is not None else 0; H = []   # hortum: aşağı sarkar, saldırıda öne savrulur ve kalkar
    for q in np.linspace(0, 1, 13): x0, y0, z0 = bb(0, 2.50, 2.42); H.append((x0 + (.16 * S(faz + q * 2.2) + .22 * sv * S(faz * .5 + varyant)) * q ** 1.4, y0 + .30 * S(q * 1.7) + kal * 1.1 * q - .22 * q ** 4, z0 - 1.95 * q + kal * 2.3 * q ** 1.6 + .10 * q ** 5, .285 * (1 - q) ** .75 + .085))
    et.boru(H, "fil", 14); V, F = tek_parca(et)
    # hortum boğumları ve boyun/omuz kırışıkları
    M = np.array(H); d2 = ((V[:, None, 1:] - M[None, :, 1:3]) ** 2).sum(-1); e = d2.argmin(1); yk = (np.sqrt(d2.min(1)) < M[e, 3] * 1.25) & (e > 1); V[yk] -= (V[yk] - M[e[yk], :3]) * (.035 * (.5 + .5 * np.sin(V[yk, 2] * 62 + V[yk, 1] * 30)))[:, None]
    g.ekle(V, F, "fil")
    for t in (-1, 1):                                       # kulak: Asya fili, yelpaze gibi, kenarı kıvrık, sallanır
        c = .30 + .28 * S(faz * 1.0 + .4 * t) + .25 * abs(sv); G_ = [(0, 0, 0), (.0, .05, .32), (.20, -.02, .43), (.50, -.10, .36), (.70, -.22, .08), (.66, -.30, -.28), (.46, -.32, -.62), (.24, -.22, -.72), (.06, -.05, -.42)]; K = []
        for u, y, z in G_[1:]: K.append((t * (.46 + u * S(c + .25)), 1.93 - u * C(c + .25) * .85 + y * .3, 2.68 + z))
        mrk = np.array((t * .43, 1.95, 2.62)); K = np.array(K); ic = [mrk * (1 - w) + K * w + np.array([t * .05 * S(w * 3.1), 0, 0]) for w in (.35, .7, 1.0)]; V2 = [mrk] + [p for r_ in ic for p in r_]; V2 = [np.array(bb(*p)) for p in V2]; n = len(K); Fo = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)] + [(1 + r_ * n + k, 1 + (r_ + 1) * n + k, 1 + (r_ + 1) * n + (k + 1) % n, 1 + r_ * n + (k + 1) % n) for r_ in range(2) for k in range(n)]
        g.ekle(V2, Fo, "fil"); g.ekle(np.array(V2) + [t * -.03, .02, 0], [f[::-1] for f in Fo], "fil")
        g.boru([(*bb(t * .27, 2.44, 2.20), .095), (*bb(t * .33, 2.75, 1.98), .088), (*bb(t * .36, 3.08, 1.90), .07), (*bb(t * .34, 3.40, 1.98), .045), (*bb(t * .30, 3.62, 2.12), .012)], "dis", 10); g.boru([(*bb(t * .31, 2.86, 1.95), .100), (*bb(t * .32, 2.93, 1.93), .098)], "serit", 10)
        g.kure(bb(t * .43, 2.33, 2.60), .038, "siyah")
    for b in AYAK:
        for u in (-.5, 0, .5): g.kure((b[0] + .25 * S(u * 1.3), b[1] + .03 + .25 * C(u * 1.3), b[2] - .15), .05, "dis", .8)
    ky = .18 * S(faz + 1); g.boru([(0, -1.80, 2.25 + zb, .07), (ky * .3, -1.98, 1.9 + zb, .05), (ky * .8, -2.03, 1.4 + zb, .035), (ky, -2.0, 1.12 + zb, .03), (ky, -2.0, .95 + zb, .055), (ky, -2.0, .75 + zb, .01)], "fil", 7)
    # dökümlü örtü: sırttan iki yana iner, kıvrımlı, sırmalı kenar
    ny, na = 27, 25; Yk = np.linspace(-1.42, .98, ny); GA = np.array(GOV); V = []; Kn = []
    for a, y in enumerate(Yk):
        z0, rx, rz = (np.interp(y, GA[:, 0], GA[:, q]) for q in (1, 2, 3)); et_ = 1.12 + .10 * S(y * 5.2 + 1)
        for k in range(na):
            w = -1 + 2 * k / (na - 1); sr = max(0, abs(w) - .56) / .44; A_ = min(abs(w), .56) / .56 * math.pi * .5; kv = .045 * S(y * 13 + S(y * 4) + faz * .6) * sr; sg = 1 if w >= 0 else -1; V.append((sg * ((rx + .06) * S(A_) + kv + .05 * sr + .05 * sr * S(faz + y)), y, z0 + zb + (rz + .055) * C(A_) - et_ * .82 * sr))
    n0 = len(V); g.ekle(V, [(a * na + k, a * na + k + 1, (a + 1) * na + k + 1, (a + 1) * na + k) for a in range(ny - 1) for k in range(na - 1)], "ortu"); V = np.array(V)
    for k in (0, na - 1): g.boru([(*V[a * na + k], .035) for a in range(ny)], "serit", 6)
    for k in (3, na - 4): g.boru([(*(V[a * na + k] + [.012 * (1 if k > 9 else -1), 0, 0]), .016) for a in range(ny)], "serit", 5)
    for a in (0, ny - 1): g.boru([(*V[a * na + k], .032) for k in range(na)], "serit", 6)
    for a in range(1, ny, 2):                               # püsküller
        for k in (0, na - 1): p_ = V[a * na + k]; g.boru([(*p_, .022), (p_[0], p_[1], p_[2] - .08, .03), (p_[0], p_[1], p_[2] - .16, .012)], "serit", 5)
    U = [];                                                  # alın zırhı: kubbeyi izleyen işlemeli örtü + çelik plaka
    for q in np.linspace(0, 1, 7):
        for w in np.linspace(-1, 1, 9): U.append(bb(w * (.40 - .20 * q), 2.18 + .52 * S(.35 + q * 1.35) - .16 * w * w - .02, 3.38 - .92 * q - .16 * w * w))
    g.ekle(U, [(a * 9 + k, (a + 1) * 9 + k, (a + 1) * 9 + k + 1, a * 9 + k + 1) for a in range(6) for k in range(8)], "ortu"); U = np.array(U); g.boru([(*U[a * 9], .022) for a in range(7)] + [(*U[54 + k], .022) for k in range(9)] + [(*U[a * 9 + 8], .022) for a in range(6, -1, -1)], "serit", 5); g.disk(U[2 * 9 + 4] + [0, .02, 0], (0, 1, .45), .15, "celik", .05)
    z = 3.04 + zb                                            # kule
    g.boru([(0, -1.10, z - .02, .30), (0, .68, z - .02, .30)], "deri", 10, 2.4); KOS = ((-.72, -1.0), (.72, -1.0), (.72, .62), (-.72, .62)); z += .18
    for q in range(4):
        (x0, y0), (x1, y1) = KOS[q], KOS[(q + 1) % 4]
        for h, r_ in ((-.05, .055), (.30, .03), (.64, .045)): g.boru([(x0 * 1.05, y0 * 1.05, z + h, r_), (x1 * 1.05, y1 * 1.05, z + h, r_)], "ahsap", 6)
        for u in np.linspace(0, 1, 9)[:-1]: x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u; g.boru([(x * 1.05, y * 1.05, z - .06, .028), (x * 1.05, y * 1.05, z + (.78 if u == 0 else .66), .025)], "ahsap", 5)
        n = np.array([(y1 - y0), -(x1 - x0), 0.]); n /= np.linalg.norm(n); a_, b_ = np.array([x0, y0, 0]) * 1.03, np.array([x1, y1, 0]) * 1.03; g.ekle([a_ + [0, 0, z], b_ + [0, 0, z], b_ + [0, 0, z + .46], a_ + [0, 0, z + .46]], [(0, 1, 2, 3)], "deri")
        for u in (.28, .72): c_ = np.array([x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, z + .30]) * [1.07, 1.07, 1]; g.disk(c_ + n * .05, n, .25, "kalkan", .06); g.disk(c_ + n * .10, n, .06, "celik", .03)
    g.ekle([(-.72, -1.02, z), (.72, -1.02, z), (.72, .64, z), (-.72, .64, z)], [(0, 1, 2, 3)], "deri")
    for t in (-1, 1):                                       # kuleyi bağlayan kolanlar
        for y in (-.85, .45): rx = float(np.interp(y, GA[:, 0], GA[:, 2])); g.boru([(t * .74, y, z, .035), (t * (rx + .10), y, 2.45 + zb, .035), (t * (rx + .13), y, 1.95 + zb, .035)], "deri", 6)
    for k, (x, y) in enumerate(((-.32, .15), (.32, -.45))):
        h = Govde(); h.boru([(x, y, z, .24), (x, y, z + .55, .19), (x, y, z + 1.0, .20), (x, y, z + 1.18, .10)], kumas, 10, .8); e = (x - .2, y + .55, z + 1.02); kol(h, (x - .2, y, z + 1.02), e, kumas, (0, 0, 0)); kol(h, (x + .2, y, z + 1.02), (x + .05, y + .1 + .1 * S(faz * 2 + k), z + 1.05), kumas); h.boru([(e[0], e[1] - .16 + .2 * (1 - q * q), e[2] + .55 * q, .016) for q in np.linspace(-1, 1, 7)], "ahsap", 5); h.bas((x, y + .02, z + 1.33), "serit", "migfer"); kat(h)
    h = Govde(); h.boru([(0, 1.42, 3.02 + zb, .24), (0, 1.40, 3.45 + zb, .19), (0, 1.42, 3.68 + zb, .19), (0, 1.42, 3.82 + zb, .09)], kumas, 9, .8); h.bas((0, 1.45, 3.98 + zb), "serit", "sarik")
    for t in (-1, 1): h.boru([(t * .14, 1.45, 3.1 + zb, .11), (t * .44, 1.75, 2.95 + zb, .085), (t * .50, 1.72, 2.55 + zb, .06)], "salvar", 8); kol(h, (t * .19, 1.42, 3.72 + zb), (t * .22, 1.80, 3.45 + zb), kumas)
    h.boru([(.22, 1.70, 3.40 + zb, .018), (.24, 2.15, 3.62 + zb, .015)], "ahsap", 5); kat(h)
    if varyant >= 9: bayrak(g, (.6, -.9, z + .5), 3.2, faz)
    return g


def fil_derisi(m):
    """Kırışık, çatlak fil derisi: ince ağ kabartması, açık renkli lekeler, sırtta toz."""
    nt = m.node_tree; N, L = nt.nodes, nt.links; p = next(q for q in N if q.type == "BSDF_PRINCIPLED"); tc = N.new("ShaderNodeTexCoord"); y = None
    for olc, guc, tip in ((26, .30, "v"), (60, .22, "v"), (5.0, .45, "n"), (15, .30, "n")):
        d = N.new("ShaderNodeTexVoronoi" if tip == "v" else "ShaderNodeTexNoise"); d.inputs["Scale"].default_value = olc
        if tip == "v": d.feature = "DISTANCE_TO_EDGE"
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (.8, .8, 1.9); bz = N.new("ShaderNodeTexNoise"); bz.inputs["Scale"].default_value = 4; ek = N.new("ShaderNodeVectorMath"); ek.operation = "MULTIPLY_ADD"; ek.inputs[1].default_value = (.14, .14, .14); L.new(tc.outputs["Object"], bz.inputs["Vector"]); L.new(bz.outputs[1], ek.inputs[0]); L.new(tc.outputs["Object"], ek.inputs[2]); L.new(ek.outputs[0], mp.inputs[0]); L.new(mp.outputs[0], d.inputs["Vector"]); r = N.new("ShaderNodeMapRange"); r.inputs[2].default_value = .22 if tip == "v" else 1; L.new(d.outputs[0], r.inputs[0])
        b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = guc; b.inputs["Distance"].default_value = .012 if tip == "v" else .05; L.new(r.outputs[0], b.inputs["Height"])
        if y: L.new(y.outputs[0], b.inputs["Normal"])
        y = b
    L.new(y.outputs[0], p.inputs["Normal"]); return m


NS = 8                                                      # savaş duruşu karesi (+1 yere düşmüş duruş)


def koleksiyon(ad):
    c = bpy.data.collections.new(ad); return c


def proto_at(ad, mal, kumas, varyantlar, eylem="Gallop", nf=14, savas=False):
    """Dörtnala giden at + süvari: her varyant × her adım fazı için tek ağ."""
    once = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=AT); yeni = [o for o in bpy.data.objects if o not in once]
    arm = next(o for o in yeni if o.type == "ARMATURE"); at = next(o for o in yeni if o.type == "MESH" and o.name.startswith("Horse")); a = next(x for x in bpy.data.actions if x.name.split("|")[-1].split(".")[0] == eylem)
    arm.animation_data_create(); [setattr(t, "mute", True) for t in arm.animation_data.nla_tracks]; arm.animation_data.action = a
    if getattr(a, "slots", None): arm.animation_data.action_slot = a.slots[0]
    col = koleksiyon(ad); F0, F1 = a.frame_range; boy = None; sirt = None; hedef = [mal["at"] if s.name.startswith("Main") else mal["yele"] for s in at.data.materials]
    for k in range(nf):
        q = F0 + (F1 - F0) * k / nf; bpy.context.scene.frame_set(int(q), subframe=q - int(q)); ev = at.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = ev.to_mesh(); V = np.array([ev.matrix_world @ v.co for v in me.vertices]); Fc = [tuple(p.vertices) for p in me.polygons]; mi = [p.material_index for p in me.polygons]; ev.to_mesh_clear()
        if boy is None: boy = 2.35 / (V[:, 2].max() - V[:, 2].min()) if False else .43; bas_yon = 1 if V[V[:, 2] > np.percentile(V[:, 2], 95)][:, 1].mean() > V[:, 1].mean() else -1
        V = V * boy
        if bas_yon < 0: V[:, :2] *= -1
        orta = V[(np.abs(V[:, 0]) < .12) & (np.abs(V[:, 1] - V[:, 1].mean()) < .25)]; sz = orta[:, 2].max(); sirt = V[:, 1].mean() if sirt is None else sirt
        for v in varyantlar:
            g = binici(2 * math.pi * k / nf, v, f"{kumas}_{v}" if f"{kumas}_{v}" in mal else kumas, sz + .10, sirt - .12); n0 = g.n; g.ekle(V, Fc, "at"); g.m[-len(Fc):] = [(f"at_{v}" if f"at_{v}" in mal else "at") if hedef[i] is mal["at"] else "yele" for i in mi]
            o = bpy.data.objects.new(f"{ad}_{v}_{k:02d}", g.ag(f"{ad}_{v}_{k:02d}", mal)); col.objects.link(o)
        if k == 0: V0 = V.copy(); sz0 = sz
    if savas:
        for v in varyantlar:
            km = f"{kumas}_{v}" if f"{kumas}_{v}" in mal else kumas; am = f"at_{v}" if f"at_{v}" in mal else "at"
            for k in range(NS + 1):
                q = 2 * math.pi * k / NS; g = binici(q * .5, v, km, sz0 + .06, sirt - .12, q); g.ekle(V0, Fc, "at"); g.m[-len(Fc):] = [am if hedef[i] is mal["at"] else "yele" for i in mi]
                if k == NS: yatir(g, True)
                elif v % 3 == 1: saha(g, max(0, math.sin(q)))
                col.objects.link(bpy.data.objects.new(f"{ad}_{v}_{nf + k:02d}", g.ag(f"{ad}_{v}_{nf + k:02d}", mal)))
    for o in yeni: bpy.data.objects.remove(o, do_unlink=True)
    return col, len(varyantlar), nf


def proto_yaya(ad, mal, kumas, varyantlar, nf=16, savas=False, yap=None):
    yap = yap or yaya
    col = koleksiyon(ad)
    for v in varyantlar:
        for k in range(nf): col.objects.link(bpy.data.objects.new(f"{ad}_{v}_{k:02d}", yap(2 * math.pi * k / nf, v, f"{kumas}_{v}" if f"{kumas}_{v}" in mal else kumas).ag(f"{ad}_{v}_{k:02d}", mal)))
        for k in range(NS + 1 if savas else 0):
            q = 2 * math.pi * k / NS; g = yap(q if yap is fil else .6 + .3 * math.sin(q), v, f"{kumas}_{v}" if f"{kumas}_{v}" in mal else kumas, savas=q); g = yatir(g, yap is fil) if k == NS else g; col.objects.link(bpy.data.objects.new(f"{ad}_{v}_{nf + k:02d}", g.ag(f"{ad}_{v}_{nf + k:02d}", mal)))
    return col, len(varyantlar), nf


def cogalt(ad, col, n):
    """n nokta → her noktada koleksiyondan seçilen ağ (idx, yön, boy, ton öznitelikleri kare kare değişir)."""
    me = bpy.data.meshes.new(ad); me.vertices.add(n); o = bpy.data.objects.new(ad, me); bpy.context.scene.collection.objects.link(o)
    for a, t in (("idx", "INT"), ("yonu", "FLOAT"), ("boyu", "FLOAT"), ("ton", "FLOAT"), ("devir", "FLOAT"), ("yana", "FLOAT")): me.attributes.new(a, t, "POINT")
    ng = bpy.data.node_groups.new(ad, "GeometryNodeTree"); ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"); N, L = ng.nodes, ng.links
    i, u = N.new("NodeGroupInput"), N.new("NodeGroupOutput"); ci = N.new("GeometryNodeCollectionInfo"); ci.inputs[0].default_value = col; ci.inputs["Separate Children"].default_value = True; ci.inputs["Reset Children"].default_value = True; ip = N.new("GeometryNodeInstanceOnPoints"); ip.inputs["Pick Instance"].default_value = True
    def oz(a, t): q = N.new("GeometryNodeInputNamedAttribute"); q.data_type = t; q.inputs[0].default_value = a; return q.outputs[0]
    cx = N.new("ShaderNodeCombineXYZ"); L.new(oz("yonu", "FLOAT"), cx.inputs[2]); L.new(oz("devir", "FLOAT"), cx.inputs[0]); L.new(oz("yana", "FLOAT"), cx.inputs[1]); L.new(i.outputs[0], ip.inputs["Points"]); L.new(ci.outputs[0], ip.inputs["Instance"]); L.new(oz("idx", "INT"), ip.inputs["Instance Index"]); L.new(cx.outputs[0], ip.inputs["Rotation"]); L.new(oz("boyu", "FLOAT"), ip.inputs["Scale"]); L.new(ip.outputs[0], u.inputs[0])
    o.modifiers.new("gn", "NODES").node_group = ng; return o


# ---------- arazi ----------
def _gur(x, y, tohum, okt=5, sirt=False):
    r = np.random.default_rng(tohum); s = np.zeros_like(x); g = 1.0
    for k in range(okt):
        T = r.random((64, 64)); a, b = x * 2 ** k + r.random() * 60, y * 2 ** k + r.random() * 60; i, j = np.floor(a).astype(int), np.floor(b).astype(int); u, v = a - i, b - j; u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v); q = lambda p, w: T[p % 64, w % 64]
        n = (q(i, j) * (1 - u) + q(i + 1, j) * u) * (1 - v) + (q(i, j + 1) * (1 - u) + q(i + 1, j + 1) * u) * v; s += g * ((1 - np.abs(2 * n - 1)) if sirt else n); g *= .5
    return s / 1.94


DERE = dict(y=250.0); DAG = dict(boy=190.0)


def dere(x): return DERE["y"] + 34 * np.sin(np.asarray(x) / 74.0) + 13 * np.sin(np.asarray(x) / 29.0 + 1)


def yukseklik(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float); R = np.hypot(x, y); ova = 1.6 * (_gur(x / 90, y / 90, 3, 3) - .5) + .25 * (_gur(x / 14, y / 14, 5, 2) - .5)
    ova = ova - 1.5 * np.exp(-((y - dere(x)) / 7.0) ** 2)
    t = np.clip((R - 900) / 1500, 0, 1); t = t * t * (3 - 2 * t); return ova + t * (12 + DAG["boy"] * _gur(x / 900, y / 900, 11, 6, True) ** 2.4)


def arazi():
    r = np.concatenate([np.linspace(0, 160, 110), np.geomspace(161.5, 5200, 240)]); q = np.linspace(-math.pi, math.pi, 1400) + math.pi / 2; Rr, Q = np.meshgrid(r, q, indexing="ij"); X, Y = Rr * np.cos(Q), Rr * np.sin(Q) - 12; Z = yukseklik(X, Y)
    a, b = X.shape; I = np.arange(a * b).reshape(a, b); F = np.stack([I[:-1, :-1], I[1:, :-1], I[1:, 1:], I[:-1, 1:]], -1).reshape(-1, 4)
    me = bpy.data.meshes.new("arazi"); me.from_pydata(np.stack([X, Y, Z], -1).reshape(-1, 3).tolist(), [], F.tolist()); me.polygons.foreach_set("use_smooth", [True] * len(F)); o = bpy.data.objects.new("arazi", me); bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new("zemin"); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear(); g = N.new("ShaderNodeNewGeometry")
    def gur(o_, d=8, r_=.6):
        mp = N.new("ShaderNodeVectorMath"); mp.operation = "SCALE"; mp.inputs["Scale"].default_value = o_; L.new(g.outputs["Position"], mp.inputs[0]); n = N.new("ShaderNodeTexNoise"); n.inputs["Detail"].default_value = d; n.inputs["Roughness"].default_value = r_; L.new(mp.outputs[0], n.inputs["Vector"]); return n.outputs[0]
    def karis(f, a_, b_, lo=.4, hi=.6):
        k = N.new("ShaderNodeMapRange"); k.interpolation_type = "SMOOTHSTEP"; k.inputs[1].default_value, k.inputs[2].default_value = lo, hi; L.new(f, k.inputs[0]); x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; L.new(k.outputs[0], x.inputs[0])
        for s_, w in ((6, a_), (7, b_)):
            if isinstance(w, tuple): x.inputs[s_].default_value = (*w, 1)
            else: L.new(w, x.inputs[s_])
        return x.outputs[2]
    def doku(ad, metre, h=.5, sat=1.0, v=1.0):
        """Fotoğraf dokusu; iki ayrı ölçekte harmanlanır ki döşeme tekrarı görünmesin."""
        im = bpy.data.images.load(os.path.join(PH, ad), check_existing=True); q = []
        for k, a_ in ((1 / metre, 0.0), (1 / (metre * 4.3), .7)):
            mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (k, k, k); mp.inputs["Rotation"].default_value = (0, 0, a_); L.new(g.outputs["Position"], mp.inputs[0]); t = N.new("ShaderNodeTexImage"); t.image = im; L.new(mp.outputs[0], t.inputs[0]); q.append(t.outputs[0])
        c = karis(gur(.05, 4), q[0], q[1], .35, .65); hs = N.new("ShaderNodeHueSaturation"); hs.inputs["Hue"].default_value = h; hs.inputs["Saturation"].default_value = sat; hs.inputs["Value"].default_value = v; L.new(c, hs.inputs["Color"]); return hs.outputs[0]
    kuru = doku("sparse_grass/diff.jpg", 6, .485, .85, 2.6); yesil = doku("rocky_terrain_02/diff.jpg", 16, .455, .62, 1.55); top = doku("coast_sand_01/diff.jpg", 5, .5, 1.25, .95); saman = karis(gur(.6, 8, .7), kuru, (.33, .255, .12), .35, .8)
    yer = karis(gur(.016, 6), yesil, saman, .40, .56); yer = karis(gur(.045, 9, .65), yer, top, .54, .70)
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(g.outputs["True Normal"], sp.inputs[0]); kaya = doku("aerial_rocks_02/diff.jpg", 130, .47, .55, .95); yama = doku("rocky_terrain_02/diff.jpg", 210, .45, .60, 1.0); yer2 = karis(sp.outputs[2], kaya, yama, .74, .90)
    uz = N.new("ShaderNodeCameraData"); mz = N.new("ShaderNodeMapRange"); mz.inputs[1].default_value = 800; mz.inputs[2].default_value = 1500; L.new(uz.outputs["View Distance"], mz.inputs[0]); mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; L.new(mz.outputs[0], mx.inputs[0]); L.new(yer, mx.inputs[6]); L.new(yer2, mx.inputs[7]); yer = mx.outputs[2]
    p = N.new("ShaderNodeBsdfPrincipled"); p.inputs["Roughness"].default_value = .95; p.inputs["Specular IOR Level"].default_value = .15; L.new(yer, p.inputs["Base Color"]); bu = N.new("ShaderNodeBump"); bu.inputs["Strength"].default_value = .55; bu.inputs["Distance"].default_value = .12; L.new(gur(3.5, 10, .75), bu.inputs["Height"]); L.new(bu.outputs[0], p.inputs["Normal"]); pus_bagla(nt, p.outputs[0]); me.materials.append(m); su()


def su():
    """Çubuk çayı: arazideki yatağı izleyen, göğü yansıtan ince su."""
    x = np.linspace(-900, 900, 700); y = dere(x); z = yukseklik(x, y) + .55; V = np.concatenate([np.stack([x, y - 6.5, z], 1), np.stack([x, y + 6.5, z], 1)]); n = len(x); me = bpy.data.meshes.new("su"); me.from_pydata(V.tolist(), [], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]); o = bpy.data.objects.new("su", me); bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new("su"); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear(); p = N.new("ShaderNodeBsdfPrincipled"); p.inputs["Base Color"].default_value = (.035, .045, .035, 1); p.inputs["Roughness"].default_value = .06; b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = .25; t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = 260; L.new(t.outputs[0], b.inputs["Height"]); L.new(b.outputs[0], p.inputs["Normal"]); pus_bagla(nt, p.outputs[0]); me.materials.append(m)


def _pus_ekle(col):
    """Dışarıdan gelen modellerin (ağaç, kaya) malzemesine de aynı hava pusunu bağlar."""
    for o in col.objects:
        for sl in o.material_slots:
            m = sl.material
            if not m or m.get("puslu"): continue
            nt = m.node_tree; u = next((q for q in nt.nodes if q.type == "OUTPUT_MATERIAL"), None)
            if u and u.inputs[0].links: k = u.inputs[0].links[0].from_socket; nt.nodes.remove(u); pus_bagla(nt, k); m["puslu"] = 1


def indir_ph(ad):
    """Poly Haven modeli (CC0): depoda yoksa resmî adresinden indirir."""
    import urllib.request; h = os.path.join(os.environ.get("HDRI_KLASOR", "/content/hdri"), "model", ad); yol = os.path.join(h, ad + "_1k.gltf")
    if os.path.exists(yol): return yol
    al = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "mini-dunya"}), timeout=120).read(); q = json.loads(al("https://api.polyhaven.com/files/" + ad))["gltf"]["1k"]["gltf"]
    for f, v in q["include"].items(): os.makedirs(os.path.dirname(os.path.join(h, f)), exist_ok=True); open(os.path.join(h, f), "wb").write(al(v["url"]))
    open(yol, "wb").write(al(q["url"])); return yol


def varlik(ad, gltf, boy):
    y = os.path.join(PH, gltf); y = y if os.path.exists(y) else indir_ph(gltf.split("/")[0]); once = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=y); yeni = [o for o in bpy.data.objects if o not in once]; col = koleksiyon(ad)
    for o in yeni:
        if o.type != "MESH": continue
        w = o.matrix_world.copy(); me = o.data.copy(); me.transform(w); V = np.array([v.co for v in me.vertices]); k = boy / max(1e-3, V[:, 2].max() - V[:, 2].min()); me.transform(Matrix.Translation((-V[:, 0].mean(), -V[:, 1].mean(), -V[:, 2].min()))); me.transform(Matrix.Scale(k, 4)); col.objects.link(bpy.data.objects.new(ad + "_" + o.name, me))
    for o in yeni: bpy.data.objects.remove(o, do_unlink=True)
    _pus_ekle(col); return col


def agaclar():
    """Anadolu dere boyu: ince uzun kavak ve yuvarlak söğüt (silüet; yaprak dokusunu rötuş verir)."""
    col = koleksiyon("agac"); r = np.random.default_rng(5); mal = {"yaprak": malzeme("yaprak", (.075, .10, .032), .9, 0, .4, 0), "ahsap": malzeme("govde", (.13, .10, .075), .9, 0, .2, 0)}
    for k in range(8):
        g = Govde(); kv = k < 5; boy = r.uniform(9, 13) if kv else r.uniform(5, 7); g.boru([(0, 0, -.3, .24), (0, 0, boy * .5, .14), (0, 0, boy * .9, .04)], "ahsap", 6)
        for _ in range(420 if kv else 520):
            u = r.random(); a, q = r.uniform(0, 6.3), r.random() ** .4; w = (1.15 * math.sin(math.pi * min(1, u * 1.05 + .06)) ** .6 if kv else 3.0 * math.sin(math.pi * (.12 + .8 * u)) ** .7) * q; z = boy * (.14 + .86 * u) if kv else boy * (.28 + .72 * u); c = np.array([w * math.cos(a), w * math.sin(a), z]); e = r.normal(0, .30 if kv else .36, (4, 3)); g.ekle([c + e[0], c + e[1], c + e[2], c + e[3]], [(0, 1, 2), (0, 2, 3)], "yaprak")
        col.objects.link(bpy.data.objects.new(f"agac_{k}", g.ag(f"agac_{k}", mal)))
    return col


def doga(P):
    """Dere boyu kavaklar, bozkır çalıları ve taşlar; ordunun durduğu şerit boş bırakılır."""
    r = np.random.default_rng(21); ag = agaclar(); n = P.get("agac", 170); ob = r.uniform(-900, 900, 26); x = ob[r.integers(0, len(ob), n)] + r.normal(0, 13, n); y = dere(x) + np.where(r.random(n) < .4, 12, -11) + r.normal(0, 3, n); uz = r.random(n) < .3; y[uz] = r.uniform(DERE["y"] + 60, 1300, uz.sum()); o = cogalt("agaclar", ag, n); yaz(o, x, y, yukseklik(x, y) - .1, r.integers(0, 8, n), r.uniform(0, 6.3, n), r.uniform(.6, 1.25, n), r.random(n))
    n = P.get("cali", 700); x, y = r.uniform(-420, 420, n), r.uniform(6, 800, n); o = cogalt("calilar", ag, n); yaz(o, x, y, yukseklik(x, y) - .45, r.integers(5, 8, n), r.uniform(0, 6.3, n), r.uniform(.08, .24, n), r.random(n))
    ta = varlik("tas", "rock_moss_set_01/rock_moss_set_01_1k.gltf", .55); n = P.get("tas", 900); x, y = r.uniform(-300, 300, n), r.uniform(4, 500, n); o = cogalt("taslar", ta, n); yaz(o, x, y, yukseklik(x, y) - .08, r.integers(0, len(ta.objects), n), r.uniform(0, 6.3, n), r.lognormal(-.6, .6, n).clip(.15, 2.0), r.random(n))


def gok_oku(P):
    """Gerçek gökyüzü (Poly Haven HDRI, CC0): güneşin yeri resimden bulunur, pus rengi ufuktan alınır."""
    ad = P.get("gokyuzu")
    if not ad: return None
    y = os.path.join(os.environ.get("HDRI_KLASOR", "/content/hdri"), f"{ad}_4k.hdr")
    if not os.path.exists(y): import urllib.request; os.makedirs(os.path.dirname(y), exist_ok=True); q = urllib.request.Request(f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/{ad}_4k.hdr", headers={"User-Agent": "mini-dunya"}); open(y, "wb").write(urllib.request.urlopen(q, timeout=120).read())
    im = bpy.data.images.load(y); w, h = im.size; A = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(A); A = A.reshape(h, w, 4)[..., :3]; lum = A.mean(2); j, i = np.unravel_index(lum.argmax(), lum.shape); u, v = (i + .5) / w, (j + .5) / h; ah = math.atan2(math.sin((u - .5) * 2 * math.pi), -math.cos((u - .5) * 2 * math.pi)); yuk = (v - .5) * math.pi
    aw = math.pi / 2 - math.radians(P.get("gunes_yonu", 292)); rz = ah - aw; guc = P.get("gok_guc", .9) / max(1e-3, float(np.median(lum[int(h * .52):int(h * .8)])))
    kb = math.pi / 2 + rz; U = [((math.atan2(math.sin(kb + q), -math.cos(kb + q)) / (2 * math.pi)) + .5) % 1 for q in np.linspace(-.5, .5, 21)]; uf = np.stack([np.minimum(A[int(h * .505):int(h * .535), int(q * w) % w], 6).mean(0) for q in U]).mean(0) * guc; uf = uf / max(1e-3, uf.mean()); uf = 1 + (uf - 1) * .6; PUS["renk"] = tuple(float(c) * P.get("pus_isik", .42) for c in uf)
    print("GOK", ad, "güneş yük", round(math.degrees(yuk), 1), "pus", [round(c, 2) for c in PUS["renk"]], flush=True); return dict(im=im, rz=rz, yuk=math.radians(P["gunes_yukseklik"]) if P.get("gunes_yukseklik") else max(yuk, math.radians(9)), guc=guc)


def ot_oncesi(merkez, n=26000, yar=70):
    """Ön plandaki gerçek ot öbekleri (düz zemin hissini kırar)."""
    col = koleksiyon("ot"); r = np.random.default_rng(4); mal = {"ot": malzeme("ot", (.21, .165, .065), .9, 0, .45, 0)}
    for k in range(6):
        v, f = [], []
        for _ in range(16):
            x, y = r.normal(0, .12, 2); h, a, e = r.uniform(.14, .50), r.uniform(0, 6.3), r.uniform(.03, .16); dx, dy = .007 * math.cos(a), .007 * math.sin(a); i = len(v); v += [(x - dx, y - dy, 0), (x + dx, y + dy, 0), (x + e * math.sin(a), y + e * math.cos(a), h)]; f.append((i, i + 1, i + 2))
        g = Govde(); g.ekle(v, f, "ot"); col.objects.link(bpy.data.objects.new(f"ot_{k}", g.ag(f"ot_{k}", mal)))
    o = cogalt("otlar", col, n); u = np.sqrt(r.random(n)) * yar; q = r.uniform(.12, math.pi - .12, n); x, y = merkez[0] + u * np.cos(q), merkez[1] + u * np.sin(q); s = _gur(x / 6, y / 6, 8, 3); yaz(o, x, y, yukseklik(x, y), r.integers(0, 6, n), r.uniform(0, 6.3, n), np.where(s > .42, r.uniform(.6, 1.5, n), 0.01), r.random(n))


def yaz(o, x, y, z, idx, yon, boy, ton, devir=None, yana=None):
    me = o.data; me.vertices.foreach_set("co", np.stack([x, y, z], 1).astype(np.float32).ravel())
    for a, w in (("idx", np.asarray(idx, np.int32)), ("yonu", np.asarray(yon, np.float32)), ("boyu", np.asarray(boy, np.float32)), ("ton", np.asarray(ton, np.float32)), *((k, np.asarray(w, np.float32)) for k, w in (("devir", devir), ("yana", yana)) if w is not None)): me.attributes[a].data.foreach_set("value", w)
    me.update()


# ---------- toz ----------
def toz_proto():
    col = koleksiyon("toz"); me = bpy.data.meshes.new("toz_0"); me.from_pydata([(-1, 0, -1), (1, 0, -1), (1, 0, 1), (-1, 0, 1)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(); uv.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
    m = bpy.data.materials.new("toz"); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links; N.clear(); tc = N.new("ShaderNodeTexCoord"); at = N.new("ShaderNodeAttribute"); at.attribute_type = "INSTANCER"; at.attribute_name = "ton"
    mp = N.new("ShaderNodeVectorMath"); mp.operation = "SUBTRACT"; mp.inputs[1].default_value = (.5, .5, 0); L.new(tc.outputs["UV"], mp.inputs[0]); ln = N.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; L.new(mp.outputs[0], ln.inputs[0])
    n = N.new("ShaderNodeTexNoise"); n.noise_dimensions = "4D"; n.inputs["Scale"].default_value = 2.6; n.inputs["Detail"].default_value = 6; w = N.new("ShaderNodeMath"); w.operation = "MULTIPLY"; w.inputs[1].default_value = 97; L.new(at.outputs["Fac"], w.inputs[0]); L.new(w.outputs[0], n.inputs["W"]); L.new(tc.outputs["UV"], n.inputs["Vector"])
    a = N.new("ShaderNodeMapRange"); a.interpolation_type = "SMOOTHSTEP"; a.inputs[1].default_value = .5; a.inputs[2].default_value = .05; a.inputs[3].default_value = 0; a.inputs[4].default_value = 1; L.new(ln.outputs["Value"], a.inputs[0]); b = N.new("ShaderNodeMapRange"); b.interpolation_type = "SMOOTHSTEP"; b.inputs[1].default_value = .36; b.inputs[2].default_value = .68; L.new(n.outputs[0], b.inputs[0])
    c = N.new("ShaderNodeMath"); c.operation = "MULTIPLY"; L.new(a.outputs[0], c.inputs[0]); L.new(b.outputs[0], c.inputs[1]); k = N.new("ShaderNodeMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = .72; L.new(c.outputs[0], k.inputs[0]); fr = N.new("ShaderNodeAttribute"); fr.attribute_type = "INSTANCER"; fr.attribute_name = "soluk"; k2 = N.new("ShaderNodeMath"); k2.operation = "MULTIPLY"; L.new(k.outputs[0], k2.inputs[0]); L.new(fr.outputs["Fac"], k2.inputs[1])
    d = N.new("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = (.62, .50, .35, 1); t = N.new("ShaderNodeBsdfTranslucent"); t.inputs[0].default_value = (.62, .50, .35, 1); ad = N.new("ShaderNodeMixShader"); L.new(d.outputs[0], ad.inputs[1]); L.new(t.outputs[0], ad.inputs[2]); tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); L.new(k2.outputs[0], mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(ad.outputs[0], mx.inputs[2]); o = N.new("ShaderNodeOutputMaterial"); L.new(mx.outputs[0], o.inputs[0]); me.materials.append(m)
    col.objects.link(bpy.data.objects.new("toz_0", me)); return col


# ---------- ışık, kamera ----------
def isik(P, G=None):
    s = bpy.context.scene; w = bpy.data.worlds.new("gok"); s.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; N.clear(); yuk, az = G["yuk"] if G else math.radians(P.get("gunes_yukseklik", 17)), math.radians(P.get("gunes_yonu", 200))
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Generated"], sp.inputs[0]); r = N.new("ShaderNodeValToRGB"); L.new(sp.outputs[2], r.inputs[0]); e = r.color_ramp.elements; e[0].position = 0; e[0].color = (.66, .63, .56, 1); e[1].position = .55; e[1].color = (.12, .22, .40, 1); q = e.new(.10); q.color = (.50, .56, .60, 1)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.3, 1.3, 7); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 2.1; n.inputs["Detail"].default_value = 9; n.inputs["Roughness"].default_value = .58; L.new(tc.outputs["Generated"], mp.inputs[0]); L.new(mp.outputs[0], n.inputs["Vector"]); k = N.new("ShaderNodeMapRange"); k.interpolation_type = "SMOOTHSTEP"; k.inputs[1].default_value = .50; k.inputs[2].default_value = .72; k.inputs[4].default_value = .75; L.new(n.outputs[0], k.inputs[0])
    x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; x.inputs[7].default_value = (.86, .82, .75, 1); L.new(k.outputs[0], x.inputs[0]); L.new(r.outputs[0], x.inputs[6]); b = N.new("ShaderNodeBackground"); b.inputs[1].default_value = P.get("gok", .85); L.new(x.outputs[2], b.inputs[0]); o = N.new("ShaderNodeOutputWorld"); L.new(b.outputs[0], o.inputs[0])
    if G:
        mp2 = N.new("ShaderNodeMapping"); mp2.inputs["Rotation"].default_value = (0, 0, G["rz"]); L.new(tc.outputs["Generated"], mp2.inputs[0]); ev = N.new("ShaderNodeTexEnvironment"); ev.image = G["im"]; L.new(mp2.outputs[0], ev.inputs[0]); mn = N.new("ShaderNodeVectorMath"); mn.operation = "MINIMUM"; mn.inputs[1].default_value = (P.get("gok_tavan", 9),) * 3; L.new(ev.outputs[0], mn.inputs[0]); L.new(mn.outputs[0], b.inputs[0]); b.inputs[1].default_value = G["guc"]
    g = bpy.data.lights.new("gunes", "SUN"); g.energy = P.get("gunes", 5.0); g.angle = .0095; g.color = (1, .74, .48); go = bpy.data.objects.new("gunes", g); s.collection.objects.link(go); d = Vector((math.cos(yuk) * math.sin(az), math.cos(yuk) * math.cos(az), math.sin(yuk))); go.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    # bulut gölgeleri: ovadan geçen ışık-gölge lekeleri (kameraya görünmez yüksek levha)
    me = bpy.data.meshes.new("bulut"); me.from_pydata([(-6000, -6000, 0), (6000, -6000, 0), (6000, 6000, 0), (-6000, 6000, 0)], [], [(0, 1, 2, 3)]); bo = bpy.data.objects.new("bulut", me); bo.location = (0, 0, 900); s.collection.objects.link(bo)
    for a in ("visible_camera", "visible_diffuse", "visible_glossy", "visible_transmission"): setattr(bo, a, False)
    m = bpy.data.materials.new("bulut"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear(); tc = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = P.get("bulut_olcek", .0045); n.inputs["Detail"].default_value = 4; L.new(tc.outputs["Object"], n.inputs["Vector"]); k = N.new("ShaderNodeMapRange"); k.interpolation_type = "SMOOTHSTEP"; k.inputs[1].default_value = P.get("bulut_esik", .50); k.inputs[2].default_value = k.inputs[1].default_value + .10; k.inputs[4].default_value = .80; L.new(n.outputs[0], k.inputs[0]); t = N.new("ShaderNodeBsdfTransparent"); d_ = N.new("ShaderNodeBsdfDiffuse"); d_.inputs[0].default_value = (0, 0, 0, 1); x = N.new("ShaderNodeMixShader"); L.new(k.outputs[0], x.inputs[0]); L.new(t.outputs[0], x.inputs[1]); L.new(d_.outputs[0], x.inputs[2]); o = N.new("ShaderNodeOutputMaterial"); L.new(x.outputs[0], o.inputs[0]); me.materials.append(m); return bo


def saf(b, r):
    """Birlik: merkez, yön, en×derinlik (kişi), aralık; satırlar hafif düzensiz."""
    en, der, (ay, ax) = b["en"], b["derinlik"], b["aralik"]; s, k = np.meshgrid(np.arange(en), np.arange(der)); s, k = s.ravel(), k.ravel(); n = len(s); d = b.get("duzensiz", .12)
    x = (s - (en - 1) / 2) * ay + r.normal(0, ay * d, n); y = -k * ax + r.normal(0, ax * d, n)
    if b.get("kabarti"): y += b["kabarti"] * (_gur(x / 28, y / 60, b.get("tohum", 2), 3) - .5) * 2
    if b.get("seyrek"): tut = r.random(n) > b["seyrek"] * _gur(x / 17, y / 17, 9, 2); x, y = x[tut], y[tut]
    a = math.radians(b["yon"]); return b["merkez"][0] + x * math.cos(a) - y * math.sin(a), b["merkez"][1] + x * math.sin(a) + y * math.cos(a), a


def kur(P):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; PUS.update(P.get("pus", {})); G = gok_oku(P); DAG["boy"] = P.get("dag", 190); DERE["y"] = P.get("dere", 250); r = np.random.default_rng(P.get("tohum", 7))
    ort = {k: malzeme(k, v, .85 if k not in ("celik",) else .38, 0 if k != "celik" else .9) for k, v in RENK.items()}; ort["zincir"] = malzeme("zincir", (.20, .20, .21), .5, .7); ort["yele"] = malzeme("yele", (.018, .013, .01), .8, 0, .5, .25); ort["at"] = malzeme("at", (.12, .062, .032), .62, 0, .85, .35); ort["fil"] = fil_derisi(malzeme("fil", (.092, .080, .072), .82, 0, .30, .55)); ort["dis"] = malzeme("dis", (.62, .55, .42), .5, 0, .1, .2)
    for v, c in enumerate(((.17, .08, .038), (.11, .052, .027), (.075, .045, .03), (.045, .03, .022), (.21, .115, .055), (.24, .20, .165))): ort[f"at_{v}"] = malzeme(f"at_{v}", c, .6, 0, .4, .3)
    SV = bool(P.get("savas"))
    B = []
    for i, b in enumerate(P["birlikler"]):
        T = b["renk"]; mal = dict(ort); [mal.__setitem__(k, malzeme(f"{k}{i}", tuple(T.get(k, d)), .9)) for k, d in (("kumas", (.3, .05, .04)), ("kumas2", (.2, .12, .08)), ("salvar", (.12, .09, .07)), ("kalkan", (.28, .05, .04)), ("eyer", (.25, .05, .04)), ("serit", (.4, .3, .1)), ("sancak", (.42, .02, .018)), ("ortu", (.045, .06, .14)))]
        KU = T.get("kumaslar", []); [mal.__setitem__(f"kumas_{v}", malzeme(f"kumas{i}_{v}", tuple(KU[q % len(KU)]), .92)) for q, v in enumerate([*b.get("varyant", [0, 1, 2, 3]), 9]) if KU]
        x, y, a = saf(b, r); n = len(x); atli = b["tur"] == "atli"; c1 = (proto_at if atli else proto_yaya)(f"b{i}a", mal, "kumas", [*b.get("varyant", [0, 1, 2, 3]), 9], savas=SV, **({"yap": fil} if b["tur"] == "fil" else {})); o = cogalt(f"birlik{i}", c1[0], n); hz = b.get("hiz", 0) * r.normal(1, .05, n)
        B.append(dict(o=o, x=x, y=y, a=a, n=n, nv=c1[1], nf=c1[2], v=np.where(r.random(n) < b.get("sancak", .012), c1[1] - 1, r.integers(0, c1[1] - 1, n)), faz=r.random(n), hz=hz, boy=r.normal(1, .04, n).clip(.9, 1.1), ton=r.random(n), sap=r.normal(0, .05 if atli else .035, n), atli=atli, adim=6.0 if atli else 3.4 if b["tur"] == "fil" else 1.5, salin=r.random(n) * 6.3, b=b))
    if SV: catisma(P, B, r)
    arazi(); doga(P); K = P["kamera"]; ot_oncesi((K["yer"][0][0], K["yer"][0][1] + 4), P.get("ot", 26000)); bulut = isik(P, G); Tz = []
    for q in B:                                              # toz: atların ardından doğar, büyür, rüzgârla savrulur
        if not q["b"].get("toz"): continue
        n = q["b"]["toz"]; o = cogalt("toz" + q["o"].name, toz_proto(), n); o.data.attributes.new("soluk", "FLOAT", "POINT"); o.visible_shadow = False; Tz.append(dict(o=o, q=q, n=n, kim=r.integers(0, q["n"], n), dog=r.uniform(-5, P["sure"], n), omur=r.uniform(2.5, 5, n), ton=r.random(n), dx=r.normal(0, 1.2, n), don=r.uniform(-.5, .5, n)))
    cam = bpy.data.cameras.new("k"); co = bpy.data.objects.new("k", cam); s.collection.objects.link(co); s.camera = co; cam.lens = K.get("mercek", 35); cam.clip_end = 9000
    return s, B, Tz, co, K, bulut


def catisma(P, B, r):
    """Çarpışma hesabı. Fil durmaz: önündekini savurur, savrulan yanındakini devirir, yakındakiler kaçışır, hat yarılır.
    Süvari hızla girer, çarptığını devirir ve yavaşlar. Yaya mızrakla karşılar. Düşen, düşme hareketiyle iner. Kimse iç içe geçmez.
    dur: 0 yürür, 1 dövüşür, 2 yerde, 3 havada/düşüyor."""
    from scipy.spatial import cKDTree
    dt = 1 / FPS; on = int(P.get("onceden", 0) * FPS); K = int(P["sure"] * FPS) + 2; X = np.concatenate([np.stack([q["x"], q["y"]], 1) for q in B]); kim = np.concatenate([np.full(q["n"], i) for i, q in enumerate(B)]); N = len(X); al = lambda f: np.array([f(q) for q in B])[kim]
    tar = al(lambda q: q["b"].get("taraf", 0)); tur = al(lambda q: {"yaya": 0, "atli": 1, "fil": 2}[q["b"]["tur"]]); yon = al(lambda q: q["a"]).astype(float); V0 = np.concatenate([np.broadcast_to(q["hz"], q["n"]) for q in B]).astype(float); hz = V0.copy(); cap = np.array([.36, 1.0, 1.9])[tur]; er = np.array([2.1, 2.3, 3.4])[tur]; agir = np.array([1., 5, 60])[tur]
    faz = np.concatenate([q["faz"] for q in B]); sf = r.random(N); dur = np.zeros(N, int); kay = P.get("kayip", 1.0); H = [[] for _ in B]; bol = np.concatenate([[0], np.cumsum([q["n"] for q in B])]); tempo = r.uniform(.8, 1.2, N)
    z = np.zeros(N); vz = np.zeros(N); vx = np.zeros((N, 2)); aci = np.zeros(N); w_ = np.zeros(N); kac = np.zeros(N); yal = np.zeros(N); don = np.zeros(N); yuk_ = np.zeros(N); kyon = np.zeros(N); savrulan = 0; ileri = lambda a: np.stack([-np.sin(a), np.cos(a)], 1); aci0 = lambda v: np.arctan2(-v[:, 0], v[:, 1])

    def firlat(k, v, yuk):
        """k askerleri v (m/s) hızıyla savrulur, yuk (m/s) yukarı; sırtı savrulduğu yöne döner."""
        dur[k] = 3; vx[k] = v; vz[k] = yuk; z[k] = 0; hz[k] = 0; yon[k] = aci0(-v); hava = np.maximum(.45, 2 * yuk / 9.8 + .12); w_[k] = (math.pi / 2) / hava; don[k] = r.normal(0, 1.6, len(k)) * np.clip(np.asarray(yuk) / 3, .2, 1.3); yal[k] = 0
    for f in range(on + K):
        c = dur < 2; yak = np.full(N, 99.0); es = np.zeros(N, int)
        for t in (0, 1):
            m, d_ = np.where(c & (tar == t))[0], np.where(c & (tar != t))[0]
            if len(m) and len(d_): u, e = cKDTree(X[d_]).query(X[m]); yak[m], es[m] = u, d_[e]
        temas = c & (yak < er + cap[es] * .6) & (kac <= 0); F = X[es] - X; hd = np.where(kac > 0, kyon, np.arctan2(-F[:, 0], F[:, 1])); fk = (hd - yon + math.pi) % (2 * math.pi) - math.pi; yon = yon + np.where(c & ((yak < 9) | (kac > 0)) & (tur < 2), np.clip(fk, -5 * dt, 5 * dt), 0)
        dur[c] = np.where(temas[c], 1, 0); fren = np.array([.02, .16, .97])[tur]; hz = np.where(temas, hz * fren ** (dt * 1.6), np.where(kac > 0, np.minimum(hz + 9 * dt, 4.2 * tempo), np.minimum(hz + 3.5 * dt, V0))); hz[dur >= 2] = 0; kac = np.maximum(0, kac - dt); yal *= .10 ** dt; yuk_ *= .30 ** dt; hz = np.where((tur == 2) & (dur < 2), V0 * (1 - .50 * np.minimum(1, yuk_ / 5)), hz)
        # ---- gövde çarpması: fil ve hızlı at
        yy = np.where((dur < 2) & (tur == 0))[0]; ag = cKDTree(X[yy]) if len(yy) else None
        for q in np.where((dur < 2) & ((tur == 2) | ((tur == 1) & (hz > 3.0) & (yak < 4))))[0] if len(yy) else ():
            F_ = ileri(yon[q:q + 1])[0]; S_ = np.array([F_[1], -F_[0]]); fl = tur[q] == 2; a = yy[ag.query_ball_point(X[q] + F_ * (4 if fl else .8), 8.5 if fl else 1.6)]; a = a[(tar[a] != tar[q]) & (dur[a] < 2)]
            if not len(a): continue
            D = X[a] - X[q]; ug, yn = D @ F_, D @ S_; sg = np.where(yn >= 0, 1., -1.); v_ = max(hz[q], 1.5)
            if fl:
                vur = (ug > -1.6) & (ug < 3.9) & (np.abs(yn) < np.where(ug > 1.2, 2.1, 1.35)); on_ = vur & (ug > 1.2); k = a[vur]; n = len(k)
                if n:
                    guc = np.where(on_[vur], r.uniform(.45, 1.35, n), r.uniform(.25, .6, n)); firlat(k, F_ * (v_ * .7 + 3.2 * guc)[:, None] + S_ * (sg[vur] * r.uniform(1.2, 3.8, n) * (.5 + guc * .6))[:, None], 4.6 * guc); savrulan += n; yuk_[q] += n
                    on2 = (ug > 1) & (ug < 7.5) & (np.abs(yn) < 3) & ~vur; k = a[on2]; yal[k] = np.maximum(yal[k], np.radians(26) * np.clip(1.35 - ug[on2] / 7.5, 0, 1) * r.uniform(.4, 1.2, len(k))); X[k] += F_ * (r.uniform(.02, .10, len(k)))[:, None]      # darbe dalgası: arkadakiler sendeler
                kc = ~vur & (ug > -2) & (ug < 6.0) & (np.abs(yn) < 3.6) & (r.random(len(a)) < 1.1 * dt); k = a[kc]
                if len(k): kac[k] = r.uniform(.9, 2.2, len(k)); kyon[k] = aci0(F_ * .75 + S_ * (sg[kc] * r.uniform(.5, 1.4, len(k)))[:, None])
            else:
                vur = (ug > 0) & (ug < 1.9) & (np.abs(yn) < .75); k = a[vur]; n = len(k)
                if n: firlat(k, F_ * (v_ * r.uniform(.35, .7, n))[:, None] + S_ * (sg[vur] * r.uniform(.4, 1.8, n))[:, None], r.uniform(.8, 2.2, n)); hz[q] *= .72 ** n; savrulan += n
        # ---- savrulan, yanındakini devirir
        hv, ay = np.where((dur == 3) & (tur == 0) & (np.abs(vx).sum(1) > 2.6) & (z < 1.0))[0], np.where((dur < 2) & (tur == 0))[0]
        if len(hv) and len(ay):
            u, e = cKDTree(X[hv]).query(X[ay], distance_upper_bound=.75); k = u < .75; k &= r.random(len(ay)) < 4.5 * dt; d_ = ay[k]
            if len(d_): firlat(d_, vx[hv[e[k]]] * .45 + r.normal(0, .3, (len(d_), 2)), r.uniform(.3, 1.0, len(d_)))
        dus = (dur < 2) & (r.random(N) < dt * kay * np.where(temas, np.array([.10, .13, .0])[tur], 0)); k = np.where(dus & (tur == 0))[0]
        if len(k): firlat(k, -ileri(yon[k]) * r.uniform(.5, 1.4, len(k))[:, None], r.uniform(.1, .6, len(k)))
        k = np.where(dus & (tur == 1))[0]; dur[k] = 3; w_[k] = (math.pi / 2) / .6; vx[k] = ileri(yon[k]) * (hz[k] * .5)[:, None]; hz[k] = 0
        # ---- havadakiler
        h = dur == 3; yon[h] += don[h] * dt; X[h] += vx[h] * dt; z[h] += vz[h] * dt; vz[h] -= 9.8 * dt; ye = h & (z <= 0); z[ye] = 0; vz[ye] = 0; vx[ye] *= .25 ** (dt * 4); aci[h] = np.minimum(aci[h] + w_[h] * dt, math.pi / 2); dur[h & (z <= 0) & (aci >= math.pi / 2 - 1e-6)] = 2
        yr = dur == 2; X[yr] += vx[yr] * dt; vx[yr] *= .02 ** dt
        X = X + ileri(yon) * (hz * dt)[:, None]; ay = np.where(dur < 2)[0]
        for _ in range(3):                                   # omuz omuza: itişme
            p = cKDTree(X[ay]).query_pairs(2.9, output_type="ndarray")
            if not len(p): break
            a, b = ay[p[:, 0]], ay[p[:, 1]]; D = X[a] - X[b]; u = np.linalg.norm(D, axis=1) + 1e-6; fy = (np.maximum(tur[a], tur[b]) == 2) & (np.minimum(tur[a], tur[b]) == 0) & (tar[a] != tar[b]); g = np.clip(np.where(fy, 1.0, (cap[a] + cap[b]) * .95) - u, 0, .5); w = agir[b] / (agir[a] + agir[b]); it = D / u[:, None] * (g * .6)[:, None]; np.add.at(X, a, it * w[:, None]); np.add.at(X, b, -it * (1 - w)[:, None])
        faz = (faz + hz * dt / np.array([1.5, 5.8, 3.4])[tur]) % 1; sf = (sf + dt * np.array([1.1, .9, .35])[tur] * tempo * np.where(dur == 3, 1.8, 1)) % 1
        if f >= on:
            F_ = ileri(yon); S_ = np.stack([np.cos(yon), np.sin(yon)], 1); si = np.sin(aci); dv = np.where(tur == 0, np.where(dur == 3, aci, np.where(dur < 2, yal, 0)), 0); yn = np.where((dur == 3) & (tur == 1), aci, 0); Y = X + F_ * (np.where(dur == 3, np.sin(dv) * .9, 0))[:, None] - S_ * np.sin(yn)[:, None]; hazir = (tur == 0) & (dur == 0) & (yak < 11 * tempo) & (kac <= 0); zz = z + np.where(dur == 3, np.where(tur == 0, .9 * (1 - np.cos(dv)) * np.clip(z, 0, 1) + .2 * si, .42 * si), 0); yo = yon + np.where((dur == 2) & (tur == 0), math.pi, 0)
            for i, q in enumerate(B):
                s_ = slice(bol[i], bol[i + 1]); nf = q["nf"]; k = np.where(dur[s_] == 2, nf + NS, np.where((dur[s_] == 3) | ((dur[s_] == 1) & (tur[s_] == 0)) | ((dur[s_] == 1) & ((tur[s_] == 2) | (hz[s_] < 3))) | hazir[s_], nf + (np.where(tur[s_] == 2, faz[s_], np.where(hazir[s_], .25 + .12 * np.sin(6.28 * sf[s_]), sf[s_])) * NS).astype(int) % NS, (faz[s_] * nf).astype(int) % nf)); H[i].append((Y[s_, 0].copy(), Y[s_, 1].copy(), yo[s_].copy(), q["v"] * (nf + NS + 1) + k, zz[s_].copy(), dv[s_].copy(), yn[s_].copy()))
    for i, q in enumerate(B): q["iz"] = H[i]
    print("CATISMA", N, "asker,", int((dur == 1).sum()), "dovusen,", int((dur == 2).sum()), "yerde,", int((dur == 3).sum()), "havada,", savrulan, "savrulan,", int((kac > 0).sum()), "kacan", flush=True)


def konum(q, t):
    d = q["hz"] * t; x = q["x"] - math.sin(q["a"]) * d + .35 * np.sin(q["salin"] + t * .8) * (1 if q["atli"] else .1); y = q["y"] + math.cos(q["a"]) * d; return x, y


def an(P, S, t):
    s, B, Tz, co, K, bulut = S
    for q in B:
        if "iz" in q: x, y, yo, ix, zz, dv, yn = q["iz"][min(int(round(t * FPS)), len(q["iz"]) - 1)]; yaz(q["o"], x, y, yukseklik(x, y) + zz, ix, yo, q["boy"], q["ton"], dv, yn); continue
        x, y = konum(q, t); f = (q["faz"] + t * np.where(q["atli"], 24 / 14.0, 1) * np.where(q["atli"], q["hz"] / 9.5, q["hz"] / q["adim"])) % 1; k = (f * q["nf"]).astype(int) % q["nf"]; yaz(q["o"], x, y, yukseklik(x, y), q["v"] * q["nf"] + k, q["a"] + q["sap"], q["boy"], q["ton"])
    u = t / P["sure"]; u = u if K.get("dogrusal", True) else u * u * (3 - 2 * u); i = lambda a: Vector(a[0]).lerp(Vector(a[-1]), u); c = i(K["yer"]); c.z += float(yukseklik(c.x, c.y)); co.location = c; co.rotation_euler = (i(K["bakis"]) - c).to_track_quat("-Z", "Y").to_euler()
    for z in Tz:
        q = z["q"]; yas = t - z["dog"]; x, y = np.zeros(z["n"]), np.zeros(z["n"]); X = q["x"][z["kim"]]; Y = q["y"][z["kim"]]; d = q["hz"][z["kim"]] * z["dog"]; w = np.clip(yas, 0, None)
        if "iz" in q: fd = np.clip(np.round(z["dog"] * FPS).astype(int), 0, len(q["iz"]) - 1); X = np.array([q["iz"][a_][0][b_] for a_, b_ in zip(fd, z["kim"])]); Y = np.array([q["iz"][a_][1][b_] for a_, b_ in zip(fd, z["kim"])]); d = np.zeros(z["n"])
        x = X - math.sin(q["a"]) * d + z["dx"] + 1.3 * w; y = Y + math.cos(q["a"]) * d + .4 * w; o = np.clip(yas / z["omur"], 0, 1); can = (yas > 0) & (yas < z["omur"]); b = (1.3 + 6.5 * o ** .6) * np.where(can, 1, .0001); yon = np.arctan2(y - c.y, x - c.x) - math.pi / 2
        yaz(z["o"], x, y, yukseklik(x, y) + .45 * b, np.zeros(z["n"]), yon, b, z["ton"]); z["o"].data.attributes["soluk"].data.foreach_set("value", (np.where(can, np.clip(o / .12, 0, 1) * (1 - o) ** 1.3, 0)).astype(np.float32))
    bulut.location.x = 9 * t * 1.0


def iz_yaz(P, B, yol):
    """Bilgi kutusunun çizgisi için: gösterilen askerin/filin her karedeki gerçek yeri."""
    C = []
    for k in P.get("kutular", []):
        q = B[k["birlik"]]; b = q["b"]; a = q["a"]; sx, sy = k.get("nokta", [0, 0]); X, Y = b["merkez"][0] + sx * math.cos(a) - sy * math.sin(a), b["merkez"][1] + sx * math.sin(a) + sy * math.cos(a)
        if "iz" not in q: C.append(None); continue
        n = int(np.argmin((q["x"] - X) ** 2 + (q["y"] - Y) ** 2)); yk = {"fil": 3.3, "atli": 2.0}.get(b["tur"], 1.5); C.append([[float(h[0][n]), float(h[1][n]), float(yukseklik(h[0][n], h[1][n])) + yk] for h in q["iz"]])
    json.dump(dict(fps=FPS, iz=C), open(yol, "w"))


def main():
    a = sys.argv; P = json.load(open(a[1])); globals().__setitem__("FPS", P.get("fps", FPS)); cik = a[2]; os.makedirs(cik, exist_ok=True); al = lambda k, d: a[a.index(k) + 1] if k in a else d; S = kur(P); s = S[0]; s.render.engine = "CYCLES"; W, H = map(int, al("--boy", "1280x720").split("x")); s.render.resolution_x, s.render.resolution_y = W, H; cy = s.cycles; cy.samples = int(al("--ornek", "48")); cy.use_denoising = True; cy.max_bounces = 4; cy.transparent_max_bounces = 256; cy.use_adaptive_sampling = True
    cy.denoiser = "OPENIMAGEDENOISE"; cy.denoising_use_gpu = "--gpu" in a
    if "--gpu" in a: p = bpy.context.preferences.addons["cycles"].preferences; p.compute_device_type = "OPTIX"; p.get_devices(); [setattr(d, "use", d.type == "OPTIX") for d in p.devices]; cy.device = "GPU"
    iz_yaz(P, S[1], os.path.join(os.path.dirname(os.path.abspath(cik)), "iz.json"))
    if "--iz" in a: return
    s.render.use_persistent_data = True; s.view_settings.view_transform = "AgX"; s.view_settings.look = "AgX - Medium High Contrast"; s.view_settings.exposure = P.get("pozlama", .15); s.render.image_settings.file_format = "PNG"; N = int(P["sure"] * FPS); L = [int(x) for x in al("--kare", "").split(",") if x] or range(int(al("--bas", 0)), N, int(al("--adim", 1)))
    for k in L:
        y = os.path.join(cik, f"k{k:04d}.png")
        if os.path.exists(y) and "--kare" not in a: continue
        an(P, S, k / FPS); s.render.filepath = y; bpy.ops.render.render(write_still=True)
    print("ORDU3B_TAMAM", len(L), "kare", sum(q["n"] for q in S[1]), "asker", flush=True)


if __name__ == "__main__": main()
