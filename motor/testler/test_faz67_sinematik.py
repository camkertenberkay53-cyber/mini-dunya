"""Faz-67 — sinematik görsel motoru (AI dönem sahnesi + taktik harita, 3D yok) — tamamen offline.

Gerçek Gemini görsel API'si ÇAĞRILMAZ: ai_gorsel.Uretici'nin 'gonder' ve 'uyku' bağımlılıkları taklit edilir; HTTP hata
sınıflandırması urllib.request.urlopen taklidiyle sınanır. Görseller numpy gürültüsünden üretilen PNG'lerdir."""
from __future__ import annotations

import base64
import copy
import importlib.util
import io
import json
import subprocess
import urllib.error
from pathlib import Path

import cv2
import numpy as np
import pytest

from motor.uretim import gorsel25d, konu_profili as kp, sozlesme, veri
from motor.varlik import ai_gorsel as ag, commons_toplayici as ct, tarihi_gorsel as tg

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_67", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)
MOHAC = json.loads((KOK / "deneyler/faz66/mohac_havuz.json").read_text())
KIT_VAR = bool(veri.kitler())


def _png(w: int, h: int, tohum: int = 0) -> bytes:
    rng = np.random.default_rng(tohum)
    img = rng.integers(0, 255, (h, w, 3), dtype=np.uint8)
    img[: h // 2, :, tohum % 3] = 255   # dHash'leri birbirinden ayırmak için tohuma bağlı yapı
    img[:, : (tohum * 37) % w, :] //= 3
    return cv2.imencode(".png", img)[1].tobytes()


def _yanit(png: bytes) -> dict:
    return {"candidates": [{"content": {"parts": [{"text": "x", "thought": True},
                                                  {"inlineData": {"mimeType": "image/png",
                                                                  "data": base64.b64encode(png).decode()}}]}}]}


def _kayit(i, metin, yil):
    return {"id": f"ark_{i:03d}", "iddia": metin, "durum": "dogrulanmis", "yil": None, "iddia_atomlari": {"yil": [yil]},
            "bagimsiz_kaynak_sayisi": 2, "kaynaklar": [{"id": "wp", "url": "https://x", "eser": "x", "tur": "ansiklopedi"}]}


KADES = {"konum": {"enlem": 34.56, "boylam": 36.51}, "kayitlar": [
    _kayit(1, "Kadeş Muharebesi MÖ 1274'te Mısır ile Hitit orduları arasında yapıldı.", -1274),
    _kayit(2, "Mısır firavunu II. Ramses Hitit kralı Muvattalli ile savaştı.", -1274),
    _kayit(3, "Hitit savaş arabaları Mısır ordusuna saldırdı.", -1274)]}
PREVEZE = {"kayitlar": [_kayit(i, t, 1538) for i, t in enumerate([
    "Preveze Deniz Muharebesi 1538'de Osmanlı donanması ile Venedik ve Haçlı donanması arasında yapıldı.",
    "Barbaros Hayreddin Paşa komutasındaki Osmanlı donanması 1538'de kadırgalarla saldırdı.",
    "The Venetian fleet withdrew in 1538 after the naval battle with the Ottoman fleet.",
    "Osmanlı kadırgaları 1538'de Venedik gemilerini kuşattı."], 1)]}
MALAZGIRT = {"kayitlar": [_kayit(i, t, 1071) for i, t in enumerate([
    "Malazgirt Meydan Muharebesi 1071'de Selçuklu ordusu ile Bizans ordusu arasında yapıldı.",
    "Selçuklu sultanı Alparslan Bizans imparatoru Romen Diyojen'i yendi.",
    "Selçuklu atlı okçuları Bizans ordusunu kuşattı.",
    "Bizans ordusunun bir kısmı 1071'de savaş alanından çekildi."], 1)]}


# ================================================================== 1) kitsiz konular sinematikte hazırlık kapısından geçer

@pytest.mark.skipif(not KIT_VAR, reason="dönem kitleri yok (eksik kurulum)")
@pytest.mark.parametrize("konu,havuz,donemler", [
    ("Kadeş Muharebesi", KADES, ["evrensel"]),
    ("Preveze Deniz Muharebesi", PREVEZE, ["osmanli-15yy"]),
    ("Malazgirt Meydan Muharebesi", MALAZGIRT, ["evrensel"]),   # 15. yy Bizans kiti 1071'e uymaz
    ("Mohaç Meydan Muharebesi", MOHAC, ["osmanli-15yy"]),
])
def test_kitsiz_konular_sinematik_kapidan_gecer(konu, havuz, donemler):
    k, m, kat = kp.olustur(konu, copy.deepcopy(havuz), gorsel_motoru="sinematik")
    assert kat == [] and k["donemler"] == donemler and m["gorsel_motoru"] == "sinematik"
    assert sozlesme.konu_denetle(k) == []                                          # şema + (sanal) dönem kiti
    r = kp.profil_denetle(k, m, kat, ("shorts",), gorsel_motoru="sinematik")
    assert r["gecti"], r["hatalar"]
    assert not any("3D" in h for h in r["hatalar"])


@pytest.mark.skipif(not KIT_VAR, reason="dönem kitleri yok")
def test_blender3d_kitsiz_konuyu_hala_reddeder():
    k, m, kat = kp.olustur("Kadeş Muharebesi", copy.deepcopy(KADES))   # varsayılan blender3d
    assert k["donemler"] == [] and "gorsel_motoru" not in m
    r = kp.profil_denetle(k, m, kat)
    assert not r["gecti"] and any("desteklenen 3D dönem kiti yok" in x for x in r["hatalar"])
    k, m, kat = kp.olustur("Preveze Deniz Muharebesi", copy.deepcopy(PREVEZE))
    assert any("olay türü deniz" in x for x in kp.profil_denetle(k, m, kat)["hatalar"])
    # sinematikte deniz yalnız uyarı
    k, m, kat = kp.olustur("Preveze Deniz Muharebesi", copy.deepcopy(PREVEZE), gorsel_motoru="sinematik")
    r = kp.profil_denetle(k, m, kat, gorsel_motoru="sinematik")
    assert r["gecti"] and any("deniz" in u for u in r["uyarilar"])


def test_sinematik_profil_eksik_taraf_ve_yil_reddeder():
    h = {"kayitlar": [_kayit(i, f"Bilinmeyen bir olay yaşandı ve ordu ilerledi {i}.", 1300) for i in range(1, 4)]}
    for x in h["kayitlar"]:
        x["iddia_atomlari"] = {}
    try:
        k, m, kat = kp.olustur("Bilinmeyen Olay", h, gorsel_motoru="sinematik")
    except kp.ProfilHatasi:
        return
    r = kp.profil_denetle(k, m, kat, gorsel_motoru="sinematik")
    assert not r["gecti"] and any(x.startswith(("taraf", "tarih")) for x in r["hatalar"])


@pytest.mark.skipif(not KIT_VAR, reason="dönem kitleri yok")
def test_sinematik_kapi_tek_taraf_yil_donem_koordinat_hatalari():
    k, m, kat = kp.olustur("Kadeş Muharebesi", copy.deepcopy(KADES), gorsel_motoru="sinematik")
    tek = dict(m, taraflar=m["taraflar"][:1])
    assert any(x.startswith("taraf: en az 2") for x in kp.profil_denetle(k, tek, kat, gorsel_motoru="sinematik")["hatalar"])
    yilsiz = dict(m, tarih=dict(m["tarih"], yil=None))
    assert any(x.startswith("tarih:") for x in kp.profil_denetle(k, yilsiz, kat, gorsel_motoru="sinematik")["hatalar"])
    assert any(x.startswith("dönem:") for x in
               kp.profil_denetle(dict(k, donemler=["osmanli-15yy"]), m, kat, gorsel_motoru="sinematik")["hatalar"])
    kotu = dict(m, konum={"enlem": 123.0, "boylam": 0.0})
    assert any("koordinat" in x for x in kp.profil_denetle(k, kotu, kat, gorsel_motoru="sinematik")["hatalar"])
    hsiz = {x: v for x, v in k.items() if x != "harita"}
    assert any(x.startswith("harita") for x in kp.profil_denetle(hsiz, m, kat, gorsel_motoru="sinematik")["hatalar"])


@pytest.mark.skipif(not KIT_VAR, reason="dönem kitleri yok")
def test_evrensel_sanal_kit_blender_derlemesine_girmez():
    assert {x["etiket"] for x in veri.kitler().values()} >= {"evrensel"}
    assert not list((KOK / "motor/kit/faz3").glob("*evrensel*"))                 # sanal: dosyası yok
    assert veri.kitler()["_evrensel"]["sanal"] is True


def test_korunan_moduller_degismedi():
    # Faz-73: harita.py kullanıcı isteğiyle değişti (etiket çakışması); korunan modüller plan_denetim + kaos sinema
    d = subprocess.run(["git", "diff", "--stat", "origin/main", "--", "motor/uretim/plan_denetim.py", "kaos/sinema/motor.py"],
                       cwd=KOK, capture_output=True, text=True)
    if d.returncode != 0:
        pytest.skip("origin/main yok")
    assert d.stdout.strip() == ""


# ================================================================== 2) stil kilidi

def test_stil_kilidi_deterministik_ve_her_isteme_girer():
    a = ag.stil_kilidi("Kadeş Muharebesi", -1274, "Kadeş", ["Mısır", "Hitit"], "kara")
    b = ag.stil_kilidi("Kadeş Muharebesi", -1274, "Kadeş", ["Mısır", "Hitit"], "kara")
    assert a == b and len(a["ozet"]) == 16
    assert "13th century BCE" in a["donem"] and "terracotta" in a["palet"]      # antik palet
    istemler = [ag.sahne_istemi(a, {"istem_en": f"scene {i}", "olcek": o}, "9:16")
                for i, o in enumerate(("genis", "orta", "yakin"))]
    for i in istemler:
        assert a["metin"] in i and a["yasaklar"] in i and "vertical" in i and "9:16" in i
    for yasak in ("no text", "no watermark", "no modern objects", "no cartoon"):
        assert yasak in a["yasaklar"]
    assert "period-accurate costume, armor" in a["donem"]
    d = ag.stil_kilidi("Preveze", 1538, "Preveze", ["Osmanlı", "Venedik"], "deniz")
    assert "teal" in d["palet"] and d["ozet"] != a["ozet"]
    assert "horizontal" in ag.sahne_istemi(d, {"istem_en": "x"}, "16:9")
    # istem özeti stil değişince değişir → önbellek eski stilden görseli kullanmaz
    assert ag.istem_ozeti(ag.sahne_istemi(a, {"istem_en": "x"}, "9:16"), "9:16") != \
        ag.istem_ozeti(ag.sahne_istemi(d, {"istem_en": "x"}, "9:16"), "9:16")


def test_stil_bilgisi_pilottan_ve_metadan():
    k = json.loads((KOK / "motor/uretim/pilotlar/otlukbeli-1473/konu.json").read_text())
    b = ou.stil_bilgisi(k)
    assert b["yil"] == 1473 and len(b["taraflar"]) >= 2
    m = {"tarih": {"yil": -1274}, "yer": "Kadeş", "taraflar": [{"ad": "Mısır"}, {"ad": "Hitit"}],
         "olay_turu": {"tur": "kara"}}
    assert ou.stil_bilgisi({"baslik": "Kadeş"}, m) == {"baslik": "Kadeş", "yil": -1274, "yer": "Kadeş",
                                                       "taraflar": ["Mısır", "Hitit"], "olay_turu": "kara", "donem": "-1274"}
    assert ou.stil_bilgisi({"baslik": "X", "ozet": "MÖ 52'de değil, MÖ 1274 yılında"})["yil"] == -1274


def test_bilinmeyen_model_adi_reddedilir(monkeypatch):
    monkeypatch.setenv("AI_GORSEL_MODELLERI", "imagen-4.0-generate-001")
    with pytest.raises(ag.GorselHatasi, match="doğrulanmamış"):
        ag.modeller()
    monkeypatch.setenv("AI_GORSEL_MODELLERI", "gemini-3.1-flash-lite-image")
    assert ag.modeller() == ("gemini-3.1-flash-lite-image",)
    g = ag.govde("p", "9:16", "gemini-3.1-flash-lite-image")
    assert g["generationConfig"] == {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "9:16", "imageSize": "1K"}}


