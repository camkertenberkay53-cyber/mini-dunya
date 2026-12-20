"""Faz-122: Tarih Sahnesi belgesel geliştirmeleri — soğuk açılış, seriler, uzun belgeselden Shorts, kaynakça."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from motor.anlatim import uretim as ur
from motor.studyo import kuyruk_yoneticisi as kq
from motor.studyo import yayin_isi as yi
from motor.studyo import youtube_yukle as yt

KOK = Path(__file__).resolve().parents[2]


def test_soguk_acilis_kanca_tarzi_ve_kurali():
    assert sum(1 for k, _ in ur.KANCA_TARZLARI if k == "sahne") == 2
    assert "TARİH · YER" in ur.KANCA_KURALLARI
    assert all("Sen olsan" not in q for _, q in ur.KAPANIS_SORULARI)   # ciddi kanal: laubali 'sen' yok


def test_kaynakca_kullanilan_kartlardan():
    ara = {"kartlar": [{"id": "C1", "kaynaklar": ["K1", "K2"]}, {"id": "C2", "kaynaklar": ["K2"]},
                       {"id": "C3", "kaynaklar": ["K3"]}],
           "kaynaklar": [{"id": "K1", "baslik": "Vikipedi: Mohaç", "url": "https://tr.wikipedia.org/x", "tur": "ansiklopedi"},
                         {"id": "K2", "baslik": "İnalcık, Osmanlı İmparatorluğu Klasik Çağ", "url": "", "tur": "ikincil"},
                         {"id": "K3", "baslik": "Kullanılmayan", "url": "", "tur": "ikincil"}]}
    cs = [{"kartlar": ["C1"]}, {"kartlar": ["C2"]}, {"kartlar": []}]
    k = ur.kaynakca(cs, ara)
    assert [x["baslik"] for x in k] == ["İnalcık, Osmanlı İmparatorluğu Klasik Çağ", "Vikipedi: Mohaç"]
    metin = yt.kaynakca_metni(k)
    assert "Kaynaklar:" in metin and "• Vikipedi: Mohaç — https://tr.wikipedia.org/x" in metin
    assert yt.kaynakca_metni([]) == ""


def test_seriler_havuzla_uyumlu_ve_sirali():
    h = kq.havuz_oku(KOK / "konu_havuzu.yaml")
    uzun = {k for _, k in kq.konular(h, "uzun")}
    for ad, ks in kq.seriler(h):
        assert ks and all(k in uzun for k in ks), ad
    s = kq.seri_bul(h, "Fetret Devri")
    assert s["ad"] == "Osmanlı'nın Yükselişi" and s["no"] == 2
    # kuruluş yayınlandı → sıradaki uzun konu serinin 2. bölümü
    sira = kq.aday_sirasi(h, "uzun", datetime(2026, 12, 13).date(), {kq._slug("Osmanlı Devleti'nin kuruluşu")})
    assert sira[1][1] == "Fetret Devri"


def test_turev_kuyrugu_ve_uretim(tmp_path, monkeypatch):
    durum = {"u-2026-12-13-fetret-devri": {"durum": "yuklendi", "turev": 2, "url": "https://youtu.be/abc"}}
    assert kq.turev_adayi(durum, set())[0] == "@uzun:u-2026-12-13-fetret-devri:1"
    assert kq.turev_adayi(durum, {"t1-fetret-devri"})[1] == "t2-fetret-devri"
    assert kq.turev_adayi(durum, {"t1-fetret-devri", "t2-fetret-devri"}) is None
    t = kq.takvim_oku(KOK / "yayin_takvimi.yaml")
    h = kq.havuz_oku(KOK / "konu_havuzu.yaml")
    gs = kq.otomatik_gorevler(t, durum, h, datetime(2026, 12, 14, 6, tzinfo=timezone.utc))
    tv = [g for g in gs if g["konu"].startswith("@uzun:")]
    assert tv and tv[0]["yayin_tarihi_saati"].endswith("T12:00:00+03:00") and tv[0]["kimlik"].endswith("t1-fetret-devri")
    assert len(tv) == 2   # iki açı → iki gün; sonra havuz konusu
    # yayın işi türev dosyasını yazar, üretim onu okur
    is_ = tmp_path / "is"
    is_.mkdir()
    (is_ / "anlatim_senaryo.json").write_text(json.dumps({"baslik": "Fetret", "bolumler": [
        {"no": 1, "ad": "Giriş"}, {"no": 2, "ad": "Ankara bozgunu", "ozet": "1402"},
        {"no": 3, "ad": "Kardeş kavgası", "ozet": "Şehzadeler"}]}))
    (is_ / "arastirma.json").write_text(json.dumps({"kartlar": [{"id": "C1", "iddia": "x", "guven": "kesin"}]}))
    (is_ / "konu.json").write_text(json.dumps({"konu": "Fetret Devri"}))
    assert yi.turev_yaz("u-2026-12-13-fetret-devri", is_, tmp_path / "durum.json") == 2
    monkeypatch.setattr(ur, "TUREV_KLASOR", tmp_path)
    tv = ur.turev_yukle("@uzun:u-2026-12-13-fetret-devri:2")
    assert tv["konu"] == "Fetret Devri: Kardeş kavgası" and "TEK BİR ANI" in tv["odak"]
    assert tv["arastirma"]["kartlar"][0]["id"] == "C1"
    with pytest.raises(ur.AnlatimHatasi):
        ur.turev_yukle("@uzun:u-yok:1")


def test_seri_listesi_ve_aciklama(monkeypatch):
    monkeypatch.setenv("KONU_HAVUZU", str(KOK / "konu_havuzu.yaml"))
    ad = yi.oynatma_listeleri("uzun", "u-2026-12-13-fetret-devri")
    assert "Osmanlı'nın Yükselişi" in ad
    assert "Osmanlı'nın Yükselişi" in yi.oynatma_listeleri("shorts", "s-2026-12-14-t1-fetret-devri")
    durum = {"u-2026-12-09-osmanli-devleti-nin-kurulusu": {"durum": "yuklendi", "url": "https://youtu.be/k"}}
    m = yi.seri_metni("u-2026-12-13-fetret-devri", durum)
    assert "(2/5)" in m and "https://youtu.be/k" in m
    assert yi.seri_metni("u-2026-12-13-hititler-yok", {}) == ""


def test_seri_listesi_yoksa_acilir():
    cagri = []

    def istek(yontem, url, token, json_=None, **_):
        cagri.append((yontem, url))
        if "playlists?part=snippet&mine" in url:
            return {"items": []}
        if yontem == "POST" and "playlists?" in url:
            return {"id": "PL1"}
        if "playlistItems?part=id" in url:
            return {"items": []}
        return {}

    import motor.studyo.youtube_yukle as y
    orj = y.erisim_jetonu
    y.erisim_jetonu = lambda istek=None: "t"
    try:
        out = y.listelere_ekle("v1", ["Uzun Belgeseller", "Selçuklular"], istek, olustur={"Selçuklular"})
    finally:
        y.erisim_jetonu = orj
    assert out == {"Uzun Belgeseller": "liste yok", "Selçuklular": "eklendi"}
