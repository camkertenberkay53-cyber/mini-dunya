"""Faz-149: astronomi simülatörü, senkron deprem laboratuvarı, katmanlı şehir — hesap doğrulamaları."""
import math

import cairo
import numpy as np
import pytest

from motor.anlatim import astronomi as ast
from motor.anlatim import deprem_lab as dl
from motor.anlatim import gz_ortak, sahneler as sh
from motor.anlatim import sehir_katman as sk


def test_gunes_konumu_ve_gun_uzunlugu():
    assert ast.gun_no("06-21") == 171 and ast.gun_no("01-01") == 0
    dek, lon = ast.gunes(171, 12.0, 23.44)
    assert dek == pytest.approx(23.44, abs=0.05) and lon == pytest.approx(0.0)
    assert abs(ast.gunes(79, 12, 23.44)[0]) < 0.01                       # ılım: δ = 0
    assert ast.gunes(355, 12, 23.44)[0] == pytest.approx(-23.44, abs=0.2)   # kış gündönümü
    assert ast.gunes(171, 18.0, 23.44)[1] == pytest.approx(-90.0)          # 18 UTC: Güneş 90°B'de tepede
    assert ast.gunes(171, 12, 0)[0] == 0                                   # eğiklik 0: mevsim yok
    assert ast.gun_uzunlugu(0, 23.44) == pytest.approx(12.0)
    assert ast.gun_uzunlugu(70, 23.44) == 24 and ast.gun_uzunlugu(-70, 23.44) == 0   # kutup gündüzü / gecesi
    assert ast.gun_uzunlugu(41, 23.44) == pytest.approx(15.0, abs=0.2)       # İstanbul, 21 Haziran ≈ 15 sa


def test_kure_aydinlanma_gunes_altinda_en_parlak():
    R = 60
    srf = ast.kure(R, 0.0, 0.0, 0.0, 0.0, kent=False)   # Güneş tam ortada (0°, 0°)
    a = np.frombuffer(srf.get_data(), np.uint8).reshape(2 * R, 2 * R, 4)[:, :, :3].astype(float).sum(-1)
    egik = np.frombuffer(ast.kure(R, 0.0, 0.0, 0.0, 80.0, kent=False).get_data(), np.uint8).reshape(
        2 * R, 2 * R, 4)[:, :, :3].astype(float).sum(-1)
    assert a[R, R] > egik[R, R] * 1.3                     # aynı nokta: Güneş tepedeyken, 80° yandayken olduğundan parlak
    srf = ast.kure(R, 0.0, 0.0, 0.0, 180.0, kent=False)   # Güneş arkada → ön yüz gece
    b = np.frombuffer(srf.get_data(), np.uint8).reshape(2 * R, 2 * R, 4)[:, :, :3].astype(float).sum(-1)
    assert b[R, R] < a[R, R] * 0.25                      # gece tarafı: yalnız %5 taban ışık + gece mavisi


def test_deprem_hesaplari():
    sp = {"buyukluk": 7.4, "derinlik_km": 15, "istasyonlar": [{"ad": "A", "mesafe_km": 90}], "kaynak": "k1"}
    r = dl.coz(sp)
    s = r["ist"][0]
    assert s["r"] == pytest.approx(math.hypot(90, 15))
    assert s["ts"] - s["tp"] == pytest.approx(s["r"] * (1 / 3.5 - 1 / 6.0))
    assert r["L"] == pytest.approx(10 ** (-2.44 + 0.59 * 7.4)) and 80 < r["L"] < 90   # Wells & Coppersmith
    t = np.linspace(0, 60, 2000)
    iz = dl.sismogram(t, s, r["kirilma_sn"])
    assert np.all(iz[t < s["tp"]] == 0) and np.abs(iz[t > s["ts"]]).max() > np.abs(iz[(t > s["tp"]) & (t < s["ts"])]).max()
    assert dl.denetle([{**sp, "tur": "deprem_lab"}], {"k1"}) == []
    assert len(dl.denetle([{"tur": "deprem_lab", "buyukluk": 12, "istasyonlar": []}], set())) == 2


