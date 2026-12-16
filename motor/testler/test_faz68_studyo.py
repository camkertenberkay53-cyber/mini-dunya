"""Faz-68 — tam otonom belgesel stüdyosu (offline; bütün harici API'ler taklit).

Kapsam: Shorts altyazı alt bandı + yarı saydam kutu + kanca alt bantta; harita taraf etiketleri; uzun HD seslendirme
(Chirp 3 HD / ElevenLabs → Edge → Piper) ve alıntı sesi; SFX; alıntı kartı; kapak; AI klip (Veo) + kurguya
yerleştirme; yayın kuyruğu; YouTube yükleyici (SEO/bölümler/zamanlama/kapak/ilk yorum); yayın işi; uzundan Shorts
kesiti; çok dilli dublaj; analitik geri besleme; iş akışları."""
from __future__ import annotations

import base64
import copy
import importlib.util
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
import yaml
from PIL import Image

from motor.studyo import (ai_klip, alinti_karti, analitik_geri_besleme as an, cok_dilli, kapak, kuyruk_yoneticisi as kq,
                          sfx, shorts_kesit, yayin_isi, youtube_yukle as yt)
from motor.uretim import konu_profili as kp, kurgu, seslendirme, veri
from motor.varlik import tarihi_gorsel as tg


@pytest.fixture(autouse=True)
def _kanal_korumasi_yok(monkeypatch):
    """config.yaml'daki gerçek kanal_id sahte YouTube'da 'yanlış kanal' sayılmasın (koruma ayrı test edilir)."""
    monkeypatch.setattr(yt, "_kanal_ayari", lambda anahtar: "")

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_68", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)
FFMPEG = subprocess.run(["which", "ffmpeg"], capture_output=True).returncode == 0
ffmpeg_gerekli = pytest.mark.skipif(not FFMPEG, reason="ffmpeg yok")


def _video(yol: Path, sure=2.0, W=64, H=112, ses=False):
    k = ["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size={W}x{H}:rate=30:duration={sure}"]
    if ses:
        k += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={sure}", "-c:a", "aac", "-shortest"]
    subprocess.run(k + ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(yol)], check=True)
    return yol


def _sure(yol: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(yol)],
                                capture_output=True, text=True).stdout)


# ================================================================== 1) altyazı

def _ass(tmp_path, W=1080, H=1920):
    plan = {"cozunurluk": [W, H], "cekimler": [{"sure_sn": 2.2}, {"sure_sn": 4}],
            "ses": {"cizelge": [{"cumle": "S1", "ses_bas_sn": 0.3, "ses_sure_sn": 1.6},
                                {"cumle": "S2", "ses_bas_sn": 2.4, "ses_sure_sn": 3.5}]}}
    sen = {"kanca": "S1", "cumleler": [{"id": "S1", "metin": "Tek bir gün her şeyi değiştirdi mi?"},
                                       {"id": "S2", "metin": "Osmanlı ordusu doğuya yürüdü ve durdu."}]}
    ass = kurgu._altyazi(plan, sen, tmp_path).read_text(encoding="utf-8").splitlines()
    stil = {x.split(",")[0][7:]: x.split(",") for x in ass if x.startswith("Style: ")}
    return stil, [x.split(",", 9) for x in ass if x.startswith("Dialogue: ")]


def test_shorts_altyazi_alt_bant_yari_saydam_kutu_ince_golge(tmp_path):
    stil, diy = _ass(tmp_path)
    a = stil["Ana"]
    assert a[18] == "2" and a[21] == str(round(1920 * 0.135)) and 0.12 * 1920 <= int(a[21]) <= 0.15 * 1920
    assert a[15] == "3" and a[6] == a[5] == "&H66000000" and a[17] == "1"            # kutu %60 opak, ince gölge
    assert kurgu._ass_alfa(0.55) == "&H73000000" and kurgu._ass_alfa(0.65) == "&H59000000"
    assert kurgu.ALTYAZI_KUTU_OPAKLIK == veri.kural("kurgu")["altyazi_kutu_opaklik"] == 0.60
    ana = " ".join(d[9] for d in diy if d[3] == "Ana")
    assert not [d for d in diy if d[3] == "Kanca"]                                   # üstte kanca başlığı yok
    assert ana.count("Tek bir") == 1 and "Osmanlı" in ana                             # kanca alt bantta, bir kez


def test_yatay_altyazi_ve_kanca_degismedi(tmp_path):
    stil, diy = _ass(tmp_path, 1920, 1080)
    assert stil["Ana"][21] == str(int(1080 * 0.33)) and stil["Ana"][6] == "&H5A000000"
    assert sum(d[3] == "Kanca" for d in diy) == 1


# ================================================================== 2) harita etiketleri

@pytest.mark.parametrize("ad,beklenen", [("Ordu", "Ordusu"), ("Piyade", "Piyadesi"), ("Süvari", "Süvarisi"),
                                         ("Toplar", "Topları"), ("Okçular", "Okçuları"), ("Gemi", "Gemisi"),
                                         ("Kurt", "Kurtu")])
def test_iyelik_eki(ad, beklenen):
    assert kp.iyelik(ad) == beklenen


@pytest.mark.skipif(not veri.kitler(), reason="kit yok")
def test_harita_birlik_etiketi_taraf_adini_tasir():
    spec = importlib.util.spec_from_file_location("t67", KOK / "motor/testler/test_faz67_sinematik.py")
    t = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(t)
    k, _, _ = kp.olustur("Kadeş Muharebesi", copy.deepcopy(t.KADES), gorsel_motoru="sinematik")
    adlar = {b["ad"] for ev in k["harita"]["evreler"] for b in ev.get("birlikler", [])}
    assert {"Mısır Ordusu", "Hitit Ordusu"} <= adlar and "Ordu" not in adlar
    from motor.uretim import harita
    h = harita.Harita(k["harita"], boyut=(180, 320))
    assert harita.kare(h, k["harita"]["evreler"][0], None, 0.5, None).size == (180, 320)


# ================================================================== 3) seslendirme

def test_uzun_ses_motoru_secimi(monkeypatch):
    for k in ("MOTOR_TTS_UZUN", "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "GOOGLE_TTS_API_KEY", "MOTOR_TTS"):
        monkeypatch.delenv(k, raising=False)
    assert seslendirme.uzun_tercihi() == "edge"                                    # uzun form: varsayılan ücretsiz Edge Neural
    monkeypatch.setenv("MOTOR_TTS", "piper")
    assert seslendirme.uzun_tercihi() == "piper"                                      # açık operatör tercihi korunur
    monkeypatch.setenv("MOTOR_TTS", "edge")
    assert seslendirme.uzun_tercihi() == "edge"
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "g")
    assert seslendirme.uzun_tercihi() == "chirp3hd"
    monkeypatch.setenv("ELEVENLABS_API_KEY", "e")
    assert seslendirme.uzun_tercihi() == "chirp3hd"                                  # ses kimliği yoksa ElevenLabs yok
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "v")
    assert seslendirme.uzun_tercihi() == "elevenlabs"
    monkeypatch.setenv("MOTOR_TTS_UZUN", "edge")
    assert seslendirme.uzun_tercihi() == "edge"
    monkeypatch.setenv("MOTOR_TTS_UZUN", "yok")
    with pytest.raises(SystemExit):
        seslendirme.uzun_tercihi()


def _pcm(sn=0.5, sr=24000):
    return (np.sin(np.linspace(0, 400 * sn, int(sr * sn))) * 12000).astype("<i2").tobytes()


