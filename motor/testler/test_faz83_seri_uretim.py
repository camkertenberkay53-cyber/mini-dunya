"""Faz-83 — seri üretim: haftalık temalar, konu tekrarı yok, kalite kapısı, oynatma listeleri, sağlık uyarıları."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from motor.studyo import kuyruk_yoneticisi as kq, saglik, yayin_isi  # noqa: E402
from motor.studyo import youtube_yukle as yy  # noqa: E402
from motor.anlatim import uretim  # noqa: E402

HAVUZ = kq.havuz_oku(KOK / "konu_havuzu.yaml")
TAKVIM = kq.takvim_oku(KOK / "yayin_takvimi.yaml")


def test_havuz_genis_ve_tekrarsiz():
    for mod, en_az in (("shorts", 150), ("uzun", 40)):
        k = kq.konular(HAVUZ, mod)
        assert len(k) >= en_az
        slug = [kq._slug(x) for _, x in k]
        assert len(slug) == len(set(slug)), "aynı biçimde tekrar eden konu"


def test_haftalik_tema_ve_capraz_tekrar_yok():
    simdi = datetime(2026, 12, 6, 6, 0, tzinfo=timezone.utc)   # pazar
    gorevler = kq.otomatik_gorevler(TAKVIM, {}, HAVUZ, simdi)
    tema = HAVUZ["haftalik_tema"]["shorts"]
    for g in gorevler:
        gun = datetime.fromisoformat(g["yayin_tarihi_saati"]).isoweekday()
        beklenen = tema[gun] if g["mod"] == "shorts" else HAVUZ["haftalik_tema"]["uzun"][gun]
        assert g["kategori"] == beklenen
    slug = [g["kimlik"][13:] for g in gorevler]
    assert len(slug) == len(set(slug)), "Shorts ve uzun aynı konuyu art arda almamalı"


def test_tema_bitince_diger_temalardan_devam():
    h = {"haftalik_tema": {"shorts": {d: "a" for d in range(1, 8)}}, "shorts": {"a": ["X"], "b": ["Y", "Z"]}}
    t = {"otomatik": {"acik": True, "ileri_gun": 1}}
    g = kq.otomatik_gorevler(t, {}, h, datetime(2026, 12, 6, 6, 0, tzinfo=timezone.utc))
    assert [x["konu"] for x in g] == ["X", "Y", "Z"]


def test_kalite_kapisi():
    sen = {"sahneler": [{"tur": "kanca"}, {"tur": "gorsel", "dosya": "x"}]}
    h = uretim.kalite_kapisi({"ses_motoru": ["piper"], "resim": {"planli": 4, "uretilen": 1}}, sen)
    assert len(h) == 3
    sen["sahneler"][0]["dosya"] = "k"
    assert uretim.kalite_kapisi({"ses_motoru": ["gemini"], "resim": {"planli": 4, "uretilen": 3}}, sen) == []


def test_oynatma_listesi_secimi():
    assert yayin_isi.oynatma_listeleri("shorts", "s-2026-12-07-mohac-meydan-muharebesi") == \
        ["Tek Dakikada Tarih (Shorts)", "Büyük Savaşlar"]
    assert yayin_isi.oynatma_listeleri("uzun", "u-2026-12-09-fetret-devri") == ["Uzun Belgeseller", "Osmanlı Tarihi",
                                                                              "Osmanlı'nın Yükselişi"]   # Faz-122 seri


def test_listelere_ekle_idempotent(monkeypatch):
    for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.setenv(k, "x")
    eklenen = []

    def istek(yontem, url, token=None, json_=None, **_):
        if "oauth2" in url:
            return {"access_token": "t"}
        if "/playlists?" in url:
            return {"items": [{"id": "P1", "snippet": {"title": "A"}}, {"id": "P2", "snippet": {"title": "B"}}]}
        if yontem == "GET" and "playlistItems" in url:
            return {"items": [{"id": "i"}]} if "P2" in url else {"items": []}
        eklenen.append(json_["snippet"]["playlistId"])
        return {}
    r = yy.listelere_ekle("V", ["A", "B", "C"], istek)
    assert r == {"A": "eklendi", "B": "zaten var", "C": "liste yok"} and eklenen == ["P1"]


def test_saglik_hata_kayip_ve_sessizlik():
    simdi = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)
    durum = {"s-2026-12-07-mohac-meydan-muharebesi": {"durum": "hata", "deneme": 3, "neden": "kalite kapısı: x"},
             "s-2026-12-05-osmanli-misir-hazinesi": {"durum": "yuklendi", "guncelleme": "2026-12-05T13:30:00+00:00"}}
    s = saglik.denetle(TAKVIM, durum, HAVUZ, simdi)
    assert any("KAYBEDİLDİ" in x and "mohac" in x for x in s)
    assert any("30 saattir" in x for x in s)
    assert saglik.denetle(TAKVIM, {}, HAVUZ, simdi) == []


def test_saglik_havuz_azaldi():
    h = {"shorts": {"a": ["X"]}, "uzun": {"b": ["Y", "Z", "W", "V"]}}
    s = saglik.denetle({"otomatik": {"acik": False}}, {}, h, datetime(2026, 12, 7, tzinfo=timezone.utc))
    assert len(s) == 1 and "shorts/a" in s[0]


def test_is_akisi_issue_yetkisi():
    import yaml
    w = yaml.safe_load((KOK / ".github/workflows/otonom_yayin.yml").read_text())
    assert w["permissions"]["issues"] == "write"
    assert "motor.studyo.saglik" in json.dumps(w, ensure_ascii=False)


def test_bolum_kisa_kalirsa_kapi_uyarir():
    sen = {"sahneler": [{"tur": "harita", "anlatim": [{"metin": "a b c d e", "kartlar": []}]}]}
    h = uretim.senaryo_denetle(sen, {"kartlar": []}, "uzun", bolum_mu=True, hedef_kelime=300)
    assert any("bölüm kısa" in x for x in h)


def test_bilinmeyen_yer_gemini_ile_konumlanir(tmp_path):
    import json as js

    class G:
        def tamamla(self, istem, adim, baglam):
            assert "Uydurmakale" in istem
            return js.dumps({"Uydurmakale": [31.5, 39.4], "Ay": [500, 10]})
    sen = {"sahneler": [{"tur": "harita", "rotalar": [{"yol": ["Bursa", "Uydurmakale"]}],
                         "isaretler": [{"yer": "Ay"}], "anlatim": []}]}
    b = uretim.konumlari_tamamla(sen, G(), tmp_path / "k.json")
    assert b == {"Uydurmakale": [31.5, 39.4]}          # sınır dışı yanıt atılır
    from motor.anlatim import cografya as cg
    assert cg.sehir_konumu("Uydurmakale") == (31.5, 39.4)


def test_yatay_harita_en_az_genislik():
    from motor.anlatim import sahneler as sh
    assert sh.ENKUCUK_KM_YATAY > sh.ENKUCUK_KM
