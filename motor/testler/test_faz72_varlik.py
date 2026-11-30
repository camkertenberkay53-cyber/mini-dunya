"""Faz-72 — Sinematik varlık motoru: SFX/overlay/LUT kataloğu, Cinematic Audio Director, görsel kimlik (offline).

Bütün varlıklar testte sentetik üretilir (numpy + FFmpeg); ağ, API ya da ücretli servis kullanılmaz."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
import pytest
import soundfile as sf
import yaml

from motor.studyo import gorsel_efekt as ge
from motor.studyo import sinematik_ses as ss
from motor.studyo import varlik_katalogu as vk
from motor.studyo import varlik_motoru as vm

KOK = Path(__file__).resolve().parents[2]
SR = 48000


@pytest.fixture
def kutuphane(tmp_path, monkeypatch):
    """Geçici varlık kökü (sfx_kutuphanesi / overlays / luts) + geçici önbellek."""
    from motor import ayar
    k = tmp_path / "kutuphane"
    for d in ("sfx_kutuphanesi", "overlays", "luts"):
        (k / d).mkdir(parents=True)
    monkeypatch.setenv("VARLIK_KUTUPHANESI", str(k))
    monkeypatch.setenv("VARLIK_INDEKSI", str(k / "varlik_indeksi.json"))
    monkeypatch.setattr(ayar, "ONBELLEK", tmp_path / "onb")
    ss._ONB.clear()
    return k


def _ses(yol: Path, sure: float, sr: int = 44100, kanal: int = 1, tur: str = "darbe", genlik: float = 0.8) -> Path:
    n = int(sure * sr)
    t = np.arange(n) / sr
    if tur == "darbe":     # hızlı atak, üstel sönüm; tepe ~10 ms'de
        y = np.sin(2 * np.pi * 90 * t) * np.exp(-t / 0.05) * np.minimum(t / 0.01, 1)
    else:                  # sürekli ton (ambiyans/drone)
        y = 0.5 * np.sin(2 * np.pi * 110 * t) + 0.3 * np.sin(2 * np.pi * 167 * t)
    y = (y / np.abs(y).max() * genlik).astype(np.float32)
    x = np.stack([y] * kanal, -1) if kanal > 1 else y
    if yol.suffix == ".mp3":
        w = yol.with_suffix(".tmp.wav")
        sf.write(w, x, sr)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(w), "-b:a", "128k", str(yol)], check=True)
        w.unlink()
    else:
        sf.write(yol, x, sr)
    return yol


def _klip(yol: Path, W: int = 360, H: int = 640, sure: float = 1.0, kaynak: str | None = None) -> Path:
    src = kaynak or f"testsrc2=size={W}x{H}:rate=30:duration={sure}"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", src, "-c:v", "libx264", "-preset",
                    "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(yol)], check=True)
    return yol


def _kare(yol: Path, W=360, H=640, t=0.5) -> np.ndarray:
    return ge._kare(yol, t, W, H).astype(np.int16)


# ================================================================== 1) katalog: indeks, kategori, süre, güven

def test_sfx_otomatik_indekslenir_alanlar_ve_sure(kutuphane):
    s = kutuphane / "sfx_kutuphanesi"
    _ses(s / "sword_clash_01.wav", 1.5, 44100, 2)
    _ses(s / "Epic_Riser_Build.mp3", 3.0)
    (s / "alt").mkdir()
    _ses(s / "alt" / "calm_ambience.ogg", 6.0, 22050, tur="ton")
    (s / "notlar.txt").write_text("ses değil")
    ind = vk.guncelle()
    kay = {x["ad"]: x for x in ind["sesler"]}
    assert set(kay) == {"sword_clash_01.wav", "Epic_Riser_Build.mp3", "calm_ambience.ogg"}
    w = kay["sword_clash_01.wav"]
    for alan in ("ad", "yol", "sure_sn", "format", "sample_rate", "kanal", "kategori", "guven", "kullanim_sayisi"):
        assert alan in w, alan
    assert (w["sure_sn"], w["format"], w["sample_rate"], w["kanal"], w["kategori"]) == (1.5, "wav", 44100, 2, "battle_clash")
    assert kay["calm_ambience.ogg"]["sure_sn"] == pytest.approx(6.0, abs=0.01) and kay["calm_ambience.ogg"]["sample_rate"] == 22050
    assert kay["Epic_Riser_Build.mp3"]["sure_sn"] == pytest.approx(3.0, abs=0.08) and kay["Epic_Riser_Build.mp3"]["kategori"] == "riser"
    assert json.loads((kutuphane / "varlik_indeksi.json").read_text()) == ind


@pytest.mark.parametrize("ad,sure,beklenen", [
    ("hook_impact_01.wav", 1.0, "hook_impact"), ("cinematic_boom_hook.wav", 1.5, "hook_impact"),
    ("impact_heavy.wav", 1.0, "general_impact"), ("break_hit_deep.wav", 1.2, "break_hit"),
    ("braam_stinger.wav", 2.0, "break_hit"), ("riser_short.wav", 2.0, "riser"),
    ("horse_gallop_army.wav", 10, "march_ambient"), ("heartbeat_pulse.wav", 20, "tension_drone"),
    ("sword_blade_metal.wav", 1.0, "battle_clash"), ("war_drums.wav", 8, "battle_clash"),
    ("calm_atmosphere.wav", 40, "outro_ambient"), ("whoosh_fast.wav", 0.6, "general_whoosh"),
])
def test_dosya_adindan_kategori(ad, sure, beklenen):
    k, g, _ = vk.ses_kategorisi(ad, sure)
    assert k == beklenen and g >= vk.GUVEN_ESIGI


@pytest.mark.parametrize("ad,sure", [("wind.wav", 30), ("random_take_07.wav", 2), ("impact.wav", 40), ("ses.wav", 1)])
def test_dusuk_guven_unclassified_zorla_atanmaz(ad, sure):
    k, g, _ = vk.ses_kategorisi(ad, sure)
    assert k == "unclassified" and g < vk.GUVEN_ESIGI


def test_sure_yardimci_olcut_tek_basina_kategori_vermez():
    assert vk.ses_kategorisi("take_01.wav", 0.5)[0] == "unclassified"            # kısa ama anahtar kelimesiz
    assert vk.ses_kategorisi("take_01.wav", 120)[0] == "unclassified"
    assert vk.ses_kategorisi("impact.wav", 1.0)[0] == "general_impact"           # süre uyumu güveni korur
    assert vk.ses_kategorisi("impact.wav", 1.0)[1] > vk.ses_kategorisi("impact.wav", 40)[1]


def test_yeniden_tarama_yinelenen_kayit_yok_guncelle_sil(kutuphane):
    s = kutuphane / "sfx_kutuphanesi"
    _ses(s / "break_hit_a.wav", 1.0)
    _ses(s / "whoosh_a.wav", 0.5)
    a = vk.guncelle()
    b = vk.guncelle()
    assert a == b and len(b["sesler"]) == 2
    _ses(s / "break_hit_a.wav", 2.0)                                               # içerik değişti → yeniden ölçülür
    (s / "whoosh_a.wav").unlink()
    c = vk.guncelle()
    assert [x["ad"] for x in c["sesler"]] == ["break_hit_a.wav"] and c["sesler"][0]["sure_sn"] == 2.0


def test_bozuk_ses_dosyasi_indekste_gecersiz_secilmez(kutuphane):
    s = kutuphane / "sfx_kutuphanesi"
    (s / "break_hit_bozuk.wav").write_bytes(b"RIFF\x00\x00\x00\x00WAVEbozuk")
    (s / "battle_clash_bos.mp3").write_bytes(b"")
    _ses(s / "break_hit_iyi.wav", 1.0)
    ind = vk.guncelle()
    kay = {x["ad"]: x for x in ind["sesler"]}
    assert kay["break_hit_bozuk.wav"]["gecerli"] is False and "hata" in kay["break_hit_bozuk.wav"]
    assert kay["battle_clash_bos.mp3"]["gecerli"] is False
    sec = vk.Secici(ind, "u1")
    assert sec.ses("break_hit", "k")["ad"] == "break_hit_iyi.wav"
    assert sec.ses("battle_clash", "k") is None


def test_overlay_ve_lut_indeksi_alfa_profil(kutuphane):
    o, lu = kutuphane / "overlays", kutuphane / "luts"
    cv2.imwrite(str(o / "dust_particles.png"), np.zeros((64, 36, 4), np.uint8))
    cv2.imwrite(str(o / "grain_film.png"), np.zeros((64, 36, 3), np.uint8))
    _klip(o / "fog_mist.mp4", 36, 64, 0.5)
    (o / "kirik_overlay.mov").write_bytes(b"bozuk")
    ge.cube_yaz("cold_tension", lu / "night_blue.cube", 5)
    (lu / "bozuk.cube").write_text("LUT_3D_SIZE 3\n0 0 0\n")
    ind = vk.guncelle()
    ov = {x["ad"]: x for x in ind["overlays"]}
    assert ov["dust_particles.png"]["alfa"] is True and ov["dust_particles.png"]["kategori"] == "toz"
    assert ov["grain_film.png"]["alfa"] is False and ov["grain_film.png"]["kategori"] == "grain"
    assert ov["fog_mist.mp4"]["kategori"] == "sis" and ov["fog_mist.mp4"]["hareketli"] is True
    assert ov["kirik_overlay.mov"]["gecerli"] is False
    lt = {x["ad"]: x for x in ind["luts"]}
    assert lt["night_blue.cube"]["profil"] == "cold_tension" and lt["night_blue.cube"]["gecerli"]
    assert lt["bozuk.cube"]["gecerli"] is False


def test_depodaki_klasorler_ve_hazir_lutlar():
    for d in ("sfx_kutuphanesi", "overlays", "luts"):
        assert (KOK / "motor/studyo" / d / ".gitkeep").exists()
    for p in ge.PROFILLER:
        y = KOK / "motor/studyo/luts" / f"mini_dunya_{p}.cube"
        assert vk.lut_bilgisi(y)["boyut"] == 17 and vk._etiket(y.name, vk.LUT_PROFILLERI) == p
    ind = json.loads((KOK / "motor/studyo/varlik_indeksi.json").read_text())
    # Faz-75: depoda üç Faz-75 profili (33³) de var; Faz-72 profilleri aynen korunur
    assert ind["surum"] == vk.SURUM and {x["profil"] for x in ind["luts"]} == set(ge.PROFILLER) | set(ge.FAZ75_PROFILLER)


# ================================================================== 2) seçim: tekrar, belirlenimcilik, kullanım

def test_secim_tekrar_yok_belirlenimci_ve_az_kullanilana_yonelir(kutuphane, tmp_path, monkeypatch):
    monkeypatch.setenv("VARLIK_KULLANIMI", str(tmp_path / "kullanim.json"))
    s = kutuphane / "sfx_kutuphanesi"
    for i in range(3):
        _ses(s / f"battle_clash_{i}.wav", 1.0)
    ind = vk.guncelle()
    tek = vk.Secici(ind, "tek-sahne")                                             # tek seçim, kaydet, yeniden koş
    ilk = tek.ses("battle_clash", "S1")["ad"]
    tek.kaydet()
    for _ in range(3):                                                             # kendi kullanımı sayılmaz → aynı
        assert vk.Secici(vk.guncelle(), "tek-sahne").ses("battle_clash", "S1")["ad"] == ilk
    vk.kullanim_kaydet("tek-sahne", [])
    a = vk.Secici(ind, "otlukbeli-oto")
    secim = [a.ses("battle_clash", f"S{i}")["ad"] for i in range(4)]
    assert len(set(secim[:3])) == 3 and secim[3] != secim[2]                       # önce hiç tekrar yok, sonra ardışık yok
    a.kaydet()
    b = vk.Secici(vk.guncelle(), "otlukbeli-oto")                                  # aynı üretim yeniden: aynı seçim
    assert [b.ses("battle_clash", f"S{i}")["ad"] for i in range(4)] == secim
    vk.kullanim_kaydet("baska-video", ["sfx_kutuphanesi/battle_clash_0.wav", "sfx_kutuphanesi/battle_clash_1.wav"])
    c = vk.Secici(vk.guncelle(), "yeni-video")
    assert c.ses("battle_clash", "S1")["ad"] == "battle_clash_2.wav"               # en az kullanılan önce
    assert vk.guncelle()["sesler"][0]["kullanim_sayisi"] == 2                      # 2 üretim kullandı
    a.kaydet()
    a.kaydet()                                                                     # yeniden koşu sayacı şişirmez
    u = json.loads((tmp_path / "kullanim.json").read_text())["uretimler"]["otlukbeli-oto"]
    assert sorted(u) == sorted(set(u)) and len(u) == 3


# ================================================================== 3) Cinematic Audio Director

def _senaryo():
    from motor.uretim import ses_yonetmeni
    s = {"format": "shorts", "kanca": "S1", "final": "S5", "cumleler": [
        {"id": "S1", "metin": "Neden kimse kazanmadı?", "amac": "kanca", "niyet": {"tur": "gorsel25d"}},
        {"id": "S2", "metin": "Ordular ovaya yerleşti.", "amac": "baglam", "niyet": {"tur": "harita"}},
        {"id": "S3", "metin": "Süvariler birden hücum etti.", "amac": "olay", "niyet": {"tur": "gorsel25d"}},
        {"id": "S4", "metin": "Sultanın ordusu dağıldı ve binlerce asker öldü.", "amac": "donum", "niyet": {"tur": "gorsel25d"}},
        {"id": "S5", "metin": "Sonunda bir çağ kapandı.", "amac": "final", "niyet": {"tur": "gorsel25d"}}]}
    return ses_yonetmeni.yonet(s)


def _plan(sen, sure=3.0):
    cz = [{"cumle": c["id"], "goruntu_bas_sn": i * sure, "goruntu_son_sn": (i + 1) * sure, "ses_bas_sn": i * sure + 0.0,
           "ses_sure_sn": sure - 0.6} for i, c in enumerate(sen["cumleler"])]
    ck = [{"id": c["id"], "cumle": c["id"], "cumleler": [c["id"]], "tur": c["niyet"]["tur"], "sure_sn": sure}
          for c in sen["cumleler"]]
    return {"konu": "test-oto", "format": "shorts", "tohum": 3, "cekimler": ck,
            "ses": {"cizelge": cz, "toplam_sn": sure * len(cz)}}


def _tam_kutuphane(s: Path):
    _ses(s / "hook_impact_a.wav", 1.0)
    _ses(s / "riser_a.wav", 2.0, tur="ton")
    _ses(s / "tension_drone_a.wav", 8.0, tur="ton")
    _ses(s / "battle_clash_a.wav", 2.0)
    _ses(s / "march_ambient_a.wav", 8.0, tur="ton")
    _ses(s / "break_hit_a.wav", 1.0)
    _ses(s / "outro_ambient_a.wav", 8.0, tur="ton")
    _ses(s / "general_whoosh_a.wav", 0.6)


def test_rol_bazli_yerlesim_ve_yerlesik_sesin_atlanmasi(kutuphane):
    _tam_kutuphane(kutuphane / "sfx_kutuphanesi")
    sen, = (_senaryo(),)
    plan = _plan(sen)
    y = ss.Yonetmen(plan, sen, SR, vk.Secici(vk.guncelle(), "t"), vm.ayarlar()["ses"])
    alt = np.zeros(int(15 * SR), np.float32)
    kap = y.uygula(alt, None)
    kat = {(r["cumle"], r["kategori"]) for r in y.rapor}
    assert {("S1", "hook_impact"), ("S1", "riser"), ("S2", "general_whoosh"), ("S3", "battle_clash"),
            ("S3", "march_ambient"), ("S5", "outro_ambient")} <= kat
    assert not any(c == "S4" for c, _ in kat)                                      # kırılma ayrı adımda
    assert kap == {"S1", "S2", "S3", "S5"}
    riser = next(r for r in y.rapor if r["kategori"] == "riser")
    assert riser["bas_sn"] + riser["sure_sn"] == pytest.approx(3.0, abs=0.01)     # sonraki sahneye geçişte biter
    dosyalar = [r["dosya"] for r in y.rapor]
    assert all(a != b for a, b in zip(dosyalar, dosyalar[1:]))


def test_kirilma_ducking_ve_break_hit_senkronu(kutuphane):
    _tam_kutuphane(kutuphane / "sfx_kutuphanesi")
    sen = _senaryo()
    plan = _plan(sen)
    ayar = vm.ayarlar()["ses"]
    y = ss.Yonetmen(plan, sen, SR, vk.Secici(vk.guncelle(), "t"), ayar)
    yatak = np.full(int(15 * SR), 0.2, np.float32)                                # sabit 'müzik' yatağı
    alt = yatak.copy()
    r = y.kirilma(alt)
    t0 = 9.0                                                                       # S4 ses başlangıcı
    assert r["cumle"] == "S4" and r["olay_sn"] == t0
    d = r["duck"]
    assert 0.35 <= d["son_sn"] - d["bas_sn"] <= 0.5 and d["bas_sn"] == t0
    hit = alt - yatak * _zarf_tahmini(alt, yatak)
    duck_bolge = alt[int((t0 + 0.30) * SR): int((t0 + 0.34) * SR)]
    assert np.allclose(duck_bolge, 0.2 * ayar["kirilma_duck_kazanc"], atol=0.01)  # müzik kısıldı (darbe sönmüş)
    assert np.allclose(alt[int((t0 + 0.8) * SR): int((t0 + 1.0) * SR)], 0.2, atol=1e-4)   # müzik geri geldi
    assert np.allclose(alt[: int((t0 - 0.05) * SR)], 0.2)                          # öncesine dokunulmadı
    tepe = int(np.argmax(np.abs(alt[int((t0 - 0.2) * SR): int((t0 + 0.2) * SR)]))) / SR + t0 - 0.2
    assert abs(tepe - t0) <= 0.005                                                 # darbe tepesi olay anında (±5 ms)
    assert hit is not None


def _zarf_tahmini(alt, yatak):
    return np.ones_like(alt)


def test_kirilma_zorunlu_degil_ve_yanlis_yere_uygulanmaz(kutuphane):
    _tam_kutuphane(kutuphane / "sfx_kutuphanesi")
    sen = _senaryo()
    sen["cumleler"][3]["metin"] = "Ordu nehri geçti."
    sen["cumleler"][3]["amac"] = "olay"
    from motor.uretim import ses_yonetmeni
    sen = ses_yonetmeni.yonet({k: v for k, v in sen.items()} | {"cumleler": [{k: v for k, v in c.items() if k != "ses"}
                                                                           for c in sen["cumleler"]]})
    assert all(c["ses"]["rol"] != "kirilma" for c in sen["cumleler"])
    y = ss.Yonetmen(_plan(sen), sen, SR, vk.Secici(vk.guncelle(), "t"), vm.ayarlar()["ses"])
    alt = np.full(int(15 * SR), 0.2, np.float32)
    assert y.kirilma(alt) is None and np.all(alt == 0.2)
    k = dict(sen["cumleler"][0], ses=dict(sen["cumleler"][0]["ses"], rol="kirilma"))
    assert not ss.gercek_kirilma(k, sen)                                           # kanca kırılma sayılmaz
    n = {"id": "S3", "metin": "Ordular ilerledi.", "amac": "olay", "ses": {"rol": "kirilma"}}
    assert not ss.gercek_kirilma(n, sen)                                           # rol var ama dönüm/kayıp yok
    assert ss.gercek_kirilma(dict(n, amac="donum"), sen)


def test_efektler_fade_ile_ve_duzeyinde():
    y = ss._hazirla(np.ones(SR, np.float32), SR, 1.0, -6.0, 0.1)
    assert abs(y[0]) < 1e-6 and abs(y[-1]) < 1e-6                                   # fade-in / fade-out
    assert y[SR // 2] == pytest.approx(10 ** (-6 / 20), rel=1e-3) and np.abs(y).max() <= 10 ** (-6 / 20) + 1e-6
    assert y[int(0.05 * SR)] == pytest.approx(0.5 * 10 ** (-6 / 20), rel=0.02)     # doğrusal 100 ms rampa


def test_anlatim_onceligi_cakisan_sfx_kisilir_anlatima_dokunulmaz():
    t = np.arange(SR) / SR
    anlatim = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    anlatim[: SR // 2] = 0                                                         # ilk yarı sessiz
    kopya = anlatim.copy()
    efekt = np.full(SR, 0.25, np.float32)
    y = ss.anlatim_payi(efekt, 0, anlatim, SR, 12)
    assert np.array_equal(anlatim, kopya)
    konusma = slice(int(0.65 * SR), int(0.95 * SR))
    oran = 20 * np.log10(np.sqrt((anlatim[konusma] ** 2).mean()) / np.sqrt((y[konusma] ** 2).mean()))
    assert oran >= 11.5                                                            # SFX anlatımın ≥12 dB altında
    assert np.allclose(y[: int(0.4 * SR)], 0.25)                                   # sessiz bölümde dokunulmaz


def _sureler(tmp_path, sen):
    out = {}
    for i, c in enumerate(sen["cumleler"]):
        w = tmp_path / f"{c['id']}.wav"
        t = np.arange(int(2.4 * SR)) / SR
        sf.write(w, (0.3 * np.sin(2 * np.pi * (180 + 20 * i) * t)).astype(np.float32), SR)
        out[c["id"]] = {"wav": str(w), "sure_sn": 2.4}
    return out


def _karisim(tmp_path, sen, plan, **k):
    from motor.uretim import kurgu
    d = tmp_path / f"k{len(list(tmp_path.glob('k*')))}"
    d.mkdir()
    return kurgu._ses_karisimi(plan, sen, _sureler(tmp_path, sen), d, sinematik=True, **k)


def test_bos_kutuphanede_yerlesik_ses_aynen(kutuphane, tmp_path, monkeypatch):
    sen = _senaryo()
    plan = _plan(sen)
    a = _karisim(tmp_path, sen, plan)
    monkeypatch.setenv("VARLIK_MOTORU", "0")
    b = _karisim(tmp_path, sen, plan)
    assert a["sfx"] == b["sfx"] and a["sfx"]                                        # yerleşik SFX aynen
    assert a["varlik_sesleri"]["efektler"] == [] and "varlik_sesleri" not in b
    assert a["dramatik_sessizlik"] == b["dramatik_sessizlik"] != []                 # Voice Director davranışı korunur
    xa, _ = sf.read(a["wav"])
    xb, _ = sf.read(b["wav"])
    assert np.array_equal(xa, xb)


def test_tam_kutuphane_karisim_clipping_yok_ve_vd_sessizligi_yerine_hassas_duck(kutuphane, tmp_path, monkeypatch):
    _tam_kutuphane(kutuphane / "sfx_kutuphanesi")
    sen = _senaryo()
    r = _karisim(tmp_path, sen, _plan(sen))
    v = r["varlik_sesleri"]
    assert v["kirilma"]["cumle"] == "S4" and r["dramatik_sessizlik"] == []
    assert {"S1", "S3", "S5"} <= set(v["yerlesik_atlanan"])
    assert not [e for e in r["sfx"] if e["cumle"] in v["yerlesik_atlanan"]]
    assert r["kirpilan_ornek"] == 0 and r["tepe"] <= 0.95
    # aşırı yüksek SFX düzeyi verilse bile clipping yok
    from motor.uretim import veri
    k = veri.kural("kurgu")
    bozuk = dict(k, varlik_motoru=dict(k["varlik_motoru"], ses=dict(k["varlik_motoru"]["ses"],
                                                                      duzey_db={x: 0 for x in ss.VARSAYILAN_DUZEY})))
    asil = veri.kural
    monkeypatch.setattr(veri, "kural", lambda ad: bozuk if ad == "kurgu" else asil(ad))
    r2 = _karisim(tmp_path, sen, _plan(sen))
    x, _ = sf.read(r2["wav"])
    assert r2["kirpilan_ornek"] == 0 and np.abs(x).max() <= 0.951


def test_bozuk_ses_dosyasinda_uretim_cokmez(kutuphane, tmp_path):
    s = kutuphane / "sfx_kutuphanesi"
    _ses(s / "break_hit_a.wav", 1.0)
    _ses(s / "hook_impact_a.wav", 1.0)
    vk.guncelle()
    (s / "break_hit_a.wav").write_bytes(b"RIFF....bozuk sonradan")                 # indeksten sonra bozuldu
    (s / "hook_impact_a.wav").unlink()                                             # indeksten sonra silindi
    sen = _senaryo()
    y = ss.Yonetmen(_plan(sen), sen, SR, vk.Secici(vk.oku(), "t"), vm.ayarlar()["ses"])
    alt = np.zeros(int(15 * SR), np.float32)
    assert y.uygula(alt, None) == set() and y.kirilma(alt) is None
    assert {x["kategori"] for x in y.yedek} == {"hook_impact", "break_hit"}
    r = _karisim(tmp_path, sen, _plan(sen))                                        # kurgu: yeniden taranır, yerleşik sese düşer
    assert r["sfx"] and r["dramatik_sessizlik"] and r["varlik_sesleri"]["efektler"] == []
    assert r["varlik_sesleri"]["kirilma"] is None and r["kirpilan_ornek"] == 0


# ================================================================== 4) görsel: overlay, LUT, harita, kalite

def _alfa_png(yol: Path, W=360, H=640):
    img = np.zeros((H, W, 4), np.uint8)
    img[200:300, 100:200] = (255, 255, 255, 255)                                   # yalnız kare görünür
    cv2.imwrite(str(yol), img)
    return yol


def test_png_alfa_korunur_yalniz_gorunen_bolge_etkilenir(kutuphane, tmp_path):
    k = _klip(tmp_path / "k.mp4", kaynak="color=c=0x404040:size=360x640:rate=30:duration=1")
    ov = {"alfa": True, "kategori": "toz"}
    y, r = ge.uygula_klip(k, tmp_path, None, None, 0.0, ov, _alfa_png(tmp_path / "dust.png"), 0.2, 0.0, {})
    assert r["durum"] == "uygulandi"
    a, b = _kare(k), _kare(y)
    assert np.abs(b - a)[400:, :].mean() < 1.0                                     # alfa 0: görüntü aynen
    ic = (b - a)[220:280, 120:180].mean()
    assert ic == pytest.approx(0.2 * (255 - 64), abs=6)                            # opaklık 0.2


def test_overlay_yogunluk_kontrolu_ve_ust_sinir(kutuphane, tmp_path):
    k = _klip(tmp_path / "k.mp4", kaynak="color=c=0x404040:size=360x640:rate=30:duration=1")
    ov = {"alfa": True, "kategori": "toz"}
    png = _alfa_png(tmp_path / "dust.png")
    farklar = []
    for op in (0.1, 0.2):
        y, _ = ge.uygula_klip(k, tmp_path, None, None, 0.0, ov, png, op, 0.0, {})
        farklar.append((_kare(y) - _kare(k))[220:280, 120:180].mean())
    assert farklar[1] / farklar[0] == pytest.approx(2.0, rel=0.1)
    # sahne motoru: yapılandırma ne derse desin overlay opaklığı ≤ %22; yoğunluk 0 → overlay yok
    cv2.imwrite(str(kutuphane / "overlays" / "dust_a.png"), cv2.imread(str(png), cv2.IMREAD_UNCHANGED))
    sen = _senaryo()
    plan = {"konu": "t", "cekimler": [{"id": "S3", "cumle": "S3", "tur": "gorsel25d"}]}
    for yog, beklenen in ((5.0, 0.22), (0.0, 0.0)):
        _, rap = ge.uygula(tmp_path, plan, sen, [str(k)],
                           {"overlay": {"acik": True, "yogunluk": yog, "opaklik": {"savas": 0.18}}, "lut": {"acik": False}},
                           vk.Secici(vk.guncelle(), f"t{yog}"))
        assert rap[0]["sahne"] == "savas" and rap[0]["opaklik"] == beklenen


def test_overlay_yoksa_ve_bozuksa_guvenli(kutuphane, tmp_path):
    k = _klip(tmp_path / "k.mp4")
    sen = _senaryo()
    plan = {"konu": "t", "cekimler": [{"id": "S1", "cumle": "S1", "tur": "gorsel25d"},
                                      {"id": "S3", "cumle": "S3", "tur": "gorsel25d"}]}
    ayar = {"overlay": {"acik": True, "opaklik": {"savas": 0.18, "komutan": 0.06}}, "lut": {"acik": False}}
    yeni, rap = ge.uygula(tmp_path, plan, sen, [str(k), str(k)], ayar, vk.Secici(vk.guncelle(), "a"))
    assert rap[0]["sahne"] == "komutan" and rap[0]["overlay"] is None and rap[0]["grain_yedek"] > 0   # FFmpeg greni
    assert rap[1]["sahne"] == "savas" and rap[1]["overlay"] is None and rap[1]["durum"] == "efektsiz"
    assert yeni[1] == str(k)
    (kutuphane / "overlays" / "dust_bozuk.png").write_bytes(b"\x89PNG bozuk")
    ind = vk.guncelle()
    assert ind["overlays"][0]["gecerli"] is False
    y2, r2 = ge.uygula_klip(k, tmp_path, None, None, 0.0, {"alfa": True}, kutuphane / "overlays" / "dust_bozuk.png",
                            0.2, 0.0, {})
    assert y2 == k and r2["durum"] == "efektsiz" and "overlay atlandı" in r2["overlay_hatasi"]   # özgün çekim
    y3, r3 = ge.uygula_klip(k, tmp_path, "neutral_cinematic", None, 0.5, {"alfa": True},
                            kutuphane / "overlays" / "dust_bozuk.png", 0.2, 0.0, {})
    assert r3["durum"] == "uygulandi" and "overlay_hatasi" in r3                   # renk kalır, overlay düşer


def test_lut_varsa_uygulanir_profil_matematigiyle_ayni(kutuphane, tmp_path):
    k = _klip(tmp_path / "k.mp4", kaynak="gradients=size=360x640:rate=30:duration=1:c0=0x804020:c1=0x2060a0:seed=1")
    lut = ge.cube_yaz("historical_bronze", kutuphane / "luts" / "bronze.cube", 33)
    y, r = ge.uygula_klip(k, tmp_path, "historical_bronze", lut, 1.0, None, None, 0, 0.0, {})
    assert r["durum"] == "uygulandi"
    a = _kare(k).astype(np.float32) / 255
    bek = ge.profil_rgb(a, "historical_bronze") * 255
    assert np.abs(_kare(y) - bek).mean() < 3.0                                     # LUT gerçekten uygulandı
    assert np.abs(_kare(y) - a * 255).mean() > 2.0
    renkli = _klip(tmp_path / "renkli.mp4", kaynak="color=c=0x3080e0:size=360x640:rate=30:duration=1")
    tam, _ = ge.uygula_klip(renkli, tmp_path, "historical_bronze", lut, 1.0, None, None, 0, 0.0, {})
    y5, _ = ge.uygula_klip(renkli, tmp_path, "historical_bronze", lut, 0.5, None, None, 0, 0.0, {})   # güç LUT'ta
    o = _kare(renkli).astype(np.float32)
    d_tam, d_yarim = np.abs(_kare(tam) - o).mean(), np.abs(_kare(y5) - o).mean()
    assert d_tam > 5 and 0.35 < d_yarim / d_tam < 0.8                               # özgün·0.5 + LUT·0.5 (tam LUT ≈ 1.0)
    assert len(list((Path(__import__("motor.ayar", fromlist=["x"]).ONBELLEK) / "gorsel_efekt").glob("karma_*.cube"))) == 1
    _, rap = ge.uygula(tmp_path, {"konu": "t", "cekimler": [{"id": "S3", "cumle": "S3", "tur": "gorsel25d"}]}, _senaryo(),
                       [str(k)], {"overlay": {"acik": False}, "lut": {"acik": True, "guc": {"historical_bronze": 0.7}}},
                       vk.Secici(vk.guncelle(), "t"))
    assert rap[0]["lut"] == "bronze.cube" and rap[0]["guc"] == 0.7 and rap[0]["durum"] == "uygulandi"


def test_lut_yoksa_ffmpeg_yedegi_ve_hafif(kutuphane, tmp_path):
    k = _klip(tmp_path / "k.mp4")
    sen = _senaryo()
    for cid, profil in (("S3", "historical_bronze"), ("S1", "neutral_cinematic")):
        _, rap = ge.uygula(tmp_path, {"konu": "t", "cekimler": [{"id": cid, "cumle": cid, "tur": "gorsel25d"}]}, sen,
                           [str(k)], {"overlay": {"acik": False}, "lut": {"acik": True, "guc": {profil: 0.6}}},
                           vk.Secici(vk.guncelle(), "t"))
        assert rap[0]["profil"] == profil and rap[0]["lut"] == "ffmpeg_yedek" and rap[0]["durum"] == "uygulandi"
        assert 0 < rap[0]["olcum"]["ortalama_fark"] < 10 and rap[0]["olcum"]["ayrinti_orani"] > 0.8


def test_harita_ve_kart_sahnesine_overlay_lut_grain_uygulanmaz(kutuphane, tmp_path):
    harita = _klip(tmp_path / "harita.mp4")
    kart = _klip(tmp_path / "kart.mp4")
    oz = harita.read_bytes()
    cv2.imwrite(str(kutuphane / "overlays" / "dust.png"), np.full((64, 36, 4), 255, np.uint8))
    sen = _senaryo()
    plan = {"konu": "t", "cekimler": [{"id": "S2", "cumle": "S2", "tur": "harita"},
                                      {"id": "S2b", "cumle": "S2", "tur": "kart"}]}
    ayar = {"overlay": {"acik": True, "yogunluk": 1.0, "opaklik": {"savas": 0.18}},
            "lut": {"acik": True, "guc": {"historical_bronze": 0.7}}}
    yeni, rap = ge.uygula(tmp_path, plan, sen, [str(harita), str(kart)], ayar, vk.Secici(vk.guncelle(), "t"))
    assert yeni == [str(harita), str(kart)] and harita.read_bytes() == oz
    assert [r["sahne"] for r in rap] == ["harita", "diger"] and all(r["durum"] == "dokunulmadi" for r in rap)
    assert all("profil" not in r and "overlay" not in r for r in rap)


def test_sahne_turleri_ve_final_sadelesir(kutuphane, tmp_path):
    sen = _senaryo()
    t = {c["id"]: ge.sahne_turu({"id": c["id"], "cumle": c["id"], "tur": "gorsel25d"}, sen) for c in sen["cumleler"]}
    assert t == {"S1": "komutan", "S2": "anlatim", "S3": "savas", "S4": "savas", "S5": "final"}
    k = _klip(tmp_path / "k.mp4")
    cv2.imwrite(str(kutuphane / "overlays" / "dust.png"), np.zeros((64, 36, 4), np.uint8))
    sen2 = json.loads(json.dumps(sen))
    sen2["cumleler"][4]["metin"] = "Savaş bitti, binlerce asker öldü."                 # savaş sonrası final: bronz
    _, rap2 = ge.uygula(tmp_path, {"konu": "t", "cekimler": [{"id": "S5", "cumle": "S5", "tur": "gorsel25d"}]}, sen2,
                        [str(k)], {"overlay": {"acik": True, "opaklik": {"savas": 0.18}}, "lut": {"acik": True,
                                   "guc": {"historical_bronze": 0.7}}}, vk.Secici(vk.guncelle(), "t2"))
    assert rap2[0]["profil"] == "historical_bronze" and rap2[0]["guc"] == pytest.approx(0.35)
    assert rap2[0]["overlay"] is None                                              # finalde overlay yok (sadeleşme)
    _, rap = ge.uygula(tmp_path, {"konu": "t", "cekimler": [{"id": "S5", "cumle": "S5", "tur": "gorsel25d"}]}, sen,
                       [str(k)], {"overlay": {"acik": True, "final_carpani": 0.5}, "lut": {"acik": True, "final_carpani": 0.5,
                                                                                          "guc": {"historical_bronze": 0.7}}},
                       vk.Secici(vk.guncelle(), "t"))
    assert rap[0]["sahne"] == "final" and rap[0]["overlay"] is None
    assert rap[0]["profil"] == "neutral_cinematic" and rap[0]["guc"] == pytest.approx(0.25)    # 0.5 × final 0.5


def test_kalite_korumasi_asiri_efekti_geri_alir(kutuphane, tmp_path):
    k = _klip(tmp_path / "k.mp4")
    beyaz = tmp_path / "beyaz.png"
    cv2.imwrite(str(beyaz), np.full((640, 360, 4), 255, np.uint8))
    y, r = ge.uygula_klip(k, tmp_path, None, None, 0.0, {"alfa": True}, beyaz, 0.9, 0.0,
                          {"en_cok_ortalama_fark": 22.0, "en_az_ayrinti_orani": 0.8})
    assert y == k and r["durum"] == "yedek_ozgun" and "kalite koruması" in r["neden"]


def test_ayni_overlay_ardisik_sahnelerde_tekrarlanmaz(kutuphane, tmp_path):
    k = _klip(tmp_path / "k.mp4")
    img = np.zeros((640, 360, 4), np.uint8)
    img[10:20, 10:20] = 255
    cv2.imwrite(str(kutuphane / "overlays" / "dust_a.png"), img)                    # tek overlay
    sen = _senaryo()
    for c in sen["cumleler"][1:4]:
        c["ses"]["rol"] = "kirilma"                                                # hepsi 'savas'
    plan = {"konu": "t", "cekimler": [{"id": f"S{i}", "cumle": f"S{i}", "tur": "gorsel25d"} for i in (2, 3, 4)]}
    _, rap = ge.uygula(tmp_path, plan, sen, [str(k)] * 3, {"overlay": {"acik": True, "opaklik": {"savas": 0.18}},
                                                           "lut": {"acik": False}}, vk.Secici(vk.guncelle(), "t"))
    ov = [r["overlay"] for r in rap]
    assert ov == ["dust_a.png", None, "dust_a.png"]                                # aynı overlay arka arkaya değil
    assert [r["sahne"] for r in rap] == ["savas"] * 3


def test_efekt_onbellegi_ozgun_cekime_dokunmaz(kutuphane, tmp_path):
    k = _klip(tmp_path / "k.mp4")
    oz = k.read_bytes()
    y1, r1 = ge.uygula_klip(k, tmp_path, "neutral_cinematic", None, 0.5, None, None, 0, 0.0, {})
    y2, r2 = ge.uygula_klip(k, tmp_path, "neutral_cinematic", None, 0.5, None, None, 0, 0.0, {})
    assert y1 == y2 and r2 == {"durum": "uygulandi", "onbellekten": True} and k.read_bytes() == oz
    from motor import ayar
    assert y1.parent == Path(ayar.ONBELLEK) / "gorsel_efekt"
    p = ge.ai_klip._probe(y1) if hasattr(ge, "ai_klip") else __import__("motor.studyo.ai_klip", fromlist=["x"])._probe(y1)
    from motor.studyo import ai_klip
    q = ai_klip._probe(k)
    assert (p["W"], p["H"], p["fps"], p["pix"], p["tb"]) == (q["W"], q["H"], q["fps"], q["pix"], q["tb"])   # concat -c copy


# ================================================================== 5) kapatılabilirlik, maliyet, kilitler

def test_motor_kapatilabilir_ve_hatada_yerlesik(kutuphane, monkeypatch):
    assert vm.ayarlar()["acik"] is True and vm.bolum("ses") is not None
    monkeypatch.setenv("VARLIK_MOTORU", "0")
    assert vm.bolum("ses") is None and vm.bolum("overlay") is None and vm.secici("x") is None
    monkeypatch.delenv("VARLIK_MOTORU")
    monkeypatch.setattr(vk, "guncelle", lambda *a, **k: (_ for _ in ()).throw(OSError("salt okunur")))
    assert vm.secici("x") is None                                                  # katalog hatası → yerleşik sistem


def test_ag_api_yok_butce_ve_maliyet_degismez(kutuphane, tmp_path, monkeypatch):
    import urllib.request
    from motor.orkestrasyon import butce, maliyet
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("ağ çağrısı"))
    maliyet.baslat()
    _tam_kutuphane(kutuphane / "sfx_kutuphanesi")
    sen = _senaryo()
    _karisim(tmp_path, sen, _plan(sen))
    ge.uygula_klip(_klip(tmp_path / "k.mp4"), tmp_path, "cold_tension", None, 0.6, None, None, 0, 0.0, {})
    assert maliyet.aktif().kayitlar == []                                          # ücretli kayıt yok
    for m in ("varlik_katalogu", "sinematik_ses", "gorsel_efekt", "varlik_motoru"):
        src = (KOK / "motor/studyo" / f"{m}.py").read_text()
        assert not any(x in src for x in ("urllib", "requests", "http://", "https://", "butce.cagri_oncesi"))
    assert butce.VARSAYILAN_LIMIT_TL == 300.0 and butce.limit_tl() == 300.0
    assert yaml.safe_load((KOK / "config.yaml").read_text())["butce"]["haftalik_limit_tl"] == 300.0
    import importlib.util
    sp = importlib.util.spec_from_file_location("ou72", KOK / "otonom_uret.py")
    ou = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(ou)
    assert ou.SINEMATIK_SAHNE["shorts"] == 5                                       # 5 sahneli Shorts korunur


def test_youtube_yayin_kilidi_korunur(tmp_path, monkeypatch):
    from motor.studyo import youtube_yukle as yt
    monkeypatch.delenv("YOUTUBE_YAYIN", raising=False)
    r = yt.yukle(tmp_path / "v.mp4", "K", "shorts", kalite_gecti=True, istek=lambda *a, **k: pytest.fail("yükleme"))
    assert r["durum"] == "atlandi" and "YOUTUBE_YAYIN" in r["neden"]
    w = yaml.safe_load((KOK / ".github/workflows/yayin_yukle.yml").read_text())
    assert "vars.YOUTUBE_YAYIN || '0'" in json.dumps(w)


def test_gorsel_yon_kilidi_korunur():
    from motor.varlik import ai_gorsel as ag
    assert ag.yonelim_uyumsuz(1920, 1080, "9:16") and ag.OKUMA & 0x80                # IMREAD_IGNORE_ORIENTATION