def test_chirp_ve_elevenlabs_istekleri(monkeypatch, tmp_path):
    cagri = []

    def http(url, govde, bas):
        cagri.append((url, govde, bas))
        if "texttospeech" in url:
            return json.dumps({"audioContent": base64.b64encode(b"RIFF" + b"\0" * 40 + _pcm()).decode()}).encode()
        return _pcm()
    monkeypatch.setattr(seslendirme, "_HTTP", http)
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "GIZLI")
    seslendirme._hd_uret("chirp3hd", "merhaba", {"voice": "tr-TR-Chirp3-HD-Charon", "dil": "tr-TR"}, tmp_path / "a.wav")
    u, g, b = cagri[0]
    assert u == seslendirme.CHIRP_API and b == {"x-goog-api-key": "GIZLI"} and "GIZLI" not in u
    assert g["voice"] == {"languageCode": "tr-TR", "name": "tr-TR-Chirp3-HD-Charon"} and g["audioConfig"]["audioEncoding"] == "LINEAR16"
    x, sr = sf.read(tmp_path / "a.wav")
    assert sr == 24000 and abs(len(x) / sr - 0.5) < 0.01
    monkeypatch.setenv("ELEVENLABS_API_KEY", "K")
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", "VID")
    seslendirme._hd_uret("elevenlabs", "selam", {"model": "eleven_multilingual_v2"}, tmp_path / "b.wav")
    assert cagri[1][0] == seslendirme.ELEVEN_API.format(ses="VID") and cagri[1][2] == {"xi-api-key": "K"}
    monkeypatch.delenv("GOOGLE_TTS_API_KEY")
    with pytest.raises(RuntimeError, match="GOOGLE_TTS_API_KEY yok"):
        seslendirme._hd_uret("chirp3hd", "x", {"voice": "v"}, tmp_path / "c.wav")


def test_hd_motor_duserse_edgee_sonra_pipera(monkeypatch, tmp_path):
    monkeypatch.setattr(seslendirme, "ONBELLEK", tmp_path)
    monkeypatch.setattr(seslendirme, "_DUSEN", {})
    sirayla = []

    def uret(motor, eksik, cfg, kon):
        sirayla.append(motor)
        if motor in ("chirp3hd", "edge"):
            raise RuntimeError(f"{motor} yok")
        for x in eksik:   # Faz-70: (cid, metin, wav, konuşan, prozodi)
            wav = x[2]
            sf.write(str(wav), np.zeros(24000, np.float32) + 0.1, 24000)
    monkeypatch.setattr(seslendirme, "_uret", uret)
    r = seslendirme.olc([{"id": "S1", "metin": "bir"}], motor="chirp3hd")
    assert sirayla == ["chirp3hd", "edge", "piper"] and r["S1"]["motor"] == "piper"
    assert "edge" in r["S1"]["yedek_nedeni"]
    sirayla.clear()
    seslendirme.olc([{"id": "S2", "metin": "iki"}], motor="chirp3hd")
    assert sirayla == ["piper"]                                                      # düşen motorlar süreçte atlanır


def test_alinti_cumlesi_ayri_ses_tonu():
    import yaml as y
    cfg = y.safe_load((KOK / "config.yaml").read_text())
    assert seslendirme.konusan_sec({"alinti": {"metin": "x", "kaynak": "y"}}, "anlatici", cfg) == "alinti"
    assert seslendirme.konusan_sec({}, "anlatici", cfg) == "anlatici"
    assert cfg["voices"]["alinti"]["edge"]["pitch"] != cfg["voices"]["anlatici"]["edge"]["pitch"]
    h = seslendirme._hedefler([{"id": "S1", "metin": "a"}, {"id": "S2", "metin": "a", "alinti": {"metin": "a", "kaynak": "b"}}],
                              "anlatici", cfg, "edge")
    assert h["S1"][1] != h["S2"][1] and h["S2"][2] == "alinti"
    assert cfg["voices"]["anlatici"]["chirp3hd"]["voice"].startswith("tr-TR-Chirp3-HD-")


# ================================================================== 4) SFX

def test_sfx_anahtar_kelime_ve_duzey():
    assert sfx.turler("Süvariler hücum etti, kılıçlar çarpıştı") == ["suvari", "kilic"]
    assert sfx.turler("Toplar surları dövdü") == ["top"] and sfx.turler("Donanma limana girdi") == ["deniz"]
    assert sfx.turler("Antlaşma imzalandı") == []
    sr = 48000
    plan = {"tohum": 3, "ses": {"cizelge": [
        {"cumle": "S1", "goruntu_bas_sn": 0.0, "goruntu_son_sn": 3.0},
        {"cumle": "S2", "goruntu_bas_sn": 3.0, "goruntu_son_sn": 6.0},
        {"cumle": "S3", "goruntu_bas_sn": 6.0, "goruntu_son_sn": 9.0}]}}
    sen = {"cumleler": [{"id": "S1", "metin": "Atlı okçular hücum etti", "niyet": {"tur": "gorsel25d"}},
                        {"id": "S2", "metin": "Cephe değişti", "niyet": {"tur": "harita"}},
                        {"id": "S3", "metin": "Barış geldi", "niyet": {"tur": "gorsel25d"}}]}
    alt = np.zeros(9 * sr, np.float32)
    r = sfx.ekle(alt, plan, sen, sr)
    assert [x["tur"] for x in r] == ["suvari", "harita"]
    tepe = float(np.abs(alt).max())
    assert tepe == pytest.approx(10 ** (-24 / 20), rel=0.05)                          # -24 dBFS
    assert np.abs(alt[int(6.2 * sr):]).max() == 0                                     # anahtar kelimesiz cümle sessiz
    alt2 = np.zeros(9 * sr, np.float32)
    sfx.ekle(alt2, plan, sen, sr)
    assert np.array_equal(alt, alt2)                                                  # tohumlu
    with pytest.raises(ValueError):
        sfx.sentez("uzay", 1, sr)


def test_sfx_yalniz_sinematikte(tmp_path):
    (tmp_path / "uretim_ayari.json").write_text(json.dumps({"gorsel_motoru": "sinematik"}))
    assert kurgu.sinematik_mi(tmp_path)
    (tmp_path / "uretim_ayari.json").write_text(json.dumps({"gorsel_motoru": "blender3d"}))
    assert not kurgu.sinematik_mi(tmp_path) and not kurgu.sinematik_mi(tmp_path / "yok")
    src = (KOK / "motor/uretim/kurgu.py").read_text()
    assert "if sinematik:   # Faz-68" in src and "sfx.ekle(alt, plan, senaryo, SR, atla=atla)" in src   # Faz-72: atla


# ================================================================== 5) alıntı kartı

ARA = {"kartlar": [{"id": "C1", "iddia": "Ramses kitabesinde 'Ben tek başıma binlerce düşmanı yendim' yazar."}]}


