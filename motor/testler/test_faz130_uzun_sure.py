"""Faz-130: uzun video 10-12 dk + izlenme oranı kuralları."""
from motor.anlatim import uretim as u


def test_uzun_10_12_dk():
    b = u.BICIM["uzun"]
    assert b["hedef_sn"] == (600, 740) and b["kelime"] == (1350, 1600)
    assert u.BICIM["shorts"]["hedef_sn"] == (45, 75)
    ist = u.taslak_istemi("Malazgirt", {"kartlar": [{"id": "k1", "iddia": "1071."}]})
    assert "10-12 dk" in ist and "5-6 bölüm" in ist and "15-20" not in ist


def test_merak_kurallari():
    ilk = u.bolum_kurali({"no": "1", "kelime": 260, "sonraki": ["B: o"]})
    assert "İLK 30 SANİYE" in ilk and "GİRİŞ BÖLÜMÜ" in ilk
    orta = u.bolum_kurali({"no": "3", "kelime": 260, "sonraki": ["D: o"], "yazilan": "x"})
    assert "merak köprüsü" in orta and "TEKRAR YASAĞI" in orta
def test_shorts_en_cok_3_resim():
    from motor.anlatim import uretim as u
    assert u.BICIM["shorts"]["ai_gorsel"] == 3
