"""Faz-96 — 'Ya Olsaydı? / Dünyanın En…' kanalı: uydu haritası sahnesi, senaryo kapısı, gündem slotu (ağsız)."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import cairo
import pytest
from PIL import Image

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from motor.anlatim import dunya_istem  # noqa: E402
from motor.anlatim import yaolsaydi as yo  # noqa: E402
from motor.studyo import gundem  # noqa: E402
from motor.studyo import kuyruk_yoneticisi as kq  # noqa: E402


@pytest.fixture(autouse=True)
def agsiz(monkeypatch, tmp_path):
    from shapely.geometry import box
    doku = tmp_path / "doku.jpg"
    Image.new("RGB", (720, 360), (30, 80, 140)).save(doku)
    monkeypatch.setenv("UYDU_DOKU", str(doku))
    yo.doku_yolu.cache_clear()
    yo._doku.cache_clear()
    monkeypatch.setattr(yo, "ulke_verisi", lambda: {"TR": {"geo": box(26, 36, 45, 42), "ad": "Türkiye"},
                                                    "GB": {"geo": box(-6, 50, 2, 58), "ad": "Birleşik Krallık"},
                                                    "RU": {"geo": box(30, 45, 180, 75), "ad": "Rusya"}})

    def bayrak(iso, boy):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, boy, boy)
        c = cairo.Context(s)
        c.set_source_rgb(0.8, 0.1, 0.1)
        c.paint()
        return s
    monkeypatch.setattr(yo, "bayrak", bayrak)
    monkeypatch.setattr(yo, "bayrak_rengi", lambda iso: (0.8, 0.1, 0.1))


def test_dunya_sahnesi_butun_ogelerle_cizilir():
    spec = {"tur": "dunya", "etiket": "TAKAS | TÜRK – İNGİLİZ", "baslik": "Yer değiştirseler?",
            "ulkeler": [{"iso": "TR"}, {"iso": "GB"}], "tasi": {"iso": "GB", "hedef": [35, 39]},
            "toplar": [{"iso": "TR", "konum": [33, 39], "ifade": "kizgin", "sapka": "asker"}],
            "oklar": [{"yol": [[30, 40], [35, 41], [40, 40]], "ikon": "tank"}],
            "noktalar": [{"konum": [143.2, 63.46], "etiket": "Oymyakon", "deger": "-71,2 °C", "ikon": "kar"}],
            "rozetler": [{"ikon": "insan", "deger": "500", "konum": [40, 38]}],
            "sira": {"no": 3, "baslik": "Filipinler", "alt": "yıllık deprem", "deger": "1471"},
            "takvim": {"bas": 1, "son": 70, "etiket": "GÜN"}, "carpisma": [40, 40], "_cumle_anlari": [0.0, 1.5, 3.0]}
    s = yo.Dunya(spec, 270, 480, 5.0)
    srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 270, 480)
    for t in (0.0, 0.05, 1.0, 2.5, 4.9):
        s.ciz(cairo.Context(srf), t)


def test_otomatik_kadraj_ulke_ve_tasimayi_icine_alir():
    k = yo.Dunya._otomatik_kadraj({"ulkeler": [{"iso": "TR"}], "tasi": {"iso": "TR", "hedef": [140, 63]}}, 1080, 1920)
    assert 60 < k["merkez"][0] < 110 and k["genislik_km"] > 5000


def test_dunya_kapisi():
    iyi = [{"tur": "dunya", "baslik": "x", "etiket": "A | B", "ulkeler": [{"iso": "TR"}],
            "toplar": [{"iso": "TR", "konum": [33, 39]}], "anlatim": [{"metin": "a"}, {"metin": "b"}]}]
    assert dunya_istem.denetle(iyi, "shorts") == []
    kotu = [{"tur": "harita", "ulkeler": [{"iso": "XX"}], "anlatim": [{"metin": "a"}, {"metin": "b"}]}]
    h = " | ".join(dunya_istem.denetle(kotu, "shorts"))
    assert "'dunya' değil" in h and "baslik" in h and "ISO" in h and "tek öğe" in h


def test_gundem_slotu_ve_uzun_yok():
    t = kq.takvim_oku(KOK / "kanallar/yo/yayin_takvimi.yaml")
    t["otomatik"]["acik"] = True
    h = kq.havuz_oku(KOK / "kanallar/yo/konu_havuzu.yaml")
    gs = kq.birlestir(t, {}, h, datetime(2026, 12, 8, 6, tzinfo=timezone.utc))
    assert all(g["mod"] == "shorts" for g in gs)
    gun = [g for g in gs if g["yayin_tarihi_saati"].startswith("2026-12-08")]
    assert [g["konu"] for g in gun][0] == "@gundem" and gun[1]["konu"] != "@gundem"


def test_gundem_rss_ve_konu_secimi(monkeypatch):
    rss = b"""<?xml version="1.0"?><rss xmlns:ht="https://trends.google.com/trending/rss"><channel>
    <item><title>japonya</title><ht:approx_traffic>10K+</ht:approx_traffic>
    <ht:news_item><ht:news_item_title>Japonya'da deprem</ht:news_item_title></ht:news_item></item></channel></rss>"""

    def getir(url, zaman_asimi=20):
        if "trends" in url:
            return rss
        return b'{"items": [{"articles": [{"article": "Oymyakon", "views": 900}]}]}'
    assert gundem.trendler(getir)[0]["baslik"] == "japonya"
    from motor.anlatim import uretim
    istemler = []
    monkeypatch.setattr(uretim, "_gemini_json", lambda g, istem, adim, b: istemler.append(istem) or
                        {"konu": "Japonya aslında ne kadar uzun", "gundem": "japonya"})
    r = gundem.konu_sec(object(), ["Eski konu"], getir)
    assert r["konu"] == "Japonya aslında ne kadar uzun" and "Oymyakon" in istemler[0] and "Eski konu" in istemler[0]
    r = gundem.konu_sec(object(), ["Japonya aslında ne kadar uzun"], getir)   # tekrar → yok
    assert r["konu"] is None
