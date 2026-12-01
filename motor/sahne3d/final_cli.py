"""Faz-76B / 76B.1 — tek komutla video üretimi (Google Colab ya da GPU makinesi).

    python3 -m motor.sahne3d.final_cli --set acik_arazi                    # OTOMATİK (önerilen)
    python3 -m motor.sahne3d.final_cli --set acik_arazi --mod hizli         # yalnız hızlı doğrulama videosu
    python3 -m motor.sahne3d.final_cli --set kale_surlari --mod final --cycles-gpu   # eski davranış: doğrudan final

OTOMATİK kip (Faz-76B.1) — sürekli döngü yok, en çok üç Blender çalıştırması:
  1. HIZLI video (--hizli-sure sn, varsayılan 4): her kare render edilir (gerçek kamera + sahne hareketi),
     360x640, düşük örnek, hafif efekt. Motor donanıma göre seçilir: GPU varsa Cycles GPU (EGL gerektirmez),
     olmazsa EEVEE; o da açılmazsa Cycles CPU. Bu adım başarısızsa gerçek hata + log sonu basılır.
  2. GPU varsa FINAL süre sondası: final profilde 2 anahtar kare render edilip kare süresi ölçülür →
     --sure (varsayılan 15) sn'lik final tahmini --butce-dk içinde kalıyorsa FINAL render (1080x1920).
  3. Final sığmıyorsa (ya da GPU yoksa) ve hızlı kipte --sure sn'lik video bütçeye sığıyorsa uzun HIZLI video.
Sonuç: <cikti>/<set>_ozet.json + ekrana MP4 yolu, çözünürlük, FPS, süre. YouTube'a YÜKLEMEZ.

Çıktı kökü: --cikti ya da $MOTOR_ONBELLEK/sahne3d (varsayılan /tmp/motor_onbellek/sahne3d)."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from motor import ayar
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


def motor_sirasi(gpu: dict, istek: str = "otomatik") -> list[str]:
    """Denenecek render motorları (ilki başarısız/zaman aşımı olursa sonraki). Cycles aygıtı Blender içinde
    otomatik seçilir: OPTIX → CUDA → … bulunamazsa CPU (GPU zorlanmaz)."""
    if istek == "eevee":
        return ["BLENDER_EEVEE"]
    if istek == "cycles":
        return ["CYCLES"]
    return ["CYCLES", "BLENDER_EEVEE"] if gpu["var"] else ["BLENDER_EEVEE", "CYCLES"]


def video_bilgi(yol: Path) -> dict:
    """ffprobe: çözünürlük, fps, süre (sn), boyut (MB)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate:format=duration", "-of", "json", str(yol)],
                       capture_output=True, text=True, timeout=60)
    j = json.loads(r.stdout or "{}")
    st = (j.get("streams") or [{}])[0]
    pay, _, payda = str(st.get("r_frame_rate", "0/1")).partition("/")
    return {"cozunurluk": f"{st.get('width')}x{st.get('height')}",
            "fps": round(float(pay) / float(payda or 1), 3) if float(payda or 1) else 0.0,
            "sure_sn": round(float((j.get("format") or {}).get("duration") or 0), 2),
            "boyut_mb": round(yol.stat().st_size / 1e6, 2)}


def kismi_video(kare_dizini: Path, hedef: Path, fps: int = 24, en_az: int = 24) -> Path | None:
    """Zaman aşımında o ana kadar render edilen ardışık karelerden (≥ 1 sn) MP4 — açıkça 'kısmi' adlı."""
    n = 0
    while (kare_dizini / f"kare_{n + 1:04d}.png").exists():
        n += 1
    if n < en_az:
        return None
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i",
                    str(kare_dizini / "kare_%04d.png"), "-frames:v", str(n), "-c:v", "libx264", "-crf", "18",
                    "-preset", "veryfast", "-pix_fmt", "yuv420p", str(hedef)], check=True, timeout=300)
    return hedef