# ================================================================== 3) retry / backoff / eşzamanlılık

class Gonderici:
    def __init__(self, plan):
        self.plan, self.cagrilar = list(plan), []

    def __call__(self, url, veri, anahtar, zaman_asimi):
        self.cagrilar.append((url.split("/models/")[1].split(":")[0], veri["contents"][0]["parts"][0]["text"]))
        x = self.plan.pop(0) if self.plan else self.plan_son
        if isinstance(x, Exception):
            raise x
        return x


def test_retry_sinirli_ve_retry_after_tavanli():
    uyku = []
    g = Gonderici([ag.GorselHatasi("kota", "429", 429, bekle=500.0), ag.GorselHatasi("sunucu", "503", 503),
                   _yanit(_png(768, 1365))])
    u = ag.Uretici("AIza", gonder=g, uyku=uyku.append, en_cok_bekleme=60)
    r = u.uret("p", "9:16")
    assert r["model"] == "gemini-3.1-flash-image" and r["retry"] == 2 and r["deneme"] == 3
    assert uyku == [60, 12.0] and u.cagri == 3 and u.retry == 2                   # Retry-After 500 → tavan 60


def test_tukenince_acik_hata_sonsuz_dongu_yok():
    uyku = []
    g = Gonderici([])
    g.plan_son = ag.GorselHatasi("sunucu", "500", 500)
    g.plan = [ag.GorselHatasi("sunucu", "500", 500)] * 6
    u = ag.Uretici("AIza", gonder=g, uyku=uyku.append, deneme=3)
    with pytest.raises(ag.GorselHatasi) as e:
        u.uret("p", "16:9")
    assert e.value.sinif == "tukendi" and u.cagri == 6 and len(uyku) == 4       # 2 model × 3 deneme, sonda bekleme yok
    assert [m for m, _ in g.cagrilar] == ["gemini-3.1-flash-image"] * 3 + ["gemini-3.1-flash-lite-image"] * 3


