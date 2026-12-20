"""Faz-71 güncellemesi — haftalık limit yok; maliyet tahmini ve gerçekleşen tutar izlenir."""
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
_spec = importlib.util.spec_from_file_location("otonom_uret_no_budget", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)

PAZAR_SON = datetime(2026, 11, 29, 20, 59, 59, tzinfo=timezone.utc)
PAZARTESI = datetime(2026, 11, 29, 21, 0, 0, tzinfo=timezone.utc)
KUR = maliyet.USD_TRY_VARSAYILAN


@pytest.fixture(autouse=True)
def _temiz(monkeypatch):
    monkeypatch.delenv("USD_TRY", raising=False)
    monkeypatch.delenv("MALIYET_FIYATLARI", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("AI_KLIP", raising=False)
    monkeypatch.delenv("MINI_DUNYA_WEEKLY_BUDGET_TL", raising=False)
    maliyet.baslat()
    yield
    butce.kapat()
    maliyet.baslat()


def _defter(yol: Path, hafta: str, harcanan_tl: float, an=None) -> None:
    d = butce._yeni_defter(an)
    d["hafta"] = hafta
    d["kosular"] = [{
        "kosu_id": "onceki", "mod": "uzun", "bicimler": ["uzun"], "durum": "tamam",
        "tahmini_tl": harcanan_tl, "gercek_tl": harcanan_tl,
        "bicim_gercek_tl": {"uzun": harcanan_tl}, "bicim_tahmini_tl": {"uzun": harcanan_tl},
    }]
    yol.write_text(json.dumps(d))


def _yol() -> Path:
    return butce.defter_yolu()


def test_haftalik_takvim_sadece_maliyet_raporlamasi_icin_korunur():
    assert butce.hafta_anahtari(PAZAR_SON) == "2026-W48"
    assert butce.hafta_anahtari(PAZARTESI) == "2026-W49"
    assert butce.sifirlanma(PAZAR_SON).isoformat() == "2026-11-30T00:00:00+03:00"
    assert butce.hafta_baslangici(PAZARTESI).isoformat() == "2026-11-30T00:00:00+03:00"
    _defter(_yol(), "2026-W48", 780.0, PAZAR_SON)
    onceki = butce.defter_oku(an=PAZAR_SON)
    assert onceki["limit_tl"] is None
    assert butce.haftalik_ozet(onceki)["haftalik_gercek_tl"] == 780.0
    assert butce.haftalik_ozet(onceki)["kalan_tl"] is None
    yeni = butce.defter_oku(an=PAZARTESI)
    o = butce.haftalik_ozet(yeni)
    assert yeni["hafta"] == "2026-W49"
    assert o["haftalik_gercek_tl"] == 0.0 and o["kalan_tl"] is None
    assert yeni["onceki_hafta"] == {"hafta": "2026-W48", "gercek_tl": 780.0}


def test_300_tl_sinir_ayar_ve_eski_env_artik_etkisiz(monkeypatch):
    assert butce.VARSAYILAN_LIMIT_TL is None
    assert butce.limit_tl() is None
    config = yaml.safe_load((KOK / "config.yaml").read_text())
    assert "butce" not in config
    monkeypatch.setenv("MINI_DUNYA_WEEKLY_BUDGET_TL", "1")
    assert butce.limit_tl() is None


def test_300_tl_asilsa_da_rezervasyon_gemini_ve_gorsel_cagrisi_devam_eder(tmp_path):
    _defter(_yol(), butce.hafta_anahtari(), 1299.50)
    k = butce.baslat("limit-yok", "shorts", ["shorts"])

    # Tahmin 300 TL'nin çok üzerinde olsa da üretim oturumu durdurulmaz.
    k.rezerve(5000.0, {"shorts_ai_gorsel": 5000.0}, {"shorts": 5000.0})
    k.cagri_oncesi("llm", "ön-denetim", 2500.0)
    assert k.kosu["tahmini_tl"] == 5000.0
    assert k.ucusta_tl == 2500.0

    gonderilen_llm = []

    def llm_tasiyici(*args):
        gonderilen_llm.append(args)
        return 200, json.dumps({
            "candidates": [{"content": {"parts": [{"text": "{}"}]}}],
            "usageMetadata": {"promptTokenCount": 40, "candidatesTokenCount": 12},
        }), {}

    p = GeminiLLMProvider(modeller=("gemini-3.7-flash",), tasiyici=llm_tasiyici,
                          anahtar="test", uyku=lambda _: None)
    assert p.tamamla("test istem", "senaryo", {}) == "{}"
    assert len(gonderilen_llm) == 1

    gorsel_bytes = cv2.imencode(".png", np.zeros((12, 12, 3), np.uint8))[1].tobytes()
    gorsel_b64 = base64.b64encode(gorsel_bytes).decode()
    gonderilen_gorsel = []

    def gorsel_tasiyici(*args):
        gonderilen_gorsel.append(args)
        return {"candidates": [{"content": {"parts": [{"inlineData": {"data": gorsel_b64}}]}}]}

    u = ag.Uretici("test", gonder=gorsel_tasiyici,
                   modeller_=("gemini-3.1-flash-image",), uyku=lambda _: None)
    u.uret("tarihî sahne", "9:16")
    assert len(gonderilen_gorsel) == 1 and u.cagri == 1
    assert maliyet.aktif().ozet()["toplam"]["tl"] > 0
    assert k.kosu["gercek_tl"] > 0


def test_cache_hit_ucretsizdir_ve_maliyet_raporlanir(tmp_path):
    k = butce.baslat("cache-test", "shorts", ["shorts"])
    stil = ag.stil_kilidi("Otlukbeli", 1473, "Otlukbeli", [])
    sahne = {"gorsel_id": "otl-c1", "istem_en": "x", "olcek": "genis"}
    istem = ag.sahne_istemi(stil, sahne, "9:16")
    img = np.random.default_rng(1).integers(0, 255, (1920, 1080, 3), dtype=np.uint8)
    ag.kayit_yaz(tmp_path, "otl-c1", cv2.imencode(".png", img)[1].tobytes(),
                 {"cozunurluk": [1080, 1920]}, sahne, stil, istem, "9:16",
                 "gemini-3.1-flash-image", {})
    u = ag.Uretici("x", gonder=lambda *a: pytest.fail("cache hit API çağrısı yapmamalı"),
                   uyku=lambda _: None)
    kayit, rapor = ag.sahne_uret(sahne, stil, "9:16", u, tmp_path, {})
    assert rapor["kaynak"] == "cache" and u.cagri == 0
    o = maliyet.aktif().ozet()
    assert o["toplam"]["gorsel_cache"] == 1 and o["toplam"]["tl"] == 0.0
    assert k.kosu["gercek_tl"] == 0.0


def test_retry_ve_basarisiz_deneme_maliyeti_aninda_kaydedilir():
    butce.baslat("retry-test", "shorts", ["shorts"])
    veri = base64.b64encode(cv2.imencode(".png", np.zeros((8, 8, 3), np.uint8))[1].tobytes()).decode()
    n = {"i": 0}

    def gonder(*args):
        n["i"] += 1
        if n["i"] < 3:
            raise ag.GorselHatasi("kota", "HTTP 429", 429, 0)
        defter = json.loads(_yol().read_text())["kosular"][-1]
        assert defter["gercek_tl"] == pytest.approx(2 * 0.101 * KUR, abs=0.01)
        return {"candidates": [{"content": {"parts": [{"inlineData": {"data": veri}}]}}]}

    u = ag.Uretici("x", gonder=gonder, modeller_=("gemini-3.1-flash-image",), uyku=lambda _: None)
    u.uret("istem", "9:16")
    t = maliyet.aktif().ozet()["toplam"]
    assert t["basarisiz_deneme"] == 2 and t["gorsel_ai"] == 1
    assert t["tl"] == pytest.approx(3 * 0.101 * KUR, abs=0.01)
    assert butce.aktif().ucusta_tl == pytest.approx(0.0, abs=1e-9)


def test_on_tahmin_hd_ses_ve_ai_klip_maliyetini_hesaplamaya_devam_eder():
    t0, _, _ = butce.on_tahmin(["uzun"], "sinematik", ou.SINEMATIK_SAHNE)
    t1, kalem, _ = butce.on_tahmin(["uzun"], "sinematik", ou.SINEMATIK_SAHNE,
                                   {"uzun": "chirp3hd"}, {"uzun": 3})
    assert kalem["uzun_hd_ses"] == pytest.approx(16_000 * 30e-6 * KUR, abs=0.01)
    assert kalem["uzun_ai_klip"] == pytest.approx(3 * 4 * 0.40 * KUR, abs=0.01)
    assert t1 > t0
    t_blender, blender_kalem, _ = butce.on_tahmin(["shorts"], "blender3d", ou.SINEMATIK_SAHNE)
    assert blender_kalem["shorts_ai_gorsel"] == 0.0 and t_blender < 20


def test_maliyet_ozetinde_limit_yok_ama_gercek_harcama_var(tmp_path, monkeypatch):
    _defter(_yol(), butce.hafta_anahtari(), 680.0)
    k = butce.baslat("rapor-test", "shorts", ["shorts"])
    maliyet.aktif().llm("senaryo", "gemini-3.7-flash",
                        {"promptTokenCount": 1000, "candidatesTokenCount": 100})
    o = k.ozet()
    md = butce.markdown(o)
    assert o["limit_tl"] is None and o["kalan_tl"] is None
    assert o["haftalik_gercek_tl"] > 680.0
    assert "Sınırsız" in md and "Haftalık harcama — gerçekleşen" in md


def test_shorts_bes_dramatik_sahne_kurali_korunur():
    assert ou.SINEMATIK_SAHNE == {"shorts": 5, "uzun": 30}
    assert [x[0] for x in ou.SHORTS_DRAMATIK_SAHNELER] == ["kanca", "dugum", "gerilim", "kirilma", "sonuc"]
    stil = ag.stil_kilidi("Otlukbeli", 1473, "Otlukbeli", [])
    ara = {"kartlar": [{"iddia": "a", "guven": "kesin"}]}
    s = ou.sahne_plani_istemi({"baslik": "Otlukbeli"}, ara, 5, stil, "shorts")
    assert "tam olarak 5 farklı" in s and "SHORTS DRAMATİK YAPI" in s


def test_github_is_akisi_artik_butce_kilidi_icermez():
    w = yaml.safe_load((KOK / ".github/workflows/belgesel_uret.yml").read_text())
    assert "concurrency" not in w
    assert "BUTCE_DEFTERI" not in w["env"]
    assert "MINI_DUNYA_WEEKLY_BUDGET_TL" not in w["env"]
    plan = w["jobs"]["plan"]
    assert "butce_kilidi" not in plan.get("outputs", {})
    assert "butce_hafta" not in plan.get("outputs", {})
    assert "butce_kilidi" not in w["jobs"]["render"]["if"]
    assert "butce_kilidi" not in w["jobs"]["kurgu"]["if"]
    assert not any("Haftalık bütçe defteri" in (x.get("name") or "")
                   for x in plan["steps"] + w["jobs"]["kurgu"]["steps"])