def cpu_onizleme(set_adi: str, kok: Path, sure: float = 2.0, limit_sn: int = 30) -> dict:
    """Faz-76B.2: GPU YOK → tek Blender çalıştırması, 'cpu_onizleme' profili (Workbench, 240x426, zaman
    çizelgesinde her 4. kare = 12 gerçek kare / 2 sn; ağır öğeler kapalı). EEVEE/Cycles denenmez, motor
    geçişi yok. limit_sn aşılırsa süreç durdurulur ve ölçülen performans (kare/sn) raporlanır."""
    import time
    cikti = kok / f"{set_adi}_cpu_onizleme"
    _log(f"▶ GPU yok → CPU önizleme: {set_adi}, {sure:g} sn, 240x426, Workbench, sınır {limit_sn} sn")
    t0 = time.time()
    ozet = {"set": set_adi, "gpu": {"var": False}, "kip": "cpu_onizleme", "motor": "BLENDER_WORKBENCH",
            "video": None, "durum": "HATA", "adimlar": []}
    try:
        r = render_blender.calistir(set_adi, "cpu_onizleme", cikti=cikti, test_modu=False, sure_sn=sure,
                                    zaman_asimi=limit_sn)
    except subprocess.TimeoutExpired:
        gecen = time.time() - t0
        kd = cikti / "kareler"
        n = len(list(kd.glob("kare_*.png"))) if kd.exists() else 0
        toplam = len(range(1, int(round(sure * 24)) + 1, 4))
        neden = (f"{limit_sn} sn içinde {n}/{toplam} kare render edildi" +
                 (f" (kare başı ~{(gecen - 5) / n:.1f} sn; tahmini toplam ~{5 + (gecen - 5) / n * toplam:.0f} sn)"
                  if n else " — Blender sahne kurulumu/ilk kare bu sürede bitmedi (CPU çok yavaş ya da takıldı)"))
        ozet["hata"] = {"asama": "zaman_asimi", "son_satirlar": [neden]}
        return ozet
    ozet["adimlar"].append({"adim": "cpu_onizleme", "durum": r["durum"], "asama": r.get("asama"),
                            "sure": r.get("sure"), "qa": (r.get("qa") or {}).get("hatalar")})
    if r["durum"] in ("TAMAM", "QA_RED") and r.get("video") and Path(r["video"]).exists():
        ozet.update(durum="TAMAM", video=r["video"], qa=(r.get("qa") or {}).get("hatalar") or [],
                    sure_sn=round(time.time() - t0, 1), kare=len(r["kareler"]))
    else:
        ozet["hata"] = {"asama": r.get("asama") or r["durum"],
                        "son_satirlar": r.get("son_satirlar") or r.get("hatalar") or []}
    return ozet


def _calistir(set_adi, profil, motor, kok_cikti, **k) -> dict:
    """Tek Blender çalıştırması. Zaman aşımında: render edilmiş ≥1 sn kare varsa kısmi MP4 (durum KISMI)."""
    try:
        r = render_blender.calistir(set_adi, profil, cikti=kok_cikti, test_modu=False, motor_zorla=motor, **k)
    except subprocess.TimeoutExpired as e:
        r = {"durum": "HATA", "asama": "zaman_asimi", "son_satirlar": [f"{e.timeout} sn içinde bitmedi"]}
        kd = Path(kok_cikti) / "kareler"
        kv = kismi_video(kd, Path(kok_cikti) / "kismi.mp4") if kd.exists() else None
        if kv:
            n = len(list(kd.glob("kare_*.png")))
            r = {"durum": "KISMI", "video": str(kv), "kareler": list(range(1, n + 1)), "qa": {"hatalar": [
                f"zaman aşımı ({e.timeout} sn): yalnız ilk {n} kare render edildi"]}, "butce": {}, "sure": {}}
    r["motor"] = motor
    return r


def _ozet_yaz(kok: Path, set_adi: str, ozet: dict) -> Path:
    kok.mkdir(parents=True, exist_ok=True)
    yol = kok / f"{set_adi}_ozet.json"
    yol.write_text(json.dumps(ozet, ensure_ascii=False, indent=1))
    return yol


def _log(*a):
    print(*a, flush=True)


