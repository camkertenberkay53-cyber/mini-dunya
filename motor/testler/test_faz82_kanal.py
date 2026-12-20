"""Faz-82 — kanal hazırlığı: ad config'ten, kanal metinleri, API adımları (sahte istek), otomatik yayın açık."""
import sys
from pathlib import Path

import yaml

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from motor.studyo import kanal_hazirla as kh  # noqa: E402


def test_kanal_adi_ve_altbilgi_configten():
    from motor.anlatim.cizim import kanal
    from motor.studyo import youtube_yukle as yy
    assert kanal()["ad"] == "TARİH SAHNESİ"
    assert "abone" in yy._altbilgi().lower()


def test_kanal_metinleri_ve_gorseller():
    a = yaml.safe_load((KOK / "kanal/kanal.yaml").read_text())
    assert a["ad"] == "Tarih Sahnesi" and len(a["aciklama"]) <= 1000 and len(a["oynatma_listeleri"]) >= 2
    for f in ("profil.png", "banner.jpg", "filigran.png"):
        assert (KOK / "kanal" / f).stat().st_size > 5000
    from PIL import Image
    assert Image.open(KOK / "kanal/banner.jpg").size == (2560, 1440)
    assert Image.open(KOK / "kanal/profil.png").size == (800, 800)


def test_anahtar_kelime_metni_tirnak_ve_sinir():
    m = kh.anahtar_kelime_metni(["tarih", "Osmanlı tarihi"] + ["x" * 60] * 20)
    assert m.startswith('tarih "Osmanlı tarihi"') and len(m) <= 500


def test_hazirla_adimlari_ve_hata_raporu(monkeypatch):
    monkeypatch.setattr(kh.yy, "_kanal_ayari", lambda anahtar: "")   # sahte kanal UC1 (koruma ayrı test)
    for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.setenv(k, "x")
    cagrilar = []

    def istek(yontem, url, token=None, json_=None, veri=None, basliklar=None, **_):
        cagrilar.append((yontem, url.split("?")[0].rsplit("/", 2)[-2:]))
        if "oauth2" in url:
            return {"access_token": "t"}
        if url.endswith("mine=true") and "channels" in url:
            return {"items": [{"id": "UC1", "snippet": {"title": "Eski Ad"}, "brandingSettings": {"channel": {}}}]}
        if "channelBanners" in url:
            return {"url": "https://b"}
        if "watermarks" in url:
            from motor.studyo.youtube_yukle import YuklemeHatasi
            raise YuklemeHatasi("HTTP 403: insufficientPermissions")
        if "playlists" in url and yontem == "GET":
            return {"items": []}
        if "playlists" in url:
            return {"id": "PL" + str(len(cagrilar))}
        if yontem == "PUT":
            assert json_["brandingSettings"]["image"]["bannerExternalUrl"] == "https://b"
            assert json_["brandingSettings"]["channel"]["country"] == "TR"
        return {}
    r = kh.hazirla(istek=istek)
    assert r["mevcut_ad"] == "Eski Ad" and r["durum"] == "kismi"
    assert r["adimlar"]["filigran"].startswith("hata: HTTP 403")
    assert r["adimlar"]["banner_yukle"] == "tamam" and len(r["adimlar"]["oynatma_listeleri"]) == 4
    assert any("Tarih Sahnesi" in x for x in r["elle_yapilacak"])


def test_otomatik_yayin_acik_ve_is_akisi():
    t = yaml.safe_load((KOK / "yayin_takvimi.yaml").read_text())
    assert t["otomatik"]["acik"] is True and t["otomatik"]["gorsel_motoru"] == "anlatim"
    w = yaml.safe_load((KOK / ".github/workflows/kanal_hazirla.yml").read_text())
    assert "workflow_dispatch" in w[True]



def test_faz93_yanlis_kanalda_hicbir_sey_degismez(monkeypatch):
    for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.setenv(k, "x")
    yazma = []

    def istek(yontem, url, token=None, **_):
        if "oauth2" in url:
            return {"access_token": "t"}
        if "channels" in url:
            return {"items": [{"id": "UCbaska", "snippet": {"title": "Başka"}, "brandingSettings": {}}]}
        yazma.append(url)
        return {}
    r = kh.hazirla(istek=istek, eski_sil_oncesi="2026-12-07T00:00:00Z")
    assert r["durum"] == "hata" and "beklenen" in r["neden"] and yazma == []


def test_faz93_ingilizce_kanal_eski_videolar_silinir_yeniler_kalir(monkeypatch):
    for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.setenv(k, "x")
    monkeypatch.setenv("KANAL_AYAR", str(kh.KOK / "kanallar/en/config.yaml"))
    EN = "UCip2ub9dulOE3YeaAgv5R7A"
    silinen, marka = [], {}

    def istek(yontem, url, token=None, json_=None, **_):
        if "oauth2" in url:
            return {"access_token": "t"}
        if "channels?part=contentDetails" in url:
            return {"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "UU1"}}}]}
        if "channels" in url and yontem == "GET":
            return {"items": [{"id": EN, "snippet": {"title": "miniworldtoonstv"}, "brandingSettings": {}}]}
        if "playlistItems" in url:
            return {"items": [
                {"contentDetails": {"videoId": "ESKI1", "videoPublishedAt": "2026-11-21T12:31:42Z"},
                 "snippet": {"channelId": EN, "title": "A Giant Sponge"}},
                {"contentDetails": {"videoId": "YENI1", "videoPublishedAt": "2026-12-07T14:00:00Z"},
                 "snippet": {"channelId": EN, "title": "Thermopylae"}}]}
        if yontem == "DELETE":
            silinen.append(url.split("id=")[1])
        if yontem == "PUT":
            marka.update(json_["brandingSettings"]["channel"])
        if "channelBanners" in url:
            return {"url": "https://b"}
        if "playlists" in url and yontem == "GET":
            return {"items": []}
        if "playlists" in url:
            return {"id": "PL"}
        return {}
    r = kh.hazirla(istek=istek, dizin=kh.KOK / "kanallar/en/kanal", durum=kh.KOK / "yok.json",
                   eski_sil_oncesi="2026-12-07T00:00:00Z")
    assert silinen == ["ESKI1"] and r["adimlar"]["eski_videolari_sil"]["adet"] == 1
    assert marka["country"] == "US" and marka["defaultLanguage"] == "en" and "animated map" in marka["keywords"]
