"""Faz-142: Anlamsal Yönetmen — anlam etiketleri, anlam↔görsel uyumu, sahne devamlılığı, kamera niyeti."""
from motor.anlatim import anlamsal as an
from motor.anlatim import uretim as u


def c(metin, anlam=None):
    return {"metin": metin, **({"anlam": anlam} if anlam else {})}


def test_sezgisel_etiketler():
    assert an.etiket_tahmin("Bu yüzden ordu geri çekildi.") == "neden"
    assert an.etiket_tahmin("Türkiye, Almanya'dan iki katı büyüktür.") == "karsilastirma"
    assert an.etiket_tahmin("Sınırlar hızla genişledi.") == "degisim"
    assert an.etiket_tahmin("Ordu Anadolu'ya doğru ilerledi.") == "hareket"
    assert an.etiket_tahmin("Kuşatma 53 gün sürdü.") == "sure"
    assert an.etiket_tahmin("Yüzölçümü 783 bin km².") == "buyukluk"
    assert an.etiket_tahmin("1071'de iki ordu karşılaştı.") == "olay"


def test_anlam_gorsel_uyumu_ve_eksik_etiket():
    sahneler = [{"tur": "harita", "anlatim": [c("Osmanlı ordusu Bizans'tan on kat büyüktü.", "karsilastirma")]},
                {"tur": "karsilastirma", "anlatim": [c("80 bine karşı 7 bin.", "karsilastirma")]}]
    h = an.denetle(sahneler, "shorts")
    assert any("sahne 1" in x and "KARSILASTIRMA" in x for x in h) and not any("sahne 2" in x for x in h)
    h = an.denetle([{"tur": "harita", "anlatim": [c("Bir"), c("İki")]}], "shorts")
    assert any("'anlam' yok" in x for x in h)
    # etiketsiz sahnede (yalnız sezgisel) anlam-görsel uyumu denetlenmez: yanlış pozitif onarım yok
    assert not any("göstermiyor" in x for x in an.denetle([{"tur": "harita", "anlatim": [c("Oysa daha büyüktü.")]}],
                                                          "shorts"))


def test_gereksiz_sahne_kirilmasi():
    k = {"merkez": [30, 40], "genislik_km": 900}
    sahneler = [{"tur": "harita", "kamera": k, "rotalar": [1], "anlatim": [c("Ordu batıya ilerledi ve nehri geçti.", "hareket")]},
                {"tur": "harita", "kamera": k, "rotalar": [1], "anlatim": [c("Sonra yürüdü.", "hareket")]}]
    assert any("kırılması" in x and "sahne 2" in x for x in an.denetle(sahneler, "shorts"))
    sahneler[1]["anlatim"] = [c("Bu yüzden şehir düştü.", "neden")]
    assert not any("kırılması" in x for x in an.denetle(sahneler, "shorts"))   # anlam değişti → yeni sahne doğru


def test_kamera_niyeti_uygulanir():
    s = [{"tur": "harita", "kamera": {"merkez": [30, 40], "genislik_km": 1000}, "anlatim": [c("1453'te şehir fethedildi.", "olay")]},
         {"tur": "dunya", "kamera": {"merkez": [30, 40], "genislik_km": 1000}, "anlatim": [c("Yüzölçümü 783 bin km².", "buyukluk")]},
         {"tur": "harita", "kamera": {"merkez": [30, 40], "genislik_km": 1000}, "kamera_son": {"merkez": [10, 40], "genislik_km": 900},
          "anlatim": [c("Sınır genişledi.", "degisim")]}]
    notlar = an.kamera_uygula(s)
    assert s[0]["kamera_son"]["genislik_km"] == 550 and s[0]["kamera"]["merkez"] == [30, 40] and s[1]["kamera_son"]["genislik_km"] == 1800
    assert s[2]["kamera_son"]["merkez"] == [10, 40]   # modelin verdiği kamera korunur
    assert notlar and "2 sahneye" in notlar[0]
    p = an.plan(s)
    assert p[0]["kamera"] == "yaklas" and p[1]["kamera"] == "uzaklas"


def test_istemde_ve_denetimde():
    assert "ANLAMSAL YÖNETMEN" in u.GORSEL_CESITLILIK
