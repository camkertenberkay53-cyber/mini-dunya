"""Faz-76D — Cycles T4 hız ayarı, yumuşatma/kafa ölçeği, key+rim ışığı, dikey kadraj, Colab uyumu."""
from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from motor.sahne3d import cesitlilik, kurallar, onizleme, render_blender, yonetmen

REPO = Path(__file__).resolve().parents[2]
BPY = importlib.util.find_spec("bpy") is not None and shutil.which("ffmpeg") is not None


def test_cycles_t4_ayarlari():
    c = kurallar.ayar()["cycles"]
    assert c["gurultu_giderici"][0] == "OPTIX" and "OPENIMAGEDENOISE" in c["gurultu_giderici"]
    assert (c["max_bounces"], c["diffuse_bounces"], c["glossy_bounces"], c["volume_bounces"]) == (4, 2, 2, 1)
    assert c["adaptive_threshold"] == 0.05
    assert onizleme.profil("final")["cycles_ornek"] == 32 and onizleme.profil("onizleme")["cycles_ornek"] == 12


def test_dikey_kadraj_geri_yukari_ve_kurallar_gecer():
    ct = kurallar.ayar()["kamera_yonetmeni"]["cekim_turleri"]
    assert ct["omuz_ustu"]["mesafe_m"] >= 12 and ct["omuz_ustu"]["yukseklik_m"] >= 2.5
    assert ct["capraz_takip"]["yukseklik_m"] >= 2.2 and ct["genis"]["mesafe_m"] >= 36
    for p in cesitlilik.PROFILLER:
        for s in ("acik_arazi", "kale_surlari", "saray_salonu"):
            t = yonetmen.sahne_tarifi(s, profil=p, tohum=4)
            assert t["hatalar"] == [] and t["nisan_yukseklik_orani"] >= 0.65


def test_colab_cycles_gpu_varsayilan():
    """Faz-76B.1: notebook final_cli'yi otomatik kipte çağırır; GPU varsa ilk motor Cycles (GPU)."""
    from motor.sahne3d import final_cli
    nb = json.loads((REPO / "colab" / "sahne3d_final.ipynb").read_text())
    kod = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    assert '"otonom_uret.py", "planla"' in kod and "--cycles-gpu" not in kod          # Faz-77: üretim hattı
    assert final_cli.motor_sirasi({"var": True})[0] == "CYCLES"


def test_indirici_eksikte_varsayilan_cikis_0_kati_1(tmp_path, monkeypatch):
    sp = importlib.util.spec_from_file_location("ovi", REPO / "scripts" / "otomatik_varlik_indir.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)

    def kapali(*a, **k):
        raise OSError("ağ kapalı")
    monkeypatch.setattr(m, "json_al", kapali)
    assert m.main(["--doku", "--eskiyi-koru", "--kok", str(tmp_path)]) == 0      # kar/çamur eksik ama akış durmaz
    r = json.loads((tmp_path / "indirme_raporu.json").read_text())
    assert any("kar" in u for u in r["doku_denetimi"])
    assert m.main(["--doku", "--eskiyi-koru", "--kati", "--kok", str(tmp_path)]) == 1


@pytest.mark.skipif(not BPY, reason="bpy/ffmpeg yok")
def test_cycles_hiz_ayari_ve_gurultu_giderici_render(tmp_path, monkeypatch):
    monkeypatch.setenv("MINI_DUNYA_CYCLES_CPU", "1")    # bu ortamda GPU yok: ayarlar CPU Cycles'ta doğrulanır
    r = render_blender.calistir("saray_salonu", "onizleme", kare=2, cikti=tmp_path / "c", motor_zorla="CYCLES",
                                cozunurluk=(144, 256))
    assert r["durum"] == "TAMAM", r
    rp = json.loads(Path(r["rapor"]).read_text())
    assert rp["render"]["motor"] == "CYCLES" and rp["cycles"]["ornek"] == 12
    assert rp["cycles"]["sekme"] == [4, 2, 2, 1] and abs(rp["cycles"]["adaptif_esik"] - 0.05) < 1e-6
    assert rp["cycles"]["denoiser"] in ("OPTIX", "OPENIMAGEDENOISE")
    assert rp["render"]["cozunurluk"] == [144, 256]


def test_gpu_yokken_cycles_sessizce_cpuya_dusmez(tmp_path, monkeypatch):
    if not BPY:
        pytest.skip("bpy yok")
    # Faz-76B.1: GPU yoksa Cycles CPU'ya AÇIKÇA geçer (rapor uyarısı); yalnız MINI_DUNYA_GPU_ZORUNLU=1 iken durur
    monkeypatch.setenv("MINI_DUNYA_GPU_ZORUNLU", "1")
    r = render_blender.calistir("saray_salonu", "onizleme", kare=2, cikti=tmp_path / "c", motor_zorla="CYCLES",
                                cozunurluk=(144, 256))
    assert r["durum"] == "HATA" and any("GPU" in x for x in r["son_satirlar"])
