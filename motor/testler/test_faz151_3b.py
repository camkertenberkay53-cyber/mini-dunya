"""Faz-151: 3B çekirdek (izdüşüm/gölgeleme), fay hesapları (W&C 1994), zemin büyütmesi, 3B şehir, dikey düzen."""
import math

import cairo
import numpy as np
import pytest

from motor.anlatim import dikey_duzen as dd
from motor.anlatim import fay3b, gz_ortak, sahneler as sh, sehir3b, uc_boyut as ub


def test_izdusum_perspektif():
    k = ub.Kamera(hedef=(0, 0, 0), yaw=0, pitch=0, uzaklik=100, odak=500, merkez=(250, 250))
    (e, d) = k.izdus([(0, 0, 0), (10, 0, 0), (0, 0, 10), (10, 100, 0)])
    assert np.allclose(e[0], (250, 250)) and d[0] == pytest.approx(100)
    assert e[1][0] == pytest.approx(300) and e[2][1] == pytest.approx(200)     # x sağa, z yukarı
    assert e[3][0] == pytest.approx(275)                                      # iki kat uzakta yarı boy
    k2 = ub.Kamera(hedef=(0, 0, 0), yaw=90, pitch=0, uzaklik=100, odak=500, merkez=(0, 0))
    assert k2.konum == pytest.approx([-100, 0, 0])                            # yaw 90: doğuya bakar


def test_kutu_normalleri_disari_bakar():
    for f in ub.kutu(0, 0, 0, 10, 10, 10, (1, 1, 1)):
        P = f.noktalar
        n = np.cross(P[1] - P[0], P[2] - P[0])
        assert np.dot(n, P.mean(axis=0) - np.array([0, 0, 5])) > 0


def test_fay_hesaplari_wells_coppersmith():
    h = fay3b.fay_hesap(7.4, 15)
    assert h["L"] == pytest.approx(10 ** (-2.44 + 0.59 * 7.4)) and 80 < h["L"] < 90
    assert h["MD"] == pytest.approx(10 ** (-5.46 + 0.82 * 7.4)) and 3.5 < h["MD"] < 4.5
    assert h["W"] == 20.0                                                     # sismojenik kalınlıkla sınırlı
    assert fay3b.kayma(0, 0, h) == pytest.approx(h["MD"])                     # merkez yüzeyde en büyük
    assert fay3b.kayma(h["L"] / 2, 0, h) == 0 and fay3b.kayma(0, h["W"], h) == 0
    assert fay3b.buyutme(1500) == pytest.approx(math.sqrt(2600 / 2000))        # kaya üstünde ≈ 1,14
    assert fay3b.buyutme(250) == pytest.approx(math.sqrt(2600 * 1500 / (2000 * 250)))
    assert fay3b.denetle([{"tur": "fay3b", "buyukluk": 7.4, "kaynak": "k1", "gozlenen": {"kirilma_km": 145}}],
                         {"k1"})                                               # gözlenen değer kaynaksız → ret


def test_sehir3b_veri_ve_olcu():
    x, y = sehir3b.xy(28.9802, 41.0086)
    x2, y2 = sehir3b.xy(28.9741, 41.0256)                                    # Ayasofya → Galata Kulesi ≈ 1,95 km
    assert math.hypot(x2 - x, y2 - y) == pytest.approx(1950, rel=0.06)
    yz = sehir3b.anit_modeli("Ayasofya", 0, 0, 1.0, 1400)
    tepe = max(f.noktalar[:, 2].max() for f in yz)
    assert tepe == pytest.approx(55.5, abs=1.0)                              # kubbe tepesi ≈ 55,6 m
    assert max(f.noktalar[:, 2].max() for f in sehir3b.anit_modeli("Ayasofya", 0, 0, 1.0, 1600)) > tepe  # minareler
    k = sehir3b.konutlar()
    assert len(k) > 500
    s = sh.sahne({"tur": "sehir3b", "sehir": "konstantinopolis"}, 270, 480, 12)
    assert s._yogunluk(1453) < s._yogunluk(1200) < s._yogunluk(560)           # 1453 öncesi seyrelme (tahmin)


def test_dikey_bolgeler_altyaziya_tasmaz():
    b = dd.bolgeler(1080, 1920, True)
    for ad in ("baslik", "ana", "veri"):
        x, y, w, h = b[ad]
        assert y + h <= b["altyazi"][1] + 1e-6
    assert b["ana"][3] >= 0.4 * 1920 and set(dd.GUVEN) == {"olculmus", "hesaplanmis", "tahmin", "temsili"}


@pytest.mark.parametrize("spec", [
    {"tur": "fay3b", "buyukluk": 7.4, "derinlik_km": 15, "zeminler": [{"ad": "ova", "vs": 250, "x_km": -20}],
     "gozlenen": {"kirilma_km": 145}},
    {"tur": "sehir3b", "sehir": "konstantinopolis"},
])
@pytest.mark.parametrize("w,h", [(270, 480), (480, 270)])
def test_cizim(spec, w, h):
    s = sh.sahne(dict(spec), w, h, 8.0)
    for t in (0.2, 4.0, 7.9):
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        s.ciz(cairo.Context(srf), t)
        assert np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)[:, :, :3].std() > 3


def test_anahtar(monkeypatch):
    from motor.anlatim import dunya_istem as di
    from motor.anlatim import uretim as u
    monkeypatch.setenv("FAY_3B", "1")
    monkeypatch.setenv("SEHIR_3B", "1")
    ara = {"kartlar": [{"id": "k1", "guven": "dogrulanmis", "iddia": "x"}]}
    assert "3B FAY" in di.istem("x", ara, "shorts") and "ZAMAN MAKİNESİ 3B" in u.harita_kilavuzu()
    assert '"fay3b"' in gz_ortak.oncelik("dunya") and '"sehir3b"' in gz_ortak.oncelik("tarih")
