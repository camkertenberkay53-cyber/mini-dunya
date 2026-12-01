"""Faz-76A — Sahne Yönetmeni sözleşmesi (offline, render yok): anti-Warband kuralları, 3 set, varlık deposu, önizleme."""
from __future__ import annotations

import copy
import json

import pytest

from motor.sahne3d import kurallar, onizleme, varlik_deposu as vd
from motor.uretim import veri

IYI = {"set": "acik_arazi", "plan_turu": "genis",
       "kamera": {"lens_mm": 135, "f_stop": 2.8, "dof": True, "odak": "suvari_1", "mesafe_m": 18},
       "render": {"view_transform": "AgX", "look": "AgX - Medium High Contrast", "pozlama_ev": -0.3, "motion_blur": True,
                  "deklansor": 0.5},
       "atmosfer": {"hacim_yogunluk": 0.008, "anizotropi": 0.6},
       "isiklar": [{"rol": "anahtar", "enerji": 4.0, "kamera_aci_derece": 155}, {"rol": "dolgu", "enerji": 0.8, "kamera_aci_derece": 20}],
       "fizik": ["ruzgar", "toz", "kumas_sancak"],
       "ozne": {"tur": "insan", "kadraj_orani": 0.25},
       "kalabalik": {"model_varyanti": 4, "zaman_kaydirma": True}}


def test_sinematik_cekim_gecer():
    assert kurallar.cekim_denetle(IYI) == []


@pytest.mark.parametrize("yol,deger,beklenen", [
    (("render", "view_transform"), "Filmic", "renk yönetimi"),
    (("render", "pozlama_ev"), 1.3, "pozlama"),
    (("kamera", "lens_mm"), 50, "telefoto"),
    (("kamera", "dof"), False, "DOF"),
    (("kamera", "f_stop"), 8.0, "diyafram"),
    (("render", "motion_blur"), False, "motion blur"),
    (("atmosfer", "hacim_yogunluk"), 0.0, "hacimsel sis"),
    (("ozne", "kadraj_orani"), 0.7, "yüz planına"),
    (("kamera", "mesafe_m"), 2.0, "mesafesi"),
    (("plan_turu",), "yakin", "yakın yüz"),
    (("set",), "orman", "tanımsız"),
])
def test_anti_warband_ihlalleri_yakalanir(yol, deger, beklenen):
    c = copy.deepcopy(IYI)
    hedef = c
    for a in yol[:-1]:
        hedef = hedef[a]
    hedef[yol[-1]] = deger
    h = kurallar.cekim_denetle(c)
    assert any(beklenen in x for x in h), h


def test_duz_aydinlatma_ve_ters_isiksiz_cekim_reddedilir():
    c = copy.deepcopy(IYI)
    c["isiklar"] = [{"rol": "anahtar", "enerji": 3.0, "kamera_aci_derece": 30}]                 # kameranın arkasından güneş
    h = kurallar.cekim_denetle(c)
    assert any("ters ışık" in x for x in h) and any("tek düz güneş" in x for x in h)
    c["isiklar"] = [{"rol": "anahtar", "enerji": 3.0, "kamera_aci_derece": 150}, {"rol": "dolgu", "enerji": 2.0}]
    assert any("dolgu/anahtar" in x for x in kurallar.cekim_denetle(c))


def test_ruzgar_toz_ve_kalabalik_kurallari():
    c = copy.deepcopy(IYI)
    c["fizik"], c["kalabalik"] = [], {"model_varyanti": 1, "zaman_kaydirma": False}
    h = kurallar.cekim_denetle(c)
    assert any("rüzgâr" in x for x in h) and any("toz" in x for x in h) and any("kalabalık" in x for x in h)


def test_uc_ana_set_ve_aksiyonlar_tanimli():
    s = veri.kural("sahne_yonetmeni")["setler"]
    assert set(s) == {"acik_arazi", "kale_surlari", "saray_salonu", "deniz_savasi"}   # Faz-76E: deniz seti
    assert {"kosan_suvari", "yuruyen_ordu", "sancak_dalgalanma"} <= set(s["acik_arazi"]["aksiyonlar"])
    assert {"mancinik_atisi", "sura_yaklasma"} <= set(s["kale_surlari"]["aksiyonlar"])
    assert {"taht", "yuruyus", "isik_huzmeleri", "karar_ani"} <= set(s["saray_salonu"]["aksiyonlar"])
    for ad, x in s.items():   # her setin örnek kamerası kendi kurallarına uyar
        assert x["kamera_ornek"]["lens_mm"] >= 85 and x["kamera_ornek"]["f_stop"] <= 4.0


def _v(**k):
    v = {"id": "insan-01", "kategori": "insan", "dosya": "insan/a.glb", "kaynak_turu": "tarama", "iskelet": True,
         "animasyonlar": ["yuru"]}
    v.update(k)
    return v


def test_varlik_deposu_kurallari():
    """Faz-76B kullanıcı kararı: lisans ayrımı zorunlu değil; teknik kurallar (prosedürel insan/at yok, hareketli, PBR) kalır."""
    assert vd.varlik_denetle(_v()) == []
    assert vd.varlik_denetle(_v(lisans="herhangi")) == [] and vd.varlik_denetle(_v(lisans=None)) == []
    assert any("prosedürel" in x for x in vd.varlik_denetle(_v(kaynak_turu="prosedurel")))
    assert any("hareketsiz" in x for x in vd.varlik_denetle(_v(iskelet=False, animasyonlar=[])))
    assert vd.varlik_denetle(_v(id="at-1", kategori="at", dosya="at/a.glb", iskelet=False, animasyonlar=["dortnala"])) == []
    assert any("proxy" in x for x in vd.varlik_denetle(_v(kaynak_turu="test_proxy")))
    assert vd.varlik_denetle(_v(kaynak_turu="test_proxy"), test_modu=True) == []
    d = {"id": "tas", "kategori": "dokular_pbr", "dosya": "dokular_pbr/tas", "haritalar": {"albedo": "a.png"}}
    assert any("PBR" in x and "normal" in x for x in vd.varlik_denetle(d))


def test_depo_iskeleti_ve_set_hazirligi(tmp_path):
    for k in vd.KATEGORILER + ("yerel",):
        assert (vd.KOK / k).is_dir()
    assert (vd.KOK / "README.md").exists()
    assert vd.set_hazir_mi("acik_arazi", tmp_path)["hazir"] is False
    (tmp_path / "kayit.json").write_text(json.dumps({"varliklar": [_v()]}))
    assert vd.kayit_oku(tmp_path)["varliklar"][0]["id"] == "insan-01"


def test_onizleme_butce_plani():
    gpu = onizleme.kare_plani(5.5, 0.15, 30, 2.0)
    assert gpu["kip"] == "tam_hareket" and len(gpu["kareler"]) == 132 and gpu["tahmini_sn"] <= 30
    p = onizleme.profil("onizleme")
    cpu = onizleme.kare_plani(5.5, p["kare_sn_olcum"], p["hedef_toplam_sn"], p["derleme_sn"], en_cok=p["anahtar_kare"][1])
    assert cpu["kip"] == "anahtar_kare" and cpu["tahmini_sn"] <= 30 and cpu["kareler"][0] == 1 and cpu["kareler"][-1] == 132
    assert 2 <= len(cpu["kareler"]) <= 16
