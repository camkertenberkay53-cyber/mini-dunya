"""Faz-71 — global haftalık bütçe kilidi (MINI_DUNYA_WEEKLY_BUDGET_TL) ve 5 sahnelik Shorts (offline; ağ yok)."""
from __future__ import annotations

import base64
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml

from motor.orkestrasyon import butce, maliyet
from motor.orkestrasyon.gemini import GeminiLLMProvider
from motor.varlik import ai_gorsel as ag

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_71", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)

PAZAR_SON = datetime(2026, 11, 29, 20, 59, 59, tzinfo=timezone.utc)    # TR: Pazar 23:59:59
PAZARTESI = datetime(2026, 11, 29, 21, 0, 0, tzinfo=timezone.utc)      # TR: Pazartesi 00:00:00
KUR = maliyet.USD_TRY_VARSAYILAN


@pytest.fixture(autouse=True)
def _temiz(monkeypatch):
    monkeypatch.delenv("USD_TRY", raising=False)
    monkeypatch.delenv("MALIYET_FIYATLARI", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("AI_KLIP", raising=False)
    maliyet.baslat()
    yield
    butce.kapat()
    maliyet.baslat()


def _defter(yol: Path, hafta: str, harcanan_tl: float, an=None) -> None:
    d = butce._yeni_defter(an, 300.0)
    d["hafta"] = hafta
    d["kosular"] = [{"kosu_id": "onceki", "mod": "uzun", "bicimler": ["uzun"], "durum": "tamam",
                     "tahmini_tl": harcanan_tl, "gercek_tl": harcanan_tl,
                     "bicim_gercek_tl": {"uzun": harcanan_tl}, "bicim_tahmini_tl": {"uzun": harcanan_tl}}]
    yol.write_text(json.dumps(d))


def _yol() -> Path:
    return butce.defter_yolu()


# ================================================================== 1) hafta / sıfırlama

def test_pazartesi_0000_istanbul_hafta_degisimi_ve_sifirlama():
    assert butce.hafta_anahtari(PAZAR_SON) == "2026-W48" and butce.hafta_anahtari(PAZARTESI) == "2026-W49"
    assert butce.sifirlanma(PAZAR_SON).isoformat() == "2026-11-30T00:00:00+03:00"
    assert butce.hafta_baslangici(PAZARTESI).isoformat() == "2026-11-30T00:00:00+03:00"
    # UTC'de hâlâ Pazar olsa da TR'de Pazartesi → yeni hafta (UTC+3 hesabı)
    assert PAZARTESI.weekday() == 6 and butce.hafta_anahtari(PAZARTESI) != butce.hafta_anahtari(PAZAR_SON)
    _defter(_yol(), "2026-W48", 280.0, PAZAR_SON)
    d = butce.defter_oku(an=PAZAR_SON)
    assert d["hafta"] == "2026-W48" and butce.haftalik_ozet(d)["kalan_tl"] == 20.0
    d = butce.defter_oku(an=PAZARTESI)
    o = butce.haftalik_ozet(d)
    assert d["hafta"] == "2026-W49" and o["haftalik_gercek_tl"] == 0 and o["kalan_tl"] == 300.0
    assert d["onceki_hafta"] == {"hafta": "2026-W48", "gercek_tl": 280.0}
    k = butce.Kilit("k1", "shorts", ["shorts"], an=PAZARTESI)                    # yeni haftada çağrı serbest
    k.cagri_oncesi("llm", "senaryo", 50.0)


def test_limit_ortam_degiskeni_ve_config(monkeypatch):
    assert butce.limit_tl() == 300.0                                               # config.yaml butce.haftalik_limit_tl
    assert yaml.safe_load((KOK / "config.yaml").read_text())["butce"]["haftalik_limit_tl"] == 300.0
    monkeypatch.setenv("MINI_DUNYA_WEEKLY_BUDGET_TL", "120.5")
    assert butce.limit_tl() == 120.5 and butce.defter_oku()["limit_tl"] == 120.5


# ================================================================== 2) sert kilit (300 TL sınırı)

def test_300_tl_sinirinda_yeni_ucretli_cagri_kesin_engellenir():
    _defter(_yol(), butce.hafta_anahtari(), 299.5)
    k = butce.baslat("k2", "shorts", ["shorts"])
    gonderilen = []

    def tasiyici(*a):
        gonderilen.append(a)
        return 200, json.dumps({"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}), {}
    p = GeminiLLMProvider(modeller=("gemini-3.7-flash",), tasiyici=tasiyici, anahtar="x", uyku=lambda s: None)
    with pytest.raises(butce.ButceKilidiAsildi) as e:
        p.tamamla("x" * 4000, "senaryo", {})
    assert gonderilen == [] and e.value.durum == "BUTCE_KILIDI_ASILDI" and e.value.limit_tl == 300.0
    u = ag.Uretici("x", gonder=lambda *a: gonderilen.append(a), modeller_=("gemini-3.1-flash-image",),
                   uyku=lambda s: None)
    with pytest.raises(butce.ButceKilidiAsildi):
        u.uret("istem", "9:16")
    assert gonderilen == [] and u.cagri == 0
    d = json.loads(_yol().read_text())
    assert [x["asama"] for x in d["kosular"][-1]["engellenen"]] == ["llm:senaryo", "gorsel:gorsel"]
    assert k.harcanan() == pytest.approx(299.5) and maliyet.aktif().kayitlar == []   # engellenen çağrı harcama değil


def test_sinirin_tam_ustu_ve_tam_alti():
    _defter(_yol(), butce.hafta_anahtari(), 290.0)
    k = butce.baslat("k3", "shorts", ["shorts"])
    k.cagri_oncesi("gorsel", "g", 10.0)                                            # 290 + 10 = 300 → izin
    with pytest.raises(butce.ButceKilidiAsildi):
        k.cagri_oncesi("gorsel", "g", 0.01)                                        # uçuştaki 10 TL sayılır
    k.serbest(10.0)
    k.cagri_oncesi("gorsel", "g", 0.01)


def test_engel_ara_katmanlarda_yutulmaz():
    _defter(_yol(), butce.hafta_anahtari(), 300.0)
    butce.baslat("k4", "shorts", ["shorts"])
    p = GeminiLLMProvider(modeller=("gemini-3.7-flash",), tasiyici=lambda *a: pytest.fail("gönderildi"), anahtar="x",
                          uyku=lambda s: None)
    with pytest.raises(butce.ButceKilidiAsildi):
        try:
            p.tamamla("x", "gorsel_sorgu", {})
        except Exception:   # noqa: BLE001 — üretim kodundaki 'devam et' blokları gibi
            pytest.fail("bütçe kilidi Exception olarak yutuldu")


def test_ucretli_ses_ve_klip_engellenince_ucretsiz_yola_duser(tmp_path, monkeypatch):
    from motor.studyo import ai_klip
    from motor.uretim import seslendirme
    _defter(_yol(), butce.hafta_anahtari(), 300.0)
    butce.baslat("k5", "uzun", ["uzun"])
    monkeypatch.setattr(seslendirme, "_HTTP", lambda *a: pytest.fail("HD ses isteği gönderildi"))
    with pytest.raises(RuntimeError, match="bütçe kilidi"):                       # zincir edge'e düşer
        seslendirme._hd_uret("chirp3hd", "Merhaba dünya.", {"voice": "v"}, tmp_path / "a.wav")
    g = tmp_path / "g.png"
    cv2.imwrite(str(g), np.zeros((32, 18, 3), np.uint8))
    monkeypatch.setattr(ai_klip, "modeller", lambda istek: ["veo-x"])
    with pytest.raises(ai_klip.KlipHatasi, match="bütçe kilidi"):                 # cümle 2.5D'de kalır
        ai_klip.klip_uret(g, "istem", tmp_path / "k.mp4", "9:16", istek=lambda *a, **k: pytest.fail("Veo isteği"))


# ================================================================== 3) önbellek 0 TL, retry maliyeti

def test_cache_hit_sifir_tl_ve_cagri_yok(tmp_path):
    _defter(_yol(), butce.hafta_anahtari(), 299.99)                                # bütçe dolu olsa bile önbellek serbest
    k = butce.baslat("k6", "shorts", ["shorts"])
    stil = ag.stil_kilidi("Otlukbeli", 1473, "Otlukbeli", [])
    sahne = {"gorsel_id": "otl-c1", "istem_en": "x", "olcek": "genis"}
    istem = ag.sahne_istemi(stil, sahne, "9:16")
    img = np.random.default_rng(1).integers(0, 255, (1920, 1080, 3), dtype=np.uint8)
    ag.kayit_yaz(tmp_path, "otl-c1", cv2.imencode(".png", img)[1].tobytes(), {"cozunurluk": [1080, 1920]}, sahne, stil,
                 istem, "9:16", "gemini-3.1-flash-image", {})
    u = ag.Uretici("x", gonder=lambda *a: pytest.fail("önbellekte API çağrısı"), uyku=lambda s: None)
    kayit, r = ag.sahne_uret(sahne, stil, "9:16", u, tmp_path, {})
    assert r["kaynak"] == "cache" and u.cagri == 0
    o = maliyet.aktif().ozet()
    assert o["toplam"]["gorsel_cache"] == 1 and o["toplam"]["tl"] == 0.0
    assert k.kosu["gercek_tl"] == 0.0 and json.loads(_yol().read_text())["kosular"][-1]["gercek_tl"] == 0.0


def test_retry_ve_basarisiz_deneme_maliyeti_aninda_dusulur():
    butce.baslat("k7", "shorts", ["shorts"])
    veri = base64.b64encode(cv2.imencode(".png", np.zeros((8, 8, 3), np.uint8))[1].tobytes()).decode()
    n = {"i": 0}

    def gonder(*a):
        n["i"] += 1
        if n["i"] < 3:
            raise ag.GorselHatasi("kota", "HTTP 429", 429, 0)
        defter = json.loads(_yol().read_text())["kosular"][-1]
        assert defter["gercek_tl"] == pytest.approx(2 * 0.101 * KUR, abs=0.01)   # iki deneme anında defterde
        return {"candidates": [{"content": {"parts": [{"inlineData": {"data": veri}}]}}]}
    u = ag.Uretici("x", gonder=gonder, modeller_=("gemini-3.1-flash-image",), uyku=lambda s: None)
    u.uret("istem", "9:16")
    t = maliyet.aktif().ozet()["toplam"]
    assert t["basarisiz_deneme"] == 2 and t["gorsel_ai"] == 1 and t["tl"] == pytest.approx(3 * 0.101 * KUR, abs=0.01)
    assert butce.aktif().ucusta_tl == pytest.approx(0.0, abs=1e-9)                # uçuştaki tahminler serbest
    yanit = [(503, "{}", {}), (200, json.dumps({"candidates": [{"content": {"parts": [{"text": "{}"}]}}],
                                                "usageMetadata": {"promptTokenCount": 1000, "candidatesTokenCount": 100}}), {})]
    p = GeminiLLMProvider(modeller=("gemini-3.7-flash",), tasiyici=lambda *a: yanit.pop(0), anahtar="x",
                          uyku=lambda s: None, beklemeler_503=(0,), yedek_503=False)
    p.tamamla("istem", "senaryo", {})
    a = maliyet.aktif().ozet()["asamalar"]["senaryo"]
    assert a["basarisiz_deneme"] == 1 and a["llm_cagri"] == 1
    assert a["usd"] > maliyet.llm_cagri_tahmini("gemini-3.7-flash", 5, butce.CAGRI_CIKTI_TOKEN)   # 503 tahmini dahil


# ================================================================== 4) ön rezervasyon (yarım video yok)

def _planla_cagrilmamali(monkeypatch):
    monkeypatch.setattr(ou, "havuz_kur", lambda *a, **k: pytest.fail("araştırma başladı (rezervasyon geçmemeliydi)"))
    monkeypatch.setattr(ou, "gemini", lambda *a, **k: pytest.fail("Gemini sağlayıcısı kuruldu"))


def test_rezervasyon_sigmiyorsa_uretime_hic_baslanmaz(tmp_path, monkeypatch):
    _defter(_yol(), butce.hafta_anahtari(), 280.0)                                 # kalan 20 TL < Shorts tahmini
    _planla_cagrilmamali(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    gh, oz = tmp_path / "gh.txt", tmp_path / "ozet.md"
    monkeypatch.setenv("GITHUB_OUTPUT", str(gh))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(oz))
    cikti = tmp_path / "c"
    kod = ou.main(["planla", "--konu", "Otlukbeli Savaşı", "--mod", "shorts", "--is", str(tmp_path / "is"),
                   "--cikti", str(cikti)])
    assert kod == 0                                                                # temiz çıkış
    r = json.loads((cikti / "otonom_planla.json").read_text())
    assert r["durum"] == "BUTCE_KILIDI_ASILDI" and r["asama"] == "rezervasyon" and r["gecti"] is False
    ur = json.loads((cikti / "uretim_raporu.json").read_text())
    assert ur["durum"] == "BUTCE_KILIDI_ASILDI" and ur["butce"]["kalan_tl"] == 20.0
    assert ur["maliyet"]["gerceklesen_tl"] == 0.0 and ur["maliyet"]["tahmini_tl"] > 20.0
    assert "butce_kilidi=true" in gh.read_text() and "matris=[]" in gh.read_text()
    d = json.loads(_yol().read_text())
    assert d["kosular"][-1]["durum"] == "BUTCE_KILIDI_ASILDI" and d["kosular"][-1]["gercek_tl"] == 0.0
    assert "Haftalık limit | 300.00 TL" in oz.read_text() and "Pazartesi 00:00" in oz.read_text()
    assert (tmp_path / "is" / "maliyet_fisi.json").exists()                        # plan artifact'ı boş kalmaz


def test_rezervasyon_sigiyorsa_baslar_ve_tahmin_kaydedilir(tmp_path, monkeypatch):
    _defter(_yol(), butce.hafta_anahtari(), 100.0)
    k = butce.baslat("k8", "shorts", ["shorts"])
    r = ou.butce_rezervasyonu(["shorts"], "sinematik")
    assert 0 < r["tahmini_tl"] <= 200 and k.kosu["tahmini_tl"] == r["tahmini_tl"]
    assert set(r["kalemler"]) >= {"arastirma_ve_profil_llm", "shorts_senaryo_llm", "shorts_ai_gorsel"}
    assert r["kalemler"]["shorts_ai_gorsel"] == pytest.approx(5 * 0.101 * KUR, abs=0.01)   # 5 sahne, hepsi yeni sayılır


def test_on_tahmin_hd_ses_ve_ai_klip_eklenir(monkeypatch):
    t0, _, _ = butce.on_tahmin(["uzun"], "sinematik", ou.SINEMATIK_SAHNE)
    t1, kal, _ = butce.on_tahmin(["uzun"], "sinematik", ou.SINEMATIK_SAHNE, {"uzun": "chirp3hd"}, {"uzun": 3})
    assert kal["uzun_hd_ses"] == pytest.approx(16_000 * 30e-6 * KUR, abs=0.01)
    assert kal["uzun_ai_klip"] == pytest.approx(3 * 4 * 0.40 * KUR, abs=0.01) and t1 > t0
    tb, kb, _ = butce.on_tahmin(["shorts"], "blender3d", ou.SINEMATIK_SAHNE)
    assert kb["shorts_ai_gorsel"] == 0.0 and tb < 20


# ================================================================== 5) raporlama (tahmini vs gerçek, biçim, adet)

def test_rapor_haftalik_ozet_shorts_uzun_ve_kurgu_devri(tmp_path, monkeypatch):
    _defter(_yol(), butce.hafta_anahtari(), 120.0)                                 # bu hafta 1 uzun (120 TL)
    d = json.loads(_yol().read_text())                                             # + kilide takılmış bir Shorts
    d["kosular"].append({"kosu_id": "kilitli", "mod": "shorts", "bicimler": ["shorts"], "durum": "BUTCE_KILIDI_ASILDI",
                         "tahmini_tl": 0.0, "gercek_tl": 0.0})
    _yol().write_text(json.dumps(d))
    is_kok, cikti = tmp_path / "is", tmp_path / "c"
    (is_kok / "s1").mkdir(parents=True)
    oz = tmp_path / "ozet.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(oz))
    monkeypatch.setenv("GEMINI_API_KEY", "x")

    def planla(*a, **k):
        ou.butce_rezervasyonu(["shorts"], "sinematik")
        maliyet.aktif().llm("arastirma", "gemini-3.7-flash", {"promptTokenCount": 400_000, "candidatesTokenCount": 0})
        ou.maliyet_bicimi("shorts")
        maliyet.aktif().gorsel("gorsel", "gemini-3.1-flash-image", "ai")
        maliyet.aktif().gorsel("gorsel", "gemini-3.1-flash-image", "cache")
        ou.maliyet_bicimi(None)
        return {"isler": [{"kimlik": "s1", "is": str(is_kok / "s1")}], "kimlik": "s1", "parcalar": []}
    monkeypatch.setattr(ou, "planla", planla)
    assert ou.main(["planla", "--konu", "K", "--mod", "shorts", "--is", str(is_kok), "--cikti", str(cikti)]) == 0
    r = json.loads((cikti / "otonom_planla.json").read_text())
    gercek = (0.4 * 0.75 + 0.101) * KUR
    b = r["butce"]
    assert b["limit_tl"] == 300.0 and b["sifirlanma_metni"] == "Pazartesi 00:00 (Europe/Istanbul)"
    assert b["haftalik_gercek_tl"] == pytest.approx(120 + gercek, abs=0.02)
    assert b["kalan_tl"] == pytest.approx(300 - 120 - gercek, abs=0.02)
    assert b["shorts"]["adet"] == 1 and b["shorts"]["kosu"] == 2                    # kilitli koşu adet değil
    assert b["shorts"]["gercek_tl"] == pytest.approx(gercek, abs=0.02)
    assert b["uzun"]["adet"] == 1 and b["uzun"]["gercek_tl"] == 120.0
    assert b["haftalik_tahmini_tl"] == pytest.approx(120 + b["kosu"]["tahmini_tl"], abs=0.02)
    assert r["maliyet"]["tahmini_tl"] == b["kosu"]["tahmini_tl"] and r["maliyet"]["gerceklesen_tl"] == pytest.approx(gercek, abs=0.01)
    assert b["kosu"]["tahmini_tl"] != r["maliyet"]["gerceklesen_tl"]               # iki alan ayrı

    def kurgu_yap(is_, c):
        c.mkdir(parents=True, exist_ok=True)
        (c / "s1_uretim_raporu.json").write_text(json.dumps({"format": "shorts"}))
        return {"gecti": True}
    monkeypatch.setattr(ou, "kurgu_yap", kurgu_yap)
    maliyet.baslat()
    assert ou.main(["kurgu", "--kimlik", "s1", "--is", str(is_kok), "--cikti", str(cikti)]) == 0
    ur = json.loads((cikti / "video" / "s1_uretim_raporu.json").read_text())
    assert ur["butce"]["shorts"]["adet"] == 1 and ur["butce"]["uzun"]["adet"] == 1
    assert ur["maliyet"]["tahmini_tl"] == b["kosu"]["tahmini_tl"]
    assert ur["maliyet"]["gerceklesen_tl"] == pytest.approx(gercek, abs=0.01)
    md = oz.read_text()
    assert "Kalan bütçe" in md and "Shorts toplam (gerçek / tahmini) · adet" in md and "Uzun belgesel toplam" in md
    assert "Bu koşu — tahmini (rezervasyon)" in md


# ================================================================== 6) 5 sahnelik Shorts

def test_shorts_bes_dramatik_sahne():
    assert ou.SINEMATIK_SAHNE == {"shorts": 5, "uzun": 30}
    assert [x[0] for x in ou.SHORTS_DRAMATIK_SAHNELER] == ["kanca", "dugum", "gerilim", "kirilma", "sonuc"]
    stil = ag.stil_kilidi("Otlukbeli", 1473, "Otlukbeli", [])
    ara = {"kartlar": [{"iddia": "a", "guven": "kesin"}]}
    s = ou.sahne_plani_istemi({"baslik": "Otlukbeli"}, ara, 5, stil, "shorts")
    assert "tam olarak 5 farklı" in s and "SHORTS DRAMATİK YAPI" in s
    for ad in ("Hook", "Knot / map-like setting", "Tension", "Clash / turning point", "Outcome"):
        assert ad in s
    assert "SHORTS DRAMATİK YAPI" not in ou.sahne_plani_istemi({"baslik": "X"}, ara, 30, stil, "uzun")
    t5, k5, _ = butce.on_tahmin(["shorts"], "sinematik", {"shorts": 5})
    t8, k8, _ = butce.on_tahmin(["shorts"], "sinematik", {"shorts": 8})
    assert k8["shorts_ai_gorsel"] - k5["shorts_ai_gorsel"] == pytest.approx(3 * 0.101 * KUR, abs=0.01) and t5 < t8
    assert ou.EN_AZ_GORSEL["shorts"] <= 5


# ================================================================== 7) iş akışı

def test_is_akisi_cache_concurrency_ve_kilit_kosullari():
    w = yaml.safe_load((KOK / ".github/workflows/belgesel_uret.yml").read_text())
    assert w["concurrency"] == {"group": "mini-dunya-haftalik-butce", "cancel-in-progress": False}
    assert w["env"]["BUTCE_DEFTERI"] == "/tmp/butce/butce_defteri.json"
    plan = w["jobs"]["plan"]
    adim = {s.get("name", ""): s for s in plan["steps"]}
    geri = next(s for n, s in adim.items() if n.startswith("Haftalık bütçe defteri") and "restore" in s["uses"])
    kaydet = next(s for n, s in adim.items() if n.startswith("Haftalık bütçe defteri") and "save" in s["uses"])
    assert "always()" in kaydet["if"] and kaydet["with"]["key"] == geri["with"]["key"]
    assert "steps.hafta.outputs.anahtar" in geri["with"]["restore-keys"]
    sira = [s.get("name", "") for s in plan["steps"]]
    assert sira.index(kaydet["name"]) > sira.index("Plan") > sira.index(geri["name"])
    assert plan["outputs"]["butce_kilidi"] == "${{ steps.plan.outputs.butce_kilidi }}"
    assert "butce_kilidi != 'true'" in w["jobs"]["render"]["if"] and "butce_kilidi != 'true'" in w["jobs"]["kurgu"]["if"]
