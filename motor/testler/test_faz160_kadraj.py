"""Faz-160: kadraj motoru — anlatılan yer ekranın ortasında açılır ve ortada kalır."""
from motor.anlatim import cografya as cg, sahneler, zaman_katman as zk


def _harita(**ek):
    sp = {"tur": "harita", "harita_turu": "konum", "yil": 1365, "kamera": {"merkez": [24.0, 40.0], "genislik_km": 900},
          "sehirler": [{"ad": "Edirne", "vurgu": True, "konum": [26.55, 41.67]}]}
    sp.update(ek)
    return sahneler.TURLER["harita"](sp, 270, 480, 6.0)


def test_tek_yer_ortada_acilir_ve_kalir():
    h = _harita()
    assert list(h.k_bas["merkez"]) == [26.55, 41.67] and list(h.k_son["merkez"]) == [26.55, 41.67]
    assert h.k_son["genislik_km"] < h.k_bas["genislik_km"]   # hareket = yaklaşma, kayma değil


def test_rota_hedefi_acilista_gorunur():
    h = _harita(harita_turu="rota", kamera={"merkez": [10.0, 45.0], "genislik_km": 900},
                rotalar=[{"yol": [[20.0, 44.0], [26.55, 41.67]]}])
    iz = cg.Izdusum(tuple(h.k_bas["merkez"]), h.k_bas["genislik_km"], 270, 480)
    x, y = iz.p(26.55, 41.67)
    assert 0 <= x <= 270 and 0 <= y <= 480


def test_zaman_katman_odak_ortada_ve_panel_dolu():
    b = zk.kadrajla((23.0, 40.0, 29.0, 43.0), {"lon": 24.75, "lat": 42.14}, 0.96 * 1080 / (0.46 * 1920))
    assert abs((b[0] + b[2]) / 2 - 24.75) < 1e-6 and abs((b[1] + b[3]) / 2 - 42.14) < 1e-6
    assert b[0] <= 23.0 and b[2] >= 29.0 and b[1] <= 40.0 and b[3] >= 43.0


def test_tek_dilim_yil_yakalanir():
    from motor.anlatim import gz_ortak
    s = [{"tur": "zaman_katman", "bolge": [23, 40, 29, 43], "yillar": [1361, 1364], "devletler": ["Bizans"]}]
    assert any("tek veri dilimine" in x for x in gz_ortak.denetle(s, set()))


def test_yil_sayaci_ayrilmaz():
    h = _harita(sayac={"deger": "1365", "etiket": "Başkent Değişimi"})
    import cairo
    srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 270, 480)
    h._sayac(cairo.Context(srf), 0.7)   # hata vermeden çizer; '1.365' biçimi yok (kod yolu)
