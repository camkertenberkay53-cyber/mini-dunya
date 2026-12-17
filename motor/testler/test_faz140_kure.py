"""Faz-140: illüstrasyon küre + akış alanı (Bilgi Topu). Coğrafya verisi yoksa atlanır."""
import cairo
import numpy as np
import pytest

from motor.anlatim import cografya as cg
from motor.anlatim import dunya_istem as di
from motor.anlatim import sahneler as sh


def _veri_var():
    try:
        cg.ne("ne_50m_land")
        cg.ne("ne_50m_admin_0_countries")
        return True
    except cg.CografyaHatasi:
        return False


veri = pytest.mark.skipif(not _veri_var(), reason="coğrafya verisi yok")


@veri
@pytest.mark.parametrize("w,h", [(270, 480), (480, 270)])
def test_kure_ciziliyor_akis_ve_ulke(w, h):
    from motor.anlatim import kure_sahnesi as ks
    spec = {"tur": "kure", "merkez": [35, 39], "merkez_son": [0, 20], "ulkeler": [{"iso": "TR", "etiket": "Türkiye"}],
            "akis": "akinti", "baslik": "Okyanus akıntıları", "panel": [{"baslik": "EN HIZLI", "deger": "2 m/sn"}]}
    s = sh.sahne(spec, w, h, 3.0)
    assert isinstance(s, ks.Kure) and s.ulkeler and s.iz_kara.any()   # akıntı karada çizilmez
    srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    s.ciz(cairo.Context(srf), 2.0)
    a = np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)[:, :, :3].astype(int)
    merkez = a[int(s.cy) - 5:int(s.cy) + 5, int(s.cx) - 5:int(s.cx) + 5]
    assert merkez.mean() > 30                         # küre çizildi (zemin çok koyu)
    if h > w:
        assert (a[int(h * 0.78):].max(axis=2) > 200).mean() < 0.002   # altyazı bölgesi boş


@veri
def test_dunya_tarafinda_kure_kurallari():
    from motor.anlatim import kure_sahnesi as ks
    ko = ks.kara_orani()
    assert ko.shape == (ks.TH, ks.TW) and 0.2 < (ko > 0.5).mean() < 0.4   # dünyanın ~%29'u kara
    assert "kure" in di.DUNYA_TURLERI and "İLLÜSTRASYON DÜNYA" in di.KILAVUZ
    dunya = {"tur": "dunya", "baslik": "x", "etiket": "A | B", "ulkeler": [{"iso": "TR"}], "anlatim": [{"metin": "a"}]}
    h = di.denetle([dict(dunya), {"tur": "kure"}, dict(dunya), {"tur": "kure"}, {"tur": "nokta"}, {"tur": "kure"}], "shorts")
    assert any("en çok 2" in x for x in h)
