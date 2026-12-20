"""Ortak varlık katmanı (Blender içinde çalışır) — Poly Haven CC0: doku, model, gökyüzü (HDRI).
Her şey çalışma anında API'den indirilir ve önbelleğe alınır; ağ yoksa depodaki kopya (motor/varlik/cc0/polyhaven)
kullanılır; o da yoksa None döner (çağıran prosedürel yedeğe düşer). Lisans: CC0 (https://polyhaven.com/license)."""
import json, os, urllib.request

import bpy

API = "https://api.polyhaven.com"
UA = {"User-Agent": "mini-dunya (github.com/camkertenberkay53-cyber/mini-dunya)"}
ONBELLEK = os.environ.get("VARLIK_ONBELLEK", "/tmp/ph")
DEPO = os.environ.get("VARLIK_DEPO", "")          # isteğe bağlı: depo içindeki polyhaven klasörü
KAYIT = []                                         # kullanılan varlıklar (künye için)


def _al(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def _jget(yol):
    return json.loads(_al(API + yol))


def _indir(url, hedef):
    if not os.path.exists(hedef):
        os.makedirs(os.path.dirname(hedef), exist_ok=True)
        with open(hedef, "wb") as f:
            f.write(_al(url))
    return hedef


def hdri_sec(adaylar, kategori="skies"):
    """Verilen kimliklerden ilk bulunanı; hiçbiri yoksa kategorideki en çok indirileni indirir."""
    for k in list(adaylar) + [None]:
        try:
            if k is None:
                liste = _jget(f"/assets?t=hdris&c={kategori}")
                k = max(liste, key=lambda x: liste[x].get("download_count", 0))
            d = _jget(f"/files/{k}")["hdri"]["2k"]["hdr"]
            yol = _indir(d["url"], f"{ONBELLEK}/{k}/hdri_2k.hdr")
            KAYIT.append({"kimlik": k, "tur": "hdri"})
            return yol
        except Exception:  # noqa: BLE001
            continue
    return None


def doku(kimlik, coz="2k"):
    """{'diff','nor','arm'} dosya yolları ya da None."""
    yerel = os.path.join(DEPO, kimlik) if DEPO else ""
    if yerel and os.path.exists(os.path.join(yerel, "diff.jpg")):
        KAYIT.append({"kimlik": kimlik, "tur": "doku", "kaynak": "depo"})
        return {"diff": f"{yerel}/diff.jpg", "nor": f"{yerel}/nor_gl.jpg", "arm": f"{yerel}/arm.jpg"}
    try:
        f = _jget(f"/files/{kimlik}")
        out = {}
        for anahtar, ad in (("Diffuse", "diff"), ("nor_gl", "nor"), ("arm", "arm")):
            if anahtar in f:
                c = coz if coz in f[anahtar] else sorted(f[anahtar])[0]
                out[ad] = _indir(f[anahtar][c]["jpg"]["url"], f"{ONBELLEK}/{kimlik}/{ad}_{c}.jpg")
        KAYIT.append({"kimlik": kimlik, "tur": "doku"})
        return out if "diff" in out else None
    except Exception:  # noqa: BLE001
        return None


def model(kimlik, coz="1k"):
    """glTF'i içe aktarır; tek nesneye birleştirip sahne dışında (gizli koleksiyonda) döndürür. Yoksa None."""
    try:
        yerel = os.path.join(DEPO, kimlik, f"{kimlik}_{coz}.gltf") if DEPO else ""
        if yerel and os.path.exists(yerel):
            yol = yerel
        else:
            d = _jget(f"/files/{kimlik}")["gltf"][coz]["gltf"]
            yol = _indir(d["url"], f"{ONBELLEK}/{kimlik}/{os.path.basename(d['url'])}")
            for alt, e in (d.get("include") or {}).items():
                _indir(e["url"], f"{ONBELLEK}/{kimlik}/{alt}")
        once = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=yol)
        yeni = [o for o in bpy.data.objects if o not in once]
        agler = [o for o in yeni if o.type == "MESH"]
        if not agler:
            return None
        bpy.ops.object.select_all(action="DESELECT")
        for o in agler:
            o.select_set(True)
        bpy.context.view_layer.objects.active = agler[0]
        if len(agler) > 1:
            bpy.ops.object.join()
        nes = bpy.context.view_layer.objects.active
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        for o in yeni:
            if o is not nes and o.name in bpy.data.objects:
                bpy.data.objects.remove(o, do_unlink=True)
        kol = bpy.data.collections.get("_varlik") or bpy.data.collections.new("_varlik")
        if kol.name not in bpy.context.scene.collection.children:
            bpy.context.scene.collection.children.link(kol)
            bpy.context.view_layer.layer_collection.children[kol.name].exclude = True
        for k in list(nes.users_collection):
            k.objects.unlink(nes)
        kol.objects.link(nes)
        nes.name = kimlik
        KAYIT.append({"kimlik": kimlik, "tur": "model"})
        return nes
    except Exception as e:  # noqa: BLE001
        print("model yüklenemedi", kimlik, e)
        return None


def pbr_dugum(nt, yollar, olcek, vektor=None, renk_carp=None):
    """Bir PBR doku setinden (diff/nor/arm) Color, Roughness, Normal çıkışları üreten düğümleri kurar."""
    N, L = nt.nodes, nt.links
    if vektor is None:
        tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (olcek, olcek, olcek)
        L.new(tc.outputs["Object"], mp.inputs["Vector"]); vektor = mp.outputs["Vector"]
    def img(yol, renk):
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(yol, check_existing=True)
        t.image.colorspace_settings.name = "sRGB" if renk else "Non-Color"
        t.projection = "BOX"; t.projection_blend = 0.3
        L.new(vektor, t.inputs["Vector"]); return t
    cikis = {"renk": img(yollar["diff"], True).outputs["Color"]}
    if yollar.get("arm"):
        sep = N.new("ShaderNodeSeparateColor"); L.new(img(yollar["arm"], False).outputs["Color"], sep.inputs[0])
        cikis["puruz"] = sep.outputs["Green"]
    if yollar.get("nor"):
        nm = N.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
        L.new(img(yollar["nor"], False).outputs["Color"], nm.inputs["Color"]); cikis["normal"] = nm.outputs["Normal"]
    return cikis
