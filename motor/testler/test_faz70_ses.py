"""Faz-70 — Cinematic Voice Director, akıllı ses miksajı ve otonom dayanıklılık (offline; Edge-TTS taklit).

Kapsam: yönetmenlik kuralları (rol/duygu/hız/perde/vurgu/duraklama), Edge-TTS'e gerçekte aktarılan parametreler
(rate, pitch; SSML yok; segment normalize edilmez), dürüst uygulama raporu, cümle arası gerçek sessizlik + zaman
çizelgesi, FFmpeg concat ile tek parça anlatım izi ve tek seferde loudnorm, sahneye göre SFX düzeyi ve dramatik
sessizlik, yumuşak uyarı toleransı (Shorts + uzun), konuşma dili istemi."""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from motor.studyo import kalite, sfx
from motor.uretim import sahne_bolucu, ses_yonetmeni as sy, seslendirme, sozlesme, veri

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_70", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)
FFMPEG = subprocess.run(["which", "ffmpeg"], capture_output=True).returncode == 0
ffmpeg_gerekli = pytest.mark.skipif(not FFMPEG, reason="ffmpeg yok")


def _sen():
    m = ["Neden kimse kazanmadı?", "Mısır ordusu Orontes kıyısında kamp kurdu.", "Hitit arabaları birden hücum etti.",
         "Ramses'in ordusu dağıldı ve binlerce asker öldü.", "Sonunda iki kral da zafer ilan etti."]
    amac = ["kanca", "baglam", "olay", "donum", "final"]
    return {"format": "shorts", "kanca": "S1", "final": "S5", "ana_fikir": "Kadeş'te kesin bir galip çıkmadı ama iki taraf da zafer ilan etti.",
            "cumleler": [{"id": f"S{i}", "metin": t, "amac": a, "kartlar": ["C1"], "niyet": {"tur": "harita", "evre": "E1", "metin": f"b{i}"}}
                         for i, (t, a) in enumerate(zip(m, amac), 1)]}


# ================================================================== 1) yönetmenlik kuralları

def test_rol_duygu_prozodi_ve_sinirlar():
    o = sy.yonet(_sen())
    ses = [c["ses"] for c in o["cumleler"]]
    assert [x["rol"] for x in ses] == ["hook", "bilgi", "gerilim", "kirilma", "final"]
    assert [x["duygu"] for x in ses] == ["merakli", "ciddi", "gerilimli", "huzunlu", "guclu"]
    assert ses[1]["hiz"] == "+0%" and ses[1]["perde"] == "+0Hz"                       # bilgi: temel ses sabit
    for x in ses:
        assert -6 <= int(x["hiz"][:-1]) <= 4 and -2 <= int(x["perde"][:-2]) <= 1
        assert 120 <= x["duraklama_once_ms"] <= 450 and 120 <= x["duraklama_sonra_ms"] <= 450
        assert 1 <= len(x["vurgu_kelimeler"]) <= 2 and x["duygu"] in sy.DUYGULAR and x["rol"] in sy.ROLLER
    assert ses[1]["vurgu_kelimeler"] == ["Orontes"] and ses[3]["vurgu_kelimeler"] == ["Ramses'in"]
    assert sy.yonet(o) == o and "ses" not in _sen()["cumleler"][0]                    # belirlenimci, kopya
    assert not [h for h in sozlesme.sema_hatalari("senaryo", o) if "ses" in h]       # şema 'ses' alanını kabul eder
    k = copy.deepcopy(o)
    k["cumleler"][0]["ses"]["duraklama_once_ms"] = 900
    assert any("duraklama_once_ms" in h for h in sozlesme.sema_hatalari("senaryo", k))


def test_edge_prozodisi_temel_uzerine_fark():
    temel = {"voice": "tr-TR-AhmetNeural", "rate": "-4%", "pitch": "-6Hz"}
    assert sy.edge_prozodisi(temel, {"rol": "kirilma", "hiz": "-6%", "perde": "-2Hz"}) == {"rate": "-10%", "pitch": "-8Hz"}
    assert sy.edge_prozodisi(temel, {"rol": "hook", "hiz": "+9%", "perde": "+5Hz"}) == {"rate": "+0%", "pitch": "-5Hz"}  # sınır
    assert sy.edge_prozodisi(temel, {"rol": "bilgi", "hiz": "+3%", "perde": "+1Hz"}) == {"rate": "-4%", "pitch": "-6Hz"}
    assert sy.edge_prozodisi(temel, None) == {"rate": "-4%", "pitch": "-6Hz"}
    with pytest.raises(ValueError):
        sy.edge_prozodisi(temel, {"rol": "hook", "hiz": "hızlı", "perde": "+0Hz"})