def test_model_yok_ve_yetki_tekrar_edilmez_sonraki_modele_gecilir():
    uyku = []
    g = Gonderici([ag.GorselHatasi("model_yok", "404", 404), _yanit(_png(768, 1365))])
    u = ag.Uretici("AIza", gonder=g, uyku=uyku.append)
    assert u.uret("p", "9:16")["model"] == "gemini-3.1-flash-lite-image" and uyku == []
    g.plan = [_yanit(_png(768, 1365))]
    u.uret("p", "9:16")
    assert g.cagrilar[-1][0] == "gemini-3.1-flash-lite-image"                    # 404 veren model bu koşuda atlanır
    g2 = Gonderici([ag.GorselHatasi("yetki", "403", 403), ag.GorselHatasi("yetki", "403", 403)])
    with pytest.raises(ag.GorselHatasi, match="tukendi"):
        ag.Uretici("AIza", gonder=g2, uyku=uyku.append).uret("p", "9:16")
    assert len(g2.cagrilar) == 2 and uyku == []


def test_anahtarsiz_uretici_kurulmaz():
    with pytest.raises(ag.GorselHatasi, match="anahtar"):
        ag.Uretici("")


def test_http_hata_siniflandirmasi_ve_anahtar_sizmaz(monkeypatch):
    def hata(kod, ra=None):
        def f(req, timeout):
            assert req.get_header("X-goog-api-key") == "GIZLI"
            raise urllib.error.HTTPError(req.full_url, kod, "x", {"Retry-After": ra} if ra else {}, io.BytesIO(b""))
        return f
    for kod, sinif in ((429, "kota"), (404, "model_yok"), (400, "istek_gecersiz"), (403, "yetki"), (503, "sunucu")):
        monkeypatch.setattr(ag.urllib.request, "urlopen", hata(kod, "7"))
        with pytest.raises(ag.GorselHatasi) as e:
            ag._gonder(ag.API.format(model="m"), {}, "GIZLI", 5)
        assert e.value.sinif == sinif and e.value.bekle == 7.0 and "GIZLI" not in str(e.value)

    def zaman(req, timeout):
        raise TimeoutError()
    monkeypatch.setattr(ag.urllib.request, "urlopen", zaman)
    with pytest.raises(ag.GorselHatasi, match="zaman_asimi"):
        ag._gonder("https://x.test/m", {}, "GIZLI", 5)


