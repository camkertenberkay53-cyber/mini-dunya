"""Faz-136: Bilgi Topu veri sahneleri (nokta / olcek / yazi) — çizim, çakışma, denetim ve senaryo kuralları."""
import cairo
import numpy as np
import pytest

from motor.anlatim import dunya_istem as di
from motor.anlatim import sahneler as sh
from motor.anlatim import veri_sahneleri as vs

ORNEK = [{"tur": "nokta", "baslik": "Dünya 100 kişi olsaydı", "birim": "1 nokta = 82 milyon kişi",
          "gruplar": [{"etiket": "Asya", "deger": 59}, {"etiket": "Afrika", "deger": 18}, {"etiket": "Avrupa", "deger": 9},
                      {"etiket": "Amerika", "deger": 13}, {"etiket": "Okyanusya", "deger": 1}]},
         {"tur": "olcek", "baslik": "En yüksek yapılar", "birim": "m",
          "ogeler": [{"etiket": "Galata", "deger": 67}, {"etiket": "Burj Halife", "deger": 828}]},
         {"tur": "olcek", "ogeler": [{"etiket": "Ay", "deger": 3474}, {"etiket": "Güneş", "deger": 1392700}]},
         {"tur": "yazi", "satirlar": ["1 SAATTE", "1.670 KM"], "vurgu": 1, "alt": "Ekvatorda dönüş hızı"}]


@pytest.mark.parametrize("w,h", [(540, 960), (960, 540)])
@pytest.mark.parametrize("spec", ORNEK)
def test_ciziliyor_ve_altyazi_bolgesi_bos(spec, w, h):
    s = sh.sahne(dict(spec), w, h, 6.0)
    for t in (0.0, 1.5, 5.9):
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        s.ciz(cairo.Context(srf), t)
    a = np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)[:, :, :3].astype(int)
    assert a.std() > 8                                         # boş ekran değil
    if h > w:   # dikeyde alt %25 (yakılan altyazı) yalnız zemin: parlak piksel yok
        assert (a[int(h * 0.78):].max(axis=2) > 200).mean() < 0.002
    assert s.sesler and all(0 <= t_ <= 6.0 for t_, _ in s.sesler)


def test_nokta_toplami_100_ve_olcek_daire_secimi():
    n = vs.Nokta(dict(ORNEK[0]), 540, 960, 6)
    assert sum(g["n"] for g in n.gruplar) == 100 and None not in n.son
    assert not vs.Olcek(dict(ORNEK[1]), 540, 960, 6).daire and vs.Olcek(dict(ORNEK[2]), 540, 960, 6).daire


def test_dunya_denetimi_veri_sahnesi_ister():
    dunya = {"tur": "dunya", "baslik": "x", "etiket": "A | B", "ulkeler": [{"iso": "TR"}], "anlatim": [{"metin": "a"}]}
    h = di.denetle([dict(dunya)] * 6, "shorts")
    assert any("veri sahnesi" in x for x in h)
    h = di.denetle([dict(dunya), dict(ORNEK[0]), dict(dunya), dict(dunya), dict(dunya), dict(dunya)], "shorts")
    assert not any("veri sahnesi" in x for x in h) and not any("geçersiz" in x for x in h)
    h = di.denetle([dict(dunya), dict(ORNEK[0]), dict(ORNEK[3]), dict(dunya), dict(dunya)], "shorts")
    assert any("art arda" in x for x in h)
    assert "VERİ SAHNELERİ" in di.KILAVUZ and "nokta" in di.kullanilan_teknikler([dict(ORNEK[0])])