# ================================================================== 2) Edge-TTS parametre aktarımı

def _mp3_yaz(yol: Path, genlik: float, sure: float = 0.6):
    t = np.linspace(0, sure, int(24000 * sure), endpoint=False)
    sf.write(str(yol), (np.sin(2 * np.pi * 220 * t) * genlik).astype(np.float32), 24000, format="WAV")


@ffmpeg_gerekli
def test_edge_yalniz_rate_pitch_ssml_yok_normalize_yok(tmp_path, monkeypatch):
    monkeypatch.setattr(seslendirme, "ONBELLEK", tmp_path)
    monkeypatch.setattr(seslendirme, "_DUSEN", {})
    cagri = []

    def edge(metin, voice, rate, pitch, mp3):
        cagri.append({"metin": metin, "voice": voice, "rate": rate, "pitch": pitch})
        _mp3_yaz(mp3, 0.25)
    monkeypatch.setattr(seslendirme, "_EDGE", edge)
    o = sy.yonet(_sen())
    r = seslendirme.olc(o["cumleler"], motor="edge")
    assert len(cagri) == 5 and all("<" not in c["metin"] and "prosody" not in c["metin"] for c in cagri)
    assert {c["voice"] for c in cagri} == {"tr-TR-AhmetNeural"}
    by = {c["metin"]: c for c in cagri}
    assert by[o["cumleler"][1]["metin"]]["rate"] == "-4%" and by[o["cumleler"][1]["metin"]]["pitch"] == "-6Hz"   # bilgi = temel
    assert by[o["cumleler"][3]["metin"]]["rate"] == "-10%" and by[o["cumleler"][3]["metin"]]["pitch"] == "-8Hz"   # kırılma
    p = r["S4"]["prozodi"]
    assert p["uygulanan"] == {"rate": "-10%", "pitch": "-8Hz"} and set(p["uygulanan"]) <= set(sy.EDGE_PARAMETRELERI)
    assert p["duygu"].startswith("uygulanmadı") and p["vurgu_kelimeler"].startswith("uygulanmadı")
    x, _ = sf.read(r["S4"]["wav"])
    assert 0.2 < np.abs(x).max() < 0.3                                                # segment normalize edilmedi
    cagri.clear()
    seslendirme.olc(o["cumleler"], motor="edge")
    assert cagri == []                                                                 # önbellek: yeniden üretim yok
    o2 = copy.deepcopy(o)
    o2["cumleler"][3]["ses"]["hiz"] = "-5%"
    seslendirme.olc(o2["cumleler"], motor="edge")
    assert len(cagri) == 1                                                             # prozodi önbellek anahtarında


def test_hd_ve_piper_motorlarinda_prozodi_uygulandi_denmez():
    r = sy.uygulama_raporu("piper", {"rol": "kirilma"}, None)
    assert r["uygulanan"] == {} and "uygulanmadı" in r["hiz_perde"]
    assert sy.uygulama_raporu("edge", None, None) == {}


def test_yonetmensiz_cumle_onbellek_anahtari_degismedi(tmp_path):
    import yaml
    cfg = yaml.safe_load((KOK / "config.yaml").read_text())
    h = seslendirme._hedefler([{"id": "S1", "metin": "merhaba"}], "anlatici", cfg, "edge")
    assert h["S1"][3] is None
    h2 = seslendirme._hedefler([{"id": "S1", "metin": "merhaba", "ses": {"rol": "bilgi", "hiz": "+0%", "perde": "+0Hz"}}],
                               "anlatici", cfg, "edge")
    assert h2["S1"][1] != h["S1"][1] and h2["S1"][3] == {"rate": "-4%", "pitch": "-6Hz"}


# ================================================================== 3) duraklama + zaman çizelgesi