def test_dusunce_taslagi_gorsel_olarak_alinmaz():
    taslak, son = _png(64, 64, 1), _png(64, 64, 2)
    y = {"candidates": [{"content": {"parts": [
        {"inlineData": {"data": base64.b64encode(taslak).decode()}, "thought": True},
        {"inlineData": {"data": base64.b64encode(son).decode()}}]}}]}
    assert ag.gorsel_ayikla(y) == son


def test_engellenen_ve_gorselsiz_yanit():
    with pytest.raises(ag.GorselHatasi, match="engellendi"):
        ag.gorsel_ayikla({"promptFeedback": {"blockReason": "SAFETY"}})
    with pytest.raises(ag.GorselHatasi, match="icerik_yok"):
        ag.gorsel_ayikla({"candidates": [{"content": {"parts": [{"text": "yalnız metin"}]}, "finishReason": "STOP"}]})


# ================================================================== 4) kalite kapısı

def test_kalite_kapisi_kirpar_ve_reddeder():
    png, o = ag.kalite(_png(1600, 1600), "9:16")
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    assert img.shape[:2] == (1600, 900) and o["kirpma"] == [350, 0, 900, 1600]    # merkezden, büyütmesiz
    _, o = ag.kalite(_png(1365, 768), "16:9")
    assert o["kirpma"] is None
    with pytest.raises(ag.GorselHatasi, match="kısa kenar"):
        ag.kalite(_png(1024, 1024), "9:16")                                       # kırpınca 576 px
    with pytest.raises(ag.GorselHatasi, match="tek renk"):
        ag.kalite(cv2.imencode(".png", np.full((1365, 768, 3), 90, np.uint8))[1].tobytes(), "9:16")
    with pytest.raises(ag.GorselHatasi, match="çözülemedi"):
        ag.kalite(b"bozuk", "9:16")


# ================================================================== 5) önbellek, kısmi başarısızlık, kopya, rapor

def _sahneler(n=4):
    return [{"gorsel_id": f"t-oto-sahne-{i:02d}", "aciklama": f"sahne {i}", "istem_en": f"scene number {i}",
             "olcek": ("genis", "orta", "yakin")[i % 3], "sahne": "olay", "commons_sorgu": f"q{i}"} for i in range(1, n + 1)]


def _uretici(basarisiz=(), ayni=False):
    def gonder(url, veri, anahtar, zaman_asimi):
        t = veri["contents"][0]["parts"][0]["text"]
        gonder.n += 1
        if any(f"scene number {i}\n" in t for i in basarisiz):
            raise ag.GorselHatasi("istek_gecersiz", "400", 400)
        tohum = 0 if ayni else int(t.split("scene number ")[1].split("\n")[0])
        return _yanit(_png(768, 1365, tohum))
    gonder.n = 0
    return ag.Uretici("AIza", gonder=gonder, uyku=lambda s: None), gonder


STIL = ag.stil_kilidi("T", 1473, "Otlukbeli", ["Osmanlı", "Akkoyunlu"])
BILGI = {"yil": 1473, "yer": "Otlukbeli", "donem": "1473", "taraflar": ["Osmanlı", "Akkoyunlu"]}


def test_basarili_sahneler_onbellekten_basarisiz_yeniden_denenir(tmp_path):
    u, g = _uretici(basarisiz=(2,))
    kabul, rap = ag.toplu_uret(_sahneler(), STIL, "9:16", u, tmp_path, BILGI)
    assert [r["durum"] for r in rap] == ["tamam", "basarisiz", "tamam", "tamam"] and len(kabul) == 3
    assert rap[1]["kaynak"] is None and "istek_gecersiz" in rap[1]["hata"]
    ilk = g.n
    u2, g2 = _uretici()
    kabul, rap = ag.toplu_uret(_sahneler(), STIL, "9:16", u2, tmp_path, BILGI)
    assert [r["kaynak"] for r in rap] == ["cache", "ai", "cache", "cache"] and len(kabul) == 4
    assert g2.n == 1 and ilk >= 3                                                  # yalnız başarısız sahne üretildi
    oz = ag.rapor_ozeti(rap, u2)
    assert (oz["sahne"], oz["ai"], oz["cache"], oz["commons"], oz["basarisiz"], oz["api_cagri"]) == (4, 1, 3, 0, 0, 1)
    # bozulan dosya önbellekten kullanılmaz (SHA)
    (tmp_path / "t-oto-sahne-01.png").write_bytes(b"x")
    u3, g3 = _uretici()
    _, rap = ag.toplu_uret(_sahneler(1), STIL, "9:16", u3, tmp_path, BILGI)
    assert rap[0]["kaynak"] == "ai" and g3.n == 1


