"""Faz-87 — harita kalitesi: arazi, küre açılışı, sınır büyümesi, savaş, kuşatma, ticaret, 3B eğim, etiket düzeni,
efekt sesleri ve senaryo entegrasyonu. Coğrafya verisi gerekir (ANLATIM_COGRAFYA ya da önbellek); yoksa atlanır."""
import math

import cairo
import numpy as np
import pytest

from motor.anlatim import cografya as cg
from motor.anlatim import efekt
from motor.anlatim import harita_ek as ek
from motor.anlatim import sahneler as sh
from motor.anlatim import uretim as u


def _veri_var():
    try:
        cg.ne("ne_50m_land")
        cg.devletler_yili(1500)
        return True
    except cg.CografyaHatasi:
        return False


veri = pytest.mark.skipif(not _veri_var(), reason="coğrafya verisi yok")


def _ciz(spec, t, w=540, h=960, sure=8.0):
    s = sh.sahne(spec, w, h, sure)
    srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    s.ciz(cairo.Context(srf), t)
    return s, np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)


def test_homografi_koseleri_tam_ekrana_gerer():
    e = ek.Egim(400, 300)
    for (x, y), (X, Y) in zip(((0, 0), (400, 0), (332, 300), (68, 300)), ((0, 0), (400, 0), (400, 300), (0, 300))):
        px, py = e.ileri(x, y)
        assert abs(px - X) < 1e-6 and abs(py - Y) < 1e-6


def test_alan_metni_ve_yaklasik_alan():
    from shapely.geometry import box
    assert ek.alan_metni(3_800_000) == "≈ 3,8 milyon km²"
    assert ek.alan_metni(450_000) == "≈ 450 bin km²"
    a = ek.alan_km2(box(0, 0, 1, 1))   # ekvatorda 1°×1° ≈ 12.300 km²
    assert 12_000 < a < 12_400


def test_efekt_sesleri_sessiz_degil_ve_sinirli():
    for tur in ("harita", "kure", "davul", "carpisma", "top"):
        x = efekt.uret(tur, 48000)
        assert len(x) > 0 and not np.isnan(x).any()
        assert 0.05 < np.abs(x).max() <= efekt.SEVIYE[tur] + 1e-6
    iz = efekt.yerlestir(48000 * 5, 48000, [(0.0, "kure"), (2.0, "top"), (2.1, "top"), (9.0, "davul")])
    assert iz.shape == (48000 * 5,) and np.abs(iz).max() > 0.1


def test_harita_turu_ve_zenginlestirme():
    sen = {"sahneler": [{"tur": "kanca"},
                        {"tur": "harita", "rotalar": [{"yol": ["A", "B"]}]},
                        {"tur": "harita", "rotalar": [{"yol": ["A", "B"]}]},
                        {"tur": "harita", "savas": {"yer": "Mercidabık"}},
                        {"tur": "harita", "buyume": {"devlet": "Osmanlı", "yillar": [1400, 1500]}}]}
    u.haritalari_zenginlestir(sen)
    h = [s for s in sen["sahneler"] if s["tur"] == "harita"]
    assert h[0]["kure_acilis"] is True and not h[1].get("kure_acilis")
    assert [s["harita_turu"] for s in h] == ["rota", "rota", "savas", "buyume"]
    assert h[1]["egim"] is True   # öncekiyle aynı tür → eğik (farklı görünsün)
    assert h[2]["egim"] is True   # savaş → eğik


@veri
def test_kure_acilisi_once_dunya_sonra_harita():
    spec = {"tur": "harita", "yil": 1516, "kure_acilis": True, "kamera": {"merkez": [34, 34], "genislik_km": 2200},
            "devletler": [{"ad": "Osmanlı"}], "sehirler": [{"ad": "Kahire"}]}
    s, k0 = _ciz(spec, 0.2)
    assert (0.0, "kure") in [(round(t, 1), x) for t, x in s.sesler]
    koyu = (k0[..., :3].max(axis=2) < 50).mean()
    assert koyu > 0.3   # uzay zemini
    _, k1 = _ciz(spec, 5.0)
    assert (k1[..., :3].max(axis=2) < 50).mean() < 0.05   # haritaya geçti


