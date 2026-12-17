"""Faz-138: görsel hafıza 2.0 + özgünlük raporu."""
import json
import subprocess

import numpy as np

from motor.anlatim import ozgunluk as oz
from motor.anlatim import uretim as u

A = {"sahneler": [{"tur": "harita", "savas": 1, "kamera": {"bas": {"merkez": [30, 40], "genislik_km": 3000},
                                                           "son": {"merkez": [30, 40], "genislik_km": 900}}},
                  {"tur": "zaman", "olaylar": [{"ikon": "kale"}]},
                  {"tur": "arsiv", "ara": "Mehmed II portrait"},
                  {"tur": "harita", "rotalar": [1], "kamera": {"merkez": [28, 41], "genislik_km": 900},
                   "kamera_son": {"merkez": [34, 39], "genislik_km": 900}}]}


def test_kimlik_katmanlari():
    k = oz.kimlik(A, {"tema": "gece"})
    assert k["sahne"][0] == "harita:savas" and k["kamera"][:2] == ["yaklas", "yok"] and k["kamera"][3] == "kay"
    assert "eser:mehmed ii portrait" in k["varlik"] and "ikon:kale" in k["varlik"]
    assert "gorunum:gece" in k["zemin"] and "arsiv" in k["animasyon"]


def _kareler(seed, n=12):
    r = np.random.default_rng(seed)
    return [r.random((64, 36)) for _ in range(n)]


def test_renkten_bagimsiz_kare_izi():
    g = np.zeros((64, 36))
    g[20:40, 10:26] = 1.0                       # aynı şekil
    a, b = oz._ozet_kare(g), oz._ozet_kare(g * 0.4 + 0.3)   # farklı ton/parlaklık
    assert oz.kare_benzerligi(a, b) > 0.95
    c = oz._ozet_kare(np.fliplr(np.eye(64, 36)))
    assert oz.kare_benzerligi(a, c) < 0.85


def test_ozgunluk_ve_rapor(tmp_path):
    yeni = {"kimlik": oz.kimlik(A), "kare": oz.kare_izleri_gorsel(_kareler(1))}
    ayni = {"kimlik": oz.kimlik(A), "kare": list(yeni["kare"])}
    farkli = {"kimlik": oz.kimlik({"sahneler": [{"tur": "nokta"}, {"tur": "olcek"}, {"tur": "yazi"}]}),
              "kare": oz.kare_izleri_gorsel(_kareler(2))}
    o = oz.ozgunluk(yeni, [("s-1-farkli", farkli), ("s-2-ayni", ayni)])
    assert o["puan"] < 10 and o["en_benzer"][0]["video"] == "s-2-ayni"
    assert oz.ozgunluk(yeni, [("s-1-farkli", farkli)])["puan"] > 60
    md = oz.rapor_md("s-x", o, yeni)
    assert "Özgünlük puanı" in md and "⚠️" in md and "görüntü (renkten bağımsız)" in md
    assert oz.ozgunluk(yeni, [])["puan"] == 100


def test_kare_izi_videodan(tmp_path):
    v = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=108x192:d=6", "-pix_fmt", "yuv420p",
                    str(v)], check=True)
    iz = oz.kare_izleri_video(v, "shorts")
    assert 3 <= len(iz) <= oz.EN_COK_KARE and all(x.count("|") == 2 for x in iz)


def test_senaryo_hafizasi_cok_katmanli(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"s-2026-12-16-x": {"guncelleme": "2026-12-16T10:00:00", "gorsel_kimlik": oz.kimlik(A)}}))
    h = u.hafiza_denetle(A, p)
    assert h and "kamera" in h[0]
    B = {"sahneler": [{"tur": "alinti"}, {"tur": "karsilastirma"}, {"tur": "harita", "buyume": 1},
                      {"tur": "kart"}, {"tur": "harita", "ticaret": 1}]}
    assert u.hafiza_denetle(B, p) == []


def test_kare_izi_budama(tmp_path):
    from motor.studyo import yayin_isi as yi
    p = tmp_path / "d.json"
    p.write_text(json.dumps({f"s-{i}": {"guncelleme": f"2026-12-{i + 1:02d}", "kare_izi": ["x"]} for i in range(5)}))
    yi.kare_izi_budama(p, tut=2)
    d = json.loads(p.read_text())
    assert [k for k, v in d.items() if v.get("kare_izi")] == ["s-3", "s-4"]
