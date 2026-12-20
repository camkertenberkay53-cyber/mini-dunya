"""Faz-154: anlamsal kamera harita sahnesini bozmamalı; Güç Nehri tek devlete düşmemeli."""
from motor.anlatim import anlamsal, gz_ortak as g


def test_kamera_uygula_harita_bicimi(monkeypatch):
    monkeypatch.setattr(anlamsal, "sahne_anlami", lambda s, yalniz_acik=True: "olay")
    monkeypatch.setitem(anlamsal.KAMERA_NIYET, "olay", "yaklas")
    s = [{"tur": "harita", "kamera": {"merkez": [95, 46], "genislik_km": 4500}}]
    anlamsal.kamera_uygula(s)
    assert s[0]["kamera"] == {"merkez": [95, 46], "genislik_km": 4500}
    assert s[0]["kamera_son"]["genislik_km"] < 4500 and s[0]["kamera_son"]["merkez"] == [95, 46]


def test_harita_eski_bas_son_bicimini_okur():
    from motor.anlatim import sahneler
    sp = {"tur": "harita", "yil": 600, "kamera": {"bas": {"merkez": [95, 46], "genislik_km": 4500},
                                                   "son": {"merkez": [95, 46], "genislik_km": 2500}}}
    h = sahneler.TURLER["harita"](sp, 540, 960, 5.0)
    assert abs(h.k_bas["merkez"][0] - 95) < 1e-6 and abs(h.k_bas["merkez"][1] - 46) < 1e-6


def test_nehir_tek_devlet_yakalanir():
    s = [{"tur": "nehir", "yil_bas": 550, "yil_son": 750, "devletler": ["Göktürk", "Tang Hanedanlığı", "Uygur"]}]
    assert any("nehir" in x for x in g.denetle(s, set()))
    s[0]["devletler"] = ["Göktürk", "Tang"]
    assert not any("nehir" in x for x in g.denetle(s, set()))
