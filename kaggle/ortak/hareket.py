"""Hareket katmanı: CMU hareket yakalama (BVH, kullanım kısıtı yok) verisini iskeletli (Mixamo tipi) asker modellerine aktarır,
bir yürüyüş/koşu döngüsünü N poza pişirir → birlik.gn_ornekle ile binlerce asker her biri farklı fazda yürür/koşar.
Yöntem: dünya uzayında dinlenme-farkı aktarımı  R_hedef(t) = R_kaynak(t) · R_kaynak_dinlenme⁻¹ · R_hedef_dinlenme."""
import math, os, re, urllib.request

import bmesh
import bpy
from mathutils import Matrix, Vector

import birlik

CMU_URL = "https://raw.githubusercontent.com/sfd158/cmu-mocap/master/data/{k}/{ad}.bvh"
HAREKETLER = {"yuru": "08_01", "yuru2": "35_01", "kos": "09_01", "yavas": "08_04"}
ESLE = {"Hips": "Hips", "LeftUpLeg": "LeftUpLeg", "LeftLeg": "LeftLeg", "LeftFoot": "LeftFoot", "LeftToeBase": "LeftToeBase",
        "RightUpLeg": "RightUpLeg", "RightLeg": "RightLeg", "RightFoot": "RightFoot", "RightToeBase": "RightToeBase",
        "Spine": "LowerBack", "Spine1": "Spine", "Spine2": "Spine1", "Neck": "Neck", "Head": "Head",
        "LeftShoulder": "LeftShoulder", "LeftArm": "LeftArm", "LeftForeArm": "LeftForeArm", "LeftHand": "LeftHand",
        "RightShoulder": "RightShoulder", "RightArm": "RightArm", "RightForeArm": "RightForeArm", "RightHand": "RightHand"}


def bvh_yol(ad):
    d = os.environ.get("BVH_DIZIN", "/tmp/bvh"); p = f"{d}/{ad}.bvh"
    if not os.path.exists(p):
        os.makedirs(d, exist_ok=True)
        k = f"{int(ad.split('_')[0]):03d}"
        with urllib.request.urlopen(CMU_URL.format(k=k, ad=ad), timeout=120) as r, open(p, "wb") as f:
            f.write(r.read())
    return p


def _temiz(ad):   # 'mixamorig:LeftArm_010' → 'LeftArm'
    ad = ad.split(":")[-1]
    return re.sub(r"(_\d+)+$", "", ad)


def _dongu(src, ayak="LeftFoot", bas=60):
    """Sol ayağın yükseklik tepelerinden bir adım döngüsü (iki tepe arası) bulur."""
    sc = bpy.context.scene; a0, a1 = [int(x) for x in src.animation_data.action.frame_range]
    z = []
    for f in range(a0, a1 + 1):
        sc.frame_set(f); z.append((src.matrix_world @ src.pose.bones[ayak].head).z)
    tepe = [i for i in range(max(1, bas), len(z) - 1) if z[i] > z[i - 1] and z[i] >= z[i + 1] and z[i] > (min(z) + 0.35 * (max(z) - min(z)))]
    ayr = []
    for t in tepe:   # tam adım döngüsü: aynı ayağın iki tepesi (≈0,8-1,4 sn, 120 kare/sn)
        if not ayr or t - ayr[-1] > 75: ayr.append(t)
    if len(ayr) >= 2:
        return a0 + ayr[0], a0 + ayr[1]
    return a0 + bas, a0 + bas + 130


KOL_KEMIK = ("Shoulder", "Arm", "ForeArm", "Hand")
_EKSEN = {"+X": Vector((1, 0, 0)), "-X": Vector((-1, 0, 0)), "+Y": Vector((0, 1, 0)), "-Y": Vector((0, -1, 0))}


def _yonelt(arm, kemik, yon):
    """Kemiğin (armatür uzayında) Y eksenini 'yon' doğrultusuna çevirir; başı yerinde kalır."""
    pb = arm.pose.bones[kemik]; M = pb.matrix.copy()
    rot = M.col[1].xyz.normalized().rotation_difference(yon.normalized())
    pb.matrix = Matrix.Translation(M.translation) @ rot.to_matrix().to_4x4() @ Matrix.Translation(-M.translation) @ M
    bpy.context.view_layer.update()


def kol_duzeni(arm, t_ad, ileri, faz=0.0, tur="mizrak"):
    """Yürüyüş kolu: üst kollar gövde yanında (hafif sallanır), sağ el mızrak/tüfek tutar, sol önkol kalkanı önde tutar."""
    F = arm.matrix_world.to_3x3().inverted() @ _EKSEN[ileri]; U = Vector((0, 0, 1))
    Rt = F.cross(U).normalized()            # sağ
    sal = 0.18 * math.sin(faz)
    for yan, s_ in (("Left", -1), ("Right", 1)):
        a = t_ad.get(f"{yan}Arm"); fa = t_ad.get(f"{yan}ForeArm")
        if not a or not fa: continue
        _yonelt(arm, a, -U + Rt * (0.16 * s_) + F * (0.12 + sal * s_))
        if yan == "Right":
            _yonelt(arm, fa, F * 0.75 + U * 0.55 + Rt * 0.05)       # mızrak/tüfek göğüs önünde
        else:
            _yonelt(arm, fa, F * 0.9 - U * 0.15 + Rt * 0.25)       # kalkan önde


