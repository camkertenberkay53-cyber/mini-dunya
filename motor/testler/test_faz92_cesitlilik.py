"""Faz-92 — çeşitlilik motoru, hashtagsiz meta, haftalık rapor, renk körü palet, yazı sınırı (ağsız)."""
import sys
from datetime import datetime, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from motor.anlatim import cizim as z  # noqa: E402
from motor.anlatim import uretim as u  # noqa: E402
from motor.studyo import haftalik_rapor as hr  # noqa: E402
from motor.studyo import youtube_yukle as yt  # noqa: E402

ARA = {"kartlar": [{"id": "C1", "guven": "dogrulanmis", "iddia": "x"}]}


def test_cesitlilik_belirlenimci_ve_konuya_gore_degisir():
    a, b = u.cesitlilik("Mohaç", "shorts"), u.cesitlilik("Mohaç", "shorts")
    assert a == b
    secimler = {tuple(u.cesitlilik(k, "shorts")[x] for x in ("kanca", "aci", "kapanis"))
                for k in ("Mohaç", "Talas", "Kadeş", "Malazgirt", "Piri Reis", "Çaldıran", "Viyana", "Preveze")}
    assert len(secimler) >= 6
    ist = u.senaryo_istemi("Talas", ARA, "shorts")
    assert "ÖZGÜN KURGUSU" in ist and "yorumda cevaplayacağı" in ist


def test_hashtag_cikarilir():
    assert yt.hashtagsiz("Mohaç'ta ne oldu? #Shorts #tarih") == "Mohaç'ta ne oldu?"
    assert yt.hashtagsiz("1. bölüm #1 değil, C# kalır") .startswith("1. bölüm")
    assert "#" not in yt.yedek_meta("Mohaç", "shorts", None)["baslik"]


def test_renk_koru_palet_kirmizi_yesil_yok():
    def yesil(c):
        return c[1] > c[0] + 0.1 and c[1] > c[2] + 0.05
    assert not any(yesil(c) for c in z.DEVLET_RENKLERI)
    assert not any(yesil(z.ADLI_RENK[k]) for k in ("macaristan", "safevi", "rusya"))


def test_haftalik_rapor_maliyet_ve_istatistik():
    durum = {"tr": {
        "s-2026-12-06-mohac": {"durum": "yuklendi", "video_id": "AAA", "url": "u1", "guncelleme": "2026-12-06T18:10:00+00:00",
                               "maliyet": {"tl": 2.21}, "tarz": "harita"},
        "u-2026-12-06-gokturk": {"durum": "yuklendi", "video_id": "BBB", "url": "u2", "publishAt": "2026-12-06T16:00:00Z",
                                 "maliyet": {"tl": 344.0}},
        "s-2026-11-01-eski": {"durum": "yuklendi", "video_id": "CCC", "publishAt": "2026-11-01T12:00:00Z"},
        "s-2026-12-09-gelecek": {"durum": "yuklendi", "video_id": "DDD", "publishAt": "2026-12-09T12:00:00Z"}}}

    def istek(yontem, url, token=None, **k):
        if "oauth2" in url:
            return {"access_token": "t"}
        if "/videos?" in url:
            return {"items": [{"id": "AAA", "statistics": {"viewCount": "1500", "likeCount": "40", "commentCount": "7"}},
                              {"id": "BBB", "statistics": {"viewCount": "500"}}]}
        raise yt.YuklemeHatasi("HTTP 403: insufficient scope")

    import os
    os.environ.update(YOUTUBE_CLIENT_ID="a", YOUTUBE_CLIENT_SECRET="b", YOUTUBE_REFRESH_TOKEN="c")
    md, veri = hr.rapor(durum, istek=istek, simdi=datetime(2026, 12, 7, 9, tzinfo=timezone.utc))
    assert veri["ozet"]["video"] == 2 and veri["ozet"]["izlenme"] == 2000
    assert veri["ozet"]["maliyet_tl"] == 346.21 and veri["ozet"]["en_iyi"] == "s-2026-12-06-mohac"
    assert "Analytics izni" in md and "1.500" in md


def test_shorts_aciklamasi_son_uzun_videoya_baglanir():
    from motor.studyo import yayin_isi as yi
    durum = {"u-2026-12-03-a": {"durum": "yuklendi", "url": "U1", "publishAt": "2026-12-03T16:00:00Z"},
             "u-2026-12-06-b": {"durum": "yuklendi", "url": "U2", "publishAt": "2026-12-06T16:00:00Z"},
             "u-2026-12-09-c": {"durum": "yuklendi", "url": "U3", "publishAt": "2026-12-09T16:00:00Z"},   # henüz değil
             "s-2026-12-06-x": {"durum": "yuklendi", "url": "S1"}}
    assert yi.son_uzun_url(durum, datetime(2026, 12, 7, tzinfo=timezone.utc)) == "U2"
    assert yi.son_uzun_url({}, datetime(2026, 12, 7, tzinfo=timezone.utc)) == ""


def test_kanal_kimligi_ayardan_okunur(monkeypatch):
    monkeypatch.setenv("KANAL_AYAR", str(KOK / "kanallar/en/config.yaml"))
    assert yt._kanal_ayari("kanal_id") == "UCip2ub9dulOE3YeaAgv5R7A"
    monkeypatch.delenv("KANAL_AYAR")
    assert yt._kanal_ayari("kanal_id") == "UChCI1r2ZJBX3qrhxX0DfOqA"


def test_faz95_ingilizce_ses_istemi_ve_turkce_cumle_kapisi(monkeypatch):
    from motor.uretim import seslendirme as sl
    monkeypatch.setenv("ANLATIM_DIL", "en")
    assert "ENGLISH" in sl._tts_istemi("u", "Hello") and "Türkçe" not in sl._tts_istemi("u", "Hello")
    assert "English" in sl._gemini_ses("anlatici", {"voices": {}})[1]
    monkeypatch.setenv("ANLATIM_DIL", "tr")
    assert "Türkçe" in sl._tts_istemi("u", "Merhaba")
    assert u.TURKCE.search("Persler ve Yunanlar karşılaştı") and u.TURKCE.search("Spartalılar geçidi tuttu")
    assert not u.TURKCE.search("In 480 BC Xerxes invaded Greece near İzmir and the Hellespont.")


def test_faz95_harita_az_hareketli_ve_ust_uste_kurali(monkeypatch):
    monkeypatch.setenv("ANLATIM_TARZ", "harita")
    c = [{"metin": "a", "kartlar": []}] * 3
    sen = {"sahneler": [{"tur": "harita", "kanca_yazi": "x", "sayac": {"deger": "1"}, "anlatim": c}] * 5}
    h = u.senaryo_denetle(sen, ARA, "shorts")
    # Faz-135: harita formatı artık karışık — 5 harita üst üste ve tek tür hata
    assert any("az hareketli" in x for x in h) and any("üst üste" in x for x in h)
    assert any("oranı" in x for x in h)