@veri
def test_sinir_buyumesi_bulunmayan_yili_atlar_ve_ses_ekler():
    spec = {"tur": "harita", "yil": 1600, "kamera": {"merkez": [30, 40], "genislik_km": 3600},
            "buyume": {"devlet": "Osmanlı", "yillar": [1250, 1400, 1500, 1600]}}
    s, _ = _ciz(spec, 6.0)
    assert s.buyume and [a["yil"] for a in s.buyume["adimlar"]] == [1400, 1500, 1600]
    assert sum(1 for _, x in s.sesler if x == "davul") == 2


@veri
def test_savas_ve_kusatma_cizilir_ve_sesleri_var():
    savas = {"tur": "harita", "yil": 1516, "egim": True, "kamera": {"merkez": [37.2, 36.4], "genislik_km": 900},
             "devletler": [{"ad": "Osmanlı"}, {"ad": "Memlük", "rakip": True}],
             "savas": {"yer": "Mercidabık", "taraflar": ["Osmanlı", "Memlük"], "kazanan": "Osmanlı", "etiket": "Mercidabık"}}
    s, _ = _ciz(savas, 4.0)
    assert s.savas["kazanan"] == 0
    a, b = (tr["yon"] for tr in s.savas["taraflar"])
    assert abs(abs(math.remainder(a - b, 2 * math.pi)) - math.pi) < 1e-6   # karşı karşıya
    assert {"davul", "carpisma"} <= {x for _, x in s.sesler}
    kus = {"tur": "harita", "yil": 1453, "kamera": {"merkez": [28.6, 41], "genislik_km": 900},
           "kusatma": {"yer": "İstanbul", "kusatan": "Osmanlı", "sonuc": "dustu"}}
    s, _ = _ciz(kus, 6.5)
    assert s.kusatma["dustu"] and sum(1 for _, x in s.sesler if x == "top") >= 3


@veri
def test_dogrulayici_bilinmeyen_savas_yerini_atar_digerlerini_korur():
    sen = {"sahneler": [{"tur": "harita", "yil": 1516, "kamera": {"merkez": [37, 36], "genislik_km": 1200},
                         "sehirler": [{"ad": "Halep"}],
                         "savas": {"yer": "Uydurmakasaba", "taraflar": ["Osmanlı", "Memlük"]},
                         "buyume": {"devlet": "Uydurmadevlet", "yillar": [1400, 1500]}}]}
    atilan = u.sahneleri_dogrula(sen, 540, 960)
    s = sen["sahneler"][0]
    assert s["savas"] is None and s["buyume"] is None and s["sehirler"] == [{"ad": "Halep"}]
    assert any("savas" in x for x in atilan) and any("buyume" in x for x in atilan)


@veri
def test_etiketler_ust_uste_binmez():
    spec = {"tur": "harita", "yil": 1516, "kamera": {"merkez": [36, 36], "genislik_km": 900},
            "sehirler": [{"ad": "Halep"}, {"ad": "Hama"}, {"ad": "Humus"}],
            "isaretler": [{"ikon": "savas", "yer": "Halep", "etiket": "Uzun bir savaş etiketi"}]}
    s = sh.sahne(spec, 540, 960, 8.0)
    srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 540, 960)
    s.ciz(cairo.Context(srf), 7.0)
    kutular = s._yazi_kutulari   # Faz-90: yazı kutuları (engel kutuları ayrı)
    assert s.denetim["yazi_binme"] == 0
    for i, a in enumerate(kutular):
        for b in kutular[i + 1:]:
            ortak = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
            assert ortak < 0.15 * (a[2] - a[0]) * (a[3] - a[1])


