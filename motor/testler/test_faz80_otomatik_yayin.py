"""Faz-80 — otomatik yayın: kanalın mevcut YouTube kimliği, kendini dolduran takvim, kullanıcı limiti, Gemini TTS.
Ağ yok; YouTube/Gemini çağrıları sahtelenir."""
from __future__ import annotations

import base64
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
import yaml

from motor.orkestrasyon import butce
from motor.studyo import kuyruk_yoneticisi as k, youtube_yukle as yt
from motor.uretim import seslendirme as s

KOK = Path(__file__).resolve().parents[2]
SIMDI = datetime(2026, 12, 6, 7, 0, tzinfo=timezone.utc)   # 10:00 TR, pazar


def _takvim(acik=True):
    t = yaml.safe_load((KOK / "yayin_takvimi.yaml").read_text())
    t["otomatik"]["acik"] = acik
    return t


# ------------------------------------------------------------------ YouTube kimliği

def test_kanalin_eski_yt_secretlari_kullanilir(monkeypatch):
    for a in yt.ESKI_ADLAR:
        monkeypatch.delenv(a, raising=False)
    for a in yt.ESKI_ADLAR.values():
        monkeypatch.setenv(a, "x-" + a)
    assert yt.kimlik_var() and yt.kimlik("YOUTUBE_REFRESH_TOKEN") == "x-YT_REFRESH_TOKEN"
    monkeypatch.setenv("YOUTUBE_REFRESH_TOKEN", "yeni")
    assert yt.kimlik("YOUTUBE_REFRESH_TOKEN") == "yeni"


def test_is_akislari_otomatik_mod_ve_eski_bot_korumasi():
    y = (KOK / ".github/workflows/yayin_yukle.yml").read_text()
    assert "secrets.YOUTUBE_REFRESH_TOKEN || secrets.YT_REFRESH_TOKEN" in y and "vars.YOUTUBE_YAYIN || '1'" in y
    o = (KOK / ".github/workflows/otonom_yayin.yml").read_text()
    assert "*/3" in o and "vars.AI_KLIP || 'false'" in o
    b = (KOK / ".github/workflows/bot.yml").read_text()
    assert "ESKI_BOT_YAYIN" in b and "sabah|oglen|aksam|gece|uzun|ingilizce" in b
    w = (KOK / ".github/workflows/belgesel_uret.yml").read_text()
    assert "vars.HAFTALIK_LIMIT_TL" in w and "vars.MOTOR_TTS || 'gemini'" in w


# ------------------------------------------------------------------ kendini dolduran takvim

def test_otomatik_kapaliyken_gorev_uretilmez():
    assert k.otomatik_gorevler(_takvim(False), {}, k.havuz_oku(KOK / "konu_havuzu.yaml"), SIMDI) == []


def test_otomatik_gunluk_shorts_ve_haftada_iki_uzun_her_biri_ayri_konu():
    h = k.havuz_oku(KOK / "konu_havuzu.yaml")
    g = k.otomatik_gorevler(_takvim(), {}, h, SIMDI)
    sh = [x for x in g if x["mod"] == "shorts"]
    uz = [x for x in g if x["mod"] == "uzun"]
    assert len({x["konu"] for x in sh}) == len(sh)                                # her Shorts ayrı konu
    karma = [x for x in sh if not x.get("tarz")]
    assert len(karma) == 4                                                         # dün..+2 gün, 15:00
    assert all(datetime.fromisoformat(x["yayin_tarihi_saati"]).isoweekday() in (3, 7) for x in uz)
    assert all(x["yayin_tarihi_saati"].endswith("T15:00:00+03:00") for x in karma)
    # Faz-91: 18:00 yalnız harita Shorts (7 Aralık'tan itibaren)
    assert all(x["tarz"] == "harita" and x["yayin_tarihi_saati"].endswith("T18:00:00+03:00")
               and x["yayin_tarihi_saati"] >= "2026-12-07" for x in sh if x.get("tarz"))


def test_kullanilmis_konu_tekrar_secilmez_ve_slot_konusu_sabit_kalir():
    h = k.havuz_oku(KOK / "konu_havuzu.yaml")
    durum = {"s-2026-12-01-timar-sistemi": {"durum": "yuklendi"},
             "s-2026-12-06-devsirme-sistemi": {"durum": "uretilen"}}
    g = {x["kimlik"]: x for x in k.otomatik_gorevler(_takvim(), durum, h, SIMDI)}
    assert "s-2026-12-06-devsirme-sistemi" in g                                  # başlamış slot konusu korunur
    assert not any(x["konu"] == "Tımar sistemi" for x in g.values())
    assert sum(1 for x in g.values() if x["konu"] == "Devşirme sistemi") == 1


