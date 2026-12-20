"""Faz-76B.1 — Colab tek akış: 3 adımlı notebook (statik), final_cli otomatik kip (motor sırası, kısa video yedeği,
özet), 'hizli' profil (her kare = gerçek hareket). Blender/render çalıştırmaz (hızlı)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from motor.sahne3d import final_cli, onizleme

KOK = Path(__file__).resolve().parents[2]
NB = json.loads((KOK / "colab" / "sahne3d_final.ipynb").read_text())
KOD = [("".join(c["source"])) for c in NB["cells"] if c["cell_type"] == "code"]


def test_notebook_uc_adim_ve_sozdizimi():
    assert len(KOD) == 3                                                                # HAZIRLA / ÜRET / İNDİR
    for i, k in enumerate(KOD):
        compile(k, f"hucre{i + 1}", "exec")                                            # IPython büyüsü yok
        assert "!" not in [s.strip()[:1] for s in k.splitlines()]
    h, u, d = KOD
    assert "ADIM 1" in h and "ADIM 2" in u and "ADIM 3" in d


def test_hazirla_tekrar_calistirilabilir_ve_asama_hatasi():
    h = KOD[0]
    assert 'os.path.isdir(f"{KOK}/.git")' in h and "git clone" not in h.replace('"clone"', "")  # var ise günceller
    assert '+refs/heads/{DAL}:refs/remotes/origin/{DAL}' in h                          # tek dallı klonda dal değişimi
    assert "class AsamaHatasi" in h and "[Blender kurulumu]" in h and "[varlık indirme]" in h
    assert "if mevcut:" in h                                                            # Blender bir kez indirilir
    assert "if not os.path.exists(isaret)" in h                                         # pip bir kez (imzalı)
    assert "vits-piper-tr_TR-fahrettin-medium" in h                                     # TTS modeli bir kez
    assert "otomatik_varlik_indir.py" in h and "set_hazir_mi" in h
    assert "ORTAM HAZIR" in h and "mini_dunya_hazir.json" in h


def test_uret_hucresi_uretim_hattini_cagirir_ve_gercek_hata():
    """Faz-77: ADIM 2 depodaki üretim hattını (otonom_uret.py planla → render → kurgu) çağırır; kopya motor yok."""
    u = KOD[1]
    for k in ('"planla", "--konu", KONU, "--mod", MOD, "--gorsel-motoru", "blender3d"', '"render", "--kimlik"',
              '"kurgu", "--kimlik"', "motor.sahne3d.kapasite"):
        assert k in u, k
    assert "--cycles-gpu" not in u and "raise RuntimeError" in u and "ADIM 1" in u      # GPU zorlanmaz; sahte başarı yok


def test_indir_hucresi_dosya_yoksa_anlasilir_hata():
    d = KOD[2]
    assert "files.download" in d and d.count("FileNotFoundError") >= 2


def test_motor_sirasi_gpu_zorlamaz():
    assert final_cli.motor_sirasi({"var": False}) == ["BLENDER_EEVEE", "CYCLES"]         # Cycles aygıtı: CPU'ya düşer
    assert final_cli.motor_sirasi({"var": True}) == ["CYCLES", "BLENDER_EEVEE"]
    bs = (KOK / "motor" / "sahne3d" / "blender_sahne.py").read_text()
    assert 'SC.cycles.device = "CPU"' in bs and "MINI_DUNYA_GPU_ZORUNLU" in bs           # GPU yoksa CPU, zorlama yok
    assert "cihaz taraması" in bs and "[MD]" in bs                                       # tarama canlı yazdırılır


def test_zaman_asiminda_kismi_video(tmp_path, monkeypatch):
    kd = tmp_path / "acik_arazi_hizli" / "kareler"
    kd.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=360x640:r=24:d=1.5",
                    str(kd / "kare_%04d.png")], check=True)

    def zaman_asimi(*a, **k):
        raise subprocess.TimeoutExpired("blender", 120)
    monkeypatch.setattr(final_cli.render_blender, "calistir", zaman_asimi)
    oz = final_cli.otomatik("acik_arazi", 4, 4, 20, tmp_path, "otomatik", {"var": True}, finali_dene=False,
                            test_zaman_asimi=120)
    assert oz["durum"] == "KISMI" and oz["kip"] == "hizli_kismi" and Path(oz["video"]).name == "kismi.mp4"
    assert "zaman aşımı" in oz["qa"][0]
    assert abs(final_cli.video_bilgi(Path(oz["video"]))["sure_sn"] - 1.5) < 0.1


def test_hizli_profil_her_kare():
    p = onizleme.profil("hizli")
    assert p["cozunurluk"] == [360, 640] and p["fps"] == 24
    plan = onizleme.profil_plani("hizli", 4.0)
    assert plan["kip"] == "tam_hareket" and plan["kareler"] == list(range(1, 97))       # animatik/slayt değil


def test_otomatik_kip_gpu_yokken_finali_atlar_kisa_video_teslim(tmp_path, monkeypatch):
    video = tmp_path / "hizli.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=360x640:r=24:d=2",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    cagri = []

    def sahte(set_adi, profil, **k):
        cagri.append((profil, k.get("motor_zorla"), k.get("sure_sn")))
        if k.get("motor_zorla") == "BLENDER_EEVEE":   # EEVEE açılamadı → Cycles'a (CPU) düşülmeli
            return {"durum": "HATA", "asama": "blender", "son_satirlar": ["Unable to open a display"]}
        return {"durum": "TAMAM", "video": str(video), "kareler": list(range(1, 97)), "qa": {"hatalar": []},
                "butce": {"olculen_kare_sn": 60.0}, "sure": {"blender_sn": 5800}}
    monkeypatch.setattr(final_cli.render_blender, "calistir", sahte)
    oz = final_cli.otomatik("acik_arazi", 15, 4, 20, tmp_path, "otomatik", {"var": False})
    assert oz["durum"] == "TAMAM" and oz["kip"] == "hizli" and oz["motor"] == "CYCLES"
    assert [c[0] for c in cagri] == ["hizli", "hizli"]                                  # final yok, döngü yok
    assert any(a.get("atlandi") for a in oz["adimlar"])                                 # uzun video bütçe dışı
    vb = final_cli.video_bilgi(video)
    assert vb["cozunurluk"] == "360x640" and vb["fps"] == 24 and abs(vb["sure_sn"] - 2) < 0.1


def test_otomatik_kip_hata_gercek_asamayla(tmp_path, monkeypatch):
    monkeypatch.setattr(final_cli.render_blender, "calistir",
                        lambda *a, **k: {"durum": "REDDEDİLDİ", "asama": "on_denetim", "hatalar": ["eksik: insan"]})
    oz = final_cli.otomatik("acik_arazi", 15, 4, 20, tmp_path, "otomatik", {"var": True})
    assert oz["video"] is None and oz["hata"]["asama"] == "on_denetim"
    assert oz["hata"]["son_satirlar"] == ["eksik: insan"]