def test_sahne_kaydi_alanlari_ve_lisans_kapisi(tmp_path, monkeypatch):
    u, _ = _uretici()
    kabul, rap = ag.toplu_uret(_sahneler(1), STIL, "9:16", u, tmp_path, BILGI)
    r = rap[0]
    assert set(r) >= {"gorsel_id", "durum", "kaynak", "model", "deneme", "retry", "sure_sn", "hata", "istem_ozeti"}
    k = kabul[0]
    assert k["lisans_turu"] == "AI-URETIM" and k["onay"]["insan_onayi"] is False and k["uretim"]["stil_ozeti"] == STIL["ozet"]
    assert STIL["metin"] in k["uretim"]["istem"] and k["onerilen_seviye"] == "kenburns"
    assert tg.ai_kaydi_mi(k) and tg.denetle(k) == []
    for boz in ({"onay": dict(k["onay"], insan_onayi=True)}, {"uretim": {}}, {"lisans_turu": "AI"},
                {"onay": dict(k["onay"], kaynak_edinimi="otomatik_toplayici")}):
        b = dict(k, **boz)
        assert not tg.ai_kaydi_mi(b) and tg.denetle(b), boz
    monkeypatch.setattr(tg, "YAN_DOSYA_KOK", tmp_path)
    monkeypatch.setattr(tg, "KAYIT", tmp_path / "yok.json")
    yol, _g = tg.dogrulanmis_dosya("t-oto-sahne-01")
    assert yol == tmp_path / "t-oto-sahne-01.png"


def test_ayni_gorsel_iki_sahnede_kabul_edilmez(tmp_path):
    u, _ = _uretici(ayni=True)
    kabul, rap = ag.toplu_uret(_sahneler(3), STIL, "9:16", u, tmp_path, BILGI)
    assert len(kabul) == 1 and all("dHash" in r["hata"] for r in rap[1:])


def test_ai_yoksa_yalniz_ilgili_commons_ve_yoksa_basarisiz(tmp_path):
    u, _ = _uretici(basarisiz=(1, 2))
    yedek_cagri = []

    def yedek(s):
        yedek_cagri.append(s["gorsel_id"])
        return {"gorsel_id": s["gorsel_id"], "lisans_turu": "PD-Art"} if s["gorsel_id"].endswith("01") else None
    kabul, rap = ag.toplu_uret(_sahneler(2), STIL, "9:16", u, tmp_path, BILGI, yedek)
    assert [r["kaynak"] for r in rap] == ["commons", None] and rap[1]["durum"] == "basarisiz"
    assert "Commons görseli bulunamadı" in rap[1]["hata"] and len(kabul) == 1 and len(yedek_cagri) == 2


def test_ilgisiz_commons_elenir():
    ilgisiz = {"baslik": "File:Battle of Lepanto 1571.jpg", "meta": {"ImageDescription": "naval battle painting"}}
    ilgili = {"baslik": "File:Otlukbeli battle miniature.jpg", "meta": {}}
    z = ["Otlukbeli", "Akkoyunlu", "Osmanlı"]
    assert ct.baglam_disi(ilgisiz, z) and "ilgisiz" in ct.baglam_disi(ilgisiz, z)
    assert ct.baglam_disi(ilgili, z) is None and ct.baglam_disi(ilgisiz, ()) is None
    assert ct.baglam_disi({"baslik": "File:x.jpg", "meta": {"ObjectName": "Ottoman army (Osmanlı)"}}, z) is None


def test_commons_yedegi_lisanssizi_kapidan_gecse_de_almaz(tmp_path, monkeypatch):
    monkeypatch.setattr(tg, "dogrulanmis_dosya", lambda gid: (tmp_path / gid, {}))
    lis = {"v": "CC-BY-NC-4.0"}
    y = ou.commons_yedegi({"yer": "Otlukbeli", "taraflar": ["Osmanlı"]},
                          lambda s, h: {"gorsel_id": s["gorsel_id"], "lisans_turu": lis["v"]}, tmp_path)
    assert y({"gorsel_id": "a", "commons_sorgu": "q"}) is None
    lis["v"] = "PD-Art"
    assert y({"gorsel_id": "a", "commons_sorgu": "q"})["lisans_turu"] == "PD-Art"


def test_commons_yedegi_zorunlu_kelime_ve_lisans(tmp_path):
    alinan = []

    def topla(s, hedef):
        alinan.append(s)
        return {"gorsel_id": s["gorsel_id"], "lisans_turu": "CC-BY-NC-4.0"}   # izinsiz lisans
    y = ou.commons_yedegi({"yer": "Otlukbeli", "taraflar": ["Osmanlı", "Akkoyunlu"]}, topla, tmp_path)
    assert y({"gorsel_id": "a", "commons_sorgu": "otlukbeli battle", "aciklama": "x"}) is None
    assert alinan[0]["zorunlu_kelimeler"] == ["Akkoyunlu", "Osmanlı", "Otlukbeli"]
    assert y({"gorsel_id": "b", "commons_sorgu": ""}) is None and len(alinan) == 1   # sorgu yoksa denenmez
    assert ou.commons_yedegi({"yer": "", "taraflar": []}, topla, tmp_path)({"gorsel_id": "c", "commons_sorgu": "q"}) is None