def test_alinti_kaynakta_dogrulanir_uydurma_dusurulur(tmp_path):
    assert alinti_karti.kaynakta_var_mi("Ben tek başıma binlerce düşmanı yendim", ARA)
    assert not alinti_karti.kaynakta_var_mi("Zafer bizimdir ey askerler ileri", ARA)
    sen = {"cumleler": [
        {"id": "S1", "metin": "a", "niyet": {"tur": "harita"},
         "alinti": {"metin": "Ben tek başıma binlerce düşmanı yendim", "kaynak": "Kadeş kitabesi"}},
        {"id": "S2", "metin": "b", "niyet": {"tur": "harita"}, "alinti": {"metin": "Uydurma söz burada", "kaynak": "x"}}]}
    o, kartlar = alinti_karti.uygula(sen, ARA, "kades-oto", "shorts", tmp_path, log=lambda m: None)
    assert len(kartlar) == 1 and "alinti" not in o["cumleler"][1] and o["cumleler"][1]["niyet"]["tur"] == "harita"
    assert o["cumleler"][0]["niyet"] == {"tur": "gorsel25d", "aciklama": "alıntı kartı: Kadeş kitabesi",
                                         "gorsel25d": {"gorsel_id": "kades-oto-alinti-s1"}}
    assert sen["cumleler"][0]["niyet"]["tur"] == "harita"                            # özgün senaryo değişmez
    k = kartlar[0]
    assert k["alinti"]["doku"] == "tas" and Image.open(k["yerel_yol"]).size == (1080, 1920)
    assert tg.kod_kaydi_mi(k) and tg.denetle(k) == []
    for boz in ({"onay": dict(k["onay"], insan_onayi=True)}, {"gorsel_turu": "ai_donem_sahnesi"}, {"lisans_turu": "PD"}):
        assert tg.denetle(dict(k, **boz)), boz


def test_alinti_semada_ve_istemde():
    from motor.uretim import sozlesme
    c = sozlesme.sema("senaryo")["properties"]["cumleler"]["items"]["properties"]["alinti"]
    assert c["required"] == ["metin", "kaynak"]
    assert ou.ALINTI_KURALI in ou.sinematik_kurallari({"harita": {"evreler": []}}, [])
    assert "UYDURMA" in ou.ALINTI_KURALI


# ================================================================== 6) kapak

def test_kapak_basligi_ve_cizimi(tmp_path):
    class G:
        def __init__(self, y):
            self.y = y

        def tamamla(self, *a):
            return self.y
    assert kapak.baslik_uret(G('{"baslik": "Kadeş: Kimin Zaferi?"}'), "Kadeş") == ("KADEŞ: KIMIN ZAFERI?", "gemini")
    assert kapak.baslik_uret(G('{"baslik": "çok uzun bir başlık burada beş kelime"}'), "Kadeş Muharebesi")[1] == "yedek"
    assert kapak.baslik_uret(None, "Kadeş Muharebesi") == ("KADEŞ MUHAREBESI", "yedek")
    img = tmp_path / "s.png"
    Image.fromarray(np.random.default_rng(0).integers(0, 255, (1920, 1080, 3), dtype=np.uint8)).save(img)
    r = kapak.ciz(img, "KADEŞ KİMİN ZAFERİ", tmp_path / "thumbnail.png")
    assert Image.open(tmp_path / "thumbnail.png").size == (1280, 720) and r["yukleme_dosyasi"]
    assert Path(r["yukleme_dosyasi"]).stat().st_size <= kapak.EN_COK_BAYT


def test_kapak_dramatik_sahneyi_secer_ve_raporlar(tmp_path):
    gr = {"sahne_plani": [{"gorsel_id": "a", "sahne": "baglam", "olcek": "genis"},
                          {"gorsel_id": "b", "sahne": "olay", "olcek": "yakin"},
                          {"gorsel_id": "c", "sahne": "gerilim", "olcek": "genis"},
                          {"gorsel_id": "d", "sahne": "olay", "olcek": "genis"}],
          "sahneler": [{"gorsel_id": x, "durum": "tamam"} for x in "abc"] + [{"gorsel_id": "d", "durum": "basarisiz"}]}
    assert kapak.sahne_sec(gr) == "c"
    is_ = tmp_path / "is"
    is_.mkdir()
    (is_ / "gorsel_raporu.json").write_text(json.dumps(gr))
    kok = tmp_path / "g"
    kok.mkdir()
    Image.new("RGB", (1920, 1080), (90, 60, 30)).save(kok / "c.png")
    r = kapak.uret(is_, "Kadeş Muharebesi", gorsel_kok=kok, log=lambda m: None)
    assert r["durum"] == "tamam" and r["gorsel_kaynagi"] == "sahne:c" and (is_ / "thumbnail.png").exists()
    r = kapak.uret(tmp_path / "is", "X", gorsel_kok=tmp_path / "bos", log=lambda m: None)
    assert r["durum"] == "yok" and "görsel yok" in r["neden"]
    assert ou.studyo_kapak(is_, {"baslik": "X"}, "shorts", None, [], None, None)["durum"] == "atlandi"


# ================================================================== 7) AI klip (Veo)

class Veo:
    def __init__(self, modeller=("veo-3.1-fast-generate-preview", "veo-3.1-lite-generate-preview"), basarisiz=False,
                 bitmez=False):
        self.m, self.basarisiz, self.bitmez, self.cagri = modeller, basarisiz, bitmez, []

    def __call__(self, yontem, url, govde=None, ham=False):
        self.cagri.append((yontem, url.split("v1beta/")[-1]))
        if url.endswith("pageSize=200"):
            return {"models": [{"name": f"models/{m}", "supportedGenerationMethods": ["predictLongRunning"]} for m in self.m]
                    + [{"name": "models/gemini-x", "supportedGenerationMethods": ["generateContent"]}]}
        if url.endswith(":predictLongRunning"):
            if self.basarisiz:
                raise ai_klip.KlipHatasi("HTTP 429")
            self.govde = govde
            return {"name": "operations/op1"}
        if url.endswith("operations/op1"):
            return {"done": not self.bitmez, "response": {"generateVideoResponse": {"generatedSamples": [
                {"video": {"uri": "https://x/video.mp4"}}]}}}
        if ham:
            return b"VIDEO"
        raise AssertionError(url)


def test_veo_model_kesfi_ve_klip(tmp_path):
    v = Veo()
    assert ai_klip.modeller(v) == ["veo-3.1-lite-generate-preview", "veo-3.1-fast-generate-preview"]
    img = tmp_path / "g.png"
    Image.new("RGB", (64, 112)).save(img)
    r = ai_klip.klip_uret(img, "p", tmp_path / "k.mp4", "9:16", istek=v, uyku=lambda s: None)
    assert r["model"] == "veo-3.1-lite-generate-preview" and (tmp_path / "k.mp4").read_bytes() == b"VIDEO"
    assert v.govde["parameters"] == {"aspectRatio": "9:16", "durationSeconds": 4, "resolution": "720p"}
    assert v.govde["instances"][0]["image"]["mimeType"] == "image/png"
    with pytest.raises(ai_klip.KlipHatasi, match="Veo modeli yok"):
        ai_klip.klip_uret(img, "p", tmp_path / "x.mp4", "9:16", istek=Veo(modeller=()), uyku=lambda s: None)
    with pytest.raises(ai_klip.KlipHatasi, match="zaman aşımı"):
        ai_klip.klip_uret(img, "p", tmp_path / "x.mp4", "9:16", istek=Veo(bitmez=True), uyku=lambda s: None,
                          zaman_asimi=30, bekleme=10)


def _sen_klip():
    return {"kanca": "S1", "cumleler": [
        {"id": "S1", "metin": "a", "niyet": {"tur": "gorsel25d", "aciklama": "ordu", "gorsel25d": {"gorsel_id": "g1"}}},
        {"id": "S2", "metin": "b", "niyet": {"tur": "harita"}}]}