def test_cumle_arasi_gercek_duraklamalar():
    o = sy.yonet(_sen())
    sr = {c["id"]: {"sure_sn": 2.0} for c in o["cumleler"]}
    z = sahne_bolucu.zaman_cizelgesi(o, sr)
    aralik = [round(z[i + 1]["ses_bas_sn"] - (z[i]["ses_bas_sn"] + 2.0), 3) for i in range(len(z) - 1)]
    ob = veri.kural("shorts")["olu_bosluk"]   # Faz-75b: yönetmen nefesi de ölü boşluk tavanına tabi (ağır cümle: 0,9)
    beklenen = [min((o["cumleler"][i]["ses"]["duraklama_sonra_ms"] + o["cumleler"][i + 1]["ses"]["duraklama_once_ms"]) / 1000,
                    ob["dramatik_en_cok_sn"] if sahne_bolucu.agirlik(o, i) == "agir" else ob["en_cok_sn"])
                for i in range(len(z) - 1)]
    assert aralik == pytest.approx(beklenen, abs=1e-3)
    z0 = sahne_bolucu.zaman_cizelgesi(_sen(), sr)                                     # yönetmensiz: eski çizelge
    assert [x["ses_bas_sn"] for x in z0] != [x["ses_bas_sn"] for x in z]
    d = veri.kural("shorts")["duraklama_sn"]
    assert round(z0[1]["ses_bas_sn"] - z0[0]["ses_bas_sn"] - 2.0, 3) == min(d["kanca_sonrasi"], ob["en_cok_sn"])


def test_uzun_bolum_gecisi_varsayilandan_kisa_olmaz():
    cs = [{"id": f"S{i}", "metin": "Bir şey oldu.", "bolum": b} for i, b in enumerate(["B1", "B1", "B2", "B2"], 1)]
    s = sy.yonet({"format": "uzun", "kanca": "S1", "final": "S4", "cumleler": cs,
                  "bolumler": [{"id": "B1", "roller": ["kanca"]}, {"id": "B2", "roller": ["sonuc"]}]})
    aralar = sy.duraklama_aralari(s, [0.9, 1.5, 1.8, 2.0], bolum_sinirlari=True)
    assert aralar[1] == 1.5 and aralar[0] < 0.9                                        # bölüm geçişi korunur


# ================================================================== 4) tek parça anlatım izi

def _seg(yol, genlik, sure, sr=24000):
    t = np.linspace(0, sure, int(sr * sure), endpoint=False)
    sf.write(str(yol), (np.sin(2 * np.pi * 300 * t) * genlik).astype(np.float32), sr)
    return str(yol)


@ffmpeg_gerekli
def test_anlatim_izi_sessizlik_yerlesim_ve_tek_normalizasyon(tmp_path):
    w = {"S1": _seg(tmp_path / "a.wav", 0.2, 1.0), "S2": _seg(tmp_path / "b.wav", 0.6, 1.0)}
    cz = [{"cumle": "S1", "ses_bas_sn": 0.15}, {"cumle": "S2", "ses_bas_sn": 1.55}]
    iz, r = sy.anlatim_izi(cz, w, 3.0, 48000, tmp_path)
    assert len(iz) == 3 * 48000 and r["birlestirme"] == "ffmpeg concat + gerçek sessizlik"
    assert np.abs(iz[: int(0.14 * 48000)]).max() == 0 and np.abs(iz[int(1.16 * 48000): int(1.54 * 48000)]).max() == 0
    assert r["yerlesim"][1]["sessizlik_once_sn"] == pytest.approx(0.4, abs=1e-3)
    on = np.argmax(np.abs(iz[int(1.5 * 48000):]) > 0.01) + int(1.5 * 48000)
    assert abs(on / 48000 - 1.55) < 0.002                                              # çizelgeyle örnek düzeyinde
    oran = np.abs(iz[int(1.6 * 48000): int(2.5 * 48000)]).max() / np.abs(iz[int(0.2 * 48000): int(1.1 * 48000)]).max()
    assert oran == pytest.approx(3.0, rel=0.05)                                       # segmentler ayrı normalize edilmedi
    iz2, r2 = sy.anlatim_izi(cz, w, 3.0, 48000, tmp_path, {"I": -16, "TP": -1.5, "LRA": 11})
    assert "loudnorm" in r2 and len(iz2) == len(iz)
    oran2 = np.abs(iz2[int(1.6 * 48000): int(2.5 * 48000)]).max() / np.abs(iz2[int(0.2 * 48000): int(1.1 * 48000)]).max()
    assert oran2 == pytest.approx(3.0, rel=0.08)                                      # tek, doğrusal normalizasyon
    with pytest.raises(ValueError, match="üstüne biniyor"):
        sy.anlatim_izi([{"cumle": "S1", "ses_bas_sn": 0.0}, {"cumle": "S2", "ses_bas_sn": 0.5}], w, 3.0, 48000, tmp_path)