def test_kart_sayili_kalemde_simge_yerine_sayi():
    from motor.anlatim import cizim as z
    assert z.sayi_ayir("Y-DNA R1 %50") == ("%50", "Y-DNA R1")
    assert z.sayi_ayir("Doğu Avrasya 60%") == ("60%", "Doğu Avrasya")
    assert z.sayi_ayir("1.000.000 asker") == ("1.000.000", "asker")
    assert z.sayi_ayir("552 yılında kuruldu") == (None, "552 yılında kuruldu")   # yıl: simge kalır
    assert z.sayi_ayir("Demircilik") == (None, "Demircilik")
    s = z.rozet("savas", 120, (0.7, 0.16, 0.15), (1, 1, 1), "%60")
    assert s.get_width() > 120


def test_video_sil_yanlis_videoyu_silmez_ve_gorevi_kuyruga_dondurur(tmp_path, monkeypatch):
    import json
    from motor.studyo import video_sil as v
    from motor.studyo import youtube_yukle as yy
    monkeypatch.setattr(yy, "erisim_jetonu", lambda istek: "t")
    d = tmp_path / "durum.json"
    d.write_text(json.dumps({"u-a": {"durum": "yuklendi", "url": "https://youtu.be/ABC"}, "s-b": {}}))
    cagri = []
    assert v.sil("XYZ", "u-a", d, istek=lambda *a, **k: cagri.append(a))["durum"] == "hata" and not cagri
    r = v.sil("ABC", "u-a", d, istek=lambda *a, **k: cagri.append(a[:2]))
    assert r["durum"] == "tamam" and cagri == [("DELETE", f"{yy.API}/videos?id=ABC")]
    assert list(json.loads(d.read_text())) == ["s-b"]


@veri
def test_faz88_harita_animasyonu_cumle_anlarina_bagli():
    buy = {"tur": "harita", "yil": 1600, "kamera": {"merkez": [30, 40], "genislik_km": 3600},
           "buyume": {"devlet": "Osmanlı", "yillar": [1400, 1500, 1600]}, "_cumle_anlari": [0.0, 2.5, 5.2]}
    s = sh.sahne(buy, 540, 960, 9.0)
    assert s.buyume["baslar"] == [2.5, 5.2]   # her yeni sınır yeni cümleyle açılır
    assert [t for t, x in s.sesler if x == "davul"] == [2.5, 5.2]
    sav = {"tur": "harita", "yil": 1516, "kamera": {"merkez": [37.2, 36.4], "genislik_km": 900},
           "savas": {"yer": "Mercidabık", "taraflar": ["Osmanlı", "Memlük"]}, "_cumle_anlari": [0.0, 3.1, 6.0]}
    s = sh.sahne(sav, 540, 960, 9.0)
    assert s.savas["tc"] == 3.1   # çarpışma ikinci cümleyle


def test_faz88b_tempo_ayari_agir_sesi_hafif_hizlandirir(tmp_path):
    cs = [{"metin": "a" * 120}, {"metin": "b" * 120}]
    sureler = {"S1": {"sure_sn": 10.0, "wav": str(tmp_path / "1.wav")}, "S2": {"sure_sn": 10.0, "wav": str(tmp_path / "2.wav")}}
    oranlar = []

    def hiz(w, oran):
        oranlar.append(oran)
        return 10.0 / oran
    r = {}
    notlar = u.tempo_ayarla(cs, sureler, "uzun", r, hizlandir_fn=hiz)   # 12 kr/sn → 14 hedef, en çok %10
    assert oranlar == [1.10, 1.10] and r["ses_temposu"]["once"] == 12.0 and notlar
    r, oranlar[:] = {}, []
    hizli = {"S1": {"sure_sn": 8.0, "wav": "x"}, "S2": {"sure_sn": 8.0, "wav": "y"}}   # 15 kr/sn: dokunulmaz
    assert u.tempo_ayarla(cs, hizli, "uzun", r, hizlandir_fn=hiz) == [] and oranlar == []


