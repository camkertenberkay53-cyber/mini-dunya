"""Faz-143: Güç Nehri — alan kodla hesaplanır, kaynaksız değer çizilmez, güven seviyeleri, tutarsızlık işareti."""
import cairo
import numpy as np
import pytest

from motor.anlatim import cografya as cg
from motor.anlatim import guc_nehri as gn
from motor.anlatim import sahneler as sh
from motor.anlatim import uretim as u


def _veri_var():
    try:
        cg.devletler_yili(1500)
        return True
    except cg.CografyaHatasi:
        return False


def test_kaynaksiz_deger_cizilmez_ve_disari_uzatilmaz():
    veri = [{"devlet": "Osmanlı", "yil": 1500, "deger": 8, "guven": "tahmin", "kaynak": "k1"},
            {"devlet": "Osmanlı", "yil": 1600, "deger": 22, "guven": "yaklasik", "kaynak": "k2"},
            {"devlet": "Osmanlı", "yil": 1650, "deger": 99, "kaynak": ""},            # kaynaksız → yok
            {"devlet": "Osmanlı", "yil": 1700, "deger": 30, "guven": "olculmus", "kaynak": "uydurma"}]
    seri = gn.veri_serisi(veri, "Osmanlı", {"k1", "k2"})
    assert seri == [(1500, 8.0, "tahmin"), (1600, 22.0, "yaklasik")]
    assert gn.degerde(seri, 1550) == (15.0, "tahmin")      # zayıf olan güven taşınır
    assert gn.degerde(seri, 1450) == (None, None) and gn.degerde(seri, 1650) == (None, None)


def test_senaryo_denetimi():
    ara = {"kartlar": [{"id": "k1", "iddia": "x"}]}
    sen = {"sahneler": [{"tur": "harita", "kanca_yazi": "x", "anlatim": [{"metin": "a", "kartlar": [], "anlam": "olay"}]},
                        {"tur": "nehir", "gosterge": "nufus", "anlatim": [{"metin": "b", "kartlar": [], "anlam": "degisim"}],
                         "veri": [{"devlet": "Osmanlı", "yil": 1600, "deger": 22, "kaynak": "k9"}]}]}
    h = u.senaryo_denetle(sen, ara, "shorts")
    assert any("kaynak kartı olmadan" in x for x in h) and any("'guven' yok" in x for x in h)
    assert "nehir" in u.HARITA_TURLERI and "GÜÇ NEHRİ" in u.NEHIR_ISTEM


@pytest.mark.skipif(not _veri_var(), reason="coğrafya verisi yok")
@pytest.mark.parametrize("w,h", [(270, 480), (480, 270)])
def test_alan_kodla_ve_cizim(w, h):
    seri = gn.alan_serisi("Osmanlı", 1400, 1700)
    assert seri and all(g in ("yaklasik", "belirsiz") for _, _, g in seri)   # sınır verisi asla "ölçülmüş" değil
    spec = {"tur": "nehir", "baslik": "Osmanlı", "yil_bas": 1300, "yil_son": 1700, "devletler": ["Osmanlı", "Bizans"],
            "olaylar": [{"yil": 1453, "etiket": "Fetih", "devlet": "Osmanlı"}]}
    s = sh.sahne(spec, w, h, 4.0)
    srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    s.ciz(cairo.Context(srf), 3.9)
    a = np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)[:, :, :3]
    assert a.std() > 10 and s.degerler.max() > 1e5
    if h > w:
        assert (a[int(h * 0.80):].max(axis=2) > 200).mean() < 0.002


def test_anahtar(monkeypatch):
    monkeypatch.delenv("GUC_NEHRI", raising=False)
    assert "GÜÇ NEHRİ" not in u.harita_kilavuzu() and '"nehir"' not in u.harita_kilavuzu()
    monkeypatch.setenv("GUC_NEHRI", "1")
    assert "GÜÇ NEHRİ" in u.harita_kilavuzu() and '"nehir"' in u.harita_kilavuzu()