def yuruyen_sablon(ad, uid, boy, ileri="-Y", hareket="yuru", poz=12, cesit=None, ek_nesneler=None, kollar="model"):
    """Kütüphanedeki iskeletli askeri CMU hareketiyle canlandırır ve 'poz' adet pişmiş pozdan koleksiyon döndürür.
    ek_nesneler: [(nesne, kemik_adi)] — kafaya/ele takılacak donanım (miğfer, sarık, mızrak, kalkan)."""
    yeni, agler = birlik._ice_al(uid)
    tgt = next((o for o in yeni if o.type == "ARMATURE"), None)
    if tgt is None:
        raise RuntimeError("iskelet yok: " + uid)
    # kollar="model": silah/kalkan tutan kollar modelin kendi duruşundan (ilk kare) gelir, bacak/gövde CMU'dan → kalkan savrulmaz
    kol_poz = {}
    if kollar == "model" and bpy.data.actions:
        bpy.context.scene.frame_set(int(min(a.frame_range[0] for a in bpy.data.actions))); bpy.context.view_layer.update()
        kol_poz = {pb.name: pb.matrix_basis.copy() for pb in tgt.pose.bones}
    for o in yeni:   # modelin kendi animasyonlarını kapat
        if o.animation_data:
            o.animation_data.action = None
    for pb in tgt.pose.bones:
        pb.matrix_basis = kol_poz.get(pb.name, Matrix.Identity(4))
    once = set(bpy.data.objects)
    bpy.ops.import_anim.bvh(filepath=bvh_yol(HAREKETLER.get(hareket, hareket)), global_scale=0.056, rotate_mode="NATIVE")
    src = next(o for o in bpy.data.objects if o not in once and o.type == "ARMATURE")
    sc = bpy.context.scene; bpy.context.view_layer.update()
    t_ad = {_temiz(b.name): b.name for b in tgt.data.bones}
    cift = [(t_ad[t], s) for t, s in ESLE.items() if t in t_ad and s in src.data.bones
            and not (kollar == "model" and any(t.endswith(k) for k in KOL_KEMIK))]
    sira = [b.name for b in tgt.data.bones]          # ebeveyn önce
    cift.sort(key=lambda c: sira.index(c[0]))
    Ws, Wt = src.matrix_world.to_3x3(), tgt.matrix_world.to_3x3()
    s_din = {s: Ws @ src.data.bones[s].matrix_local.to_3x3() for _, s in cift}
    t_din = {t: Wt @ tgt.data.bones[t].matrix_local.to_3x3() for t, _ in cift}
    kalca_t = t_ad.get("Hips"); kalca_z0 = None
    f0, f1 = _dongu(src)
    kol = birlik._gizli_kol(ad + "_kol")
    dg = bpy.context.evaluated_depsgraph_get()
    for i in range(poz):
        f = f0 + (f1 - f0) * i / poz
        sc.frame_set(int(f), subframe=f - int(f))
        for t, s in cift:
            Rs = Ws @ src.pose.bones[s].matrix.to_3x3()
            R = Rs @ s_din[s].inverted() @ t_din[t]
            pb = tgt.pose.bones[t]
            bas_ = pb.matrix.translation.copy()
            pb.matrix = Matrix.Translation(bas_) @ (Wt.inverted() @ R).to_4x4()
            bpy.context.view_layer.update()
        if kollar == "model":   # silah/kalkan tutan yürüyüş kolu (dinlenme pozundaki T-kollar yerine)
            kol_duzeni(tgt, t_ad, ileri, faz=2 * math.pi * i / poz)
        if kalca_t:   # kalçanın inip kalkması (adım ritmi)
            hz = (src.matrix_world @ src.pose.bones["Hips"].head).z
            kalca_z0 = hz if kalca_z0 is None else kalca_z0
        dg = bpy.context.evaluated_depsgraph_get()
        parcalar = []
        for o in agler:
            e = o.evaluated_get(dg); m = bpy.data.meshes.new_from_object(e)
            parcalar.append((m, o.matrix_world.copy()))
        if ek_nesneler:
            for nes, kemik in ek_nesneler:
                kb = t_ad.get(kemik, kemik)
                if kb in tgt.pose.bones:
                    M = tgt.matrix_world @ tgt.pose.bones[kb].matrix
                    parcalar.append((nes.data, M @ nes.matrix_basis))
        me = birlik._birlestir(parcalar, f"{ad}_{i:02d}")
        for m, _ in parcalar:
            if ek_nesneler and any(m == n.data for n, _ in ek_nesneler): continue
            bpy.data.meshes.remove(m)
        me.transform(birlik._YER[ileri])
        if i == 0:   # ölçek ve ofset ilk pozdan; tüm pozlara aynısı uygulanır (titreme olmasın)
            xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
            olc = boy / max(1e-6, max(zs) - min(zs))
            DUZ = Matrix.Diagonal((olc, olc, olc, 1)) @ Matrix.Translation((-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2, -min(zs)))
        me.transform(DUZ)
        zmin = min(v.co.z for v in me.vertices)
        me.transform(Matrix.Translation((0, 0, -zmin)))   # ayak her pozda yere bassın
        if cesit:
            for mt in me.materials: birlik.renk_cesitle(mt, cesit)
        o = bpy.data.objects.new(f"{ad}_{i:02d}", me); kol.objects.link(o)
    for o in yeni + [src]:
        if o.name in bpy.data.objects: bpy.data.objects.remove(o, do_unlink=True)
    kol["poz"] = poz; kol["dongu_kare"] = f1 - f0
    sc.frame_set(1)
    return kol
