"""Faz-128: görsel paket — uydudan yere iniş, Commons fotoğrafı, belge, damga, yangın, eski harita (ağsız)."""
from __future__ import annotations

import cairo
import numpy as np
from PIL import Image

from motor.anlatim import gorsel_paket as gp


def _getir(url, yol):
    yol.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.full((256, 256, 3), 90, "uint8")).save(yol)
    return yol


def test_karo_matematigi_ve_mozaik(tmp_path, monkeypatch):
    monkeypatch.setattr(gp, "ONBELLEK", tmp_path)
    x, y = gp.karo_xy(-1.76, 43.34, 13)
    lon, lat = gp.karo_lonlat(x, y, 13)
    assert abs(lon + 1.76) < 1e-6 and abs(lat - 43.34) < 1e-6
    yol, (lon0, lat0, lon1, lat1) = gp.s2_mozaik(-1.76, 43.34, 13, 4, _getir)
    assert Image.open(yol).size == (1024, 1024) and lon0 < -1.76 < lon1 and lat0 < 43.34 < lat1
    assert gp.s2_mozaik(0, 0, 9, 2, lambda u, y: None) is None   # karo inmezse katman yok
    acik, tam = gp.yakin_esik((lon0, lat0, lon1, lat1), 1080 / 1920)
    assert 0 < tam < acik < (lon1 - lon0) * 111.32


def test_commons_lisans_ve_kisi_suzgeci(tmp_path, monkeypatch):
    monkeypatch.setattr(gp, "ONBELLEK", tmp_path)

    def sayfa(i, baslik, lis, mime="image/jpeg", w=1200, aciklama=""):
        return {"index": i, "title": baslik, "imageinfo": [{"thumburl": f"https://x/{i}.jpg", "mime": mime, "width": w,
                "extmetadata": {"LicenseShortName": {"value": lis}, "Artist": {"value": "<a>Ahmet</a>"},
                                "ImageDescription": {"value": aciklama}}}]}

    d = {"query": {"pages": {"1": sayfa(1, "File:Bunker.jpg", "CC BY-NC-SA 4.0"),
                             "2": sayfa(2, "File:Portrait of general.jpg", "Public domain"),
                             "3": sayfa(3, "File:Small.jpg", "CC0", w=300),
                             "4": sayfa(4, "File:Alp bunker.jpg", "CC BY-SA 4.0")}}}
    yol, atif = gp.commons_foto("swiss bunker", _getir, api=lambda u: d)
    assert yol.exists() and atif == "Alp bunker.jpg — Ahmet, CC BY-SA 4.0 (Wikimedia Commons)"
    assert gp.commons_foto("x", _getir, api=lambda u: {"query": {"pages": {"1": sayfa(1, "File:A.jpg", "CC BY-ND")}}}) is None


def test_on_hazirlik_sinirlar(tmp_path, monkeypatch):
    monkeypatch.setattr(gp, "ONBELLEK", tmp_path)
    monkeypatch.setattr(gp, "commons_foto", lambda q, g, a: (tmp_path / "f.jpg", f"{q} — x, CC0 (Wikimedia Commons)"))
    sen = {"sahneler": [{"tur": "dunya", "foto": [{"ara": f"a{i}", "konum": [0, 0]} for i in range(3)],
                         "belge": {"baslik": "B"}, "bilgi_karti": {"baslik": "K"}, "yakin": {"konum": [1, 1]}}
                        for _ in range(3)]}
    atif = gp.on_hazirlik(sen, _getir)
    assert sum(len(s["foto"]) for s in sen["sahneler"]) == 4
    assert sum(1 for s in sen["sahneler"] if s.get("yakin")) == 2 and "_katmanlar" in sen["sahneler"][0]["yakin"]
    assert all("belge" not in s for s in sen["sahneler"])
    assert gp.S2_ATIF in atif and any("a0" in a for a in atif)


def test_cizimler_hatasiz():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 540, 960)
    c = cairo.Context(s)
    gp.eski_gorunum(c, 540, 960)
    assert gp.yil_cipi(c, 20, 100, 0.5, "1815", 1.0)[2] > 20
    assert gp.damga(c, 270, 400, 0.5, "HEPSİ ÇÖKTÜ", 1.0) is not None
    assert gp.belge(c, 270, 300, 0.5, 360, "İŞGAL PLANI", "1940", 1.0) is not None
    gp.alevler(c, [(100, 100), (200, 200)], 0.5, 1.0, 1.0)
    y = cairo.ImageSurface(cairo.FORMAT_ARGB32, 160, 120)
    assert gp.polaroid(c, y, 270, 600, 0.5, 1.0, 0.05, "Bern") is not None
