"""Faz-85 — yıldönümü takvimi: konu tam gününde (uzun ±3 gün), başka günde seçilmez; senaryoya kart + kanca."""
import sys
from datetime import datetime, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from motor.studyo import kuyruk_yoneticisi as kq  # noqa: E402
from motor.anlatim import uretim  # noqa: E402

HAVUZ = kq.havuz_oku(KOK / "konu_havuzu.yaml")
TAKVIM = kq.takvim_oku(KOK / "yayin_takvimi.yaml")


def _gorevler(y, a, g):
    return kq.otomatik_gorevler(TAKVIM, {}, HAVUZ, datetime(y, a, g, 6, 0, tzinfo=timezone.utc))


def test_yildonumu_konulari_havuzda_ve_tarih_gecerli():
    tum = {x for m in ("shorts", "uzun") for _, x in kq.konular(HAVUZ, m)}
    for konu, (ag, yil) in kq.yildonumleri(HAVUZ).items():
        assert konu in tum
        datetime.strptime(f"2028-{ag}", "%Y-%m-%d")
        assert 1000 <= yil <= 1923


def test_bursa_6_nisan_shorts():
    g = {x["kimlik"]: x for x in _gorevler(2027, 4, 5)}
    assert g["s-2027-04-06-bursa-nin-fethi"]["yildonumu"] == "6 Nisan 1326"


def test_yildonumlu_konu_baska_gun_secilmez():
    for gun in range(1, 29):
        for x in _gorevler(2027, 2, gun):
            konu = x["konu"]
            if konu in kq.yildonumleri(HAVUZ):
                ag = kq.yildonumleri(HAVUZ)[konu][0]
                t = datetime.fromisoformat(x["yayin_tarihi_saati"])
                fark = abs((t.date() - datetime.strptime(f"{t.year}-{ag}", "%Y-%m-%d").date()).days)
                assert fark <= (3 if x["mod"] == "uzun" else 0), x["kimlik"]


def test_uzun_pencere_3_gun():
    u = [x for x in _gorevler(2027, 8, 25) if x["mod"] == "uzun"]
    assert u and u[0]["yildonumu"].endswith(("1922", "1071", "1526"))


def test_anma_kart_ve_istem(monkeypatch):
    monkeypatch.setenv("ANMA", "6 Nisan 1326")
    e = uretim.anma_ek()
    assert "yıl önce bugün" in e and "Y1" in e
    assert uretim.anma_ek({"no": "2"}) == ""
    monkeypatch.delenv("ANMA")
    assert uretim.anma_ek() == ""


def test_uzunda_ara_kancalar_gorsele_doner():
    import json

    class G:
        n = 0

        def tamamla(self, istem, adim, baglam):
            G.n += 1
            if adim == "anlatim_taslak":
                return json.dumps({"baslik": "b", "bolumler": [{"ad": f"B{i}", "ozet": "o"} for i in range(4)]})
            return json.dumps({"sahneler": [{"tur": "kanca", "vurgu_metni": "X", "anlatim": [{"metin": "a b c", "kartlar": []}]},
                                            {"tur": "gorsel", "anlatim": [{"metin": "a b c", "kartlar": []}]}]})
    sen = uretim.senaryo_uret(G(), "k", {"kartlar": []}, "uzun")
    turler = [s["tur"] for s in sen["sahneler"]]
    assert turler[0] == "kanca" and turler.count("kanca") == 1


def test_tetik_zinciri():
    import yaml
    w = lambda f: yaml.safe_load((KOK / ".github/workflows" / f).read_text())   # noqa: E731
    au = w("anlatim_uret.yml")
    assert au["permissions"]["actions"] == "write"
    assert "otonom_yayin.yml" in au["jobs"]["sonraki"]["steps"][0]["run"]
    assert "haric_run" in w("otonom_yayin.yml")[True]["workflow_dispatch"]["inputs"]
    s = w("otonom_saat.yml")
    adimlar = " ".join(a.get("run", "") for a in s["jobs"]["saat"]["steps"])
    assert "otonom_yayin.yml" in adimlar and "otonom_saat.yml" in adimlar and "sleep" in adimlar


def test_bos_harita_kapida_yakalanir():
    s = {"sahneler": [{"tur": "harita", "devletler": [{"ad": "Osmanlı"}], "anlatim": [{"metin": "a", "kartlar": []}]}]}
    assert any("harita boş" in x for x in uretim.senaryo_denetle(s, {"kartlar": []}, "uzun", bolum_mu=True))
    s["sahneler"][0]["rotalar"] = [{"yol": ["İstanbul", "Bursa"]}]
    assert not any("harita boş" in x for x in uretim.senaryo_denetle(s, {"kartlar": []}, "uzun", bolum_mu=True))


def test_harita_ambiyans_gemi_ve_bulut():
    import cairo
    import os
    os.environ.setdefault("ANLATIM_COGRAFYA", "/tmp/geo")
    from motor.anlatim import sahneler as sh
    h = sh.sahne({"tur": "harita", "yil": 1516, "kamera": {"merkez": [30, 37], "genislik_km": 2000}}, 270, 480, 3.0)
    assert len(h.bulutlar) == 3 and len(h.gemiler) >= 1
    h.ciz(cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 270, 480)), 1.5)
