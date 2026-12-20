"""Faz-159: boş sayfa asla görünmez, hiçbir kare durmaz."""
import cairo

from motor.anlatim import video


def _yuzey(w=270, h=480, renk=(0.85, 0.8, 0.7)):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    c = cairo.Context(s)
    c.set_source_rgb(*renk)
    c.paint()
    return s, c


def test_bos_kare_algilanir_ve_doldurulur():
    s, c = _yuzey()
    s.flush()
    assert video.doluluk(s, 270, 480) < video.BOS_ESIK and video.acik_mi(s, 270, 480)
    video.canli_zemin(c, 270, 480, 1.0, acik=True)
    s.flush()
    assert video.doluluk(s, 270, 480) > video.doluluk(_yuzey()[0], 270, 480)


def test_dolu_kare_bos_sayilmaz():
    s, c = _yuzey(renk=(0.1, 0.2, 0.3))
    c.set_source_rgb(0.9, 0.85, 0.6)
    for i in range(12):
        c.rectangle(10 + (i % 4) * 65, 40 + (i // 4) * 140, 40, 90)
    c.fill()
    s.flush()
    assert video.doluluk(s, 270, 480) >= video.BOS_ESIK


def test_sabit_kamera_da_hareket_eder():
    video.DIL["kamera"] = "sabit"
    a, b = video._kamera_olcegi(0.0, 5.0), video._kamera_olcegi(4.0, 5.0)
    assert a != b
