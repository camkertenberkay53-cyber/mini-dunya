"""Faz-135: bütçe kapısı, harita ağırlıklı karışık sahne formatı, görsel hafıza."""
import json
from datetime import datetime, timezone

from motor.anlatim import uretim as u
from motor.studyo import kuyruk_yoneticisi as kq


def test_haftalik_harcama_ve_limit(monkeypatch):
    simdi = datetime(2026, 12, 17, 9, tzinfo=timezone.utc)   # perşembe; hafta 14 Aralık pazartesi 00:00 TR
    d = {"a": {"guncelleme": "2026-12-15T10:00:00+00:00", "maliyet": {"tl": 100}, "bosa_tl": 20},
         "b": {"guncelleme": "2026-12-13T20:00:00+00:00", "maliyet": {"tl": 500}},   # geçen hafta
         "c": {"guncelleme": "2026-12-16T10:00:00+00:00", "maliyet": {"tl": 30.5}}}
    assert kq.haftalik_harcama([d], simdi) == 150.5
    monkeypatch.delenv("HAFTALIK_LIMIT_TL", raising=False)
    assert kq.haftalik_limit() == 650
    monkeypatch.setenv("HAFTALIK_LIMIT_TL", "500")
    assert kq.haftalik_limit() == 500


def test_sahne_karisimi():
    h = lambda turler, b="shorts": u.sahne_karisimi([{"tur": t} for t in turler], b, u.HARITA_TURLERI)
    assert any("oranı" in x for x in h(["harita"] * 8 + ["zaman", "kart"]))
    assert any("farklı sahne türü" in x for x in h(["harita", "zaman"] * 3))
    assert h(["harita", "zaman", "harita", "karsilastirma", "harita", "kart", "alinti", "harita"]) == []
    assert any("bu kanalda yok" in x for x in h(["harita", "gorsel", "zaman", "kart", "alinti"]))
    assert "SAHNE KARIŞIMI" in u.HARITA_YALNIZ and '"zaman"' in u.harita_kilavuzu()


def test_harita_yalniz_duzelt_ucretsiz_turleri_korur():
    sen = {"sahneler": [{"tur": "harita", "kamera": {"merkez": [30, 40], "genislik_km": 900}, "anlatim": [{"metin": "a"}]},
                        {"tur": "zaman", "olaylar": [], "anlatim": [{"metin": "b"}]},
                        {"tur": "gorsel", "anlatim": [{"metin": "c"}]}]}
    u.harita_yalniz_duzelt(sen)
    assert [s["tur"] for s in sen["sahneler"]] == ["harita", "zaman", "harita"]


def test_gorsel_hafiza(tmp_path):
    a = {"sahneler": [{"tur": "harita", "savas": 1}, {"tur": "zaman"}, {"tur": "harita", "rotalar": [1]},
                      {"tur": "kart"}, {"tur": "harita", "buyume": 1}]}
    imza = u.gorsel_imza(a)
    assert imza == ["harita:savas", "zaman", "harita:rotalar", "kart", "harita:buyume"]
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"s-2026-12-16-x": {"guncelleme": "2026-12-16T10:00:00", "gorsel_imza": imza}}))
    assert u.hafiza_denetle(a, p)                                     # aynı dizilim → onarım
    b = {"sahneler": [{"tur": "alinti"}, {"tur": "harita", "kusatma": 1}, {"tur": "karsilastirma"},
                      {"tur": "harita", "ticaret": 1}, {"tur": "zaman"}]}
    assert u.hafiza_denetle(b, p) == []                               # farklı dizilim → geçer
    assert u.hafiza_denetle(a, tmp_path / "yok.json") == []