# ================================================================== 6) kamera

def _sen(olcekler, amaclar=None, harita_ara=()):
    cs = []
    for i, _o in enumerate(olcekler):
        if i in harita_ara:
            cs.append({"id": f"H{i}", "amac": "olay", "niyet": {"tur": "harita", "evre": "E1"}})
        cs.append({"id": f"S{i}", "amac": (amaclar or ["baglam"] * len(olcekler))[i],
                   "niyet": {"tur": "gorsel25d", "aciklama": "x", "gorsel25d": {"gorsel_id": f"g{i}"}}})
    return {"cumleler": cs}, [{"gorsel_id": f"g{i}", "olcek": o} for i, o in enumerate(olcekler)]


def test_kamera_ardisik_tekrar_yok_yakin_planda_zoom_yok():
    sen, gl = _sen(["orta", "genis", "yakin", "orta", "orta", "genis", "orta"],
                   ["kanca", "olay", "olay", "olay", "olay", "baglam", "final"])
    o = ou.kamera_ata(sen, gl)
    assert sen["cumleler"][0]["niyet"]["gorsel25d"].get("hareket") is None          # özgün senaryo değişmez
    h = [c["niyet"]["gorsel25d"]["hareket"] for c in o["cumleler"]]
    assert h[2] == {"bas": [0.5, 0.5, 1.0], "son": [0.5, 0.5, 1.0], "ease": "inout"}
    adlar = [x if isinstance(x, str) else "sabit_kadraj" for x in h]
    assert all(a != b for a, b in zip(adlar, adlar[1:])), adlar
    assert all(x in ou.SINEMATIK_HAREKETLER for x in adlar if x != "sabit_kadraj")
    assert ou.kamera_ata(sen, gl) == o                                             # deterministik
    k = gorsel25d.yumusak_kamera(h[2])
    assert k["bas"][2] == k["son"][2] == 1.0


def test_kamera_genligi_sinirli_titresimsiz_kenar_tasmasiz():
    for h in ou.SINEMATIK_HAREKETLER:
        k = gorsel25d.yumusat({"gorsel_id": "x", "hareket": h, "guc": 2.0})
        assert k["sarsinti"] == 0.0 and k["yorunge"] == 0.0 and k["hareket"]["ease"] == "inout"
        for a in (k["hareket"]["bas"], k["hareket"]["son"]):
            assert 1.0 <= a[2] <= 1.08 + 1e-9
            m = gorsel25d._kayma_siniri(a[2])
            assert abs(a[0] - 0.5) <= m + 1e-9 and abs(a[1] - 0.5) <= m + 1e-9


# ================================================================== 7) senaryo kapısı ve üretim hattı

def test_sinematik_senaryo_3d_niyeti_reddeder(monkeypatch):
    monkeypatch.setattr(sozlesme, "senaryo_denetle", lambda s, a: [])
    monkeypatch.setattr(ou, "EN_AZ_GORSEL", {"shorts": 1, "uzun": 1})
    konu = {"harita": {"evreler": [{"id": "E1"}]}, "hedef_sure_sn": [45, 60]}
    s = {"format": "shorts", "cumleler": [
        {"id": "S1", "niyet": {"tur": "3d", "roller": []}},
        {"id": "S2", "niyet": {"tur": "gorsel25d", "aciklama": "a", "gorsel25d": {"gorsel_id": "g"}}}]}
    h = ou.senaryo_denetle(s, {}, konu, [{"gorsel_id": "g"}], motor="sinematik")
    assert h == ["S1: sinematik modda '3d' niyeti kullanılamaz; 'gorsel25d' dönem sahnesi ya da 'harita' seç"]
    k = ou.sinematik_kurallari({"harita": {"evreler": [{"id": "E1", "baslik": "b"}]}, "hedef_sure_sn": [45, 60]},
                               [{"gorsel_id": "g", "aciklama": "a"}])
    assert "'3d' niyeti YASAK" in k and "harita" in k
    kk = {"harita": {"evreler": []}, "hedef_sure_sn": [45, 60]}
    assert ou.gorsel_kurallari(kk, [], "sinematik") == ou.sinematik_kurallari(kk, [])


def test_uretim_hatti_sinematikte_3d_cesitlilik_kapisini_atlar(tmp_path):
    src = (KOK / "motor/uretim/uretim_hatti.py").read_text()
    assert 'gmotor == "sinematik" and not uc_d_var' in src and '"atlandi": "sinematik: 3D çekim yok"' in src


