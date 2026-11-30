"""Görsel yönelim düzeltmesi (yan dönme engeli) ve koşu başı maliyet fişi — offline (ağ yok, taklit taşıyıcı)."""
from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import cv2
import numpy as np
import pytest

from motor.orkestrasyon import maliyet
from motor.varlik import ai_gorsel as ag

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_ym", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)


def _desen(w: int, h: int) -> np.ndarray:
    """Yönü belli desen: soldan sağa kırmızı gradyan, yukarıdan aşağı yeşil gradyan, sol üstte beyaz işaret."""
    x = np.linspace(0, 255, w, dtype=np.float32)[None, :].repeat(h, 0)
    y = np.linspace(0, 255, h, dtype=np.float32)[:, None].repeat(w, 1)
    rng = np.random.default_rng(3)
    img = np.stack([rng.uniform(0, 60, (h, w)), y, x], -1).astype(np.uint8)
    img[: h // 10, : w // 10] = 255
    return img


def _png(img: np.ndarray) -> bytes:
    return cv2.imencode(".png", img)[1].tobytes()


def _beklenen(img: np.ndarray, oran: str) -> np.ndarray:
    k, _ = ag.merkez_kirp(img, oran)
    return cv2.resize(k, ag.HEDEF_BOYUT[oran], interpolation=cv2.INTER_AREA)


@pytest.fixture(autouse=True)
def _temiz_fis(monkeypatch):
    monkeypatch.delenv("USD_TRY", raising=False)
    monkeypatch.delenv("MALIYET_FIYATLARI", raising=False)
    maliyet.baslat()
    yield
    maliyet.baslat()


# ================================================================== 1) yönelim: üretilen görsel

@pytest.mark.parametrize("w,h,oran,beklenen", [(2752, 1536, "9:16", (1080, 1920)), (1536, 2752, "16:9", (1920, 1080))])
def test_yan_yonelimli_gorsel_dondurulmeden_merkezden_kirpilir(w, h, oran, beklenen):
    ozgun = _desen(w, h)
    png, o = ag.kalite(_png(ozgun), oran)
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    assert (img.shape[1], img.shape[0]) == beklenen and o["cozunurluk"] == list(beklenen)
    y = o["yonelim"]
    assert y["donduruldu"] is False and y["duzeltme"] == "merkez_kirpma+olcekleme" and y["ozgun"] == [w, h]
    fark = np.abs(img.astype(int) - _beklenen(ozgun, oran).astype(int)).mean()
    assert fark < 2.0                                                                  # merkezden kırpma + ölçek
    for k in (cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_90_COUNTERCLOCKWISE):
        dondu = cv2.resize(cv2.rotate(ozgun, k), beklenen)
        assert np.abs(img.astype(int) - dondu.astype(int)).mean() > 30                  # 90° döndürülmüş DEĞİL
    # yön işaretleri korunur: kırmızı soldan sağa, yeşil yukarıdan aşağı artar
    assert img[:, -5, 2].mean() > img[:, 5, 2].mean() and img[-5, :, 1].mean() > img[5, :, 1].mean()


def test_kirpinca_cozunurluk_yetmezse_reddedilir_ve_ayni_yonelim_eskisi_gibi():
    # Faz-74: tam ekran doldurma — kırpılan kısa kenar ≥ 400 px ise 1080x1920'ye ölçeklenir (bulanık dolgu yok)
    _, o = ag.kalite(_png(_desen(1376, 768)), "9:16")                                # kırpınca 432 px → doldurulur
    assert o["cozunurluk"] == [1080, 1920] and o["yonelim"]["donduruldu"] is False
    with pytest.raises(ag.GorselHatasi, match="yönelim uyumsuz"):
        ag.kalite(_png(_desen(640, 360)), "9:16")                                     # kırpınca 202 px: reddedilir
    _, o = ag.kalite(_png(_desen(1600, 1600)), "9:16")                               # kare: yönelim kuralı yok
    assert "yonelim" not in o and o["cozunurluk"] == [900, 1600]
    _, o = ag.kalite(_png(_desen(864, 1536)), "9:16")
    assert o["kirpma"] is None and "yonelim" not in o and o["cozunurluk"] == [864, 1536]   # büyütme yok


def test_exif_yonu_dik_konuma_gelir_kadraj_icin_dondurulmez():
    """Faz-75b: EXIF yönü artık AÇIKÇA normalize edilir (yan kaydedilmiş fotoğraf dik görünür); kadraja sığdırmak için
    ise asla 90° döndürülmez: dik hâli yatay olan görsel 9:16'ya merkezden kırpılır."""
    pil = pytest.importorskip("PIL.Image")
    import io
    ozgun = _desen(1080, 1920)
    b = io.BytesIO()
    im = pil.fromarray(ozgun[..., ::-1].copy())
    ex = im.getexif()
    ex[0x0112] = 6                                                                     # "90° döndür" EXIF etiketi
    im.save(b, "JPEG", quality=95, exif=ex.tobytes())
    png, o = ag.kalite(b.getvalue(), "9:16")
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    assert img.shape[:2] == (1920, 1080) and o["exif"]["exif_yonu"] == 6 and o["ozgun"] == [1920, 1080]
    assert o.get("tam_ekran") or o.get("yonelim")                                       # dik hâli yatay → kırpıldı


# ================================================================== 2) yönelim: önbellekten okunan görsel

def _onbellek_kur(tmp_path: Path, img: np.ndarray, oran: str):
    stil = ag.stil_kilidi("Otlukbeli", 1473, "Otlukbeli", ["Osmanlı", "Akkoyunlu"])
    sahne = {"gorsel_id": "otl-g1", "istem_en": "armies on a plain", "olcek": "genis", "aciklama": "açılış"}
    istem = ag.sahne_istemi(stil, sahne, oran)
    olcum = {"cozunurluk": [img.shape[1], img.shape[0]], "kirpma": None, "std": 50.0}
    ag.kayit_yaz(tmp_path, "otl-g1", _png(img), olcum, sahne, stil, istem, oran, "gemini-3.1-flash-image",
                 {"yil": 1473, "yer": "Otlukbeli"})
    return stil, sahne, istem


def test_onbellekteki_yan_gorsel_duzeltilir_kayit_tutarli(tmp_path):
    ozgun = _desen(2752, 1536)                                                         # eski koşudan yatay kalmış
    stil, sahne, istem = _onbellek_kur(tmp_path, ozgun, "9:16")
    k = ag.onbellekten(tmp_path, "otl-g1", istem, "9:16")
    img = cv2.imread(k["yerel_yol"], cv2.IMREAD_COLOR)
    assert img.shape[:2] == (1920, 1080) and k["cozunurluk"] == [1080, 1920]
    assert np.abs(img.astype(int) - _beklenen(ozgun, "9:16").astype(int)).mean() < 2.0
    j = json.loads((tmp_path / "otl-g1.json").read_text())
    assert j["sha256"] == ag._sha(Path(k["yerel_yol"])) and j["uretim"]["kalite"]["yonelim"]["donduruldu"] is False
    assert j["uretim"]["fark_ozeti"] == ag.fark_ozeti(Path(k["yerel_yol"]).read_bytes())
    oncesi = Path(k["yerel_yol"]).read_bytes()
    k2 = ag.onbellekten(tmp_path, "otl-g1", istem, "9:16")                           # ikinci okuma: dokunulmaz
    assert k2 is not None and Path(k2["yerel_yol"]).read_bytes() == oncesi
    kayit, r = ag.sahne_uret(sahne, stil, "9:16", None, tmp_path, {})
    assert r["kaynak"] == "cache" and r["durum"] == "tamam" and r["yonelim"]["donduruldu"] is False
    assert maliyet.aktif().ozet()["toplam"]["gorsel_cache"] == 1 and maliyet.aktif().ozet()["toplam"]["usd"] == 0.0


def test_onbellekteki_uyumlu_gorsele_dokunulmaz(tmp_path):
    _, _, istem = _onbellek_kur(tmp_path, _desen(1920, 1080), "16:9")
    oncesi = (tmp_path / "otl-g1.png").read_bytes()
    k = ag.onbellekten(tmp_path, "otl-g1", istem, "16:9")
    assert k and (tmp_path / "otl-g1.png").read_bytes() == oncesi and "yonelim" not in k["uretim"].get("kalite", {})


def test_ai_uretiminde_yan_gorsel_ve_fis(tmp_path):
    import base64
    veri = base64.b64encode(_png(_desen(2752, 1536))).decode()
    cagri = []

    def gonder(url, govde, anahtar, zaman):
        cagri.append(url)
        if len(cagri) == 1:
            raise ag.GorselHatasi("sunucu", "HTTP 503", 503)                           # faturalanmaz
        return {"candidates": [{"content": {"parts": [{"inlineData": {"data": veri}}]}}]}
    u = ag.Uretici("x", gonder=gonder, modeller_=("gemini-3.1-flash-image",), uyku=lambda s: None)
    stil = ag.stil_kilidi("Otlukbeli", 1473, "Otlukbeli", [])
    k, r = ag.sahne_uret({"gorsel_id": "otl-g2", "istem_en": "x"}, stil, "9:16", u, tmp_path, {})
    assert r["kaynak"] == "ai" and r["yonelim"]["olceklenen"] == [1080, 1920]
    assert cv2.imread(k["yerel_yol"]).shape[:2] == (1920, 1080)
    t = maliyet.aktif().ozet()["toplam"]
    # Faz-71: 503 alan deneme de (tahminle) harcamaya eklenir → 1 başarılı + 1 başarısız görsel
    assert t["gorsel_ai"] == 1 and t["basarisiz_deneme"] == 1 and t["usd"] == pytest.approx(0.202)


# ================================================================== 3) maliyet fişi

def test_fis_hesabi_asama_bazli():
    f = maliyet.Fis()
    f.llm("senaryo", "gemini-3.7-flash", {"promptTokenCount": 1_000_000, "candidatesTokenCount": 100_000,
                                         "thoughtsTokenCount": 100_000})
    f.llm("senaryo", "gemini-flash-latest", {"promptTokenCount": 200_000, "candidatesTokenCount": 0},
          model_surumu="gemini-2.5-flash")                                            # gerçek sürüm fiyatı
    f.gorsel("gorsel", "gemini-3.1-flash-lite-image", "ai")
    f.gorsel("gorsel", "gemini-3.1-flash-image", "cache")
    o = f.ozet(date(2026, 11, 29))
    s = o["asamalar"]["senaryo"]
    assert s["llm_cagri"] == 2 and s["girdi_token"] == 1_200_000 and s["cikti_token"] == 200_000
    assert s["usd"] == pytest.approx(0.75 + 0.2 * 3.75 + 0.2 * 0.30, abs=1e-4)
    g = o["asamalar"]["gorsel"]
    assert g["gorsel_ai"] == 1 and g["gorsel_cache"] == 1 and g["usd"] == pytest.approx(0.034)
    assert o["toplam"]["usd"] == pytest.approx(s["usd"] + g["usd"], abs=1e-4)
    assert o["toplam"]["tl"] == pytest.approx(o["toplam"]["usd"] * maliyet.USD_TRY_VARSAYILAN, abs=0.01)
    assert o["fiyat_bilinmiyor"] == []
    assert f.ozet(date(2027, 1, 2))["asamalar"]["senaryo"]["usd"] == pytest.approx(1.5 + 0.2 * 7.5 + 0.06, abs=1e-4)


def test_bilinmeyen_fiyat_ve_token_uydurulmaz(monkeypatch):
    f = maliyet.Fis()
    f.llm("bolum", "gemini-9-ultra", {"promptTokenCount": 10})
    f.llm("bolum", "gemini-3.7-flash", None)
    f.gorsel("gorsel", "imagen-x", "ai")
    o = f.ozet()
    assert o["toplam"]["usd"] == 0.0 and o["toplam"]["llm_cagri"] == 2
    assert len(o["fiyat_bilinmiyor"]) == 3 and any("token yok" in x for x in o["fiyat_bilinmiyor"])
    monkeypatch.setenv("USD_TRY", "40")
    monkeypatch.setenv("MALIYET_FIYATLARI", json.dumps({"metin": {"gemini-9-ultra": {"girdi": 1e6, "cikti": 0}},
                                                        "gorsel": {"imagen-x": 1.0}}))
    o = f.ozet()
    assert o["toplam"]["usd"] == pytest.approx(11.0) and o["toplam"]["tl"] == pytest.approx(440.0) and o["usd_try"] == 40
    md = maliyet.markdown(o)
    assert "Toplam: $11.0000" in md and "| bolum |" in md and "token yok" in md


def test_gemini_cagri_tokenlari_sayilir():
    from motor.orkestrasyon.gemini import GeminiLLMProvider
    yanitlar = [(400, json.dumps({"error": {"message": "bad"}}), {}),
                (200, json.dumps({"candidates": [{"content": {"parts": [{"text": "{}"}]}}], "modelVersion": "gemini-3.7-flash",
                                  "usageMetadata": {"promptTokenCount": 1200, "candidatesTokenCount": 300,
                                                    "thoughtsTokenCount": 50}}), {})]
    p = GeminiLLMProvider(modeller=("gemini-flash-latest", "gemini-3.7-flash"), tasiyici=lambda *a: yanitlar.pop(0),
                          anahtar="gizli-anahtar", uyku=lambda s: None)
    assert p.tamamla("istem", "senaryo", {}) == "{}"
    k = maliyet.aktif().kayitlar   # Faz-71: 400 alan deneme 'basarisiz' (tahminle) + başarılı çağrı
    assert [x["tur"] for x in k] == ["basarisiz", "llm"] and k[0]["model"] == "gemini-flash-latest"
    k = k[1:]
    assert k[0]["asama"] == "senaryo" and k[0]["model"] == "gemini-3.7-flash"
    assert k[0]["girdi_token"] == 1200 and k[0]["cikti_token"] == 350 and "gizli" not in json.dumps(k)


def test_planla_hata_ile_dursa_da_fis_yazilir(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    ozet = tmp_path / "ozet.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(ozet))
    cikti = tmp_path / "c"
    maliyet.aktif().llm("x", "gemini-3.7-flash", {"promptTokenCount": 5})              # baslat() sıfırlamalı
    kod = ou.main(["planla", "--konu", "Otlukbeli Savaşı", "--is", str(tmp_path / "is"), "--cikti", str(cikti)])
    assert kod == 2
    ur = json.loads((cikti / "uretim_raporu.json").read_text())
    assert ur["gecti"] is False and ur["asama"] == "anahtar" and ur["maliyet"]["toplam"]["llm_cagri"] == 0
    assert json.loads((cikti / "otonom_planla.json").read_text())["maliyet"]["toplam"]["usd"] == 0.0
    assert (cikti / "maliyet_fisi.json").exists() and "Maliyet fişi (tahmini) — planla" in ozet.read_text()


def test_planla_basarili_fis_is_klasorlerine_kurgu_devralir(tmp_path, monkeypatch):
    is_kok, cikti = tmp_path / "is", tmp_path / "c"
    (is_kok / "k1").mkdir(parents=True)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    def planla(*a, **k):
        maliyet.aktif().llm("senaryo", "gemini-3.7-flash", {"promptTokenCount": 1_000_000, "candidatesTokenCount": 0})
        maliyet.aktif().gorsel("gorsel", "gemini-3.1-flash-image", "ai")
        maliyet.aktif().gorsel("gorsel", "gemini-3.1-flash-image", "cache")
        return {"isler": [{"kimlik": "k1", "is": str(is_kok / "k1")}], "kimlik": "k1", "parcalar": []}
    monkeypatch.setattr(ou, "planla", planla)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    assert ou.main(["planla", "--konu", "K", "--is", str(is_kok), "--cikti", str(cikti)]) == 0
    assert not (cikti / "uretim_raporu.json").exists()                                # başarılıysa kurgu yazar
    paket = json.loads((is_kok / "k1" / "maliyet_fisi.json").read_text())
    assert paket["ozet"]["toplam"]["usd"] == pytest.approx(0.75 + 0.101)

    def kurgu_yap(is_, c):
        c.mkdir(parents=True, exist_ok=True)
        (c / "k1_uretim_raporu.json").write_text(json.dumps({"format": "shorts"}))
        return {"gecti": True}
    monkeypatch.setattr(ou, "kurgu_yap", kurgu_yap)
    maliyet.baslat()
    assert ou.main(["kurgu", "--kimlik", "k1", "--is", str(is_kok), "--cikti", str(cikti)]) == 0
    ur = json.loads((cikti / "video" / "k1_uretim_raporu.json").read_text())
    assert ur["format"] == "shorts" and ur["maliyet"]["toplam"]["usd"] == pytest.approx(0.851)
    assert ur["maliyet"]["asamalar"]["gorsel"]["gorsel_cache"] == 1 and ur["maliyet"]["asamalar"]["gorsel"]["tl"] > 0


def test_kurgu_hata_ile_durursa_uretim_raporu_yine_fisli(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    def kurgu_yap(is_, c):
        raise ou.UretimHatasi("render", "parça eksik", 1)
    monkeypatch.setattr(ou, "kurgu_yap", kurgu_yap)
    cikti = tmp_path / "c"
    assert ou.main(["kurgu", "--kimlik", "k9", "--is", str(tmp_path / "is"), "--cikti", str(cikti)]) == 1
    ur = json.loads((cikti / "video" / "k9_uretim_raporu.json").read_text())
    assert ur["gecti"] is False and ur["asama"] == "render" and "toplam" in ur["maliyet"]