def test_eski_kacan_gorev_birden_uretilip_yuklenmez():
    t = _takvim(False)
    t["gorevler"] = [{"kimlik": "eski", "konu": "Kadeş", "mod": "shorts", "yayin_tarihi_saati": "2026-11-30T19:00:00+03:00"}]
    assert k.siradaki(t, {}, SIMDI, {}) is None
    t["gorevler"][0]["yayin_tarihi_saati"] = "2026-12-06T15:00:00+03:00"
    assert k.siradaki(t, {}, SIMDI, {})["kimlik"] == "eski"


def test_cli_siradaki_havuzla(tmp_path, monkeypatch):
    t = _takvim()
    (tmp_path / "t.yaml").write_text(yaml.safe_dump(t, allow_unicode=True))
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    assert k.main(["siradaki", "--takvim", str(tmp_path / "t.yaml"), "--durum", str(tmp_path / "yok.json"),
                   "--havuz", str(KOK / "konu_havuzu.yaml"), "--simdi", SIMDI.isoformat()]) == 0
    assert "var=true" in out.read_text() and "mod=" in out.read_text()


# ------------------------------------------------------------------ kullanıcı limiti

def test_limit_yalniz_kullanici_tanimlarsa(monkeypatch, tmp_path):
    monkeypatch.delenv("HAFTALIK_LIMIT_TL", raising=False)
    monkeypatch.setenv("MINI_DUNYA_WEEKLY_BUDGET_TL", "300")              # eski kilit dikkate alınmaz
    assert butce.limit_tl() is None
    kl = butce.Kilit("k1", "shorts", ["shorts"], tmp_path / "d.json")
    kl.cagri_oncesi("llm", "senaryo", 10_000.0)                             # limit yok → serbest
    monkeypatch.setenv("HAFTALIK_LIMIT_TL", "500")
    kl = butce.Kilit("k2", "shorts", ["shorts"], tmp_path / "d2.json")
    kl.cagri_oncesi("llm", "senaryo", 400.0)
    with pytest.raises(butce.ButceKilidiAsildi):
        kl.cagri_oncesi("gorsel", "sahne", 150.0)
    assert "Haftalık limit (kullanıcı" in butce.markdown(butce.haftalik_ozet(butce.defter_oku(tmp_path / "d2.json")))


# ------------------------------------------------------------------ Gemini TTS

def _wav_b64(sn=1.0):
    b = io.BytesIO()
    sf.write(b, np.full(int(24000 * sn), 0.1, dtype="float32"), 24000, format="WAV", subtype="PCM_16")
    return base64.b64encode(b.getvalue()).decode()


def test_gemini_tts_interactions_metni_aynen_ve_uslubu_ayri_gonderir(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    gelen = []

    def sahte(url, govde, bas):
        gelen.append((url, govde))
        return json.dumps({"steps": [{"type": "model_output", "content": [{"type": "audio", "data": _wav_b64()}]}]}).encode()
    monkeypatch.setattr(s, "_HTTP", sahte)
    assert s._gemini_istek("Çaldıran, 1514.", "Charon", "belgesel", tmp_path / "a.wav") == s.GEMINI_TTS_MODELLERI[0]
    url, g = gelen[0]
    icerik = g["input"][0]["content"][0]
    assert url.endswith("/interactions") and icerik["text"] == "Çaldıran, 1514."
    assert icerik["annotations"][0]["style"] == "belgesel" and g["generation_config"]["speech_config"] == [{"voice": "Charon"}]
    assert abs(sf.info(str(tmp_path / "a.wav")).duration - 1.0) < 0.01


def test_gemini_tts_eski_bicime_ve_sonra_edgee_duser(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", "k")

    def sahte(url, govde, bas):
        if url.endswith(":generateContent"):
            pcm = (np.ones(24000) * 1000).astype("<i2").tobytes()
            return json.dumps({"candidates": [{"content": {"parts": [{"inlineData": {"data": base64.b64encode(pcm).decode()}}]}}]}).encode()
        raise OSError("HTTP 400")
    monkeypatch.setattr(s, "_HTTP", sahte)
    assert s._gemini_istek("x", "Charon", "u", tmp_path / "b.wav")
    monkeypatch.setattr(s, "_HTTP", lambda *a: (_ for _ in ()).throw(OSError("HTTP 503")))
    with pytest.raises(RuntimeError, match="Gemini TTS başarısız"):
        s._gemini_istek("x", "Charon", "u", tmp_path / "c.wav")
    assert s.YEDEK["gemini"] == ["edge", "piper"]


def test_gemini_anahtari_yoksa_acik_hata(monkeypatch, tmp_path):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY yok"):
        s._gemini_istek("x", "Charon", "u", tmp_path / "d.wav")


def test_alinti_sesi_anlaticidan_farkli():
    cfg = yaml.safe_load((KOK / "config.yaml").read_text())
    assert s._gemini_ses("anlatici", cfg)[0] != s._gemini_ses("alinti", cfg)[0]
