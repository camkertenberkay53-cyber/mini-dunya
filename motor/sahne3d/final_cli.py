"""Faz-76B — tek komutla FINAL render (GPU makinesi / Google Colab).

    MINI_DUNYA_BLENDER=/yol/blender python3 -m motor.sahne3d.final_cli --set acik_arazi
    python3 -m motor.sahne3d.final_cli --hepsi --blender /content/blender/blender     # üç set
    python3 -m motor.sahne3d.final_cli --set kale_surlari --cycles-gpu                # EEVEE yerine Cycles GPU

Final profili (sahne_yonetmeni.yaml → profiller.final): 1080x1920, 24 fps tam hareket (her kare), motion blur,
tam hacimsel ışık (hacim gölgesi, karo 4), ışın izleme. Test proxy kütüphanesi final'de YASAK (qa3d).
GPU yoksa çalışmaz (--cpu-izin ile açıkça izin verilmedikçe): 2 çekirdekli CPU'da final ≈ saatler sürer.
Çıktı: $MOTOR_ONBELLEK/sahne3d/<set>_final/{final.mp4, kareler/, sonuc.json} (varsayılan /tmp/motor_onbellek). YouTube'a YÜKLEMEZ."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from motor.sahne3d import kurallar, render_blender


def gpu_var() -> dict:
    """NVIDIA (nvidia-smi) / Apple (Metal) / AMD (rocm-smi) var mı? Bulunanı döndürür."""
    if shutil.which("nvidia-smi"):
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return {"var": True, "tur": "NVIDIA", "ad": r.stdout.strip().splitlines()[0]}
    if sys.platform == "darwin":
        return {"var": True, "tur": "METAL", "ad": "Apple GPU"}
    if shutil.which("rocm-smi"):
        return {"var": True, "tur": "AMD", "ad": "ROCm"}
    return {"var": False}


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="Sahne yönetmeni — final render (GPU/Colab)")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--set", choices=list(kurallar.ayar()["setler"]))
    g.add_argument("--hepsi", action="store_true", help="üç seti sırayla render et")
    a.add_argument("--sure", type=float, default=6.0)
    a.add_argument("--blender", default=None, help="Blender ikilisi (yoksa MINI_DUNYA_BLENDER ya da bpy modülü)")
    a.add_argument("--cikti", default=None, help="çıktı kök dizini (varsayılan $MOTOR_ONBELLEK/sahne3d)")
    a.add_argument("--cycles-gpu", action="store_true", help="EEVEE yerine Cycles (GPU) — açıkça seçilir")
    a.add_argument("--cpu-izin", action="store_true", help="GPU yokken de çalıştır (çok yavaş; bilerek)")
    a.add_argument("--zaman-asimi", type=int, default=6 * 3600)
    x = a.parse_args(argv)
    if x.blender:
        os.environ["MINI_DUNYA_BLENDER"] = x.blender
    gpu = gpu_var()
    if not gpu["var"] and not x.cpu_izin:
        print(json.dumps({"durum": "REDDEDİLDİ", "neden": "GPU bulunamadı; final profili GPU/Colab içindir "
                          "(bilerek CPU'da çalıştırmak için --cpu-izin)"}, ensure_ascii=False))
        return 2
    setler = list(kurallar.ayar()["setler"]) if x.hepsi else [x.set]
    sonuc = []
    for s in setler:
        cikti = Path(x.cikti) / f"{s}_final" if x.cikti else None
        r = render_blender.calistir(s, "final", cikti=cikti, test_modu=False, sure_sn=x.sure,
                                    motor_zorla="CYCLES" if x.cycles_gpu else None, zaman_asimi=x.zaman_asimi)
        r["gpu"] = gpu
        sonuc.append(r)
        print(json.dumps({k: r.get(k) for k in ("durum", "set", "video", "hatalar", "asama", "son_satirlar")},
                         ensure_ascii=False), flush=True)
        if r["durum"] == "TAMAM" or r["durum"] == "QA_RED":
            print("QA:", r.get("qa", {}).get("hatalar") or "geçti", flush=True)
    return 0 if all(r["durum"] == "TAMAM" for r in sonuc) else 1


if __name__ == "__main__":
    sys.exit(main())
