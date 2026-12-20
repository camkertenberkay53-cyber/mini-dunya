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
    assert g.denetle(s, set()) == []   # Faz-155: Shorts'ta en az 2 imza — tek çevirme yetmez (hepsi() ikinciyi yapar)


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


def test_mecaz_bilim_sahnesi_yakalanir():
    yanlis = {"tur": "gorunmez", "model": "manyetik", "baslik": "SAVUNMA VE CAYDIRICILIK KALKANI",
              "anlatim": [{"metin": "Devasa savunma harcamaları Avrupa üzerinde görünmez bir caydırıcılık kalkanı oluşturur."}]}
    dogru = {"tur": "gorunmez", "model": "manyetik", "baslik": "GÖRÜNMEZ KALKAN",
             "anlatim": [{"metin": "Güneş rüzgârını Dünya'nın manyetik alanı saptırır."}]}
    assert g.konu_uyumu(yanlis) and g.konu_uyumu(dogru) is None
    assert any("mecaz" in x for x in g.denetle([yanlis], set()))
    assert g.konu_uyumu({"tur": "deprem_lab", "anlatim": [{"metin": "1999 depreminde fay 7,6 büyüklüğünde kırıldı."}]}) is None


def test_strateji_dar_bolge_acilir():
    from motor.anlatim import strateji as st
    b = st.bolge_genislet((24.9, 35.2, 25.3, 35.4))   # Girit Shorts'undaki Kandiye kutusu
    assert b[2] - b[0] >= 2.6 - 1e-9 and b[3] - b[1] >= 1.7 - 1e-9
    assert abs((b[0] + b[2]) / 2 - 25.1) < 1e-6 and abs((b[1] + b[3]) / 2 - 35.3) < 1e-6
    assert st.bolge_genislet((14, 42, 24, 49)) == (14, 42, 24, 49)


def test_faz155_iki_imza_ve_duz_harita(monkeypatch):
    from motor.anlatim import guc_nehri
    monkeypatch.setenv("ZAMAN_KATMANLARI", "1")
    monkeypatch.setenv("GUC_NEHRI", "1")
    monkeypatch.setattr(guc_nehri, "alan_serisi", lambda a, y0, y1: [(1500, 1e6, "yaklasik")])
    s = _sen() + [{"tur": "harita", "yil": 1517, "kamera": {"merkez": [31, 30], "genislik_km": 1500},
                   "devletler": [{"ad": "Osmanlı"}], "anlatim": [{"metin": "d"}]}]
    assert any(x.startswith("düz harita fazla") for x in g.imza_denetle(s, "shorts", "tarih"))
    notlar = g.imza_yedek_tarih_hepsi(s, 2, 1516)
    turler = [x["tur"] for x in s]
    assert len(notlar) == 2 and "zaman_katman" in turler and "nehir" in turler and turler[0] == "harita"
    assert g.imza_denetle(s, "shorts", "tarih") == []


def test_alternatif_mecaz_yakalanir():
    s = {"tur": "alternatif", "model": "eksen_egikligi", "baslik": "POTSDAM KARARI DEĞİŞSEYDİ?",
         "anlatim": [{"metin": "Liderler 1945'te farklı karar alsaydı bu topraklar Polonya'da kalabilirdi."}]}
    assert g.konu_uyumu(s)
