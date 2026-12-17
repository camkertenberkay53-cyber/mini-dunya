"""Faz-137: arşiv sahnesi (tarihî portre/minyatür/ferman) — kamu malı eser seçimi, çizim, yedek kart, kurallar."""
import cairo
import numpy as np
from PIL import Image

from motor.anlatim import arsiv_sahnesi as ar
from motor.anlatim import gorsel_paket as gp
from motor.anlatim import sahneler as sh
from motor.anlatim import uretim as u
from motor.anlatim import dunya_istem as di


def _sayfa(baslik, lis, aciklama="", gen=1200):
    return {"title": baslik, "index": 1, "imageinfo": [{"url": "https://x/" + baslik, "thumburl": "https://x/t/" + baslik,
            "width": gen, "mime": "image/jpeg", "extmetadata": {"LicenseShortName": {"value": lis},
                                                               "ImageDescription": {"value": aciklama},
                                                               "Artist": {"value": "Gentile Bellini"}}}]}


def test_commons_eser_yalniz_kamu_mali(tmp_path):
    def api(url):
        return {"query": {"pages": {"1": dict(_sayfa("File:Modern.jpg", "CC BY-SA 4.0"), index=1),
                                    "2": dict(_sayfa("File:Fatih 2015.jpg", "Public domain"), index=2),
                                    "3": dict(_sayfa("File:Mehmed II Bellini.jpg", "Public domain"), index=3)}}}
    getir = lambda url, yol: tmp_path / "e.jpg"
    r = gp.commons_eser("Mehmed II portrait", getir, api)
    assert r and "Mehmed II Bellini" in r[1] and "Public domain" in r[1]


def test_on_hazirlik_arsiv(tmp_path):
    sen = {"sahneler": [{"tur": "arsiv", "ara": "x"}, {"tur": "harita"}]}
    api = lambda url: {"query": {"pages": {"1": _sayfa("File:Eser.jpg", "PD-old")}}}
    atif = gp.on_hazirlik(sen, lambda url, yol: tmp_path / "e.jpg", api)
    assert sen["sahneler"][0]["_dosya"].endswith("e.jpg") and any("Eser.jpg" in a for a in atif)


def test_arsiv_ciziliyor_ve_yedek(tmp_path):
    Image.new("RGB", (900, 1200), (120, 40, 30)).save(tmp_path / "p.jpg")
    for spec in ({"tur": "arsiv", "_dosya": str(tmp_path / "p.jpg"), "tip": "portre", "baslik": "Fatih", "alt": "1480"},
                 {"tur": "arsiv", "tip": "belge", "baslik": "Ferman"}):   # ikincisi: eser yok → yedek kart
        for w, h in ((540, 960), (960, 540)):
            s = sh.sahne(dict(spec), w, h, 5.0)
            srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
            s.ciz(cairo.Context(srf), 3.0)
            a = np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)[:, :, :3]
            assert a.std() > 3
            if h > w:   # altyazı bölgesinde parlak yazı yok
                assert (a[int(h * 0.78):].max(axis=2) > 200).mean() < 0.002


def test_kurallar():
    assert "arsiv" in u.HARITA_TURLERI and "arsiv" in di.DUNYA_TURLERI and "ARŞİV SAHNESİ" in u.HARITA_YALNIZ
    assert isinstance(sh.TURLER["arsiv"](dict(tur="arsiv"), 540, 960, 3), ar.Arsiv)