def test_klip_varsayilan_kapali_hata_2_5d_yedegi(tmp_path, monkeypatch):
    monkeypatch.delenv("AI_KLIP", raising=False)
    v = Veo()
    r = ai_klip.planla_klipleri(tmp_path, _sen_klip(), "shorts", lambda g: tmp_path / "g.png", istek=v, log=lambda m: None)
    assert r["acik"] is False and not v.cagri and json.loads((tmp_path / "ai_klip.json").read_text())["klipler"] == {}
    monkeypatch.setenv("AI_KLIP", "1")
    Image.new("RGB", (64, 112)).save(tmp_path / "g.png")
    r = ai_klip.planla_klipleri(tmp_path, _sen_klip(), "shorts", lambda g: tmp_path / "g.png", istek=Veo(basarisiz=True),
                                uyku=lambda s: None, log=lambda m: None)
    assert r["klipler"] == {} and r["yedek"][0]["sonuc"] == "yedek_2_5d" and "429" in r["yedek"][0]["neden"]
    r = ai_klip.planla_klipleri(tmp_path, _sen_klip(), "shorts", lambda g: tmp_path / "g.png", istek=Veo(),
                                uyku=lambda s: None, log=lambda m: None)
    assert list(r["klipler"]) == ["S1"] and (tmp_path / "ai_klip" / "S1.mp4").exists()