@ffmpeg_gerekli
def test_kurgu_karisimi_yonetmenli(tmp_path, monkeypatch):
    from motor.uretim import kurgu
    # Faz-75: hermetik — depodaki gerçek SFX kütüphanesinde 'break_hit' varsa Faz-72 kırılma darbesi Voice Director'ın
    # dramatik sessizliğinin yerine geçer (tasarım gereği); bu test yerleşik davranışı boş kütüphaneyle sınar.
    (tmp_path / "kutuphane").mkdir()
    monkeypatch.setenv("VARLIK_KUTUPHANESI", str(tmp_path / "kutuphane"))
    monkeypatch.setenv("VARLIK_INDEKSI", str(tmp_path / "kutuphane" / "varlik_indeksi.json"))
    monkeypatch.setenv("VARLIK_KULLANIMI", str(tmp_path / "kullanim.json"))
    o = sy.yonet(_sen())
    sureler = {c["id"]: {"wav": _seg(tmp_path / f"{c['id']}.wav", 0.3, 1.2), "sure_sn": 1.2} for c in o["cumleler"]}
    z = sahne_bolucu.zaman_cizelgesi(o, sureler)
    plan = {"tohum": 1, "ses": {"cizelge": z, "toplam_sn": sahne_bolucu.toplam_sure(z) + 0.5}, "cekimler": []}
    r = kurgu._ses_karisimi(plan, o, sureler, tmp_path, sinematik=True)
    assert r["anlatim"]["loudnorm"] and r["anlatim"]["segment"] == 5
    assert [x["cumle"] for x in r["dramatik_sessizlik"]] == ["S4"]
    assert not [e for e in r["sfx"] if e["cumle"] == "S4"]                            # kırılmada SFX yok
    assert {e["duzey_db"] for e in r["sfx"] if e["cumle"] == "S3"} == {-18.0}          # hücum: aksiyon
    assert {e["duzey_db"] for e in r["sfx"] if e["cumle"] == "S2"} <= {-26.0}           # sakin (harita whoosh)
    x, _ = sf.read(r["wav"])
    assert abs(len(x) / 48000 - plan["ses"]["toplam_sn"]) < 0.01


# ================================================================== 5) sahneye göre SFX ve dramatik sessizlik

def _plan_cz():
    return {"tohum": 2, "ses": {"cizelge": [
        {"cumle": f"S{i}", "goruntu_bas_sn": (i - 1) * 3.0, "goruntu_son_sn": i * 3.0, "ses_bas_sn": (i - 1) * 3.0 + 0.2,
         "ses_sure_sn": 2.4} for i in (1, 2, 3)]}}


