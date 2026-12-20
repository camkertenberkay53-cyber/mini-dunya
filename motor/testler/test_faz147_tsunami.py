"""Faz-147: gerçek tsunami simülasyonu — sığ su hızı, yansıtıcı kıyı, kütle korunumu, varış, denetim."""
import math

import cairo
import numpy as np
import pytest

from motor.anlatim import fizik_sahnesi as fz
from motor.anlatim import sahneler as sh
from motor.anlatim import tsunami_sim as ts


def _duz_havuz(monkeypatch, derinlik=4000.0, kara_sutun=None):
    def sahte(lon0, lat0, lon1, lat1, coz=0.05):
        W, H = int(round((lon1 - lon0) / coz)), int(round((lat1 - lat0) / coz))
        h = np.full((H, W), derinlik, np.float32)
        if kara_sutun is not None:
            h[:, kara_sutun:] = 0
        return h
    monkeypatch.setattr(ts, "batimetri", sahte)


def test_dalga_hizi_sig_su_hizina_esit(monkeypatch):
    _duz_havuz(monkeypatch)
    sp = {"bolge": [0, -10, 20, 10], "merkez": [10, 0], "genlik_m": 1, "yaricap_km": 30, "sure_saat": 1.0,
          "yerler": [{"ad": "A", "lon": 14.0, "lat": 0.0}]}
    r = ts.coz(sp, nx_en_cok=200)
    c = math.sqrt(9.81 * 4000)                                   # 198 m/s
    d = 4.0 * 111_195                                             # 4° ekvatorda ≈ 445 km
    # eşik (genliğin %1'i) dalga cephesinin önünde yakalanır: kaynak yarıçapı kadar önce varış beklenir
    beklenen = (d - 30_000 * math.sqrt(math.log(100))) / c / 60
    assert r["yerler"][0]["varis_dk"] == pytest.approx(beklenen, rel=0.15)


def test_kiyi_yansitici_ve_kutle_korunur(monkeypatch):
    _duz_havuz(monkeypatch, kara_sutun=150)
    sp = {"bolge": [0, -10, 20, 10], "merkez": [5, 0], "genlik_m": 1, "yaricap_km": 40, "sure_saat": 0.5}
    r = ts.coz(sp, nx_en_cok=200)
    assert np.all(r["kareler"][-1][:, 150:] == 0)                 # karaya su girmez
    assert np.isfinite(r["kareler"][-1]).all() and np.abs(r["kareler"][-1]).max() < 1.0


def test_denetim_ve_kart(monkeypatch):
    _duz_havuz(monkeypatch)
    sp = {"tur": "fizik", "model": "tsunami_harita", "bolge": [0, -10, 20, 10], "merkez": [30, 0], "kaynak": "k1"}
    assert any("dışında" in x for x in fz.denetle([sp], {"k1"}))
    sp["merkez"] = [10, 0]
    sp["sure_saat"] = 0.3
    assert fz.denetle([sp], {"k1"}) == [] and fz.denetle([sp], set())
    k = fz.model_karti(sp)
    assert k["model"] == "tsunami_harita" and any("sığ su" in v for v in k["varsayimlar"])
    with pytest.raises(fz.FizikHatasi):
        fz.model_karti({**sp, "genlik_m": 500})


@pytest.mark.parametrize("w,h", [(270, 480), (480, 270)])
def test_cizim(monkeypatch, w, h):
    _duz_havuz(monkeypatch, kara_sutun=170)
    sp = {"tur": "fizik", "model": "tsunami_harita", "baslik": "x", "bolge": [0, -10, 20, 10], "merkez": [6, 0],
          "genlik_m": 1, "yaricap_km": 40, "sure_saat": 1.2, "kaynak": "k1"}
    s = sh.sahne(sp, w, h, 4.0)
    assert isinstance(s, ts.TsunamiHarita) and s.r is not None
    for t in (0.2, 2.0, 3.9):
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        s.ciz(cairo.Context(srf), t)
        assert np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)[:, :, :3].std() > 5