def test_sehir_katman_durum_ve_degisim():
    from motor.anlatim import kayip_sehir as ks
    p = ks.paketler()["konstantinopolis"]
    yp = {y["ad"]: y for y in p["yapilar"]}
    assert sk.durum(yp["Ayasofya"], 500)["var"] == 0 and sk.durum(yp["Ayasofya"], 600)["var"] == 1
    d = sk.durum(yp["Theodosius Limanı"], 1100)                     # yıkım aralığı 1000-1200: yarı + belirsiz
    assert 0 < d["var"] < 1 and d["belirsiz"]
    assert sk.durum(yp["Topkapı Sarayı"], 1468)["belirsiz"]          # yapım aralığı
    dg = sk.degisim(p, 1453, 1500)
    assert "Topkapı Sarayı" in dg["yeni"] and "Fatih Camii" in dg["yeni"]
    assert any(x.startswith("Havariyun Kilisesi → Fatih Camii") for x in dg["yikilan"])
    assert any("Ayasofya: camiye çevrildi" in x for x in sk.degisim(p, 1200, 1453)["donusen"])
    for y in p["yapilar"]:
        assert y.get("kesinlik") in sk.KESINLIK and y.get("kaynak"), y["ad"]


@pytest.mark.parametrize("spec", [
    {"tur": "astronomi", "model": "karsilastirma", "egimler": [0, 23.44, 90]},
    {"tur": "astronomi", "model": "gun", "tarih": "12-21"},
    {"tur": "deprem_lab", "buyukluk": 6.5, "derinlik_km": 10, "istasyonlar": [{"ad": "A", "mesafe_km": 30}]},
    {"tur": "sehir_katman", "sehir": "konstantinopolis"},
])
@pytest.mark.parametrize("w,h", [(270, 480), (480, 270)])
def test_cizim(spec, w, h):
    s = sh.sahne(dict(spec), w, h, 6.0)
    for t in (0.2, 3.0, 5.9):
        srf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        s.ciz(cairo.Context(srf), t)
        assert np.frombuffer(srf.get_data(), np.uint8).reshape(h, w, 4)[:, :, :3].std() > 3


def test_anahtar_ve_istem(monkeypatch):
    from motor.anlatim import dunya_istem as di
    from motor.anlatim import uretim as u
    ara = {"kartlar": [{"id": "k1", "guven": "dogrulanmis", "iddia": "x"}]}
    for a in ("ASTRONOMI_SIM", "DEPREM_LAB", "SEHIR_KATMAN"):
        monkeypatch.setenv(a, "1")
    d, t = di.istem("x", ara, "shorts"), u.harita_kilavuzu()
    assert "ASTRONOMİK MEVSİM" in d and "SENKRON DEPREM" in d and "KATMANLI ŞEHİR" in t
    assert '"astronomi"' in gz_ortak.oncelik("dunya") and '"sehir_katman"' in gz_ortak.oncelik("tarih")


def test_imza_zorunlulugu(monkeypatch):
    from motor.anlatim import uretim as u
    for _, a in gz_ortak.IMZA["tarih"] + gz_ortak.IMZA["dunya"]:
        monkeypatch.delenv(a, raising=False)
    assert gz_ortak.imza_denetle([{"tur": "harita"}], "shorts", "tarih") == []      # hepsi kapalıyken şart yok
    monkeypatch.setenv("ZAMAN_KATMANLARI", "1")
    assert gz_ortak.imza_denetle([{"tur": "harita"}], "shorts", "tarih")
    iki = [{"tur": "zaman_katman"}, {"tur": "zaman_katman"}]   # Faz-155: Shorts/bölüm en az 2, tek parça uzun 4
    assert gz_ortak.imza_denetle(iki, "shorts", "tarih") == []
    assert gz_ortak.imza_denetle([{"tur": "zaman_katman"}], "shorts", "tarih")
    assert gz_ortak.imza_denetle(iki, "uzun", "tarih")
    assert gz_ortak.imza_denetle(iki, "uzun", "tarih", bolum_mu=True) == []
    monkeypatch.setenv("ASTRONOMI_SIM", "1")
    assert gz_ortak.imza_denetle([{"tur": "panel", "paneller": [{"tur": "astronomi"}]}, {"tur": "astronomi"},
                                  {"tur": "astronomi"}], "shorts", "dunya") == []          # Faz-158: Bilgi Topu en az 3
    assert gz_ortak.imza_denetle([{"tur": "astronomi"}, {"tur": "astronomi"}], "shorts", "dunya")
    ara = {"kartlar": [{"id": "k1", "guven": "dogrulanmis", "iddia": "x"}]}
    sen = {"sahneler": [{"tur": "harita", "kanca_yazi": "x", "anlatim": [{"metin": "a", "kartlar": [], "anlam": "olay"}]}]}
    assert any("imza tekniği eksik" in x for x in u.senaryo_denetle(sen, ara, "shorts"))
    assert "ZORUNLU" in gz_ortak.oncelik("tarih")
