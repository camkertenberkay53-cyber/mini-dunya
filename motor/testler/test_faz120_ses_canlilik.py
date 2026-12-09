"""Faz-120: konuşan countryball (dudak senkronu), iki sesli diyalog, dünya sahnesi efekt sesleri."""
from __future__ import annotations

import math

import cairo
import numpy as np
import soundfile as sf

from motor.anlatim import efekt, seslendir
from motor.anlatim import uretim as ur


def test_yeni_efektler_sentezlenir():
    for tur in ("vuus", "pop", "darbe", "gumbur"):
        x = efekt.uret(tur, 24000)
        assert len(x) > 1000 and 0 < np.abs(x).max() <= efekt.SEVIYE[tur] + 1e-4


def test_pop_seyreltme_daha_sik():
    iz = efekt.yerlestir(24000 * 3, 24000, [(0.5, "pop"), (0.75, "pop"), (0.8, "pop")])
    assert np.abs(iz[int(0.75 * 24000):int(0.79 * 24000)]).max() > 0   # 0,25 sn sonra ikinci pop çalar


def test_konusmacilar_duzeltilir():
    sen = {"sahneler": [
        {"toplar": [{"iso": "TR"}], "anlatim": [{"metin": "kanca", "konusan": "TR"}, {"metin": "a", "konusan": "tr"}]},
        {"toplar": [{"iso": "GR"}], "anlatim": [{"metin": "b", "konusan": "TR"}, {"metin": "c", "konusan": "anlatici"}]},
    ]}
    notlar = ur.konusmacilari_duzelt(sen)
    a = [c for s in sen["sahneler"] for c in s["anlatim"]]
    assert "konusan" not in a[0]            # ilk cümle anlatıcının kancası
    assert a[1]["konusan"] == "TR"
    assert "konusan" not in a[2] and notlar  # sahnede TR topu yok
    assert "konusan" not in a[3]


def test_konusmaci_sesleri_ve_parcalar():
    cs = [{"id": "S1", "metin": "Anlatıcı."}, {"id": "S2", "metin": "Hey!", "konusan": "TR"},
          {"id": "S3", "metin": "Hayır!", "konusan": "GR"}, {"id": "S4", "metin": "Anlatıcı yine."}]
    sesler = seslendir.konusmaci_sesleri(cs, "Puck")
    assert sesler["TR"] != "Puck" and sesler["TR"] != sesler["GR"]
    assert [len(p) for p in seslendir._parcalar(cs)] == [1, 1, 1, 1]


def test_seslendirme_top_sesiyle_istek(tmp_path):
    cagri = []

    def istek(metin, ses, uslup, ham):
        cagri.append((metin, ses, uslup))
        sr = 24000
        n = int(len(metin) / 14 * sr) + 1
        sf.write(str(ham), (np.sin(np.arange(n) / 5) * 0.3).astype("float32"), sr)
        return "m"

    cs = [{"id": "S1", "metin": "Bu bir anlatım cümlesidir, oldukça uzun."},
          {"id": "S2", "metin": "Hey, burası benim toprağım!", "konusan": "TR"}]
    out = seslendir._tek_model(cs, tmp_path, "m", "Charon", "belgesel", istek, False, lambda s: None)
    assert cagri[0][1] == "Charon" and cagri[1][1] == "Puck" and cagri[1][2] == seslendir.TOP_USLUBU
    assert out["S2"]["ses"] == "Puck"


def test_konusma_zarfi(tmp_path):
    sr = 24000
    t = np.arange(sr) / sr
    x = (np.sin(2 * np.pi * 200 * t) * (t < 0.5)).astype("float32")
    sf.write(str(tmp_path / "a.wav"), x, sr)
    cs = [{"id": "S1", "bas": 1.0, "sure": 1.0}]
    z = ur.konusma_zarfi(cs, {"S1": {"wav": str(tmp_path / "a.wav")}}, 3.0)
    assert max(z[:25]) == 0 and max(z[32:44]) > 0.6 and max(z[50:]) < 0.2


def test_agiz_cizimi_ve_dunya_sesleri():
    from motor.anlatim import yaolsaydi as yo
    s = yo.cairo.ImageSurface(cairo.FORMAT_ARGB32, 200, 200)
    ctx = cairo.Context(s)
    for a in (0.0, 0.5, 1.0):
        yo._agiz_ciz(ctx, 100, 100, 60, "mutlu", a)
    # dünya sahnesi: konuşmacı seçimi (sahte nesneyle; uydu dokusu gerektirmez)
    d = yo.Dunya.__new__(yo.Dunya)
    d.ses_zarfi = [0.8] * 300
    d.konusma = [{"bas": 0.0, "son": 2.0}, {"bas": 2.0, "son": 4.0, "konusan": "GR"}]
    d.diyalog = True
    tr, gr = {"iso": "TR", "bas": 0.1}, {"iso": "GR", "bas": 0.5}
    assert d._agiz(tr, 1.0, [tr, gr]) == 0.0           # diyalog videosunda anlatıcı cümlesi: kimse konuşmaz
    assert d._agiz(gr, 3.0, [tr, gr]) == 0.8 and d._agiz(tr, 3.0, [tr, gr]) == 0.0
    d.diyalog = False
    assert d._agiz(gr, 1.0, [tr, gr]) == 0.8 and d._agiz(tr, 1.0, [tr, gr]) == 0.0   # en son beliren söyler
    assert math.isclose(d._agiz(gr, 20.0, [tr, gr]), 0.0)


def test_istemde_diyalog_kurali():
    from motor.anlatim import dunya_istem as di
    x = di.istem("Türkiye ile Yunanistan savaşsa", {"kartlar": [{"id": "C1", "guven": "kesin", "iddia": "x"}]}, "shorts")
    assert '"konusan"' in x and "KONUŞAN COUNTRYBALL" in x


def test_tarih_sahnesi_ciddi_uslup(monkeypatch):
    """Faz-121: Tarih Sahnesi istemi ciddi tarih üslubu taşır, countryball sunmaz; dünya sahnesinde pop sesi yok."""
    monkeypatch.setenv("ANLATIM_TARZ", "karma")
    x = ur.senaryo_istemi("Mohaç Savaşı", {"kartlar": [{"id": "C1", "guven": "kesin", "iddia": "x"}]}, "shorts")
    assert "TARİH KANALI" in x and "Espri" in x
    assert '"toplar"' not in ur.ortak_araclar_istemi("shorts")
    from motor.anlatim import yaolsaydi as yo
    d = yo.Dunya.__new__(yo.Dunya)
    d.s, d.sure = {"_ciddi": True}, 5.0
    d.toplar, d.noktalar, d.rozetler, d.oklar, d.ordular = [], [{"bas": 1.0}], [], [], []
    d.isgal = d.tasi = d.carpisma = None
    assert [t for _, t in d._ses_olaylari()] == ["vuus"]
    d.s = {}
    assert "pop" in [t for _, t in d._ses_olaylari()]
