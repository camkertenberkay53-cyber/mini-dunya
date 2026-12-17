"""Faz-153: imza sahnesi iki onarım turundan sonra da yoksa (Tarih) güvenli yedek: harita → zaman_katman."""
from motor.anlatim import gz_ortak as g


def _sen():
    return [{"tur": "harita", "yil": 1516, "kamera": {"merkez": [35, 32], "genislik_km": 2400},
             "devletler": [{"ad": "Osmanlı"}, {"ad": "Memlük", "rakip": True}], "anlatim": [{"metin": "a"}]},
            {"tur": "arsiv", "anlatim": [{"metin": "b"}]},
            {"tur": "harita", "yil": 1517, "kamera": {"merkez": [33, 30], "genislik_km": 3000},
             "devletler": [{"ad": "Osmanlı"}], "anlatim": [{"metin": "c"}]}]


def test_yedek_cevirir_ve_kapi_gecer(monkeypatch):
    monkeypatch.setenv("ZAMAN_KATMANLARI", "1")
    s = _sen()
    assert g.imza_eksik_mi(g.imza_denetle(s, "shorts", "tarih"))
    not_ = g.imza_yedek_tarih(s, 1516)
    assert not_ and s[2]["tur"] == "zaman_katman" and s[0]["tur"] == "harita"   # kanca haritası korunur
    z = s[2]
    assert z["anlatim"] == [{"metin": "c"}] and "odak" not in z                   # anlatım korunur, iddia eklenmez
    assert z["devletler"] == ["Osmanlı", "Memlük"]
    assert z["bolge"][0] < 33 < z["bolge"][2] and z["bolge"][1] < 30 < z["bolge"][3]
    assert g.imza_denetle(s, "shorts", "tarih") == [] and g.denetle(s, set()) == []


def test_anahtar_kapaliysa_dokunmaz(monkeypatch):
    monkeypatch.setenv("ZAMAN_KATMANLARI", "0")
    s = _sen()
    assert g.imza_yedek_tarih(s, 1516) is None and s[2]["tur"] == "harita"


def test_akis_hedefli_onarim_sonra_yedek(monkeypatch):
    from motor.anlatim import uretim as ur
    monkeypatch.setenv("ZAMAN_KATMANLARI", "1")
    monkeypatch.setattr(ur, "tarz", lambda: "harita")
    cagri = []
    monkeypatch.setattr(ur, "_gemini_json", lambda g_, ist, ad, ek=None: (cagri.append(ad), {"sahneler": _sen()})[1])
    monkeypatch.setattr(ur, "senaryo_denetle", lambda sen, *a, **k: g.imza_denetle(sen["sahneler"], "shorts", "tarih"))
    monkeypatch.setattr(ur, "senaryo_istemi", lambda *a, **k: "x")
    for ad in ("anma_ek", "bolum_kurali", "geri_besleme_ek"):
        monkeypatch.setattr(ur, ad, lambda *a, **k: "")
    sen = ur._sahneli_senaryo(None, "konu", {"kartlar": []}, "shorts")
    assert cagri == ["anlatim_senaryo", "anlatim_onarim", "anlatim_imza"]
    assert any(s_["tur"] == "zaman_katman" for s_ in sen["sahneler"])