def test_faz88b_yayin_saati_yalniz_planli_videoda_degisir(tmp_path, monkeypatch):
    import json
    from datetime import datetime, timezone
    from motor.studyo import yayin_saati as ys
    from motor.studyo import youtube_yukle as yy
    monkeypatch.setattr(yy, "erisim_jetonu", lambda istek: "t")
    d = tmp_path / "durum.json"
    d.write_text(json.dumps({"u-a": {"durum": "yuklendi", "url": "https://youtu.be/ABCDEFGHIJK"}}))
    cagri = []

    def istek(yontem, url, token, json_=None, **_):
        cagri.append((yontem, json_))
        return {"items": [{"status": {"privacyStatus": "private", "publishAt": "2026-12-06T17:00:00Z",
                                      "uploadStatus": "processed", "selfDeclaredMadeForKids": False}}]}
    simdi = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)
    r = ys.degistir("u-a", "2026-12-06T19:00:00+03:00", d, istek=istek, simdi=simdi)
    assert r["durum"] == "tamam" and r["publishAt"] == "2026-12-06T16:00:00Z"
    gonderilen = cagri[-1][1]["status"]
    assert gonderilen["publishAt"] == "2026-12-06T16:00:00Z" and "uploadStatus" not in gonderilen
    assert json.loads(d.read_text())["u-a"]["publishAt"] == "2026-12-06T16:00:00Z"
    assert ys.degistir("u-a", "2026-12-06T08:00:00+03:00", d, istek=istek, simdi=simdi)["durum"] == "hata"


def test_faz89_harita_yalniz_duzelt_resim_sahnesini_haritaya_cevirir():
    from motor.anlatim import uretim as u
    sen = {"sahneler": [
        {"tur": "kanca", "vurgu_metni": "Bir imparatorluk", "anlatim": [{"metin": "a"}]},
        {"tur": "harita", "yil": 1300, "kamera": {"merkez": [30, 40], "genislik_km": 2000},
         "savas": {"yer": "Bafeus"}, "anlatim": [{"metin": "b"}]},
        {"tur": "gorsel", "gorsel_istemi": "x", "anlatim": [{"metin": "c"}]}]}
    notlar = u.harita_yalniz_duzelt(sen)
    assert len(notlar) == 2
    assert all(s["tur"] == "harita" for s in sen["sahneler"])
    assert sen["sahneler"][0]["kanca_yazi"] == "Bir imparatorluk"
    assert sen["sahneler"][0]["anlatim"] == [{"metin": "a"}]
    assert sen["sahneler"][2]["anlatim"] == [{"metin": "c"}] and "savas" not in sen["sahneler"][2]


def test_faz90_kalabalik_savas_sahnesinde_yazi_binmez():
    spec = {"tur": "harita", "yil": 1071, "kamera": {"merkez": [41, 39.5], "genislik_km": 1400},
            "devletler": [{"ad": "Bizans"}, {"ad": "Selçuklu", "rakip": True}],
            "sehirler": [{"ad": "Malazgirt", "vurgu": True, "konum": [42.53, 39.14]}, {"ad": "Ahlat", "konum": [42.49, 38.75]},
                         {"ad": "Erzurum", "konum": [41.27, 39.9]}, {"ad": "Van", "konum": [43.38, 38.5]}],
            "isaretler": [{"ikon": "kale", "konum": [42.6, 39.3], "etiket": "Malazgirt Kalesi 1071"},
                          {"ikon": "ordu", "konum": [41.4, 39.8], "etiket": "Bizans Ordusu"}],
            "rotalar": [{"yol": [[39.5, 40.2], [41.3, 39.9], [42.4, 39.2]], "tur": "ok", "etiket": "Yürüyüş"}],
            "savas": {"yer": "Malazgirt", "konum": [42.4, 39.1], "etiket": "Malazgirt, 26 Ağustos 1071", "kazanan": 1},
            "sayac": {"deger": "40.000", "etiket": "asker", "ikon": "asker"},
            "anlatim": [{"metin": "a"}, {"metin": "b"}, {"metin": "c"}, {"metin": "d"}]}
    for w, h in ((540, 960), (960, 540)):
        s = sh.sahne(dict(spec), w, h, 10.0)
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        for t in (1.0, 3.0, 4.5, 6.0, 9.0):
            s.ciz(cairo.Context(srf), t)
        assert s.denetim["yazi_binme"] == 0
