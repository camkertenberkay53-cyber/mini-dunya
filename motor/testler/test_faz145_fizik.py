"""Faz-145: fizik simülasyonları — denklemler doğru, aralık denetimi, model kartı, çizim, anahtar."""
import math

import cairo
import numpy as np
import pytest

from motor.anlatim import dunya_istem as di
from motor.anlatim import fizik_sahnesi as fz
from motor.anlatim import sahneler as sh

TS = {"tur": "fizik", "model": "tsunami", "baslik": "x", "derinlik_m": 4000, "genlik_m": 1, "mesafe_km": 600, "kaynak": "k1"}
DP = {"tur": "fizik", "model": "deprem", "baslik": "x", "kaynak": "k1",
      "yerler": [{"ad": "Ankara", "mesafe_km": 330}, {"ad": "İzmit", "mesafe_km": 15}]}


def test_tsunami_denklemleri():
    r = fz.tsunami_coz(TS)
    assert math.isclose(r["c0_kmsa"], math.sqrt(9.81 * 4000) * 3.6)
    assert math.isclose(r["A_kiyi"], (4000 / 10) ** 0.25, rel_tol=1e-6)        # Green yasası, d=10 m
    assert r["d"].min() >= fz.GREEN_EN_SIG and np.all(np.diff(r["t"]) > 0)
    # sabit derinlikli kısımda süre analitik çözüme eşit
    i = np.searchsorted(r["x"], 400_000)
    assert math.isclose(r["t"][i], r["x"][i] / math.sqrt(9.81 * 4000), rel_tol=1e-9)


def test_deprem_denklemleri():
    ys = fz.deprem_coz(DP)
    assert [y["ad"] for y in ys] == ["İzmit", "Ankara"]
    assert math.isclose(ys[1]["sp"], 330 / 3.5 - 330 / 6.0)


def test_aralik_ve_kaynak_denetimi():
    with pytest.raises(fz.FizikHatasi):
        fz.tsunami_coz({**TS, "derinlik_m": 50000})
    with pytest.raises(fz.FizikHatasi):
        fz.deprem_coz({**DP, "yerler": []})
    assert fz.denetle([TS, DP], {"k1"}) == []
    h = fz.denetle([{**TS, "kaynak": None}, {**DP, "yerler": [{"ad": "A", "mesafe_km": 5000}]}], {"k1"})
    assert any("kaynak" in x for x in h) and any("aralık dışı" in x for x in h)
    k = fz.model_karti(TS)
    assert k["varsayimlar"] and k["ciktilar"]["hiz_acik_kmsa"] == 713


@pytest.mark.parametrize("sp", [TS, DP])
@pytest.mark.parametrize("w,h", [(270, 480), (480, 270)])
def test_cizim(sp, w, h):
    s = sh.sahne(dict(sp), w, h, 6.0)
    for t in (0.1, 3.0, 5.9):
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        s.ciz(cairo.Context(srf), t)
        assert np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)[:, :, :3].std() > 5


def test_anahtar(monkeypatch):
    ara = {"kartlar": [{"id": "k1", "guven": "dogrulanmis", "iddia": "x"}]}
    monkeypatch.delenv("FIZIK_SIM", raising=False)
    assert "FİZİK SİMÜLASYONU" not in di.istem("Tsunami nasıl oluşur", ara, "shorts")
    monkeypatch.setenv("FIZIK_SIM", "1")
    assert "FİZİK SİMÜLASYONU" in di.istem("Tsunami nasıl oluşur", ara, "shorts")
