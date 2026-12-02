"""Faz-77D — Eksik 3D varlığı olan çekimde hazır 2.5D görseli açıkça koru."""
from __future__ import annotations

from motor.sahne3d import varlik_deposu as vd, yonlendirme


def _plan(tur: str = "gorsel25d") -> tuple[dict, dict]:
    plan = {
        "konu": "canakkale-1915-oto",
        "tohum": 15845,
        "fps": 24,
        "cozunurluk": [1080, 1920],
        "cekimler": [{
            "id": "S4",
            "tur": tur,
            "sure_sn": 11.111,
            "cumleler": ["S4"],
            "gorsel25d": {"gorsel_id": "canakkale-1915-oto-sahne-02"},
        }],
    }
    senaryo = {
        "cumleler": [{
            "id": "S4",
            "metin": "Kaynaklara göre donanmanın en güçlü taarruzu 18 Mart günü sahneye kondu.",
        }]
    }
    return plan, senaryo


def test_eksik_3d_gemi_varken_hazir_2d_gorsel_kullanilir(monkeypatch):
    plan, senaryo = _plan()
    monkeypatch.setattr(yonlendirme, "_pytest", lambda: False)
    monkeypatch.setattr(yonlendirme, "_gorsel25d_yedegi_acik", lambda: True)
    monkeypatch.setattr(vd, "set_hazir_mi", lambda set_adi: {
        "hazir": False,
        "eksik": ["gemi"],
    })

    rapor = yonlendirme.yonlendirme_plani(
        plan, senaryo, {"kimlik": "canakkale-1915-oto", "baslik": "Çanakkale Savaşı"}
    )

    assert rapor["cekimler"] == {}
    assert rapor["tekrar"]["cekim_3d"] == 0
    assert len(rapor["atlanan"]) == 1
    neden = rapor["atlanan"][0]["neden"]
    assert "gemi" in neden
    assert "2.5D" in neden
    assert "kullanılacak" in neden


def test_3d_set_varliklari_tamsa_sinematik_yonlendirme_korunur(monkeypatch):
    plan, senaryo = _plan()
    monkeypatch.setattr(yonlendirme, "_pytest", lambda: False)
    monkeypatch.setattr(yonlendirme, "_gorsel25d_yedegi_acik", lambda: True)
    monkeypatch.setattr(vd, "set_hazir_mi", lambda set_adi: {
        "hazir": True,
        "eksik": [],
    })

    rapor = yonlendirme.yonlendirme_plani(
        plan, senaryo, {"kimlik": "canakkale-1915-oto", "baslik": "Çanakkale Savaşı"}
    )

    assert rapor["cekimler"]["S4"]["set"] == "deniz_savasi"
    assert rapor["tekrar"]["cekim_3d"] == 1
    assert rapor["atlanan"] == []


def test_gercek_3d_cekimin_kapi_kontrolu_gevs_etilmez(monkeypatch):
    plan, senaryo = _plan(tur="3d")
    plan["cekimler"][0].pop("gorsel25d")
    monkeypatch.setattr(yonlendirme, "_pytest", lambda: False)
    monkeypatch.setattr(yonlendirme, "_gorsel25d_yedegi_acik", lambda: True)
    cagri = []
    monkeypatch.setattr(vd, "set_hazir_mi", lambda set_adi: (cagri.append(set_adi) or {
        "hazir": False,
        "eksik": ["gemi"],
    }))

    rapor = yonlendirme.yonlendirme_plani(
        plan, senaryo, {"kimlik": "canakkale-1915-oto", "baslik": "Çanakkale Savaşı"}
    )

    assert rapor["cekimler"]["S4"]["set"] == "deniz_savasi"
    assert cagri == []  # 2.5D yedeği olmayan gerçek 3D çekimlerde render kapısı aynen korunur
