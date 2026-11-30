"""Faz-76A — bu makinede Blender (bpy) render hızı ölçümü (kısa; uzun render değildir).

    python3 deneyler/faz76a/onizleme_olcum.py [/tmp/f76a_olcum]
Ölçülen: EEVEE (AgX + hacimsel sis + 85 mm DOF + motion blur) farklı çözünürlük/örnek, Cycles CPU + OIDN, Workbench.
Sahne: Blender varsayılan sahnesi + 40 Suzanne (ölçü yükü için). Çıktı: <dizin>/olcum.json.
"""
import json
import sys
import time
from pathlib import Path

import bpy

D = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/f76a_olcum")
D.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=False)
sc = bpy.context.scene
sc.view_settings.view_transform = "AgX"
for i in range(40):
    bpy.ops.mesh.primitive_monkey_add(location=((i % 8) - 4, (i // 8) * 2 - 4, 0), size=0.6)
cam = sc.camera
cam.data.lens, cam.data.dof.use_dof, cam.data.dof.aperture_fstop, cam.data.dof.focus_distance = 85, True, 2.8, 10
w = bpy.data.worlds[0]
sc.world = w
w.use_nodes = True
v = w.node_tree.nodes.new("ShaderNodeVolumePrincipled")
v.inputs["Density"].default_value = 0.02
w.node_tree.links.new(v.outputs[0], w.node_tree.nodes["World Output"].inputs["Volume"])
sc.render.use_motion_blur = True
sonuc = {"bpy": bpy.app.version_string, "olcumler": []}


def kos(motor, W, H, ornek, kare):
    sc.render.engine = motor
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    if motor == "CYCLES":
        sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", ornek, True
    elif motor == "BLENDER_EEVEE":
        sc.eevee.taa_render_samples = ornek
    sc.frame_start, sc.frame_end = 1, kare
    sc.render.filepath = str(D / f"{motor}_{W}_")
    t = time.time()
    bpy.ops.render.render(animation=True)
    d = time.time() - t
    sonuc["olcumler"].append({"motor": motor, "cozunurluk": [W, H], "ornek": ornek, "kare": kare,
                              "kare_basi_sn": round(d / kare, 2)})
    print(sonuc["olcumler"][-1], flush=True)


for a in (("BLENDER_EEVEE", 360, 640, 1, 8), ("BLENDER_EEVEE", 540, 960, 4, 4), ("CYCLES", 540, 960, 4, 3),
          ("BLENDER_WORKBENCH", 360, 640, 1, 8)):
    kos(*a)
(D / "olcum.json").write_text(json.dumps(sonuc, indent=1))
