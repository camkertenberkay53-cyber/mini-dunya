"""Faz-148: Görsel Zekâ 2 — 7 teknoloji: fizik/veri doğruluğu, kanıt ayrımı, denetim, çizim, anahtarlar."""
import math

import cairo
import numpy as np
import pytest

from motor.anlatim import (akis_motoru, alternatif, cok_olcek, gorunmez, gz_ortak, kayip_sehir,  # noqa: F401
                           sahneler as sh, strateji, zaman_katman)


def test_dipol_alan_cizgisi_formulu():
    x, y = gorunmez.alan_cizgisi(4.0, 0.0)
    r = np.hypot(x, y)
    th = np.arctan2(x, y)
    assert np.allclose(r, 4.0 * np.sin(th) ** 2, atol=1e-9)          # r = L sin²θ
    assert r.max() == pytest.approx(4.0, rel=1e-3)                   # ekvatorda L
    assert gorunmez.manyetopoz(np.array([0.0]))[0] == pytest.approx(gorunmez.MANYETOPOZ_R0)
    radii = [k[1] for k in gorunmez.KATMANLAR]
    assert radii == sorted(radii) and radii[-1] == 6371.0 and radii[1] == 3480.0   # PREM


def test_isinim_bilinen_degerler():
    q = alternatif.isinim(23.44)
    assert q[0, 171] == pytest.approx(541, abs=6)                    # kuzey kutbu, gündönümü (dairesel yörünge)
    assert q[90].mean() == pytest.approx(417, abs=4)                  # ekvator yıllık ortalama
    agirlik = np.cos(np.radians(np.linspace(90, -90, 181)))[:, None]
    assert (q * agirlik).sum() / (agirlik.sum() * q.shape[1]) == pytest.approx(1361 / 4, rel=0.01)   # S0/4
    q0 = alternatif.isinim(0)
    assert q0[0].max() < 1e-6                                         # eğiklik 0: kutup hiç ışık almaz
    g = alternatif.gun_uzunlugu(23.44, np.array([0.0, 66.56, 80.0]))
    assert g[0] == pytest.approx(12, abs=0.01) and g[2] == pytest.approx(24)


def test_buyuk_daire():
    yol = akis_motoru.buyuk_daire(0, 0, 90, 0, n=3)
    assert np.allclose(yol[1], [45, 0], atol=1e-6)
    yol = akis_motoru.buyuk_daire(-74, 40.7, 28.9, 41.0, n=5)        # New York → İstanbul kuzeyden geçer
    assert yol[2][1] > 41.0


def test_strateji_kanit_denetimi():
    sp = {"tur": "strateji", "ordular": [{"ad": "A", "lon": 1, "lat": 1, "kanit": "belgeli", "kaynak": "k9"},
                                         {"ad": "B", "lon": 1, "lat": 1}],
          "kararlar": [{"metin": "x", "kanit": "varsayim"}]}
    h = strateji.denetle([sp], {"k1"})
    assert any("kaynak kartı yok" in x for x in h) and any("'kanit' yok" in x for x in h)
    sp["ordular"] = [{"ad": "A", "lon": 1, "lat": 1, "kanit": "belgeli", "kaynak": "k1"}]
    assert strateji.denetle([sp], {"k1"}) == []


def test_kayip_sehir_paketi_ve_denetim():
    p = kayip_sehir.paketler()["konstantinopolis"]
    lon0, lat0, lon1, lat1 = p["bolge"]
    for y in p["yapilar"]:
        assert lon0 < y["lon"] < lon1 and lat0 < y["lat"] < lat1 and y["konum"] in ("yerinde", "yaklasik")
    assert next(y for y in p["yapilar"] if y["ad"] == "Ayasofya")["yapim"] == 537
    h = gz_ortak.denetle([{"tur": "kayip_sehir", "sehir": "atlantis"},
                          {"tur": "kayip_sehir", "sehir": "konstantinopolis", "vurgu": ["Eyfel"]}], set())
    assert len(h) == 2
    s = sh.sahne({"tur": "kayip_sehir", "sehir": "konstantinopolis", "yil": 1400}, 200, 300, 5)
    assert "Galata Kulesi" in [y["ad"] for y in s.yapilar] and "Süleymaniye" not in [y["ad"] for y in s.yapilar]


def test_zaman_katman_sahip_tahmin_etmez(monkeypatch):
    from shapely.geometry import box
    monkeypatch.setattr(zaman_katman, "kesit", lambda yil, b, d: [(box(0, 0, 1, 1), 0, "A", 1)])
    assert zaman_katman.sahip(1400, (0, 0, 5, 5), ("A",), 0.5, 0.5) == ("A", 0)
    assert zaman_katman.sahip(1400, (0, 0, 5, 5), ("A",), 1.05, 0.5) == (None, None)   # en yakına atamaz


def test_panel_denetimi_ic_ice():
    h = gz_ortak.denetle([{"tur": "panel", "paneller": [{"tur": "kayip_sehir", "sehir": "x"}]}], set())
    assert any("2-4 panel" in x for x in h) and any("panel: sahne 1" in x for x in h)


@pytest.mark.parametrize("spec", [
    {"tur": "gorunmez", "model": "yolculuk", "baslik": "x"},
    {"tur": "alternatif", "model": "eksen_egikligi", "degerler": [0, 23.44, 45, 90]},
    {"tur": "alternatif", "model": "gun_uzunlugu"},
    {"tur": "kayip_sehir", "sehir": "konstantinopolis", "yil": 1450, "vurgu": ["Ayasofya"]},
    {"tur": "panel", "paneller": [{"tur": "gorunmez", "model": "ic_yapi"}, {"tur": "alternatif"}]},
    {"tur": "strateji", "bolge": [20, 40, 30, 45], "katmanlar": ["ordular", "kararlar"],
     "ordular": [{"ad": "A", "lon": 25, "lat": 42, "hedef": [27, 43], "kanit": "varsayim"}],
     "kararlar": [{"metin": "karar", "kanit": "varsayim"}]},
])
@pytest.mark.parametrize("w,h", [(270, 480), (480, 270)])
def test_cizim(spec, w, h, monkeypatch):
    monkeypatch.setattr(strateji, "arazi", lambda b: ([], []))
    monkeypatch.setattr(gz_ortak.Harita, "taban", lambda self, ctx, **k: None)
    s = sh.sahne(dict(spec), w, h, 6.0)
    for t in (0.2, 3.0, 5.9):
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        s.ciz(cairo.Context(srf), t)
        assert np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)[:, :, :3].std() > 3


def test_anahtarlar(monkeypatch):
    from motor.anlatim import dunya_istem as di
    from motor.anlatim import uretim as u
    ara = {"kartlar": [{"id": "k1", "guven": "dogrulanmis", "iddia": "x"}]}
    for a in gz_ortak.ANAHTARLAR.values():
        monkeypatch.delenv(a, raising=False)
    assert "GÖRÜNMEYEN DÜNYA" not in di.istem("x", ara, "shorts") and "STRATEJİ" not in u.harita_kilavuzu()
    for a in gz_ortak.ANAHTARLAR.values():
        monkeypatch.setenv(a, "1")
    d, t = di.istem("x", ara, "shorts"), u.harita_kilavuzu()
    assert all(k in d for k in ("GÖRÜNMEYEN DÜNYA", "ALTERNATİF GELECEK", "CANLI DÜNYA AKIŞI", "ÇOK ÖLÇEKLİ"))
    assert all(k in t for k in ("ZAMAN KATMANLARI", "STRATEJİ LABORATUVARI", "KAYIP ŞEHİR", "Ayasofya"))
