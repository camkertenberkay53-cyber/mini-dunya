"""Faz-144: Ölçek Teleskobu — birim çevirisi, oran doğrulaması, boyut karışmaması, çipler, anahtar."""
import math

import cairo
import numpy as np
import pytest

from motor.anlatim import dunya_istem as di
from motor.anlatim import olcek_teleskobu as ot
from motor.anlatim import sahneler as sh

SP = {"tur": "teleskop", "baslik": "x", "boyut": "uzunluk", "nesneler": [
    {"ad": "Dünya", "deger": 12742, "birim": "km", "kaynak": "k1"},
    {"ad": "İnsan", "deger": 1.7, "birim": "m", "kaynak": "k1"},
    {"ad": "Güneş", "deger": 1392700, "birim": "km", "kaynak": "k2", "guven": "yaklasik", "oran": 109}]}


def test_cevirme_ve_oran():
    ns = ot.coz(SP)
    assert [n["ad"] for n in ns] == ["İnsan", "Dünya", "Güneş"]          # küçükten büyüğe
    assert ns[1]["si"] == 12742e3 and math.isclose(ns[2]["oran"], 1392700 / 12742)
    assert ot.si(1, "ışık yılı", "uzunluk") == 9.4607304725808e15
    assert math.isclose(ot.capa(math.pi, "alan"), 2.0) and math.isclose(ot.capa(4 / 3 * math.pi, "hacim"), 2.0)
    kayit = "\n".join(ot.hesap_kaydi(SP))
    assert "Güneş / Dünya" in kayit and "×109.3" in kayit


def test_yanlis_oran_ve_birim_reddedilir():
    with pytest.raises(ot.OlcekHatasi):
        ot.coz({**SP, "nesneler": SP["nesneler"][:2] + [{**SP["nesneler"][2], "oran": 150}]})
    with pytest.raises(ot.OlcekHatasi):   # alan birimi uzunluk sahnesinde
        ot.coz({**SP, "nesneler": SP["nesneler"][:2] + [{"ad": "Türkiye", "deger": 783562, "birim": "km²"}]})
    h = ot.denetle([{**SP, "nesneler": SP["nesneler"][:2] + [{"ad": "Ay", "deger": 3474, "birim": "km"}]}], {"k1"})
    assert any("kaynak kartı" in x for x in h)
    assert ot.denetle([SP], {"k1", "k2"}) == []


def test_oran_yazi():
    assert ot.oran_yazi(109.3) == "109" and ot.oran_yazi(5205.3) == "5.205" and ot.oran_yazi(8.19e8) == "8,2·10⁸"


@pytest.mark.parametrize("w,h", [(270, 480), (480, 270)])
def test_cizim_ve_cipler(w, h):
    s = sh.sahne(dict(SP), w, h, 8.0)
    for t in (0.2, 2.5, 5.0, 7.9):
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        s.ciz(cairo.Context(srf), t)
        a = np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)
        assert a[:, :, :3].std() > 5
    # odakta Güneş varken İnsan piksel altında → temsilî
    olc = s._olcek(7.9)
    assert ot.capa(1.7, "uzunluk") * olc < ot.EN_KUCUK_PX


def test_anahtar(monkeypatch):
    ara = {"kartlar": [{"id": "k1", "guven": "dogrulanmis", "iddia": "x"}]}
    monkeypatch.delenv("OLCEK_TELESKOP", raising=False)
    assert "ÖLÇEK TELESKOBU" not in di.istem("Güneş ne kadar büyük", ara, "shorts")
    monkeypatch.setenv("OLCEK_TELESKOP", "1")
    assert "ÖLÇEK TELESKOBU" in di.istem("Güneş ne kadar büyük", ara, "shorts")
