"""Faz-74 — harita başlığında sistem notu yok, tarihî künye (Malazgirt 1071: Selçuklu / Bizans), Shorts AI görselleri
tam ekran 9:16 (gömülü bulanık şerit yok), final cümlesi tek görselde (offline)."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from motor.uretim import harita, konu_profili as kp, kunye, sahne_bolucu, veri
from motor.varlik import ai_gorsel as ag

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_74", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)
MALAZGIRT = "Malazgirt Meydan Muharebesi"


def _k(i, durum, metin, yil=()):
    return {"id": f"ark_{i:03d}", "iddia": metin, "durum": durum, "yil": None,
            "iddia_atomlari": {"yil": list(yil)} if yil else {}, "bagimsiz_kaynak_sayisi": 2,
            "kaynaklar": [{"id": "wp", "url": "https://x", "eser": "x", "tur": "ansiklopedi"}]}


# kayıt istatistiği bilerek yanlış: 1068 çoğunlukta, 'Haçlı' sözcüğü iki kayıtta (gerçek koşudaki hata)
HAVUZ = {"kayitlar": [
    _k(1, "dogrulanmis", "Malazgirt Muharebesi 1068 yılında Selçuklu ve Bizans orduları arasında yapıldı.", [1068]),
    _k(2, "dogrulanmis", "Bazı kaynaklar Malazgirt seferinin 1068'de hazırlandığını yazar.", [1068]),
    _k(3, "dogrulanmis", "Sultan Alparslan komutasındaki Selçuklu ordusu Bizans ordusunu yendi."),
    _k(4, "dogrulanmis", "Bizans imparatoru Romen Diyojen savaşta esir alındı."),
    _k(5, "dogrulanmis", "Malazgirt zaferi Haçlı seferlerine giden süreci başlattı."),
    _k(6, "dogrulanmis", "Haçlılar daha sonra Anadolu'ya girdi."),
    _k(7, "dogrulanmis", "Selçuklu süvarileri hilal taktiğiyle Bizans piyadelerini kuşattı."),
    _k(8, "tartismali", "Savaşın 1071 yılında yapıldığı da belirtilir.", [1071])]}


# ================================================================== 1) harita başlığı: sistem notu yok

@pytest.mark.parametrize("ham,temiz", [
    ("Malazgirt · 26 Ağustos 1071 (tarih tartışmalı)", "Malazgirt · 26 Ağustos 1071"),
    ("Malazgirt · 1071 (yaklaşık)", "Malazgirt · 1071"),
    ("Kadeş · MÖ 1274 [kaynak doğrulanmadı]", "Kadeş · MÖ 1274"),
    ("Ordular karşı karşıya (belirsiz)", "Ordular karşı karşıya"),
    ("Battle (approx.)", "Battle"),
    ("Ş. Mustafa · Davud Pş.", "Ş. Mustafa · Davud Pş."),
    ("Akkoyunlu (sol kanat) çöküyor", "Akkoyunlu (sol kanat) çöküyor"),      # anlamlı parantez korunur
])
def test_harita_basligi_temizlenir(ham, temiz):
    assert harita.temiz_baslik(ham) == temiz


def test_profil_haritasi_tartismali_tarihte_bile_notsuz():
    taraflar = [{"anahtar": "a", "ad": "A", "renk": [1, 0, 0], "birlikler": [], "sozluk": "osmanli"},
                {"anahtar": "b", "ad": "B", "renk": [0, 0, 1], "birlikler": [], "sozluk": "akkoyunlu"}]
    h = kp.harita_kur("Ova", {"metin": "1300", "kesinlik": "tartismali"}, taraflar,
                      {"kesinlik": "yok", "kazanan": None}, [])
    assert all("(" not in e["baslik"] and "tartışmalı" not in e["baslik"] for e in h["evreler"])
    assert h["evreler"][0]["baslik"] == "Ova · 1300"


def test_render_edilen_baslik_temiz(monkeypatch):
    v = json.loads((KOK / "motor/uretim/pilotlar/otlukbeli-1473/konu.json").read_text())["harita"]
    v = copy.deepcopy(v)
    v["evreler"][0]["baslik"] = "Otlukbeli · 1473 (tarih tartışmalı)"
    v["evreler"][0]["alt_baslik"] = "Ordular (yaklaşık konumlar)"
    yazilan = []
    monkeypatch.setattr(harita.Harita, "ust_bilgi", lambda self, im, ust, alt, g: yazilan.append((ust, alt)))
    h = harita.Harita(v)
    ev, on = harita.evre_bul(v, v["evreler"][0]["id"])
    harita.kare(h, ev, on, 1.0, None)
    harita.kare(h, ev, on, 1.0, "Malazgirt · 1068 (yaklaşık)")                  # niyetten gelen başlık da
    assert yazilan == [("Otlukbeli · 1473", "Ordular"), ("Malazgirt · 1068", "Ordular")]


# ================================================================== 2) tarihî künye: Malazgirt 1071, Selçuklu / Bizans

def test_malazgirt_kunyesi():
    k = kunye.bul(MALAZGIRT)
    assert k["yil"] == 1071 and k["gun_ay"] == [26, 8] and k["taraflar"] == ["selcuklu", "bizans"]
    assert kunye.bul("Manzikert 1071") and kunye.bul("Ankara") is None and kunye.bul("Ankara Savaşı")["yil"] == 1402
    assert kunye.tarih_metni(k) == "26 Ağustos 1071" and kunye.taraf_adlari(k) == ["Selçuklu", "Bizans"]


def test_malazgirt_profili_1071_ve_yalniz_selcuklu_bizans():
    k, m, kat = kp.olustur(MALAZGIRT, HAVUZ, gorsel_motoru="sinematik")
    assert m["tarih"]["yil"] == 1071 and m["tarih"]["metin"] == "26 Ağustos 1071" and m["tarih"]["kesinlik"] == "kesin"
    assert {"yil": 1068, "kayit_sayisi": 2} in m["tarih"]["alternatifler"]          # yanlış yıl yalnız meta'da
    assert sorted(t["ad"] for t in m["taraflar"]) == ["Bizans", "Selçuklu"]
    assert all(t["kesinlik"] == "kesin" for t in m["taraflar"])
    h = k["harita"]
    assert h["evreler"][0]["baslik"] == "Malazgirt · 26 Ağustos 1071"
    adlar = json.dumps(h, ensure_ascii=False)
    assert "Haçlı" not in adlar and "1068" not in adlar
    assert {b["taraf"] for e in h["evreler"] for b in e["birlikler"]} == {t["anahtar"] for t in m["taraflar"]}
    r = kp.profil_denetle(k, m, kat, gorsel_motoru="sinematik")
    assert r["gecti"], r["hatalar"]


def test_kunye_olmadan_istatistik_yanlis_verirdi(monkeypatch):
    monkeypatch.setattr(kunye, "bul", lambda *a: None)
    _, m, _ = kp.olustur(MALAZGIRT, HAVUZ, gorsel_motoru="sinematik")
    assert m["tarih"]["yil"] == 1068 and "Haçlılar" in [t["ad"] for t in m["taraflar"]]   # sorun gerçekten vardı


def test_senaryo_kapisi_yanlis_yil_ve_hacli_yakalar():
    konu = {"baslik": MALAZGIRT, "kimlik": "malazgirt"}
    s = {"cumleler": [
        {"id": "S1", "metin": "1068'de Malazgirt ovasında iki ordu karşılaştı.", "niyet": {"tur": "gorsel25d"}},
        {"id": "S2", "metin": "Haçlılar da Bizans saflarındaydı.", "niyet": {"tur": "gorsel25d"}},
        {"id": "S3", "metin": "Ordular dizildi.", "niyet": {"tur": "harita", "evre": "E1", "metin": "Doğu Anadolu · 1068"}},
        {"id": "S4", "metin": "Romen Diyojen 1068'de imparator olmuştu.", "niyet": {"tur": "gorsel25d"}},
        {"id": "S5", "metin": "26 Ağustos 1071'de Malazgirt'te Selçuklu ordusu kazandı.", "niyet": {"tur": "gorsel25d"}}]}
    h = kunye.senaryo_hatalari(s, konu)
    assert any(x.startswith("S1:") and "1071" in x for x in h)
    assert any(x.startswith("S2:") and "Haçlılar" in x for x in h)
    assert any(x.startswith("S3:") for x in h)                                      # harita başlığındaki yıl da
    assert not any(x.startswith(("S4:", "S5:")) for x in h)                         # ilgisiz yıl / doğru yıl serbest
    assert kunye.senaryo_hatalari(s, {"baslik": "Mohaç Meydan Muharebesi"}) == []


def test_kunye_istemlere_girer_blender3d_ilk_tur_aynen():
    konu = {"baslik": MALAZGIRT, "kimlik": "malazgirt"}
    k = ou.kunye_kurali(konu)
    assert "1071" in k and "Selçuklu ve Bizans" in k and "Haçlılar" in k and "DEĞİLDİR" in k
    assert k in ou.taslak_istemi(konu, {"kartlar": []}, [])
    assert ou.kunye_kurali({"baslik": "Mohaç Meydan Muharebesi"}) == ""
    src = Path(KOK / "otonom_uret.py").read_text()
    assert 'kunye_kurali(konu)) if motor == "sinematik"' in src                     # blender3d istemi değişmez
    assert "h += kunye.senaryo_hatalari(s, konu)" in src


# ================================================================== 3) tam ekran 9:16

_rng = np.random.default_rng(7)


def _sahne(w, h):
    x = cv2.resize(_rng.integers(0, 255, (max(2, h // 8), max(2, w // 8), 3), dtype=np.uint8), (w, h),
                   interpolation=cv2.INTER_CUBIC)
    return cv2.add(x, _rng.integers(0, 40, (h, w, 3), dtype=np.uint8))


def _letterbox(W=1536, H=2752, ih=864, tur="bulanik"):
    icerik = _sahne(W, ih)
    img = cv2.GaussianBlur(cv2.resize(icerik, (W, H)), (0, 0), 25) if tur == "bulanik" else np.full((H, W, 3), 12, np.uint8)
    y0 = (H - ih) // 2
    img[y0:y0 + ih] = icerik
    return img, icerik


def _png(img):
    return cv2.imencode(".png", img)[1].tobytes()


@pytest.mark.parametrize("tur", ["bulanik", "duz"])
def test_gomulu_serit_kirpilir_tam_ekran_1080x1920(tur):
    img, icerik = _letterbox(tur=tur)
    assert ag.doluluk(img) < 0.4                                                    # sorunlu görsel
    png, o = ag.kalite(_png(img), "9:16")
    out = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    assert out.shape[:2] == (1920, 1080) and o["tam_ekran"]["bulanik_dolgu"] is False
    assert ag.serit_bul(out) is None and ag.doluluk(out) == 1.0
    k, _ = ag.merkez_kirp(icerik, "9:16")                                           # içerik merkezden 9:16
    bek = cv2.resize(k, (1080, 1920), interpolation=cv2.INTER_CUBIC)
    yum = lambda x: cv2.GaussianBlur(x, (0, 0), 6).astype(int)                     # ±1 satırlık sınır kaymasına dayanıklı
    assert np.abs(yum(out) - yum(bek)).mean() < 6


def test_pillarbox_ve_yatay_gorsel_de_tam_ekran():
    W, H = 1536, 2752
    icerik = _sahne(700, H)
    img = cv2.GaussianBlur(cv2.resize(icerik, (W, H)), (0, 0), 25)
    x0 = (W - 700) // 2
    img[:, x0:x0 + 700] = icerik
    s = ag.serit_bul(img)
    assert s["sol"] > 0 and s["sag"] > 0 and s["ust"] == 0
    png, o = ag.kalite(_png(img), "9:16")
    assert cv2.imdecode(np.frombuffer(png, np.uint8), 1).shape[:2] == (1920, 1080)
    png, o = ag.kalite(_png(_sahne(1376, 768)), "9:16")                             # 1K yatay → kırp + doldur
    out = cv2.imdecode(np.frombuffer(png, np.uint8), 1)
    assert out.shape[:2] == (1920, 1080) and ag.doluluk(out) == 1.0 and o["yonelim"]["donduruldu"] is False


def test_dogal_gorsel_ve_sade_gokyuzu_serit_sayilmaz():
    n = _sahne(1536, 2752)
    assert ag.serit_bul(n) is None and ag.doluluk(n) >= 0.99                       # 1536x2752 ≈ 9:16
    g = n.copy()
    g[:600] = cv2.GaussianBlur(g[:600], (0, 0), 30)                                 # yalnız üstte sade gökyüzü
    assert ag.serit_bul(g) is None
    rampa = np.clip(np.abs(np.linspace(-1, 1, 2752)) * 1.6 - 0.6, 0, 1)[:, None, None]
    yumusak = cv2.GaussianBlur(n.astype(np.float32), (0, 0), 25)                   # üst ve alt sade ama KADEMELİ geçiş
    kademeli = (n * (1 - rampa) + yumusak * rampa).astype(np.uint8)
    assert ag.serit_bul(kademeli) is None
    png, o = ag.kalite(_png(n), "9:16")
    assert "tam_ekran" not in o and o["cozunurluk"] == [1536, 2752]                 # dokunulmaz, büyütme yok


def test_onbellekteki_seritli_gorsel_tam_ekrana(tmp_path):
    stil = ag.stil_kilidi("Malazgirt", 1071, "Malazgirt", ["Selçuklu", "Bizans"])
    sahne = {"gorsel_id": "mlz-1", "istem_en": "armies", "olcek": "genis"}
    istem = ag.sahne_istemi(stil, sahne, "9:16")
    img, _ = _letterbox()
    ag.kayit_yaz(tmp_path, "mlz-1", _png(img), {"cozunurluk": [1536, 2752]}, sahne, stil, istem, "9:16",
                 "gemini-3.1-flash-image", {})
    k = ag.onbellekten(tmp_path, "mlz-1", istem, "9:16")
    out = cv2.imread(k["yerel_yol"])
    assert out.shape[:2] == (1920, 1080) and ag.doluluk(out) == 1.0 and k["cozunurluk"] == [1080, 1920]
    assert json.loads((tmp_path / "mlz-1.json").read_text())["sha256"] == ag._sha(Path(k["yerel_yol"]))
    kucuk, _ = _letterbox(W=400, H=712, ih=120)                                     # tam ekrana getirilemez
    ag.kayit_yaz(tmp_path, "mlz-2", _png(kucuk), {"cozunurluk": [400, 712]}, dict(sahne, gorsel_id="mlz-2"), stil,
                 ag.sahne_istemi(stil, dict(sahne, gorsel_id="mlz-2"), "9:16"), "9:16", "gemini-3.1-flash-image", {})
    assert ag.onbellekten(tmp_path, "mlz-2", ag.sahne_istemi(stil, dict(sahne, gorsel_id="mlz-2"), "9:16"), "9:16") is None


# ================================================================== 4) final: tek görsel, kesintisiz hareket

def _g25(gid):
    return {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": gid, "hareket": "zoom_in"}, "aciklama": gid}


def test_final_cumlesi_ikinci_gorsele_bolunmez(monkeypatch):
    sen = {"format": "shorts", "kanca": "S1", "final": "S3", "cumleler": [
        {"id": "S1", "metin": "a", "amac": "kanca", "niyet": _g25("g1")},
        {"id": "S2", "metin": "b", "amac": "olay", "niyet": _g25("g2")},
        {"id": "S3", "metin": "c", "amac": "final", "niyet": _g25("g3")}]}
    cz, t = [], 0.0
    for i, s in enumerate((3.0, 7.0, 8.5)):
        cz.append({"cumle": f"S{i + 1}", "ses_bas_sn": t, "ses_sure_sn": s - 0.3, "goruntu_bas_sn": t, "goruntu_son_sn": t + s})
        t += s
    havuz = [{"gorsel_id": "g3", "aciklama": "c", "sahne": "final"}] + [
        {"gorsel_id": f"h{i}", "aciklama": "c", "sahne": "final"} for i in range(4)]
    c = sahne_bolucu.cekimlere_bol(sen, cz, havuz)
    final = [x for x in c if x["cumle"] == "S3"]
    assert len(final) == 1 and final[0]["sure_sn"] == pytest.approx(8.5)           # tek final görseli
    assert final[0]["niyet"]["gorsel25d"]["gorsel_id"] == "g3" and final[0]["niyet"]["gorsel25d"]["ease"] == "lin"
    assert veri.kural("shorts")["final_tek_gorsel"] is True
    asil = veri.kural                                                               # kural kapalıyken eski davranış: bölünür
    monkeypatch.setattr(veri, "kural", lambda ad: {**asil(ad), "final_tek_gorsel": False} if ad == "shorts" else asil(ad))
    eski = [x for x in sahne_bolucu.cekimlere_bol(sen, cz, havuz) if x["cumle"] == "S3"]
    assert len(eski) == 2 and eski[1]["niyet"]["gorsel25d"]["gorsel_id"] != "g3"     # sonda ekstra görsel (sorun)