def test_dinamik_sfx_duzeyleri_ve_fade():
    sr = 48000
    sen = {"cumleler": [
        {"id": "S1", "metin": "Süvariler hücum etti.", "niyet": {"tur": "gorsel25d"}, "ses": {"rol": "gerilim"}},
        {"id": "S2", "metin": "Nehir sakin akıyordu.", "niyet": {"tur": "harita"}, "ses": {"rol": "bilgi"}},
        {"id": "S3", "metin": "Kılıçlar düştü, kral öldü.", "niyet": {"tur": "gorsel25d"}, "ses": {"rol": "kirilma"}}]}
    alt = np.zeros(9 * sr, np.float32)
    r = sfx.ekle(alt, _plan_cz(), sen, sr)
    assert {(e["cumle"], e["duzey_db"], e["sahne"]) for e in r} >= {("S1", -18.0, "aksiyon"), ("S2", -26.0, "sakin")}
    assert not [e for e in r if e["cumle"] == "S3"]
    s1 = alt[: 3 * sr]
    assert float(np.abs(s1).max()) == pytest.approx(10 ** (-18 / 20), rel=0.05)
    bas = int(0.1 * sr)
    assert abs(alt[bas]) < 1e-3                                                        # yumuşak giriş
    e1 = [e for e in r if e["cumle"] == "S1"][-1]
    y = sfx.sentez(e1["tur"], e1["sure_sn"], sr, tohum=2 * 101 + 0 * 7 + 0) * 10 ** (-18 / 20)
    f, b = int(sfx.FADE_SN * sr), int(round(e1["bas_sn"] * sr))
    np.testing.assert_allclose(alt[b:b + f], y[:f] * np.linspace(0, 1, f), atol=1e-5)   # fade-in
    np.testing.assert_allclose(alt[b + len(y) - f:b + len(y)], y[-f:] * np.linspace(1, 0, f), atol=1e-5)   # fade-out
    assert sy.sahne_tipi({"metin": "Sessizce beklediler.", "ses": {"rol": "gerilim"}}) == "aksiyon"
    assert sy.sahne_tipi({"metin": "Sessizce beklediler.", "ses": {"rol": "bilgi"}}) == "sakin"
    s2 = alt[3 * sr: 6 * sr]
    assert float(np.abs(s2).max()) <= 10 ** (-26 / 20) * 1.05
    eski = np.zeros(9 * sr, np.float32)
    r0 = sfx.ekle(eski, _plan_cz(), {"cumleler": [{k: v for k, v in c.items() if k != "ses"} for c in sen["cumleler"]]}, sr)
    assert {e["duzey_db"] for e in r0} == {-24.0}                                      # yönetmensiz: Faz-68 aynen


def test_dramatik_sessizlik_zarfi():
    sr = 1000
    alt = np.ones(9 * sr, np.float32)
    sen = {"cumleler": [{"id": "S1", "metin": "a", "ses": {"rol": "bilgi"}}, {"id": "S2", "metin": "b", "ses": {"rol": "bilgi"}},
                        {"id": "S3", "metin": "c", "ses": {"rol": "kirilma"}}]}
    r = sy.dramatik_sessizlik(alt, _plan_cz(), sen, sr)
    assert [x["cumle"] for x in r] == ["S3"]
    a = int(r[0]["bas_sn"] * sr)
    orta = alt[a + int(0.4 * sr)]
    assert orta == pytest.approx(sy.DRAMATIK["kisma"], abs=1e-6) and alt[a - 5] == 1.0 and alt[:a].min() == 1.0
    assert a < 6.2 * sr - sy.DRAMATIK["once_sn"] * sr + 1                               # konuşmadan önce başlar
    assert 0.12 < alt[a + 100] < 1.0                                                   # rampa


# ================================================================== 6) otonom dayanıklılık

def test_yumusak_hata_siniflari():
    for h in ("kanca seslendirmesi 2.93 sn sürüyor (ölçülen); en çok 2.8 sn", ou.KANCA_KISALT,
              "S3: 'tartismali' karta (C7) dayanıyor ama kesin dille anlatılmış", "kancada merak işareti yok (sayı, soru)",
              "S1: kancada sayı/yıl yığını (1, 2)", "S5: final yalnız özetliyor; vurucu", "açılış kancası 13.00 sn sürüyor (ölçülen); en çok 12.0 sn"):
        assert ou.yumusak_mi(h), h
    for h in ("senaryo: cumleler/2/niyet: Additional properties are not allowed", "S2: gorsel25d.gorsel_id listede yok",
              "Shorts senaryosunun tek bir 'ana_fikir' cümlesi olmalı", "yanıt nesne değil",
              "ölçülen toplam süre 62.0 sn; YouTube Shorts üst sınırı 60 sn aşıldı: kısalt"):
        assert not ou.yumusak_mi(h), h
    assert veri.kural("shorts")["kanca"]["en_cok_sure_sn"] == 2.8 and ou.KANCA_HEDEF_SN == 2.3


def _uret(monkeypatch, hatalar_sirasi, motor="sinematik"):
    from motor.uretim import senaryo_uretici
    monkeypatch.setattr(senaryo_uretici, "istem", lambda k, a, h: "TEMEL")
    monkeypatch.setattr(ou, "kaynak_ihtiyati_kurali", lambda a, b=None: "")
    monkeypatch.setattr(ou, "rol_adlarini_esle", lambda s, k: [])
    monkeypatch.setattr(ou, "gorsel_kurallari", lambda *a, **k: "")
    sira = list(hatalar_sirasi)
    monkeypatch.setattr(ou, "senaryo_denetle", lambda s, *a, **k: sira.pop(0) if sira else ["S2: gorsel25d.gorsel_id listede yok"])
    sayac = {"n": 0}

    class G:
        def tamamla(self, istem, adim, b):
            sayac["n"] += 1
            s = _sen()
            s["cumleler"][1]["metin"] = f"Deneme {sayac['n']} metni burada."
            return json.dumps(s)
    konu = {"kimlik": "k-oto", "format": "shorts", "baslik": "K", "hedef_sure_sn": [20, 60], "harita": {"evreler": []}}
    return lambda: ou.senaryo_uret(G(), konu, {}, [], **({"motor": motor} if motor != "blender3d" else {}))