def otomatik(set_adi: str, sure: float, hizli_sure: float, butce_dk: float, kok: Path, motor_istek: str,
             gpu: dict, finali_dene: bool = True, test_zaman_asimi: int | None = None) -> dict:
    """Hızlı doğrulama → (GPU varsa) final süre sondası → final ya da uzun hızlı video. Döngü yok."""
    butce_sn = butce_dk * 60
    adimlar = []
    ozet = {"set": set_adi, "gpu": gpu, "adimlar": adimlar, "video": None, "durum": "HATA"}
    # 1) HIZLI doğrulama videosu — motor sırasıyla (ilk çalışan)
    hizli = None
    for motor in motor_sirasi(gpu, motor_istek):
        _log(f"▶ [1/3] hızlı video: {set_adi}, {hizli_sure:g} sn, 360x640, motor {motor}")
        r = _calistir(set_adi, "hizli", motor, kok / f"{set_adi}_hizli", sure_sn=hizli_sure,
                      zaman_asimi=int(test_zaman_asimi or butce_sn * 1.5))
        r.setdefault("son_satirlar", r.get("hatalar") or [])
        adimlar.append({"adim": "hizli", "motor": motor, "durum": r["durum"], "asama": r.get("asama"),
                        "son_satirlar": r.get("son_satirlar"), "sure": r.get("sure"), "video": r.get("video"),
                        "qa": (r.get("qa") or {}).get("hatalar")})
        if r["durum"] in ("TAMAM", "QA_RED", "KISMI") and r.get("video") and Path(r["video"]).exists():
            hizli = r
            break
        _log(f"  ✗ {motor} başarısız ({r.get('asama')}): " + " | ".join((r.get("son_satirlar") or [])[-4:]))
        if r.get("asama") not in ("blender", "zaman_asimi"):
            break   # ön denetim / varlık hatası: başka motor çözmez
    if hizli is None:
        ozet["hata"] = {"asama": adimlar[-1].get("asama") if adimlar else "baslatma",
                        "son_satirlar": adimlar[-1].get("son_satirlar") if adimlar else []}
        return ozet
    ozet.update(durum="TAMAM" if hizli["durum"] != "KISMI" else "KISMI", video=hizli["video"],
                kip="hizli" if hizli["durum"] != "KISMI" else "hizli_kismi", motor=hizli["motor"],
                qa=(hizli.get("qa") or {}).get("hatalar") or [])
    if hizli["durum"] == "KISMI":   # zaman aşımı: kısmi video teslim; uzun/final denenmez
        _log(f"  ⚠ zaman aşımı — kısmi video: {hizli['video']}")
        return ozet
    n_hizli = len(hizli["kareler"])
    kare_sn = (hizli.get("butce") or {}).get("olculen_kare_sn") or 0.0
    kurulum = float((hizli.get("sure") or {}).get("blender_sn") or 0) - kare_sn * n_hizli
    _log(f"  ✓ hızlı video: {hizli['video']} ({n_hizli} kare, {kare_sn} sn/kare)")
    # 2) FINAL: GPU varsa 2 karelik sonda → tahmin bütçedeyse tam final
    if finali_dene and gpu["var"]:
        motor_f = "CYCLES" if motor_istek in ("otomatik", "cycles") else "BLENDER_EEVEE"
        _log(f"▶ [2/3] final süre sondası ({motor_f}, 1080x1920, 2 kare)")
        s = _calistir(set_adi, "final", motor_f, kok / f"{set_adi}_final_sonda", sure_sn=sure, kare=2,
                      zaman_asimi=int(butce_sn))
        if s["durum"] in ("TAMAM", "QA_RED"):
            ks = s["sure"]["kare_render_sn"]
            f_kare = max(ks) if ks else 0
            f_kurulum = float(s["sure"]["blender_sn"]) - sum(ks)
            tahmin = f_kurulum + f_kare * int(round(sure * 24))
            adimlar.append({"adim": "final_sonda", "motor": motor_f, "kare_sn": f_kare, "tahmin_sn": round(tahmin)})
            _log(f"  final tahmini: {tahmin / 60:.1f} dk (bütçe {butce_dk:g} dk)")
            if tahmin <= butce_sn:
                _log(f"▶ [3/3] FINAL render: {sure:g} sn, 1080x1920, {motor_f}")
                f = _calistir(set_adi, "final", motor_f, kok / f"{set_adi}_final", sure_sn=sure,
                              zaman_asimi=int(max(butce_sn, tahmin) * 1.6))
                adimlar.append({"adim": "final", "motor": motor_f, "durum": f["durum"], "asama": f.get("asama"),
                                "son_satirlar": f.get("son_satirlar"), "video": f.get("video"),
                                "qa": (f.get("qa") or {}).get("hatalar")})
                if f["durum"] in ("TAMAM", "QA_RED") and f.get("video") and Path(f["video"]).exists():
                    ozet.update(video=f["video"], kip="final", motor=motor_f,
                                qa=(f.get("qa") or {}).get("hatalar") or [])
                    return ozet
                _log("  ✗ final başarısız — hızlı video teslim ediliyor: "
                     + " | ".join((f.get("son_satirlar") or [])[-4:]))
                return ozet
        else:
            adimlar.append({"adim": "final_sonda", "motor": motor_f, "durum": s["durum"], "asama": s.get("asama"),
                            "son_satirlar": s.get("son_satirlar"), "hatalar": s.get("hatalar")})
            _log(f"  final sondası başarısız ({s.get('asama') or s['durum']}): "
                 + " | ".join((s.get("hatalar") or s.get("son_satirlar") or [])[-4:]))
    elif finali_dene:
        adimlar.append({"adim": "final_sonda", "atlandi": "GPU yok — 1080x1920 final CPU'da saatler sürer"})
        _log("  final atlandı: GPU yok")
    # 3) uzun hızlı video bütçeye sığıyorsa
    if sure > hizli_sure:
        tahmin = max(0.0, kurulum) + kare_sn * int(round(sure * 24))
        if tahmin <= butce_sn:
            _log(f"▶ [3/3] hızlı video {sure:g} sn (tahmin {tahmin / 60:.1f} dk)")
            u = _calistir(set_adi, "hizli", hizli["motor"], kok / f"{set_adi}_hizli_uzun", sure_sn=sure,
                          zaman_asimi=int(butce_sn * 1.6))
            adimlar.append({"adim": "hizli_uzun", "motor": hizli["motor"], "durum": u["durum"],
                            "asama": u.get("asama"), "son_satirlar": u.get("son_satirlar"), "video": u.get("video")})
            if u["durum"] in ("TAMAM", "QA_RED") and u.get("video") and Path(u["video"]).exists():
                ozet.update(video=u["video"], kip="hizli", qa=(u.get("qa") or {}).get("hatalar") or [])
        else:
            adimlar.append({"adim": "hizli_uzun", "atlandi": f"tahmin {tahmin / 60:.1f} dk > bütçe {butce_dk:g} dk"})
            _log(f"  {sure:g} sn'lik video bütçeyi aşar (tahmin {tahmin / 60:.1f} dk) — kısa video teslim ediliyor")
    return ozet


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description="Sahne yönetmeni — tek komutla video (Colab / GPU)")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--set", choices=list(kurallar.ayar()["setler"]))
    g.add_argument("--hepsi", action="store_true", help="tüm setleri sırayla (yalnız --mod final)")
    a.add_argument("--mod", choices=["otomatik", "hizli", "cpu", "final"], default="otomatik",
                   help="otomatik: GPU varsa hızlı video (+final denemesi), GPU yoksa doğrudan CPU önizleme")
    a.add_argument("--cpu-sure", type=float, default=2.0, help="CPU önizleme süresi (sn; 2 sn = 12 gerçek kare)")
    a.add_argument("--cpu-zaman-asimi", type=int, default=30, help="CPU önizleme işlem sınırı (sn)")
    a.add_argument("--sure", type=float, default=15.0, help="hedef video süresi (sn)")
    a.add_argument("--hizli-sure", type=float, default=4.0,
                   help="otomatik kipte ilk doğrulama videosunun süresi (en az ~4 sn: kurgu kuralı ≥ 2 çekim ister)")
    a.add_argument("--butce-dk", type=float, default=20.0, help="tek render için süre bütçesi (dk)")
    a.add_argument("--motor", choices=["otomatik", "eevee", "cycles"], default="otomatik")
    a.add_argument("--blender", default=None, help="Blender ikilisi (yoksa MINI_DUNYA_BLENDER ya da bpy modülü)")
    a.add_argument("--cikti", default=None, help="çıktı kök dizini (varsayılan $MOTOR_ONBELLEK/sahne3d)")
    a.add_argument("--cycles-gpu", action="store_true", help="--mod final: EEVEE yerine Cycles GPU")
    a.add_argument("--cpu-izin", action="store_true", help="--mod final: GPU yokken de çalıştır (çok yavaş)")
    a.add_argument("--zaman-asimi", type=int, default=6 * 3600)
    a.add_argument("--test-zaman-asimi", type=int, default=None,
                   help="hızlı video için motor başına süre sınırı (sn, ör. 120); aşılırsa sıradaki motor denenir, "
                        "render edilmiş ≥1 sn kare varsa kısmi MP4 yazılır")
    x = a.parse_args(argv)
    if x.blender:
        os.environ["MINI_DUNYA_BLENDER"] = x.blender
    kok = Path(x.cikti) if x.cikti else ayar.ONBELLEK / "sahne3d"
    os.environ.setdefault("MINI_DUNYA_ILERLEME", "1")   # uzun render'da her 30 sn ilerleme satırı
    gpu = gpu_var()
    ozet = None
    _log(f"GPU: {gpu.get('ad') or 'yok'} | Blender: {os.environ.get('MINI_DUNYA_BLENDER') or 'bpy modülü'}")
    if x.mod == "cpu" or (x.mod in ("otomatik", "hizli") and x.set and not gpu["var"] and x.motor == "otomatik"):
        if not x.set:
            a.error("--mod cpu yalnız --set ile")
        # Faz-76B.2: GPU en başta yoksa uzun EEVEE/Cycles denemeleri YOK → doğrudan CPU önizleme
        ozet = cpu_onizleme(x.set, kok, x.cpu_sure, x.cpu_zaman_asimi)
    if x.mod in ("otomatik", "hizli", "cpu") and x.set:
        if ozet is not None:
            pass
        elif x.mod == "otomatik":
            ozet = otomatik(x.set, x.sure, min(x.hizli_sure, x.sure), x.butce_dk, kok, x.motor, gpu,
                            test_zaman_asimi=x.test_zaman_asimi)
        else:
            ozet = otomatik(x.set, x.sure, x.sure, x.butce_dk, kok, x.motor, gpu, finali_dene=False,
                            test_zaman_asimi=x.test_zaman_asimi)
        if ozet.get("video"):
            ozet["video_bilgi"] = video_bilgi(Path(ozet["video"]))
        yol = _ozet_yaz(kok, x.set, ozet)
        if ozet.get("video"):
            vb = ozet["video_bilgi"]
            _log(f"\n✅ VİDEO HAZIR ({ozet['kip']}, {ozet['motor']})\n   yol: {ozet['video']}\n"
                 f"   çözünürlük: {vb['cozunurluk']} | FPS: {vb['fps']:g} | süre: {vb['sure_sn']} sn | "
                 f"{vb['boyut_mb']} MB")
            if ozet.get("qa"):
                _log("   QA uyarıları: " + "; ".join(ozet["qa"][:6]))
        else:
            h = ozet.get("hata") or {}
            _log(f"\n❌ VİDEO ÜRETİLEMEDİ — aşama: {h.get('asama')}\n   " + "\n   ".join(h.get("son_satirlar") or []))
        _log(f"özet: {yol}")
        return 0 if ozet.get("video") else 1
    if x.mod != "final":
        a.error("--hepsi yalnız --mod final ile")
    # --- eski FINAL kipi (Faz-76B): doğrudan tam final, GPU yoksa reddedilir
    if not gpu["var"] and not x.cpu_izin:
        print(json.dumps({"durum": "REDDEDİLDİ", "neden": "GPU bulunamadı; final profili GPU/Colab içindir "
                          "(bilerek CPU'da çalıştırmak için --cpu-izin; ya da --mod otomatik)"}, ensure_ascii=False))
        return 2
    setler = list(kurallar.ayar()["setler"]) if x.hepsi else [x.set]
    sonuc = []
    for s in setler:
        r = render_blender.calistir(s, "final", cikti=kok / f"{s}_final", test_modu=False, sure_sn=x.sure,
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
