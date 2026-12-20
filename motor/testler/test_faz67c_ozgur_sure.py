"""Faz-67c — sinematik Shorts'ta yapay alt süre / cümle / kelime sınırları yok; yalnız 60 sn üst sınırı (offline).

Kadeş gerçek koşusu (2026-11-28): 38.5 sn'lik akıcı anlatım "hedef 45-60 sn: cümleleri uzat" kapısına takıldı."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from motor.uretim import anlati, sahne_bolucu, senaryo_uretici, sozlesme, veri

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_67c", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)

UZUN_CUMLE = ("Hitit savaş arabaları Orontes nehrinin kıyısında ilerlerken Mısır ordusunun dağınık birlikleri sabahın "
              "ilk ışıklarında neye uğradığını şaşırdı")   # 17 kelime (> 14)
KONU = {"kimlik": "kades-mo1274-oto", "format": "shorts", "baslik": "Kadeş", "ozet": "o", "hedef_sure_sn": [45, 60],
        "harita": {"evreler": [{"id": "E1", "baslik": "Dizilış"}]}}
GORSEL = [{"gorsel_id": "g1", "aciklama": "ordugâh"}]


def _sen(n=12, uzun=True):
    amac = ["kanca"] + ["olay"] * (n - 2) + ["final"]
    cs = [{"id": f"S{i}", "metin": "Neden kimse kazanmadı?" if i == 1 else (UZUN_CUMLE if uzun else "Ordular nehir kıyısında karşılaştı"), "amac": a, "kartlar": ["C1"],
           "niyet": {"tur": "harita", "evre": "E1", "metin": f"b{i}"}} for i, a in enumerate(amac, 1)]
    return {"format": "shorts", "ana_fikir": "Kadeş'te iki ordu çarpıştı, kesin galip çıkmadı.", "kanca": "S1",
            "final": f"S{n}", "cumleler": cs}


def _olc(cs):
    return {c["id"]: {"sure_sn": 1.5 if c["id"] == "S1" else 3.0} for c in cs}


@pytest.fixture
def sure(monkeypatch):
    deger = {"v": 0.0}
    monkeypatch.setattr(sahne_bolucu, "toplam_sure", lambda cz: deger["v"])
    monkeypatch.setattr(sozlesme, "senaryo_denetle", lambda s, a: [])
    monkeypatch.setattr(ou, "EN_AZ_GORSEL", {"shorts": 0, "uzun": 0})
    return deger


# ------------------------------------------------------------------ süre kapısı

def test_sinematik_38_5_sn_hatasiz_gecer(sure):
    sure["v"] = 38.5
    assert ou._sure_ve_anlati(_sen(), KONU, _olc, sinematik=True) == []
    assert ou.senaryo_denetle(_sen(), {}, KONU, GORSEL, _olc, motor="sinematik") == []


def test_sinematik_62_sn_ust_sinir_geri_beslemesi(sure):
    sure["v"] = 62.0
    h = ou.senaryo_denetle(_sen(), {}, KONU, GORSEL, _olc, motor="sinematik")
    assert len(h) == 1 and "62.0 sn" in h[0] and "üst sınırı 60 sn aşıldı" in h[0] and "kısalt" in h[0]
    sure["v"] = 60.0
    assert ou._sure_ve_anlati(_sen(), KONU, _olc, sinematik=True) == []          # sınır dahil


def test_sinematik_bos_anlati_alt_esigi(sure):
    sure["v"] = 12.0
    h = ou._sure_ve_anlati(_sen(), KONU, _olc, sinematik=True)
    assert h and "çok kısa (en az 20 sn)" in h[0]
    sure["v"] = 20.0
    assert ou._sure_ve_anlati(_sen(), KONU, _olc, sinematik=True) == []


def test_blender3d_sure_kapisi_degismedi(sure):
    sure["v"] = 38.5
    h = ou._sure_ve_anlati(_sen(8, uzun=False), KONU, _olc)
    assert h == ["ölçülen toplam süre 38.5 sn; hedef 45–60 sn: cümleleri uzat ya da cümle ekle (en çok 10 cümle, "
                 "cümle başına en çok 14 kelime)"]
    h = ou._sure_ve_anlati(_sen(), KONU, _olc)                                    # 12 cümle, 17 kelime: eski kapılar
    assert "12 cümle; Shorts için en çok 10" in h and "S2: 17 kelime; en çok 14" in h


def test_gercek_cizelgeyle_sinematik_kisa_anlati_gecer(monkeypatch):
    monkeypatch.setattr(sozlesme, "senaryo_denetle", lambda s, a: [])
    monkeypatch.setattr(ou, "EN_AZ_GORSEL", {"shorts": 0, "uzun": 0})
    s = _sen(11)
    toplam = sahne_bolucu.toplam_sure(sahne_bolucu.zaman_cizelgesi(s, _olc(s["cumleler"])))
    assert 20 < toplam < 45                                                        # eski kapı reddederdi
    assert ou.senaryo_denetle(s, {}, KONU, GORSEL, _olc, motor="sinematik") == []


# ------------------------------------------------------------------ anlati.py: varsayılan aynı, sinematik serbest

def test_anlati_varsayilan_davranis_ayni_sinematik_serbest():
    s = _sen()
    sr = _olc(s["cumleler"])
    eski, _ = anlati.shorts_denetle(s, sr)
    assert "12 cümle; Shorts için en çok 10" in eski and any("17 kelime; en çok 14" in x for x in eski)
    yeni, _ = anlati.shorts_denetle(s, sr, sinematik=True)
    assert yeni == []
    assert anlati.denetle(s, sr) == anlati.shorts_denetle(s, sr)
    assert anlati.denetle(s, sr, sinematik=True)[0] == []
    # serbestlik yalnız sayı/uzunluk: kanca, final, amaç sırası ve ana fikir kapıları sürer
    b = json.loads(json.dumps(s))
    b["cumleler"][0]["metin"] = "Bu bir başlangıç cümlesidir"
    b.pop("ana_fikir")
    h, _ = anlati.shorts_denetle(b, sr, sinematik=True)
    assert any("merak işareti" in x for x in h) and any("ana_fikir" in x for x in h)


# ------------------------------------------------------------------ istem

def test_sinematik_istemde_45_sn_ve_14_kelime_baskisi_yok(monkeypatch):
    monkeypatch.setattr(veri, "takimlar", lambda: {"a": {"rol": "suvari"}})
    temel = senaryo_uretici.istem(KONU, {"kartlar": [{"id": "C1", "guven": "kesin", "iddia": "x"}]})
    k = veri.kural("shorts")["cumle"]
    eski = f"- En çok {k['en_cok']} cümle, cümle başına en çok {k['en_cok_kelime']} kelime."
    assert eski in temel                                                           # ortak istem (blender3d) değişmedi
    yeni = ou.sinematik_istem(temel)
    assert eski not in yeni and "Cümle sayısı ve uzunluğu serbest" in yeni and "60 sn" in yeni
    assert "geçer" in ou.sinematik_istem("başka istem")                            # satır yoksa geçersiz kılma notu
    kur = ou.sinematik_kurallari(KONU, GORSEL)
    assert ou.SINEMATIK_SURE_KURALI in kur and "en çok 60 sn" in kur
    assert "45" not in kur.split("ANLATIM")[1].split("\n")[0].replace("30–45", "")
    assert "9–10 cümle" not in kur and "10–14 kelime" not in kur
    assert "9–10 cümle" in ou.gorsel_kurallari(KONU, GORSEL)                       # blender3d istemi aynı


def test_senaryo_uret_sinematik_istemi_kullanir(monkeypatch):
    istemler = []
    monkeypatch.setattr(senaryo_uretici, "istem", lambda k, a, h: "- En çok 10 cümle, cümle başına en çok 14 kelime.")
    monkeypatch.setattr(ou, "kaynak_ihtiyati_kurali", lambda a, b: "")
    monkeypatch.setattr(ou, "rol_adlarini_esle", lambda s, k: [])
    monkeypatch.setattr(ou, "senaryo_denetle", lambda *a, **k: [])

    class G:
        def tamamla(self, istem, adim, baglam):
            istemler.append(istem)
            return json.dumps(_sen(3))
    ou.senaryo_uret(G(), KONU, {}, GORSEL, motor="sinematik")
    assert "14 kelime" not in istemler[0] and "serbest" in istemler[0]
    monkeypatch.setattr(ou, "gorsel_kurallari", lambda k, g: "")
    ou.senaryo_uret(G(), KONU, {}, GORSEL)
    assert "en çok 14 kelime" in istemler[1]                                       # blender3d aynı


# ------------------------------------------------------------------ üretim hattı ve planla

def test_uretim_hatti_sinematik_anlatiyi_serbest_denetler():
    src = (KOK / "motor/uretim/uretim_hatti.py").read_text()
    assert 'anlati.denetle(sen, sureler, sinematik=True) if gmotor == "sinematik" else anlati.denetle(sen, sureler)' in src
    assert ou.SINEMATIK_SHORTS_SURE == (20.0, 60.0)


def test_planla_sinematik_shorts_hedef_suresi():
    src = (KOK / "otonom_uret.py").read_text()
    assert 'if sinematik and bicim == "shorts":' in src and 'k["hedef_sure_sn"] = list(SINEMATIK_SHORTS_SURE)' in src
    k = ou.konu_kur(KOK / "motor/uretim/pilotlar/otlukbeli-1473", "Otlukbeli", "shorts")
    assert k["hedef_sure_sn"] == [40, 50]                                          # blender3d: Faz-77 ≈45 sn