def test_parcalar_ve_uretim_ozeti(tmp_path):
    is_ = tmp_path / "is"
    is_.mkdir()
    (is_ / "uretim_ayari.json").write_text(json.dumps({"gorsel_motoru": "sinematik", "planlama_sn": 40.0}))
    rap = [{"gorsel_id": "a", "durum": "tamam", "kaynak": "ai", "model": "m", "retry": 1},
           {"gorsel_id": "b", "durum": "basarisiz", "kaynak": None, "model": None, "retry": 2, "hata": "tukendi"},
           {"gorsel_id": "c", "durum": "tamam", "kaynak": "cache", "model": "m", "retry": 0},
           {"gorsel_id": "d", "durum": "tamam", "kaynak": "commons", "model": None, "retry": 0}]

    class U:
        cagri, retry = 6, 3
    (is_ / "gorsel_raporu.json").write_text(json.dumps(ag.rapor_ozeti(rap, U())))
    r = {"gecti": True, "durum": "TAMAM", "sure_sn": 20.0,
         "mp4": {"sure_sn": 52.1, "cozunurluk": [1080, 1920], "boyut_mb": 21.4}}
    o = ou.uretim_ozeti(is_, r)
    assert o["gecti"] and o["uretim_sn"] == 60.0 and o["video_sn"] == 52.1 and o["cozunurluk"] == [1080, 1920]
    assert o["sahne"] == {"sahne": 4, "ai": 1, "cache": 1, "commons": 1, "basarisiz": 1, "tekrar_denenen": 2}
    assert (o["api_cagri"], o["retry"]) == (6, 3) and o["basarisiz_sahneler"] == [{"gorsel_id": "b", "hata": "tukendi"}]
    o = ou.uretim_ozeti(is_, dict(r, gecti=False, durum="HATA"))
    assert o["gecti"] is False and any("kurgu başarısız" in h for h in o["hatalar"])
    (is_ / "gorsel_raporu.json").unlink()
    o = ou.uretim_ozeti(is_, r)
    assert o["gecti"] is False and "gorsel_raporu.json yok" in o["hatalar"][0]   # rapor yoksa başarı denmez
    (is_ / "uretim_ayari.json").write_text(json.dumps({"gorsel_motoru": "blender3d"}))
    assert ou.uretim_ozeti(is_, r)["gecti"] is True and "sahne" not in ou.uretim_ozeti(is_, r)


# ================================================================== 8) uçtan uca planla (Kadeş — kitsiz konu)

@pytest.mark.skipif(not KIT_VAR, reason="dönem kitleri yok")
def test_planla_sinematik_kitsiz_konu_uctan_uca(tmp_path, monkeypatch):
    from motor.uretim import anlati, sahne_bolucu
    monkeypatch.setattr(sozlesme, "senaryo_denetle", lambda s, a: [])
    monkeypatch.setattr(anlati, "shorts_denetle", lambda s, sr, **_: ([], {}))
    monkeypatch.setattr(ou, "EN_AZ_GORSEL", {"shorts": 3, "uzun": 3})
    monkeypatch.setattr(sahne_bolucu, "zaman_cizelgesi", lambda s, sr: None)
    monkeypatch.setattr(sahne_bolucu, "toplam_sure", lambda c: 50.0)
    monkeypatch.setattr(ou, "GORSEL_KOK", tmp_path / "gorsel")
    monkeypatch.setattr(tg, "dogrulanmis_dosya", lambda gid: (tmp_path / gid, {}))
    sahneler = [{"aciklama": f"Sahne {i}", "istem_en": f"scene number {i}", "olcek": o, "sahne": "olay",
                 "commons_sorgu": f"kadesh {i}"} for i, o in enumerate(("genis", "orta", "yakin", "orta"), 1)]
    ids = [f"kades-mo1274-oto-sahne-{i:02d}" for i in (1, 2, 3, 4)]
    sen = {"cumleler": [{"id": f"S{i}", "metin": "m", "kartlar": ["C1"], "amac": "olay",
                         "niyet": {"tur": "gorsel25d", "aciklama": f"çekim {i}", "gorsel25d": {"gorsel_id": gid}}}
                        for i, gid in enumerate(ids[:3], 1)]
           + [{"id": "S9", "metin": "m", "kartlar": ["C1"], "niyet": {"tur": "harita", "evre": "E1", "metin": "Dizilış"}}]}

    class Sahte:
        istemler = []

        def tamamla(self, istem, adim, baglam):
            self.istemler.append((adim, istem))
            return json.dumps(sahneler if adim == "sahne_plani" else sen)

    def sahte_planla(is_):
        s = json.loads((is_ / "senaryo.json").read_text())
        (is_ / "cekim_plani.json").write_text(json.dumps({"konu": s["konu"], "cekimler": [
            {"id": c["id"], "tur": c["niyet"]["tur"], "sure_sn": 4.0, "cumleler": [c["id"]],
             **({"gorsel25d": c["niyet"]["gorsel25d"]} if c["niyet"]["tur"] == "gorsel25d" else {})}
            for c in s["cumleler"]]}))
        return {"gecti": True, "hatalar": {}, "toplam_sure_sn": 50.0}

    u, g = _uretici(basarisiz=(4,))
    sg = Sahte()
    r = ou.planla("Kadeş Muharebesi", "shorts", tmp_path / "is", "AIza", 2, havuz_fn=lambda k: copy.deepcopy(KADES),
                  saglayici_fn=lambda: sg, topla=lambda s, h: None, planla_fn=sahte_planla, olc=lambda cs: {},
                  gorsel_motoru="sinematik", gorsel_uretici_fn=lambda: u)
    ri = r["isler"][0]
    is_ = Path(ri["is"])
    assert r["gorsel_motoru"] == "sinematik" and ri["parcalar"] == [] and r["parcalar"] == []   # render işi açılmaz
    assert json.loads((is_ / "uretim_ayari.json").read_text())["gorsel_motoru"] == "sinematik"
    gr = json.loads((is_ / "gorsel_raporu.json").read_text())
    assert (gr["sahne"], gr["ai"], gr["basarisiz"], gr["oran"]) == (4, 3, 1, "9:16")
    assert gr["stil_kilidi"]["ozet"] and all(gr["stil_kilidi"]["metin"] in json.loads(
        (tmp_path / "gorsel" / f"{x}.json").read_text())["uretim"]["istem"] for x in ids[:3])
    assert r["gorsel_raporu"]["shorts"]["basarisiz"] == 1
    plan_istemi = next(i for a, i in sg.istemler if a == "sahne_plani")
    assert "STYLE LOCK" in plan_istemi
    senaryo_istemi = next(i for a, i in sg.istemler if a == "senaryo")
    assert "'3d' niyeti YASAK" in senaryo_istemi and ids[3] not in senaryo_istemi   # başarısız sahne senaryoya girmez
    s = json.loads((is_ / "senaryo.json").read_text())
    assert all("hareket" in c["niyet"]["gorsel25d"] for c in s["cumleler"] if c["niyet"]["tur"] == "gorsel25d")
    assert s["cumleler"][2]["niyet"]["gorsel25d"]["hareket"]["son"][2] == 1.0      # yakın plan: zoom yok
    assert not (KOK / "motor/uretim/pilotlar/kades-mo1274").exists()


