"""Faz-146: Evren Ölçek Motoru — katalog doğruluğu, katalogla çözme, çizerler, kamera, istem."""
import math

import cairo
import numpy as np
import pytest

from motor.anlatim import dunya_istem as di
from motor.anlatim import evren_katalog as ek
from motor.anlatim import olcek_teleskobu as ot
from motor.anlatim import sahneler as sh


def test_katalog_birimleri_ve_kaynaklari():
    for k, (ad, deger, birim, cizer, guven, kaynak) in ek.KATALOG.items():
        assert ot.si(deger, birim, "uzunluk") > 0, k
        assert cizer in ek.CIZERLER and guven in ("olculmus", "yaklasik") and len(kaynak) > 8
    # sabit tanımlar (IAU, CODATA) birebir
    assert ot.si(*ek.KATALOG["dunya_yorungesi"][1:3], "uzunluk") == 2 * 149_597_870_700
    assert math.isclose(ot.si(*ek.KATALOG["gunes"][1:3], "uzunluk"), 2 * 695_700e3)
    # katalog büyükten küçüğe sıralanabilir ve hiçbir çift aynı değil
    vals = sorted(ot.si(v[1], v[2], "uzunluk") for v in ek.KATALOG.values())
    assert all(a < b for a, b in zip(vals, vals[1:]))


def test_katalogla_cozme_model_degerini_yok_sayar():
    sp = {"tur": "teleskop", "nesneler": [{"katalog": "dunya", "deger": 99999, "birim": "km"}, {"katalog": "gunes"}]}
    ns = ot.coz(sp)
    assert ns[0]["si"] == 12742e3 and ns[1]["oran"] == pytest.approx(1391400 / 12742)
    assert ot.denetle([sp], set()) == []                               # katalog → kart gerekmez
    with pytest.raises(ot.OlcekHatasi):
        ot.coz({"tur": "teleskop", "nesneler": [{"katalog": "yok_boyle"}, {"katalog": "gunes"}]})


@pytest.mark.parametrize("cizer", sorted(ek.CIZERLER))
def test_cizerler(cizer):
    srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 200, 200)
    ctx = cairo.Context(srf)
    ek.CIZERLER[cizer](ctx, 100, 180, 120, 1.0)
    ek.CIZERLER[cizer](ctx, 100, 180, 0.5, 1.0)      # piksel altı boyut çökmemeli
    assert np.frombuffer(srf.get_data(), np.uint8).reshape(200, 200, 4)[:, :, 3].max() > 0


@pytest.mark.parametrize("w,h", [(270, 480), (480, 270)])
def test_yolculuk_kadraja_sigar(w, h):
    sp = {"tur": "teleskop", "baslik": "x", "nesneler": [{"katalog": k} for k in ("hidrojen_atomu", "dna", "insan",
                                                                                     "dunya", "samanyolu")]}
    s = sh.sahne(sp, w, h, 11.0)
    for t in np.linspace(0.6, 10.9, 12):
        olc, xm = s._kamera(t)
        assert np.isfinite(olc) and np.isfinite(xm)
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        s.ciz(cairo.Context(srf), float(t))
    # durakta odak nesnesinin en büyük ölçüsü hedef boyutta
    for k, n in enumerate(s.ns):
        olc, xm = s._kamera(0.5 + k * s.dur + 0.2)
        assert n["_boyut"] * olc == pytest.approx(s.hedef, rel=1e-6) and xm == pytest.approx(n["_x"])


def test_istem_katalogu_listeler(monkeypatch):
    ara = {"kartlar": [{"id": "k1", "guven": "dogrulanmis", "iddia": "x"}]}
    monkeypatch.setenv("OLCEK_TELESKOP", "1")
    ist = di.istem("Evren ne kadar büyük", ara, "shorts")
    assert "EVREN ÖLÇEK KATALOĞU" in ist and "samanyolu (Samanyolu)" in ist