def test_shorts_yalniz_kanca_cumlesine_klip():
    sen = _sen_klip()
    sen["cumleler"].append({"id": "S3", "metin": "c", "niyet": {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": "g3"}}})
    assert [c["id"] for c in ai_klip.hedef_cumleler(sen, "shorts")] == ["S1"]
    sen["kanca"] = "S2"                                                              # kanca harita ise klip yok
    assert ai_klip.hedef_cumleler(sen, "shorts") == []


def test_uzun_zirve_secimi_en_cok_3():
    sen = {"bolumler": [{"id": "B1", "roller": ["baglam"]}, {"id": "B2", "roller": ["savas"]}, {"id": "B3", "roller": ["sonuc"]}],
           "cumleler": [{"id": f"S{i}", "metin": "x", "bolum": b,
                         "niyet": {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": f"g{i}"}}}
                        for i, b in enumerate(["B1", "B2", "B2", "B2", "B2", "B3"], 1)]}
    assert [c["id"] for c in ai_klip.hedef_cumleler(sen, "uzun")] == ["S2", "S3", "S4"]


@ffmpeg_gerekli
def test_klip_kurguya_uyarlanip_yerlesir(tmp_path):
    cekim1, cekim2 = _video(tmp_path / "c1.mp4", 1.5), _video(tmp_path / "c2.mp4", 1.0)
    (tmp_path / "ai_klip").mkdir()
    _video(tmp_path / "ai_klip" / "S1.mp4", 0.8, 128, 224)
    (tmp_path / "ai_klip.json").write_text(json.dumps({"klipler": {"S1": {"gorsel_id": "g1", "dosya": "S1.mp4", "model": "m"}}}))
    plan = {"cekimler": [{"id": "C1", "tur": "gorsel25d", "cumleler": ["S1"], "gorsel25d": {"gorsel_id": "g1"}},
                         {"id": "C2", "tur": "harita", "cumleler": ["S2"]}]}
    yeni, rapor = ai_klip.yerlestir(tmp_path, plan, [str(cekim1), str(cekim2)], tmp_path)
    assert yeni[1] == str(cekim2) and yeni[0] != str(cekim1) and rapor[0]["durum"] == "ai_klip"
    p0, p1 = ai_klip._probe(Path(yeni[0])), ai_klip._probe(cekim1)
    assert (p0["W"], p0["H"], p0["fps"]) == (p1["W"], p1["H"], p1["fps"]) and abs(p0["sure"] - p1["sure"]) < 0.1
    liste = tmp_path / "l.txt"
    liste.write_text(f"file '{yeni[0]}'\nfile '{yeni[1]}'\n")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(liste), "-c", "copy",
                    str(tmp_path / "out.mp4")], check=True)
    assert abs(_sure(tmp_path / "out.mp4") - 2.5) < 0.15                              # concat -c copy uyumlu
    (tmp_path / "ai_klip" / "S1.mp4").unlink()
    yeni, rapor = ai_klip.yerlestir(tmp_path, plan, [str(cekim1), str(cekim2)], tmp_path)
    assert yeni[0] == str(cekim1) and rapor[0]["durum"] == "yedek_2_5d"
    assert ai_klip.yerlestir(tmp_path / "yok", plan, ["a"], tmp_path) == (["a"], [])


# ================================================================== 8) yayın kuyruğu

def test_takvim_sablonu_haftada_7_shorts_2_uzun():
    t = kq.takvim_oku(KOK / "yayin_takvimi.yaml")
    o = kq.haftalik_ozet({**t, "gorevler": []})   # tek seferlik elle eklenen görevler şablona dahil değil
    assert o["plan"] == {"shorts": 14, "uzun": 2}   # Faz-91: günde 2 Shorts and o["uyarilar"] == []
    assert all(x == {"shorts": 7, "uzun": 2} for x in o["haftalar"].values())
    assert all(set(g) >= {"konu", "mod", "yayin_tarihi_saati", "diller", "durum"} for g in t["gorevler"])


def test_takvim_denetimi_hatalari():
    h = kq.takvim_denetle({"gorevler": [
        {"kimlik": "a", "konu": "", "mod": "reels", "yayin_tarihi_saati": "2026-12-01T19:00:00", "diller": ["en"]},
        {"kimlik": "a", "konu": "x", "mod": "shorts", "yayin_tarihi_saati": "dün", "diller": ["tr", "fr"], "durum": "?"}]})
    for parca in ("konu boş", "mod 'reels'", "saat dilimi", "kimlik tekrar", "ISO 8601", "tr zorunlu", "durum '?'"):
        assert any(parca in x for x in h), parca


def _t():
    return {"uretim_on_suresi_saat": 30, "gorevler": [
        {"kimlik": "b", "konu": "B", "mod": "uzun", "yayin_tarihi_saati": "2026-12-02T20:00:00+03:00"},
        {"kimlik": "a", "konu": "A", "mod": "shorts", "yayin_tarihi_saati": "2026-12-01T19:00:00+03:00"},
        {"kimlik": "c", "konu": "C", "mod": "shorts", "yayin_tarihi_saati": "2026-12-10T19:00:00+03:00"}]}


def test_siradaki_ve_durum_gecisleri(tmp_path):
    simdi = datetime(2026, 11, 30, 18, 0, tzinfo=timezone.utc)
    assert kq.siradaki(_t(), {}, simdi)["kimlik"] == "a"
    assert kq.siradaki(_t(), {}, simdi - timedelta(days=3)) is None                  # henüz ön süre içinde değil
    d = tmp_path / "durum.json"
    kq.guncelle(d, "a", "uretilen", {"kimlik": "a-oto"}, simdi)
    assert kq.siradaki(_t(), kq.durum_oku(d), simdi + timedelta(days=1))["kimlik"] == "b"
    with pytest.raises(kq.KuyrukHatasi, match="geçişi geçersiz"):
        kq.guncelle(d, "a", "bekliyor")
    kq.guncelle(d, "a", "yuklendi", {"video_id": "v"})
    with pytest.raises(kq.KuyrukHatasi):
        kq.guncelle(d, "a", "hata")
    for i in range(3):
        kq.guncelle(d, "b", "hata", {"neden": "x"})
        sec = kq.siradaki(_t(), kq.durum_oku(d), simdi + timedelta(days=2))
        assert (sec or {}).get("kimlik") == ("b" if i < 2 else None)                  # en çok 3 deneme
    assert kq.durum_oku(d)["b"]["deneme"] == 3


def test_kuyruk_cli_github_output(tmp_path, monkeypatch):
    gh = tmp_path / "out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(gh))
    (tmp_path / "t.yaml").write_text(yaml.safe_dump(_t()))
    assert kq.main(["siradaki", "--takvim", str(tmp_path / "t.yaml"), "--durum", str(tmp_path / "d.json"),
                    "--simdi", "2026-11-30T18:00:00+00:00"]) == 0
    o = dict(x.split("=", 1) for x in gh.read_text().splitlines())
    assert o["var"] == "true" and o["kimlik"] == "a" and o["mod"] == "shorts" and o["diller"] == "tr"
    assert o["gorsel_motoru"] == "sinematik"
    assert kq.main(["guncelle", "--durum", str(tmp_path / "d.json"), "--kimlik", "a"]) == 2


# ================================================================== 9) YouTube yükleyici

class YT:
    def __init__(self, put_hata=0, kapak_hata=False):
        self.cagri, self.put_hata, self.kapak_hata = [], put_hata, kapak_hata

    def __call__(self, yontem, url, token=None, json_=None, veri=None, basliklar=None, tam=False):
        self.cagri.append({"y": yontem, "u": url, "t": token, "j": json_, "b": basliklar})
        if url == yt.JETON:
            assert b"refresh_token=RT" in veri and b"grant_type=refresh_token" in veri
            return {"access_token": "ya29.abc"}
        if url == yt.YUKLEME:
            self.meta = json_
            return 200, {"Location": "https://upload/oturum"}, b""
        if url == "https://upload/oturum":
            if self.put_hata:
                self.put_hata -= 1
                raise yt.YuklemeHatasi("HTTP 503: x")
            return 200, {}, b'{"id": "VID123"}'
        if "thumbnails/set" in url:
            if self.kapak_hata:
                raise yt.YuklemeHatasi("HTTP 403: kanal doğrulanmamış")
            return {}
        if "commentThreads" in url:
            self.yorum = json_
            return {"id": "c1"}
        raise AssertionError(url)


@pytest.fixture
def kimlik(monkeypatch):
    for k, v in (("YOUTUBE_CLIENT_ID", "CID"), ("YOUTUBE_CLIENT_SECRET", "CS"), ("YOUTUBE_REFRESH_TOKEN", "RT"),
                 ("YOUTUBE_YAYIN", "1")):
        monkeypatch.setenv(k, v)


def test_yukleme_varsayilan_kapali_ve_kimliksiz_atlanir(tmp_path, monkeypatch):
    for k in ("YOUTUBE_YAYIN", "YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    v = YT()
    r = yt.yukle(tmp_path / "v.mp4", "K", "shorts", kalite_gecti=True, istek=v)
    assert r["durum"] == "atlandi" and "YOUTUBE_YAYIN" in r["neden"] and not v.cagri
    monkeypatch.setenv("YOUTUBE_YAYIN", "1")
    r = yt.yukle(tmp_path / "v.mp4", "K", "shorts", kalite_gecti=True, istek=v)
    assert r["durum"] == "atlandi" and "kimlik" in r["neden"] and not v.cagri


def test_kalite_kapisindan_gecmeyen_yuklenmez(tmp_path, kimlik):
    v = YT()
    (tmp_path / "v.mp4").write_bytes(b"x")
    assert yt.yukle(tmp_path / "v.mp4", "K", "shorts", kalite_gecti=False, istek=v)["durum"] == "hata" and not v.cagri


def test_zamanlanmis_uzun_yukleme_bolumler_kapak_ilk_yorum(tmp_path, kimlik):
    (tmp_path / "v.mp4").write_bytes(b"video")
    (tmp_path / "k.png").write_bytes(b"png")
    v = YT(put_hata=1)
    simdi = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)
    bol = [{"baslik": "Kanca", "bas": 0.0}, {"baslik": "Taraflar", "bas": 95.2}, {"baslik": "Savaş", "bas": 410.0},
           {"baslik": "Sonuç", "bas": 3725.0}]
    r = yt.yukle(tmp_path / "v.mp4", "Malazgirt Meydan Muharebesi", "uzun", {"cumleler": [{"metin": "a"}]}, bol,
                 tmp_path / "k.png", "2026-12-05T20:00:00+03:00", True, None, istek=v, simdi=simdi, uyku=lambda s: None)
    assert r["durum"] == "yuklendi" and r["video_id"] == "VID123" and r["url"] == "https://youtu.be/VID123"
    assert r["gizlilik"] == "private" and r["publishAt"] == "2026-12-05T17:00:00Z"
    sn = v.meta["snippet"]
    assert sn["categoryId"] == "27" and "00:00 Giriş\n01:35 Taraflar\n06:50 Savaş\n1:02:05 Sonuç" in sn["description"]
    assert v.meta["status"]["publishAt"] == "2026-12-05T17:00:00Z" and v.meta["status"]["containsSyntheticMedia"]
    assert r["kapak"] == "yuklendi" and r["ilk_yorum"] == "gonderildi"
    assert v.yorum["snippet"]["videoId"] == "VID123"
    assert all(c["t"] == "ya29.abc" for c in v.cagri if c["u"] != yt.JETON)
    assert sum(c["u"] == "https://upload/oturum" for c in v.cagri) == 2              # 503 → bir kez yeniden


def test_gecmis_saat_hemen_public_shorts_meta_ve_kapak_uyarisi(tmp_path, kimlik):
    (tmp_path / "v.mp4").write_bytes(b"video")
    (tmp_path / "k.png").write_bytes(b"png")
    v = YT(kapak_hata=True)
    r = yt.yukle(tmp_path / "v.mp4", "Kadeş Muharebesi", "shorts", None, None, tmp_path / "k.png",
                 "2026-11-01T19:00:00+03:00", True, istek=v, simdi=datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert r["durum"] == "yuklendi" and r["gizlilik"] == "public" and "publishAt" not in v.meta["status"]
    assert "#" not in v.meta["snippet"]["title"]   # Faz-92: hashtag yok and r["kapak"] == "hata" and r["uyarilar"]


def test_meta_gemini_dogrulamasi_ve_bolum_kurallari():
    class G:
        def __init__(self, y):
            self.y = y

        def tamamla(self, *a):
            return self.y
    iyi = json.dumps({"baslik": "Malazgirt: Anadolu'nun Kapısı", "aciklama": "Uzun ve doğru bir açıklama metni burada.",
                      "etiketler": ["malazgirt", "tarih"], "ilk_yorum": "Sizce?"})
    assert yt.meta_uret(G(iyi), "M", "uzun", None)["kaynak"] == "gemini"
    assert yt.meta_uret(G(json.dumps({"baslik": "Malazgirt <script>", "aciklama": "Yeterince uzun bir açıklama metni burada."})),
                        "M", "uzun", None)["kaynak"] == "yedek"
    assert yt.meta_uret(G("bozuk"), "M", "shorts", None)["baslik"] == "M"   # Faz-92: hashtag yok
    assert yt.bolumler_metni([{"baslik": "a", "bas": 0}, {"baslik": "b", "bas": 30}]) == ""           # < 3 bölüm
    assert yt.bolumler_metni([{"baslik": "a", "bas": 0}, {"baslik": "b", "bas": 5}, {"baslik": "c", "bas": 40}]) == ""
    # Faz-87a: anlatım hattı bölüm başını "bas_sn" adıyla yazar
    assert yt.bolumler_metni([{"baslik": "a", "bas_sn": 0}, {"baslik": "b", "bas_sn": 65.2},
                              {"baslik": "c", "bas_sn": 190}]) == "00:00 Giriş\n01:05 b\n03:10 c"
    with pytest.raises(yt.YuklemeHatasi, match="saat dilimi"):
        yt.gizlilik("2026-12-05T20:00:00")


def test_http_hatasinda_jeton_sizmaz(monkeypatch):
    import io
    import urllib.error

    def ac(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 401, "x", {}, io.BytesIO(b'{"error": "ya29.GIZLIJETON gecersiz"}'))
    monkeypatch.setattr(yt.urllib.request, "urlopen", ac)
    with pytest.raises(yt.YuklemeHatasi) as e:
        yt._istek("GET", "https://www.googleapis.com/x", "ya29.GIZLIJETON")
    assert "GIZLIJETON" not in str(e.value) and "HTTP 401" in str(e.value)


# ================================================================== 10) yayın işi

def _kurgu_raporu(tmp_path, gecti=True):
    c = tmp_path / "cikti"
    (c / "video").mkdir(parents=True)
    (c / "video" / "k-oto.mp4").write_bytes(b"v")
    (c / "otonom_kurgu_k-oto.json").write_text(json.dumps({"gecti": gecti, "format": "shorts",
                                                             "mp4": {"yol": str(c / "video" / "k-oto.mp4")}}))
    is_ = tmp_path / "is" / "k-oto"
    is_.mkdir(parents=True)
    (is_ / "senaryo.json").write_text(json.dumps({"kanca": "S1", "cumleler": [{"id": "S1", "metin": "Neden?"}]}))
    (is_ / "konu.json").write_text(json.dumps({"baslik": "Kadeş"}))
    return c, tmp_path / "is"


@pytest.mark.parametrize("y,son", [({"durum": "yuklendi", "video_id": "V", "url": "u"}, "yuklendi"),
                                   ({"durum": "atlandi", "neden": "YOUTUBE_YAYIN kapalı"}, "uretilen"),
                                   ({"durum": "hata", "neden": "HTTP 500"}, "hata")])
def test_yayin_isi_durumlari(tmp_path, y, son, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    c, is_ = _kurgu_raporu(tmp_path)
    d = tmp_path / "durum.json"
    alinan = {}

    def yukle(video, konu, mod, sen, bol, kapak_, tarih, gecti, g):
        alinan.update(video=video, konu=konu, gecti=gecti, tarih=tarih)
        return y
    yayin_isi.isle("g1", "k-oto", "success", c, is_, "2026-12-01T19:00:00+03:00", d, yukle)
    k = kq.durum_oku(d)["g1"]
    assert k["durum"] == son and k["kanca"] == "Neden?" and alinan["konu"] == "Kadeş" and alinan["gecti"]
    assert json.loads((c / "youtube_yukleme.json").read_text())["durum"] == y["durum"]


def test_yayin_isi_kurgu_basarisizsa_hata(tmp_path):
    c, is_ = _kurgu_raporu(tmp_path, gecti=False)
    d = tmp_path / "durum.json"
    assert yayin_isi.isle("g1", "k-oto", "success", c, is_, None, d, lambda *a: pytest.fail("yüklenmemeli"))["durum"] == "hata"
    assert yayin_isi.isle("g2", "k-oto", "failure", c, is_, None, d, lambda *a: pytest.fail("x"))["durum"] == "hata"
    assert kq.durum_oku(d)["g2"]["deneme"] == 1


# ================================================================== 11) uzundan Shorts kesiti

def _uzun_plan(n=12, s=4.0):
    cz = [{"cumle": f"S{i}", "ses_bas_sn": i * s + 0.2, "ses_sure_sn": s - 0.6, "goruntu_bas_sn": i * s,
           "goruntu_son_sn": (i + 1) * s} for i in range(n)]
    plan = {"format": "uzun", "konu": "m-oto-uzun", "ses": {"cizelge": cz, "toplam_sn": n * s}}
    bol = ["B1"] * (n // 3) + ["B2"] * (n // 3) + ["B3"] * (n - 2 * (n // 3))
    sen = {"bolumler": [{"id": "B1", "baslik": "Bağlam", "roller": ["baglam"]},
                        {"id": "B2", "baslik": "Savaş", "roller": ["savas"]},
                        {"id": "B3", "baslik": "Sonuç", "roller": ["sonuc"]}],
           "cumleler": [{"id": f"S{i}", "bolum": bol[i], "metin": ("Süvariler hücum etti ve kılıçlar çarpıştı!" if bol[i] == "B2"
                                                                     else f"Olaylar sakin biçimde ilerliyordu {i}")}
                        for i in range(n)]}
    return plan, sen


def test_kesit_pencereleri_gerilimli_bolum_cakismasiz():
    plan, sen = _uzun_plan()
    ps = shorts_kesit.pencereler(plan, sen, 2, en_az=8, en_cok=12)
    assert len(ps) == 2 and ps[0]["son"] <= ps[1]["bas"]
    assert max(ps, key=lambda p: p["puan"])["bolum"] == "B2"
    assert all(8 <= p["son"] - p["bas"] <= 12 for p in ps)
    assert shorts_kesit.pencereler(plan, sen, 3, en_az=100, en_cok=120) == []
    plan2, sen2 = _uzun_plan(16)
    for c in sen2["cumleler"][2:14]:                                                  # tek, uzun ve gerilimli bölüm
        c.update(bolum="B2", metin="Süvariler hücum etti ve kılıçlar çarpıştı!")
    ps = shorts_kesit.pencereler(plan2, sen2, 3, en_az=11, en_cok=12)   # 3 cümlelik adaylar 2 adımla çakışır
    assert len(ps) == 3 and all(a["son"] <= b["bas"] for a, b in zip(ps, ps[1:]))    # en iyiler çakışsa da seçilmez
    assert shorts_kesit.kanca_metni("bir iki üç dört beş altı yedi") == "bir iki üç dört beş altı…"


@ffmpeg_gerekli
def test_kesit_9_16_kanca_kapanis_ve_60_sn_siniri(tmp_path):
    plan, sen = _uzun_plan(6, 2.0)
    is_ = tmp_path / "is"
    is_.mkdir()
    (is_ / "cekim_plani.json").write_text(json.dumps(plan))
    (is_ / "senaryo.json").write_text(json.dumps(sen))
    v = _video(tmp_path / "u.mp4", 12.0, 160, 90, ses=True)
    r = shorts_kesit.uret(is_, v, tmp_path / "c", adet=2, W=90, H=160, en_az=3.5, en_cok=4.5)
    assert r["durum"] == "tamam" and len(r["kesitler"]) == 2
    k = r["kesitler"][0]
    p = ai_klip._probe(Path(k["dosya"]))
    assert (p["W"], p["H"]) == (90, 160) and abs(p["sure"] - (k["son"] - k["bas"] + shorts_kesit.KAPANIS_SN)) < 0.2
    with pytest.raises(ValueError, match="60 sn"):
        shorts_kesit.kes(v, {"bas": 0, "son": 58.0, "cumleler": ["S0"], "bolum": "B1", "puan": 1}, plan, sen, tmp_path / "x.mp4")
    (is_ / "cekim_plani.json").write_text(json.dumps(dict(plan, format="shorts")))
    assert shorts_kesit.uret(is_, v, tmp_path / "c")["durum"] == "atlandi"


# ================================================================== 12) çok dilli dublaj

def test_dil_listesi(monkeypatch):
    monkeypatch.setenv("DILLER", "tr, en,es,en")
    assert cok_dilli.istenen_diller() == ["en", "es"]
    monkeypatch.setenv("DILLER", "tr")
    assert cok_dilli.istenen_diller() == []
    monkeypatch.setenv("DILLER", "tr,fr")
    with pytest.raises(cok_dilli.DublajHatasi, match="fr"):
        cok_dilli.istenen_diller()


def test_ceviri_eksik_cumle_reddedilir():
    class G:
        def __init__(self, y):
            self.y = y

        def tamamla(self, istem, adim, b):
            assert adim == "ceviri_en" and '"S1"' in istem
            return self.y
    sen = {"cumleler": [{"id": "S1", "metin": "bir"}, {"id": "S2", "metin": "iki"}]}
    assert cok_dilli.cevir(G('{"cumleler": [{"id": "S1", "metin": "one"}, {"id": "S2", "metin": "two"}]}'), sen, "en") == \
        {"S1": "one", "S2": "two"}
    with pytest.raises(cok_dilli.DublajHatasi, match="S2"):
        cok_dilli.cevir(G('{"cumleler": [{"id": "S1", "metin": "one"}]}'), sen, "en")


@ffmpeg_gerekli
def test_zamanlama_yuvaya_sigdirir_cok_uzunsa_hata(tmp_path):
    sr = cok_dilli.SR
    cz = [{"cumle": "S1", "ses_bas_sn": 0.2}, {"cumle": "S2", "ses_bas_sn": 2.2}]
    iz, z = cok_dilli.zamanla(cz, {"S1": np.ones(int(2.1 * sr), np.float32) * 0.1, "S2": np.ones(sr, np.float32) * 0.1},
                              4.0, tmp_path)
    assert z[0]["hiz"] > 1.0 and z[0]["ses_sure_sn"] <= 1.9 and z[1]["hiz"] == 1.0 and len(iz) == 4 * sr
    with pytest.raises(cok_dilli.DublajHatasi, match="yuva"):
        cok_dilli.zamanla(cz, {"S1": np.ones(int(3.5 * sr), np.float32), "S2": np.ones(sr, np.float32)}, 4.0, tmp_path)


@ffmpeg_gerekli
def test_shorts_dublaj_uctan_uca(tmp_path, monkeypatch):
    kd, is_ = tmp_path / "kurgu", tmp_path / "is"
    kd.mkdir()
    is_.mkdir()
    _video(kd / "goruntu.mp4", 4.0, 108, 192)
    sf.write(kd / "alt_katman.flac", np.zeros(4 * 48000, np.float32) + 0.01, 48000)
    plan = {"konu": "k-oto", "format": "shorts", "cozunurluk": [108, 192],
            "cekimler": [{"id": "C1", "sure_sn": 2.0, "metin_katmani": "1274"}, {"id": "C2", "sure_sn": 2.0}],
            "ses": {"toplam_sn": 4.0, "cizelge": [{"cumle": "S1", "ses_bas_sn": 0.2, "ses_sure_sn": 1.5},
                                                  {"cumle": "S2", "ses_bas_sn": 2.2, "ses_sure_sn": 1.5}]}}
    sen = {"kanca": "S1", "cumleler": [{"id": "S1", "metin": "Neden?"}, {"id": "S2", "metin": "Çünkü."}]}
    (is_ / "cekim_plani.json").write_text(json.dumps(plan))
    (is_ / "senaryo.json").write_text(json.dumps(sen))

    class G:
        def tamamla(self, istem, adim, b):
            return '{"cumleler": [{"id": "S1", "metin": "Why?"}, {"id": "S2", "metin": "Because."}]}'

    def ses(metin, dil, d):
        out = {}
        for cid in metin:
            p = d / f"{cid}.wav"
            sf.write(p, np.sin(np.linspace(0, 300, 48000)).astype(np.float32) * 0.3, 48000)
            out[cid] = str(p)
        return out
    assert cok_dilli.uret(is_, kd, tmp_path / "c", ["en"])["en"]["neden"].count("hazırlanmamış") == 1
    h = cok_dilli.hazirla(is_, ["en"], G(), ses)
    assert h == {"en": {"durum": "hazir", "cumle": 2}} and (is_ / "dublaj_en" / "S1.wav").exists()
    r = cok_dilli.uret(is_, kd, tmp_path / "c", ["en"])
    assert r["en"]["durum"] == "tamam", r
    assert Path(r["en"]["mp4"]).exists() and abs(_sure(Path(r["en"]["mp4"])) - 4.0) < 0.2
    assert json.loads((tmp_path / "c" / "k-oto_en_senaryo.json").read_text())["cumleler"][0]["metin"] == "Why?"
    ass = (kd / "dublaj_en" / "altyazi.ass").read_text(encoding="utf-8")
    assert "Why?" in ass and "Neden" not in ass and "1274" not in ass                  # çeviri altyazısı, TR ekran yazısı yok
    (kd / "alt_katman.flac").unlink()
    cok_dilli.hazirla(is_, ["es"], G(), ses)
    r = cok_dilli.uret(is_, kd, tmp_path / "c", ["es"])
    assert r["es"]["durum"] == "hata" and "alt_katman" in r["es"]["neden"]

    class Kota:
        def tamamla(self, *a):
            raise RuntimeError("429")
    assert cok_dilli.hazirla(is_, ["ar"], Kota(), ses)["ar"]["durum"] == "hata" and not (is_ / "dublaj_ar").exists()


# ================================================================== 13) analitik

def test_analitik_kimliksiz_atlanir_ve_istem_bos(tmp_path, monkeypatch):
    for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN", "KANAL_PERFORMANS_OZETI"):
        monkeypatch.delenv(k, raising=False)
    assert an.ozet_kur([{"video_id": "v"}], istek=lambda *a, **k: pytest.fail("çağrı yok"))["durum"] == "atlandi"
    assert an.istem_kurali() == "" and ou.analitik_kurali() == ""


def test_analitik_ozet_ve_isteme_enjeksiyon(tmp_path, kimlik):
    def istek(y, url, token=None, **k):
        if url == yt.JETON:
            return {"access_token": "t"}
        if "/videos?" in url:
            return {"items": [{"id": "A", "statistics": {"viewCount": "900"}}, {"id": "B", "statistics": {"viewCount": "100"}}]}
        if "youtubeanalytics" in url:
            assert "metrics=views,averageViewPercentage" in url
            return {"rows": [["A", 900, 41.0, 20], ["B", 100, 77.5, 40]]}
        raise AssertionError(url)
    o = an.ozet_kur([{"video_id": "A", "kanca": "Tek gün mü?"}, {"video_id": "B", "kanca": "Neden kaybettiler?"}],
                    istek=istek, bugun=datetime(2026, 12, 7).date())
    assert o["durum"] == "tamam" and o["en_iyi_kancalar"] == ["Neden kaybettiler?", "Tek gün mü?"]
    assert o["ort_izlenme_yuzde"] == 59.2
    p = tmp_path / "o.json"
    p.write_text(json.dumps(o))
    k = an.istem_kurali(p)
    assert "Neden kaybettiler?" in k and "%59.2" in k and "kopyalama" in k
    p.write_text(json.dumps({"durum": "atlandi"}))
    assert an.istem_kurali(p) == ""


# ================================================================== 14) iş akışları ve geriye uyumluluk

def _wf(ad):
    w = yaml.safe_load((KOK / ".github/workflows" / ad).read_text())
    return w, w.get("on", w.get(True))


def test_otonom_yayin_is_akisi():
    w, on = _wf("otonom_yayin.yml")
    assert on["schedule"][0]["cron"] and "workflow_dispatch" in on
    adimlar = w["jobs"]["sec-ve-tetikle"]["steps"]
    metin = json.dumps(adimlar, ensure_ascii=False)
    assert "kuyruk_yoneticisi siradaki" in metin and "gh workflow run belgesel_uret.yml" in metin
    assert "yayin_kimligi" in metin and "in_progress" in metin                        # çalışan üretim varken başlatmaz


def test_belgesel_uret_yukleme_yapmaz_yayin_ayri_is_akisinda():
    w, on = _wf("belgesel_uret.yml")
    i = on["workflow_dispatch"]["inputs"]
    assert i["yayin_kimligi"]["default"] == "" and i["diller"]["default"] == "tr" and i["ai_klip"]["default"] is False   # Faz-80: ücretli Veo varsayılan kapalı
    assert "yayin" not in w["jobs"] and w["permissions"] == {"contents": "read"}
    plan = {s_.get("name") or s_.get("id"): s_ for s_ in w["jobs"]["plan"]["steps"]}
    assert "inputs.yayin_kimligi != ''" in plan["Yayın görevi artifact'ı"]["if"]
    assert "inputs.ai_klip" in plan["Plan"]["env"]["AI_KLIP"] and plan["Plan"]["env"]["KANAL_PERFORMANS_OZETI"]
    y, on = _wf("yayin_yukle.yml")
    assert on["workflow_run"] == {"workflows": ["Belgesel üret"], "types": ["completed"]}
    adim = {s_.get("name"): s_ for s_ in y["jobs"]["yukle"]["steps"] if s_.get("name")}
    assert adim["Yükle ve durumu güncelle"]["env"]["YOUTUBE_YAYIN"] == "${{ vars.YOUTUBE_YAYIN || '1' }}"   # Faz-80: otomatik mod varsayılan açık
    assert "workflow_dispatch" in y["jobs"]["yukle"]["if"]                            # yalnız otonom tetiklemede


def test_yayin_isi_gorev_dosyasi(tmp_path, monkeypatch):
    c, is_ = _kurgu_raporu(tmp_path)
    (tmp_path / "g.json").write_text(json.dumps({"gorev": "g9", "kimlik": "k-oto", "yayin_tarihi_saati": ""}))
    monkeypatch.chdir(tmp_path)
    for k, v in (("KURGU_SONUCU", "success"), ("CIKTI", str(c)), ("IS", str(is_))):
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("YOUTUBE_YAYIN", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert yayin_isi.main(["--gorev-dosyasi", str(tmp_path / "g.json")]) == 0
    k = kq.durum_oku(tmp_path / "yayin" / "durum.json")["g9"]
    assert k["durum"] == "uretilen" and k["yukleme"].startswith("atlandi")


def test_kurulum_rehberi_ve_secretlar():
    d = (KOK / "docs/YAYIN_KURULUMU.md").read_text()
    for s in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN", "GOOGLE_TTS_API_KEY",
              "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "YOUTUBE_YAYIN"):
        assert s in d


def test_blender3d_kapak_ve_klip_cagrilari_shortsta_yok(tmp_path, monkeypatch):
    monkeypatch.delenv("KAPAK_SHORTS", raising=False)
    assert ou.studyo_kapak(tmp_path, {"baslik": "X"}, "shorts", None, ["g"], None, None)["durum"] == "atlandi"
    monkeypatch.delenv("AI_KLIP", raising=False)
    assert ou.studyo_klipleri(tmp_path, _sen_klip(), "shorts", None)["acik"] is False


# ================================================================== 15) planla entegrasyonu (sinematik, Gemini taklit)

@pytest.mark.skipif(not veri.kitler(), reason="kit yok")
def test_planla_sinematik_alinti_karti_klip_raporu(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("t67b", KOK / "motor/testler/test_faz67_sinematik.py")
    t = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(t)
    from motor.uretim import anlati, sahne_bolucu, sozlesme
    monkeypatch.setattr(sozlesme, "senaryo_denetle", lambda s, a: [])
    monkeypatch.setattr(anlati, "shorts_denetle", lambda s, sr, **_: ([], {}))
    monkeypatch.setattr(ou, "EN_AZ_GORSEL", {"shorts": 3, "uzun": 3})
    monkeypatch.setattr(sahne_bolucu, "zaman_cizelgesi", lambda s, sr: None)
    monkeypatch.setattr(sahne_bolucu, "toplam_sure", lambda c: 40.0)
    monkeypatch.setattr(ou, "GORSEL_KOK", tmp_path / "gorsel")
    monkeypatch.setattr(tg, "dogrulanmis_dosya", lambda gid: (tmp_path / gid, {}))
    monkeypatch.delenv("AI_KLIP", raising=False)
    sahneler = [{"aciklama": f"Sahne {i}", "istem_en": f"scene number {i}", "olcek": "orta", "sahne": "olay"} for i in (1, 2, 3)]
    ids = [f"kades-mo1274-oto-sahne-{i:02d}" for i in (1, 2, 3)]
    sen = {"cumleler": [{"id": f"S{i}", "metin": "m", "kartlar": ["C1"], "amac": "olay",
                         "niyet": {"tur": "gorsel25d", "aciklama": "x", "gorsel25d": {"gorsel_id": g}}}
                        for i, g in enumerate(ids, 1)]
           + [{"id": "S4", "metin": "Ramses ne dedi?", "kartlar": ["C1"], "niyet": {"tur": "harita", "evre": "E1", "metin": "a"},
               "alinti": {"metin": "Ramses Hitit kralı Muvattalli ile savaştı", "kaynak": "Kadeş kitabesi"}}]}

    class G:
        def tamamla(self, istem, adim, b):
            return json.dumps(sahneler if adim == "sahne_plani" else sen)

    def sahte_planla(is_):
        s = json.loads((is_ / "senaryo.json").read_text())
        (is_ / "cekim_plani.json").write_text(json.dumps({"konu": s["konu"], "cekimler": [
            {"id": c["id"], "tur": c["niyet"]["tur"], "sure_sn": 4.0, "cumleler": [c["id"]],
             **({"gorsel25d": c["niyet"]["gorsel25d"]} if c["niyet"]["tur"] == "gorsel25d" else {})} for c in s["cumleler"]]}))
        return {"gecti": True, "hatalar": {}, "toplam_sure_sn": 40.0}
    u, _ = t._uretici()
    r = ou.planla("Kadeş Muharebesi", "shorts", tmp_path / "is", "AIza", 2, havuz_fn=lambda k: copy.deepcopy(t.KADES),
                  saglayici_fn=lambda: G(), topla=lambda s, h: None, planla_fn=sahte_planla, olc=lambda cs: {},
                  gorsel_motoru="sinematik", gorsel_uretici_fn=lambda: u)
    is_ = Path(r["isler"][0]["is"])
    s = json.loads((is_ / "senaryo.json").read_text())
    s4 = s["cumleler"][3]
    assert s4["niyet"]["gorsel25d"]["gorsel_id"] == "kades-mo1274-oto-alinti-s4" and s4["alinti"]["kaynak"] == "Kadeş kitabesi"
    assert s4["niyet"]["gorsel25d"]["hareket"]["son"][2] == 1.0                      # kart: sabit kadraj
    atif = json.loads((is_ / "gorsel_atiflari.json").read_text())
    assert any(a["gorsel_id"].endswith("alinti-s4") and a["lisans"] == "KOD-URETIMI" for a in atif)
    assert json.loads((is_ / "ai_klip.json").read_text())["acik"] is False and r["isler"][0]["ai_klip"]["acik"] is False
    assert r["isler"][0]["kapak"]["durum"] == "atlandi"


def test_uzun_bicimde_hd_ses_shortsta_edge_kalir(monkeypatch):
    import os
    monkeypatch.setenv("MOTOR_TTS", "edge")
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "g")
    monkeypatch.delenv("MOTOR_TTS_UZUN", raising=False)
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    ou._tts_bicim("uzun", "edge")
    assert os.environ["MOTOR_TTS"] == "chirp3hd"
    ou._tts_bicim("shorts", "edge")
    assert os.environ["MOTOR_TTS"] == "edge"
    ou._tts_bicim("shorts", None)
    assert "MOTOR_TTS" not in os.environ