@pytest.mark.skipif(not KIT_VAR, reason="dönem kitleri yok")
def test_planla_sinematik_gorsel_yetersizse_durur(tmp_path, monkeypatch):
    monkeypatch.setattr(ou, "GORSEL_KOK", tmp_path / "gorsel")
    monkeypatch.setattr(ou, "EN_AZ_GORSEL", {"shorts": 3, "uzun": 3})

    class Sahte:
        def tamamla(self, istem, adim, baglam):
            assert adim == "sahne_plani", "görsel yetersizse senaryo yazılmamalı"
            return json.dumps([{"aciklama": f"S{i}", "istem_en": f"scene number {i}", "olcek": "orta"} for i in (1, 2, 3)])
    u, _ = _uretici(basarisiz=(1, 2))
    with pytest.raises(ou.UretimHatasi) as e:
        ou.planla("Kadeş Muharebesi", "shorts", tmp_path / "is", "AIza", havuz_fn=lambda k: copy.deepcopy(KADES),
                  saglayici_fn=lambda: Sahte(), topla=lambda s, h: None, gorsel_motoru="sinematik",
                  gorsel_uretici_fn=lambda: u)
    assert e.value.asama == "gorsel" and e.value.kod == 5 and "2 sahne başarısız" in str(e.value)


def test_bilinmeyen_gorsel_motoru_reddedilir(tmp_path):
    with pytest.raises(ou.UretimHatasi) as e:
        ou.planla("X", "shorts", tmp_path, "AIza", gorsel_motoru="unreal")
    assert e.value.kod == 3


# ================================================================== 9) geriye uyumluluk

def test_varsayilanlar_ve_workflow():
    import inspect
    assert inspect.signature(ou.planla).parameters["gorsel_motoru"].default == "blender3d"   # Python API değişmedi
    assert inspect.signature(kp.olustur).parameters["gorsel_motoru"].default == "blender3d"
    assert ou.VARSAYILAN_GORSEL_MOTORU == "sinematik" and ou.GORSEL_MOTORLARI == ("sinematik", "blender3d")
    import yaml
    w = yaml.safe_load((KOK / ".github/workflows/belgesel_uret.yml").read_text())
    gi = w.get("on", w.get(True))["workflow_dispatch"]["inputs"]["gorsel_motoru"]
    assert gi["default"] == "sinematik" and gi["options"] == ["sinematik", "blender3d"]
    plan = next(s for s in w["jobs"]["plan"]["steps"] if s.get("id") == "plan")
    assert '--gorsel-motoru "$GORSEL_MOTORU"' in plan["run"]
    assert "dogrula --fikstur" in plan["run"].split("else")[0] and "--gorsel-motoru" not in plan["run"].split("else")[0]
    assert "matris != '[]'" in w["jobs"]["render"]["if"]
    assert "needs.render.result == 'skipped'" in w["jobs"]["kurgu"]["if"]


def test_blender3d_senaryo_kapisi_cagri_imzasi_korunur(monkeypatch):
    cagrilar = []
    monkeypatch.setattr(ou, "senaryo_denetle", lambda *a, **k: cagrilar.append((len(a), k)) or [])
    monkeypatch.setattr(ou, "gorsel_kurallari", lambda konu, gorseller: "")
    monkeypatch.setattr(ou, "kaynak_ihtiyati_kurali", lambda a, b: "")

    class S:
        def tamamla(self, istem, adim, baglam):
            return json.dumps({"cumleler": []})
    from motor.uretim import senaryo_uretici
    monkeypatch.setattr(senaryo_uretici, "istem", lambda k, a, h: "")
    monkeypatch.setattr(ou, "normalize_senaryo", lambda s, **k: s)
    ou.senaryo_uret(S(), {"kimlik": "x", "format": "shorts"}, {}, [])
    assert cagrilar and cagrilar[0] == (5, {})                                     # motor argümanı eklenmez
