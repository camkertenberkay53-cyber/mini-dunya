"""Faz-79 — uzun belgesel 3D kataloğu: final-ready Blender setleri ve farklı kamera planları."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from motor.sahne3d import varlik_deposu, yonlendirme
from motor.uretim import veri

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_faz79_katalog", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)


def _kamera_kurallari():
    return {
        "yan_takip": {"mesafeler": ["orta", "uzak"], "hareket": "takip", "aciklama": "Yandan takip"},
        "capraz_yorunge": {"mesafeler": ["orta", "uzak"], "hareket": "yorunge", "aciklama": "Çapraz yörünge"},
        "arkadan_uzak": {"mesafeler": ["uzak"], "hareket": "sabit", "aciklama": "Arkadan uzak"},
        "drone_gecis": {"mesafeler": ["uzak"], "hareket": "drone", "aciklama": "Yüksek drone geçişi"},
        "tele_kalabalik": {"mesafeler": ["uzak"], "hareket": "sabit_suzulme", "aciklama": "Tele kalabalık"},
        "kurulus_genis": {"mesafeler": ["uzak"], "hareket": "genis_suzulme", "aciklama": "Kuruluş geniş"},
        "yuksek_genis": {"mesafeler": ["uzak"], "hareket": "yukselme", "aciklama": "Yüksek geniş"},
        "alcak_yaklasma": {"mesafeler": ["orta"], "hareket": "yaklasma", "aciklama": "Alçak yaklaşma"},
        "el_kamerasi": {"mesafeler": ["orta"], "hareket": "el", "aciklama": "El kamerası"},
        "orta_konusma": {"mesafeler": ["orta"], "hareket": "sabit_suzulme", "aciklama": "Orta konuşma"},
    }


def test_modern_katalog_final_ready_setleri_kamera_varyantlariyla_genisletir(monkeypatch):
    monkeypatch.setattr(yonlendirme, "plan_modu", lambda: {"mod": "sahne3d"})
    monkeypatch.setattr(yonlendirme, "katalog", lambda: {
        "acik_arazi": {"aciklama": "Bozkır/ova", "aksiyonlar": ["kosan_suvari", "yuruyen_ordu"]},
        "kale_surlari": {"aciklama": "Kale ve hendek", "aksiyonlar": ["mancinik_atisi"]},
    })
    monkeypatch.setattr(
        varlik_deposu, "set_hazir_mi",
        lambda set_id, final=False: {"hazir": bool(final and set_id == "acik_arazi"), "eksik": []},
    )
    monkeypatch.setattr(veri, "kural", lambda ad: {"cekimler": _kamera_kurallari()} if ad == "kamera" else {})

    katalog = ou._sahne3d_katalogu_final()
    ids = [x["katalog"] for x in katalog]

    # Açık arazi: süvari hücumu için 5, yürüyen ordu için 4 ayrı kamera seçeneği.
    assert len(katalog) == 9
    assert len(ids) == len(set(ids))
    assert all(x["niyet"]["tur"] == "3d" for x in katalog)
    assert all(x["niyet"]["sahne3d"]["set"] == "acik_arazi" for x in katalog)
    assert len({x["niyet"]["sahne3d"]["kamera"] for x in katalog}) >= 5
    assert not any("kale_surlari" in x["katalog"] for x in katalog)


def test_final_icin_hazir_olmayan_hicbir_set_3d_kataloguna_girmez(monkeypatch):
    monkeypatch.setattr(yonlendirme, "katalog", lambda: {
        "acik_arazi": {"aciklama": "Bozkır/ova", "aksiyonlar": ["kosan_suvari"]},
    })
    monkeypatch.setattr(
        varlik_deposu, "set_hazir_mi",
        lambda set_id, final=False: {"hazir": False, "eksik": ["insan", "at"]},
    )
    monkeypatch.setattr(veri, "kural", lambda ad: {"cekimler": _kamera_kurallari()} if ad == "kamera" else {})
    assert ou._sahne3d_katalogu_final() == []


def test_sahne3d_modunda_pilotun_kisa_3d_listesi_yerine_final_katalog_kullanilir(monkeypatch, tmp_path):
    modern = [{"katalog": "3D-acik_arazi-kosan_suvari-yan_takip", "aciklama": "Süvari yandan takip",
               "niyet": {"tur": "3d", "mesafe": "orta",
                         "sahne3d": {"set": "acik_arazi", "aksiyon": "kosan_suvari"}}}]
    monkeypatch.setattr(yonlendirme, "plan_modu", lambda: {"mod": "sahne3d"})
    monkeypatch.setattr(ou, "_sahne3d_katalogu_final", lambda: modern)
    sablon = tmp_path / "pilot"
    sablon.mkdir()
    (sablon / "senaryo.json").write_text(
        '{"cumleler":[{"id":"S1","metin":"eski pilot sahnesi","niyet":{"tur":"3d"}}]}',
        encoding="utf-8",
    )
    assert ou._sablon_katalog(sablon) == modern


def test_eski_planlayici_modu_geriye_donuslu_pilot_katalogunu_korur(monkeypatch, tmp_path):
    monkeypatch.setattr(yonlendirme, "plan_modu", lambda: {"mod": "eski"})
    sablon = tmp_path / "pilot"
    sablon.mkdir()
    (sablon / "senaryo.json").write_text(
        '{"cumleler":[{"id":"S1","metin":"Süvari hücumu","niyet":{"tur":"3d","eylem":"kosan_suvari"}}]}',
        encoding="utf-8",
    )
    katalog = ou._sablon_katalog(sablon)
    assert len(katalog) == 1 and katalog[0]["katalog"] == "3D-S1"
