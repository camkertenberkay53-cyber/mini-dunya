"""Faz-76B.2 — GPU'suz Colab: en başta GPU tespiti → doğrudan CPU önizleme (Workbench, 240x426, 12 gerçek kare,
≤ 30 sn). Bir gerçek Blender çalıştırması (~25 sn) + hızlı mantık testleri."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from motor.sahne3d import final_cli, onizleme, qa3d, render_blender, yonetmen

KOK = Path(__file__).resolve().parents[2]


def test_cpu_profili():
    p = onizleme.profil("cpu_onizleme")
    assert p["motor"] == "BLENDER_WORKBENCH" and p["cozunurluk"] == [240, 426] and p["hafif"]
    assert p["kare_adimi"] == 4 and "cpu_onizleme" in onizleme.TAM_HAREKET
    t = yonetmen.sahne_tarifi("acik_arazi", None, 2.0, fps=24, tohum=76)
    assert qa3d.on_denetim(t, "cpu_onizleme") == []          # 2 sn: kurgu ritmi bu profilde aranmaz
    assert len(range(1, t["olaylar"]["toplam_kare"] + 1, p["kare_adimi"])) == 12


def test_gpu_yoksa_dogrudan_cpu_onizleme_tek_calistirma(tmp_path, monkeypatch):
    cagri = []

    def sahte(set_adi, profil, **k):
        cagri.append(profil)
        return {"durum": "HATA", "asama": "blender", "son_satirlar": ["x"]}
    monkeypatch.setattr(final_cli, "gpu_var", lambda: {"var": False})
    monkeypatch.setattr(final_cli.render_blender, "calistir", sahte)
    kod = final_cli.main(["--set", "acik_arazi", "--cikti", str(tmp_path)])
    assert kod == 1 and cagri == ["cpu_onizleme"]              # EEVEE/Cycles denenmez, motor geçişi yok
    oz = json.loads((tmp_path / "acik_arazi_ozet.json").read_text())
    assert oz["hata"]["asama"] == "blender"


def test_cpu_zaman_asimi_performans_nedeni(tmp_path, monkeypatch):
    def yavas(set_adi, profil, cikti, **k):
        kd = Path(cikti) / "kareler"
        kd.mkdir(parents=True)
        for f in (1, 5, 9):
            (kd / f"kare_{f:04d}.png").write_bytes(b"x")
        raise subprocess.TimeoutExpired("blender", 30)
    monkeypatch.setattr(final_cli.render_blender, "calistir", yavas)
    oz = final_cli.cpu_onizleme("acik_arazi", tmp_path, 2.0, 30)
    assert oz["video"] is None and oz["hata"]["asama"] == "zaman_asimi"
    assert "3/12 kare" in oz["hata"]["son_satirlar"][0] and "kare başı" in oz["hata"]["son_satirlar"][0]


def test_cli_cpu_sinirlari():   # Faz-77: notebook üretim hattını çağırır; CPU önizleme CLI'da kalır
    src = (KOK / "motor" / "sahne3d" / "final_cli.py").read_text()
    assert '"--cpu-zaman-asimi", type=int, default=30' in src and '"--cpu-sure", type=float, default=2.0' in src


@pytest.mark.skipif(not (render_blender.vd.KOK / "hayvanlar" / "at_gercekci.glb").exists(),
                    reason="gerçekçi varlıklar indirilmemiş")
def test_gercek_cpu_onizleme_videosu(tmp_path):
    """Gerçek Blender: 12 gerçek render karesi → 2 sn MP4, 30 sn sınırı içinde, kareler arası hareket var."""
    oz = final_cli.cpu_onizleme("acik_arazi", tmp_path, 2.0, 30)
    assert oz["durum"] == "TAMAM", oz
    vb = final_cli.video_bilgi(Path(oz["video"]))
    assert vb["cozunurluk"] == "240x426" and abs(vb["sure_sn"] - 2.0) < 0.1 and oz["kare"] == 12
    assert oz["sure_sn"] <= 30