def test_yalniz_yumusak_uyari_kaldiysa_en_az_hatali_deneme(monkeypatch):
    k = "kanca seslendirmesi 2.93 sn sürüyor (ölçülen); en çok 2.8 sn"
    t = "S3: 'tartismali' karta (C7) dayanıyor ama kesin dille anlatılmış"
    m = "S4: 'belirsiz' karta (C2) dayanıyor ama kesin dille anlatılmış"
    # deneme1: 3 yumuşak (temkin onarımına girmez: 3 cümle değil 2 → onarım dener; onarım da yumuşak), deneme2: 1, deneme3: 2
    f = _uret(monkeypatch, [[t, m, k, ou.KANCA_KISALT], [k, ou.KANCA_KISALT], [k, ou.KANCA_KISALT], [t, m], [t, m]])
    s, gecmis = f()
    tol = gecmis[-1]
    assert tol["tolere"] and tol["uyarilar"] and all(ou.yumusak_mi(x) for x in tol["uyarilar"])
    assert len(tol["uyarilar"]) == min(len(g["hatalar"]) for g in gecmis if "hatalar" in g)
    assert "ses" in s["cumleler"][0] and s["tempo"] == "dinamik"


def test_yapisal_hata_kaldiysa_durur_ve_blender3d_aynen(monkeypatch):
    with pytest.raises(ou.UretimHatasi):
        _uret(monkeypatch, [["S2: gorsel25d.gorsel_id listede yok"]] * 3)()
    with pytest.raises(ou.UretimHatasi):
        _uret(monkeypatch, [["S3: 'tartismali' karta (C7) dayanıyor ama kesin dille anlatılmış",
                             "S2: gorsel25d.gorsel_id listede yok"]] * 6)()
    k = "kanca seslendirmesi 2.93 sn sürüyor (ölçülen); en çok 2.8 sn"
    with pytest.raises(ou.UretimHatasi):
        _uret(monkeypatch, [[k]] * 6, motor="blender3d")()                             # blender3d davranışı değişmedi


def test_tolere_uyarilar_kalite_raporuna(tmp_path):
    is_ = tmp_path / "is"
    is_.mkdir()
    (is_ / "senaryo_uyarilari.json").write_text(json.dumps({"uyarilar": ["kanca seslendirmesi 2.93 sn sürüyor"]}))
    r = kalite.uret(is_, tmp_path / "yok.mp4", tmp_path, tmp_path / "c")
    assert r["senaryo_uyarilari"] == ["kanca seslendirmesi 2.93 sn sürüyor"]
    assert any(x.startswith("senaryo (tolere edildi):") for x in r["uyarilar"])


def test_uzun_tolerans_baglantisi():
    import inspect
    src = inspect.getsource(ou.uzun_senaryo_uret)
    assert "tolerans: bool = False" in src and "yumusak_adaylar.append" in src and '"tolere": True' in src
    p = inspect.getsource(ou.planla)
    assert '**({"tolerans": True} if sinematik else {})' in p and "senaryo_uyarilari.json" in p
    assert "ses_yonetmeni.yonet(sen)" in p


# ================================================================== 7) konuşma dili istemi

def test_konusma_dili_istemleri():
    assert "DİNLENMEK için" in ou.KONUSMA_DILI and "kısa, ritmik, nefes alan" in ou.KONUSMA_DILI
    assert "fragman tonu DEĞİL" in ou.KONUSMA_DILI and "kırılma anına" in ou.KONUSMA_DILI
    assert "14 kelime" not in ou.KONUSMA_DILI                                          # Faz-67c serbestliği korunur
    assert ou.KONUSMA_DILI in ou.taslak_istemi({"baslik": "X"}, {"kartlar": []}, [])
