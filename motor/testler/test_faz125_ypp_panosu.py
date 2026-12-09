"""Faz-125: patron panosu — YPP eşikleri, ölçüm, ilerleme, tahmin, otomatik kararlar."""
from __future__ import annotations

from datetime import date

from motor.studyo import youtube_yukle as yt
from motor.studyo import ypp_panosu as yp


def test_esikler_subat_2027_iki_kat():
    assert yp.esikler(date(2027, 1, 31))["tam"] == {"abone": 1000, "saat": 4000, "shorts_90": 10_000_000}
    assert yp.esikler(date(2027, 2, 1))["tam"] == {"abone": 1000, "saat": 8000, "shorts_90": 20_000_000}
    assert yp.esikler(date(2027, 3, 1))["genis"]["shorts_90"] == 3_000_000


def test_olcum(monkeypatch):
    monkeypatch.setattr(yt, "erisim_jetonu", lambda istek=None: "t")

    def istek(yontem, url, token=None, **_):
        if "/channels?" in url:
            return {"items": [{"statistics": {"subscriberCount": "240", "viewCount": "52000", "videoCount": "40"}}]}
        if "/videos?" in url:
            return {"items": [{"statistics": {"viewCount": "2"}}, {"statistics": {"viewCount": "11"}}]}
        if "metrics=views" in url:
            return {"rows": [["SHORTS", 410000], ["VIDEO_ON_DEMAND", 900]]}
        return {"rows": [["VIDEO_ON_DEMAND", 6000], ["SHORTS", 99999]]}

    durum = {"s-2026-12-08-a": {"durum": "yuklendi", "video_id": "a", "publishAt": "2026-12-08T12:00:00Z"},
             "u-2026-12-06-b": {"durum": "yuklendi", "video_id": "b", "publishAt": "2026-12-06T16:00:00Z"},
             "u-2026-12-09-c": {"durum": "yuklendi", "video_id": "c", "publishAt": "2026-12-09T16:00:00Z"},
             "s-2026-01-01-eski": {"durum": "yuklendi", "video_id": "e", "publishAt": "2026-01-01T12:00:00Z"}}
    o = yp.olc("UCx", durum, istek, date(2026, 12, 14))
    assert o["abone"] == 240 and o["shorts_90"] == 410000 and o["uzun_saat_365"] == 100.0 and o["yukleme_90"] == 3
    assert o["son_uzun_izlenme"] == [2, 11]
    p = yp.ilerleme(o, date(2026, 12, 14))
    assert p["genis"]["abone_yuzde"] == 48.0 and p["genis"]["rota_yuzde"] == 13.7 and not p["genis"]["hazir"]
    k = yp.kararlar("tr", o, durum, [o])
    assert any("Uzun videolar 50" in x for x in k)


def test_analitik_izni_yoksa_uyari(monkeypatch):
    monkeypatch.setattr(yt, "erisim_jetonu", lambda istek=None: "t")

    def istek(yontem, url, token=None, **_):
        if "/channels?" in url:
            return {"items": [{"statistics": {"subscriberCount": "10"}}]}
        raise yt.YuklemeHatasi("HTTP 403 insufficient scope")

    o = yp.olc("UCx", {}, istek, date(2026, 12, 14))
    assert o["abone"] == 10 and o["shorts_90"] is None and "Analytics" in o["uyari"]
    assert any("Analytics izni eksik" in x for x in yp.kararlar("yo", o, {}, [o]))


def test_tahmin_ve_markdown():
    g = [{"tarih": "2026-12-14", "abone": 100}, {"tarih": "2026-12-21", "abone": 150},
         {"tarih": "2026-12-28", "abone": 200}]
    assert yp.tahmin(g, 500) == 6          # haftada 50 abone → 300 kala 6 hafta
    assert yp.tahmin(g[:1], 500) is None
    assert yp.tahmin([{"tarih": "2026-12-14", "abone": 100}, {"tarih": "2026-12-21", "abone": 90}], 500) is None
    o = {"tarih": "2026-12-28", "abone": 200, "shorts_90": 1_234_567, "uzun_saat_365": 50.5, "yukleme_90": 80}
    r = {"tarih": "2026-12-28", "kanallar": {"Bilgi Topu": {"olcum": o, "ilerleme": yp.ilerleme(o, date(2026, 12, 28)),
                                                            "tahmin_500": 6, "tahmin_1000": 16,
                                                            "kararlar": ["Örnek karar."]}}}
    m = yp.markdown(r)
    assert "| Bilgi Topu | 200 | 1.234.567 | 50.5 | 80 |" in m and "6 hf" in m and "Örnek karar." in m
    assert "8.000 saat" in m
