"""Faz-75 — sinematik atmosfer: format bazlı konfigürasyon, 3D LUT + LUT güvenliği, harita/kart muafiyeti, doğrulanmış
taktik haritası + çarpışma halkası, gerçek zamanlı karaoke / statik anahtar kelime vurgusu, overlay siyah tabanı,
ambiyans + ducking, true peak (−1 dBTP). Tamamen offline (numpy + FFmpeg); ağ/API/ücretli servis yok."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from motor.studyo import altyazi_vurgu as av
from motor.studyo import ambiyans, atmosfer, atmosfer_uretici as au, gorsel_efekt as ge, ses_standardi as ss
from motor.studyo import varlik_katalogu as vk
from motor.uretim import harita, konu_profili as kp, kunye

KOK = Path(__file__).resolve().parents[2]
STUDYO = KOK / "motor" / "studyo"
SR = 48000
ALTIN = "&H66D1FF&"   # #FFD166 → ASS &HBBGGRR&
ffmpeg_gerekli = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg yok")


@pytest.fixture
def kutuphane(tmp_path, monkeypatch):
    from motor import ayar
    k = tmp_path / "kutuphane"
    for d in ("sfx_kutuphanesi", "overlays", "luts"):
        (k / d).mkdir(parents=True)
    for p in ge.FAZ75_PROFILLER:
        shutil.copy2(STUDYO / "luts" / f"{p}.cube", k / "luts")
    for o in ("kivilcim_01.mp4", "isik_sizma_01.mp4"):
        shutil.copy2(STUDYO / "overlays" / o, k / "overlays")
    monkeypatch.setenv("VARLIK_KUTUPHANESI", str(k))
    monkeypatch.setenv("VARLIK_INDEKSI", str(k / "varlik_indeksi.json"))
    monkeypatch.setenv("VARLIK_KULLANIMI", str(tmp_path / "kullanim.json"))
    monkeypatch.setattr(ayar, "ONBELLEK", tmp_path / "onb")
    return k


def _klip(yol: Path, W=360, H=640, sure=1.0, kaynak=None) -> Path:
    src = kaynak or f"testsrc2=size={W}x{H}:rate=30:duration={sure}"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", src, "-c:v", "libx264", "-preset",
                    "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", str(yol)], check=True)
    return yol


def _kare(yol, W=360, H=640, t=0.5) -> np.ndarray:
    return ge._kare(Path(yol), t, W, H).astype(np.int16)


def _senaryo():
    return {"final": "S9", "cumleler": [
        {"id": "S1", "metin": "Ordular sabah ovada bekliyordu.", "niyet": {"tur": "gorsel25d"}},
        {"id": "S2", "metin": "Haritada iki ordu karşı karşıya.", "niyet": {"tur": "harita"}},
        {"id": "S3", "metin": "Süvariler hücum etti, kılıçlar çekildi.", "niyet": {"tur": "gorsel25d"}},
        {"id": "S4", "metin": "Kitabede şöyle yazıyordu.", "alinti": {"metin": "x", "kaynak": "y"},
         "niyet": {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": "t-alinti-s4"}}},
        {"id": "S9", "metin": "O gün tarih değişti.", "niyet": {"tur": "gorsel25d"}}]}


MALAZGIRT = {"baslik": "Malazgirt Meydan Muharebesi", "kimlik": "malazgirt-1071"}


# ================================================================== 1) format bazlı konfigürasyon

def test_format_bazli_konfigurasyon_shorts_ve_uzun_ayri(monkeypatch):
    s, u = atmosfer.ayar("shorts"), atmosfer.ayar({"format": "uzun"})
    assert s and u and s != u
    assert u["overlay"]["yogunluk"] < s["overlay"]["yogunluk"]                       # uzun: düşük overlay yoğunluğu
    assert all(u["lut"]["yogunluk"][p] < s["lut"]["yogunluk"][p] for p in ge.FAZ75_PROFILLER)
    assert u["ambiyans"]["gecis_sn"] > s["ambiyans"]["gecis_sn"]                     # uzun: yumuşak atmosfer geçişi
    assert s["altyazi"]["stil"] == "kutu" and u["altyazi"]["stil"] == "kontur"      # uzun: sade altyazı
    assert len(u["altyazi"]["turler"]) < len(s["altyazi"]["turler"])
    assert s["overlay"]["isik_sizma"]["acik"] and not u["overlay"]["isik_sizma"]["acik"]   # Shorts: hızlı geçiş
    assert s["ses"]["true_peak_dbtp"] == u["ses"]["true_peak_dbtp"] == -1.0           # ortak standart
    assert s["lut"]["sahne_profili"] == u["lut"]["sahne_profili"]                     # ortak bölüm birleşir
    assert atmosfer.format_adi({"format": "shorts"}) == atmosfer.format_adi({}) == "shorts"
    assert atmosfer.ass_rengi("#FFD166") == ALTIN
    monkeypatch.setenv("ATMOSFER", "0")
    assert atmosfer.ayar("shorts") == {} and atmosfer.bolum("uzun", "lut") is None


# ================================================================== 2) 3D LUT dosyaları ve güvenliği

@pytest.mark.parametrize("profil", ge.FAZ75_PROFILLER)
def test_lut_dosyalari_33_kup_standart_ve_belirlenimci(profil, tmp_path):
    yol = STUDYO / "luts" / f"{profil}.cube"
    assert vk.lut_bilgisi(yol) == {"boyut": 33}
    n, a = ge.lut_oku(yol)
    assert n == 33 and a.shape == (33 ** 3, 3) and a.min() >= 0 and a.max() <= 1
    assert yol.read_text() == ge.cube_yaz(profil, tmp_path / "x.cube", 33).read_text()   # kodla yeniden üretilebilir
    rampa = np.linspace(0, 1, 64)[:, None].repeat(3, 1)
    y = ge.lut_uygula(rampa, n, a) @ np.array([0.2126, 0.7152, 0.0722])
    assert np.all(np.diff(y) > 0)                                                    # ton sırası bozulmaz
    assert np.allclose(ge.lut_uygula(np.array([[0.0, 0, 0], [1, 1, 1]]), n, a), [[0, 0, 0], [1, 1, 1]], atol=2e-3)
    r = np.random.default_rng(3).random((4000, 3))
    assert np.abs(ge.lut_uygula(r, n, a) - r).mean() < 0.06                            # kontrollü (hafif) ton
    assert vk._etiket(yol.name, vk.LUT_PROFILLERI) == profil
    assert vk._etiket("mini_dunya_historical_bronze.cube", vk.LUT_PROFILLERI) == "historical_bronze"


@ffmpeg_gerekli
def test_lut_numpy_uygulamasi_ffmpeg_lut3d_ile_ayni():
    img = (np.random.default_rng(2).random((32, 32, 3)) * 255).astype(np.uint8)
    yol = STUDYO / "luts" / "savas_sicak_celik.cube"
    n, a = ge.lut_oku(yol)
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "32x32", "-i", "-",
                        "-vf", f"lut3d=file={yol}:interp=trilinear", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       input=img.tobytes(), capture_output=True, check=True)
    f = np.frombuffer(p.stdout, np.uint8).reshape(32, 32, 3).astype(float)
    assert np.abs(f - ge.lut_uygula(img / 255.0, n, a) * 255).max() <= 1.5


def _sahne(seed=5, karanlik=False):
    g = np.random.default_rng(seed)
    y = np.linspace(0, 1, 120)[:, None, None]
    img = (np.array([60, 90, 140]) * (1 - y) + np.array([150, 120, 80]) * y).repeat(90, 1)
    img += g.normal(0, 12, img.shape)
    if karanlik:
        img[:60] = img[:60] * 0.12 + 4   # geniş gölge bölgesi, içinde ayrıntı
    return np.clip(img, 0, 255).astype(np.uint8)


def test_lut_guvenligi_normal_lutta_guc_korunur():
    n, a = ge.lut_oku(STUDYO / "luts" / "savas_sicak_celik.cube")
    k = atmosfer.ayar("shorts")["lut_guvenligi"]
    g, r = ge.lut_guvenligi([_sahne(), _sahne(6, True)], n, a, 0.45, k)
    assert g == 0.45 and not r["azaltildi"] and r["denemeler"][0]["bulgu"] == []


def _lut(fn, n=17):
    e = np.linspace(0, 1, n)
    b_, g_, r_ = np.meshgrid(e, e, e, indexing="ij")
    return np.clip(fn(np.stack([r_, g_, b_], -1).reshape(-1, 3)), 0, 1)


def test_lut_guvenligi_siyah_ezilmesi_ve_patlamada_guc_duser_ya_da_atlanir():
    k = atmosfer.ayar("shorts")["lut_guvenligi"]
    ezen = _lut(lambda x: np.clip((x - 0.12) * 1.3, 0, 1))                          # gölgeleri sıfıra ezer
    g, r = ge.lut_guvenligi([_sahne(6, True)], 17, ezen, 1.0, k)
    assert g < 1.0 and r["denemeler"][0]["bulgu"] and any("siyah" in b for b in r["denemeler"][0]["bulgu"])
    patlatan = _lut(lambda x: x * 2.2)                                                # açık tonları patlatır
    g2, r2 = ge.lut_guvenligi([_sahne()], 17, patlatan, 1.0, k)
    assert g2 < 1.0 and any("patlama" in b or "kontrast" in b for b in r2["denemeler"][0]["bulgu"])
    asiri = _lut(lambda x: np.where(x < 0.5, 0.0, 1.0))                               # hiçbir güçte güvenli değil
    g3, r3 = ge.lut_guvenligi([_sahne(6, True)], 17, asiri, 1.0, dict(k, en_cok_deneme=1))
    assert g3 == 0.0 and r3.get("atlandi")


@ffmpeg_gerekli
def test_harita_yazi_ve_alinti_kartina_lut_overlay_asla_uygulanmaz(kutuphane, tmp_path):
    k = [str(_klip(tmp_path / f"k{i}.mp4")) for i in range(4)]
    plan = {"konu": "t", "format": "shorts", "cekimler": [
        {"id": "S2", "cumle": "S2", "tur": "harita"}, {"id": "S4", "cumle": "S4", "tur": "gorsel25d"},
        {"id": "K1", "cumle": "S1", "tur": "kart"}, {"id": "S3", "cumle": "S3", "tur": "gorsel25d"}]}
    yeni, rap = ge.uygula(tmp_path, plan, _senaryo(), k, {"overlay": {"acik": True}, "lut": {"acik": True},
                                                          "atmosfer": atmosfer.ayar("shorts")},
                          vk.Secici(vk.guncelle(), "t"))
    assert [r["sahne"] for r in rap[:3]] == ["harita", "kart", "diger"]            # 'kart' çekim türü: 2.5D değil
    assert all(r["durum"] == "dokunulmadi" for r in rap[:3]) and yeni[:3] == k[:3]
    assert rap[3]["sahne"] == "savas" and rap[3]["lut"] == "savas_sicak_celik.cube" and rap[3]["guc"] == 0.45
    assert rap[3]["durum"] == "uygulandi" and rap[3]["lut_guvenligi"]["guc"] == 0.45


@ffmpeg_gerekli
def test_uzun_belgesel_daha_dusuk_yogunluk(kutuphane, tmp_path):
    k = [str(_klip(tmp_path / "k.mp4"))]
    plan = {"konu": "t", "cekimler": [{"id": "S3", "cumle": "S3", "tur": "gorsel25d"}]}
    a = {"overlay": {"acik": True}, "lut": {"acik": True}}
    _, rs = ge.uygula(tmp_path, plan, _senaryo(), k, dict(a, atmosfer=atmosfer.ayar("shorts")), vk.Secici(vk.guncelle(), "a"))
    _, ru = ge.uygula(tmp_path, plan, _senaryo(), k, dict(a, atmosfer=atmosfer.ayar("uzun")), vk.Secici(vk.guncelle(), "b"))
    assert ru[0]["guc"] < rs[0]["guc"] and ru[0]["opaklik"] < rs[0]["opaklik"]


# ================================================================== 3) taktik harita: doğrulanmış taktik + çarpışma halkası

def _taraflar():
    b = [{"tur": "suvari", "ad": "Süvari", "harita": "suvari"}, {"tur": "piyade", "ad": "Piyade", "harita": "piyade"}]
    return [{"anahtar": "selcuklu", "ad": "Selçuklu", "renk": [0.2, 0.5, 0.3], "sozluk": "selcuklu", "birlikler": b},
            {"anahtar": "bizans", "ad": "Bizans", "renk": [0.6, 0.2, 0.5], "sozluk": "bizans", "birlikler": b}]


def _harita(taktik_):
    return kp.harita_kur("Malazgirt", {"metin": "26 Ağustos 1071", "kesinlik": "kesin"}, _taraflar(),
                         {"kesinlik": "kesin", "kazanan": "selcuklu"}, ["K1"], taktik_)


def test_kunyede_olmak_taktigin_dogrulandigi_anlamina_gelmez():
    t = kunye.taktik(kunye.bul("Malazgirt"))
    assert t and t["tur"] == "hilal" and t["kazanan"] == "selcuklu" and t["kaynak"]
    for ad in ("Otlukbeli", "Çaldıran", "Ankara Muharebesi", "Niğbolu", "Mercidabık"):
        k = kunye.bul(ad)
        assert k is not None and kunye.taktik(k) is None                              # künyede var, taktik yok
    k = dict(kunye.bul("Malazgirt"))
    assert kunye.taktik(dict(k, taktik=dict(k["taktik"], dogrulandi=False))) is None
    assert kunye.taktik(dict(k, taktik=dict(k["taktik"], kaynak=""))) is None
    assert kunye.taktik(dict(k, taktik=dict(k["taktik"], kazanan="hacli"))) is None


def test_taktik_verisi_yoksa_hilal_uydurulmaz_varsa_gercek_konumlardan_cizilir():
    yok = _harita(None)
    assert "taktik" not in yok
    assert {o["tur"] for e in yok["evreler"] for o in e["oklar"]} <= {"saldiri", "kacis"}
    var = _harita(kunye.taktik(kunye.bul("Malazgirt")))
    hilal = [o for o in var["evreler"][2]["oklar"] if o["tur"] == "hilal"]
    assert len(hilal) == 2 and all(o["taraf"] == "selcuklu" for o in hilal)
    e2 = {tuple(b["konum"]) for b in var["evreler"][1]["birlikler"] if b["taraf"] == "selcuklu"}
    assert all(tuple(o["yol"][0]) in e2 for o in hilal)                               # yay gerçek birlikten başlar
    assert kp.harita_denetle(var) == [] and var["taktik"]["dogrulandi"] is True
    assert var["evreler"][0]["baslik"] == "Malazgirt · 26 Ağustos 1071"               # Faz-74 temiz başlık korunur


def test_dogrulanmamis_taktik_oku_duz_ilerleme_okuna_iner():
    v = _harita(None)
    ev = dict(v["evreler"][1], oklar=[{"taraf": "selcuklu", "tur": "hilal", "yol": [[2.2, 4.1], [1.0, 6.0], [3.0, 8.0]]},
                                      {"taraf": "bizans", "tur": "kusatma", "yol": [[7.8, 6.8], [9.0, 5.0], [7.0, 3.0]]}])
    c = harita.cizilecek_oklar(v, ev)
    assert [o["tur"] for o in c] == ["saldiri", "saldiri"] and all(o.get("duzlestirildi") for o in c)
    assert c[0]["yol"] == [[2.2, 4.1], [3.0, 8.0]]                                   # yalnız genel yön
    dog = dict(v, taktik={"tur": "hilal", "dogrulandi": True, "kaynak": "k", "kazanan": "selcuklu"})
    c2 = harita.cizilecek_oklar(dog, ev)
    assert c2[0]["tur"] == "hilal" and c2[1]["tur"] == "saldiri"                     # doğrulanan tür dışındaki yay düzleşir


def test_cizim_dogrulanmamis_yayi_hic_cizmez(monkeypatch):
    v = _harita(None)
    v["evreler"][1]["oklar"].append({"taraf": "selcuklu", "tur": "hilal", "yol": [[2.2, 4.1], [1.0, 6.0], [3.0, 8.0]]})
    cizilen = []
    monkeypatch.setattr(harita.Harita, "ok", lambda self, d, o, il: cizilen.append(o))
    h = harita.Harita(v)
    ev, on = harita.evre_bul(v, "E2")
    harita.kare(h, ev, on, 0.8, None, 4.0)
    assert cizilen and all(o.get("tur", "saldiri") != "hilal" for o in cizilen)


def test_carpisma_noktasi_veriden_ve_titresimli_halka():
    v = _harita(None)
    assert harita.carpisma_noktasi(v["evreler"][0]) is None                          # ok yok → çarpışma yok
    assert harita.carpisma_noktasi(v["evreler"][1]) == [5.0, 5.0]                    # okların buluştuğu cephe
    assert harita.carpisma_noktasi(dict(v["evreler"][0], carpisma_km=[3, 4])) == [3.0, 4.0]
    assert harita.pulse_cemberleri(1.0, 1.6, 10, 100) == []
    h = harita.pulse_cemberleri(2.0, 1.6, 10, 100)
    assert h and all(10 <= r <= 100 and 0 <= a <= 220 for r, a in h)
    a1 = harita.pulse_cemberleri(1.7, 1.6, 10, 100)[0]
    a2 = harita.pulse_cemberleri(2.5, 1.6, 10, 100)[0]
    assert a2[0] > a1[0] and a2[1] < a1[1]                                           # büyür ve söner
    H = harita.Harita(v)
    ev, on = harita.evre_bul(v, "E2")
    yok = np.asarray(harita.kare(H, ev, on, 0.7, None).convert("RGB")).astype(int)
    var = np.asarray(harita.kare(H, ev, on, 0.7, None, 4.0).convert("RGB")).astype(int)
    fark = np.abs(var - yok).sum(-1) > 30
    ys, xs = np.nonzero(fark)
    assert fark.any()
    # fark yalnız çarpışma noktasının çevresinde (kamera yaklaşmasından bağımsız: kare merkezine yakın)
    assert xs.max() - xs.min() < 260 and ys.max() - ys.min() < 260


# ================================================================== 4) altyazı: gerçek zaman yoksa sahte karaoke yok

def test_anahtar_kelime_statik_vurgusu_ve_etiket_korunur():
    a = av.anahtarlar(MALAZGIRT)
    m = "{\\fad(80,80)}26 Ağustos 1071'de Malazgirt'te\\NAlp Arslan ordusu bekledi."
    v = av.vurgula(m, a)
    assert v.startswith("{\\fad(80,80)}") and "\\N" in v
    assert re.sub(r"\{[^}]*\}", "", v) == re.sub(r"\{[^}]*\}", "", m)                 # metin ve satır kırılımı aynı
    renkli = re.findall(r"\{\\c" + re.escape(ALTIN) + r"\}([^{]+)\{\\c&HFFFFFF&\}", v)
    assert renkli == ["26", "Ağustos", "1071'de", "Malazgirt'te", "Alp", "Arslan"]   # tam tarih + savaş + komutan
    assert "ordusu" not in "".join(renkli) and ALTIN not in av.vurgula("Ağustos sıcağında", a)
    assert av.vurgula("Ordular sessizce bekledi.", a) == "Ordular sessizce bekledi."
    assert "Sultan" in av.vurgula("Sultan Melikşah geldi.", {}, ("komutan",)) and \
        ALTIN in av.vurgula("Sultan Melikşah geldi.", {}, ("komutan",))              # unvan + ad
    assert ALTIN not in av.vurgula("Malazgirt 1071", av.anahtarlar(MALAZGIRT, ("savas",)), ("savas",)).split("Malazgirt")[1]


def test_gercek_kelime_zamani_denetimi():
    m = "Alp Arslan bekledi"
    k = [{"kelime": "Alp", "bas": 0.0, "son": 0.3}, {"kelime": "Arslan", "bas": 0.3, "son": 0.8},
         {"kelime": "bekledi", "bas": 0.85, "son": 1.4}]
    assert av.gercek_kelime_zamanlari({"kelimeler": k}, m) is None                   # kaynak TTS değil
    assert av.gercek_kelime_zamanlari({"kelimeler": k, "kelime_kaynagi": "tahmin"}, m) is None
    assert av.gercek_kelime_zamanlari({"kelimeler": k[:2], "kelime_kaynagi": "tts"}, m) is None
    ters = [k[1], k[0], k[2]]
    assert av.gercek_kelime_zamanlari({"kelimeler": ters, "kelime_kaynagi": "tts"}, m) is None
    assert av.gercek_kelime_zamanlari({"kelimeler": k, "kelime_kaynagi": "tts"}, m, 1.0) is None   # ses süresini aşar
    assert av.gercek_kelime_zamanlari({"kelimeler": k, "kelime_kaynagi": "tts"}, m, 1.5) == k


def _altyazi_plan():
    sen = {"kanca": "S1", "final": "S2", "cumleler": [
        {"id": "S1", "metin": "Bin yıl önce ordular toplandı."},
        {"id": "S2", "metin": "26 Ağustos 1071'de Malazgirt'te Alp Arslan kazandı."}]}
    plan = {"konu": "malazgirt-1071", "format": "shorts", "cozunurluk": [1080, 1920],
            "cekimler": [{"id": "S1", "cumleler": ["S1"], "sure_sn": 3.0}, {"id": "S2", "cumleler": ["S2"], "sure_sn": 4.0}],
            "ses": {"cizelge": [{"cumle": "S1", "ses_bas_sn": 0.2, "ses_sure_sn": 2.5},
                                {"cumle": "S2", "ses_bas_sn": 3.2, "ses_sure_sn": 3.4}]}}
    return sen, plan


def _diyaloglar(ass: Path) -> list[tuple[str, str, str]]:
    out = []
    for x in ass.read_text(encoding="utf-8").splitlines():
        if x.startswith("Dialogue:") and ",Ana," in x:
            p = x.split(",", 9)
            out.append((p[1], p[2], p[9]))
    return out


def test_kurgu_altyazi_gercek_zaman_yoksa_zamanlar_aynen_yalniz_renk(tmp_path):
    from motor.uretim import kurgu
    sen, plan = _altyazi_plan()
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    duz = _diyaloglar(kurgu._altyazi(plan, sen, tmp_path / "a"))
    vur = _diyaloglar(kurgu._altyazi(plan, sen, tmp_path / "b", atm=atmosfer.ayar("shorts"), sureler={"S2": {"wav": "x"}},
                                     konu=MALAZGIRT))
    assert [(a, b) for a, b, _ in duz] == [(a, b) for a, b, _ in vur]                # zaman çizelgesi hiç değişmedi
    assert any(ALTIN in m for _, _, m in vur) and not any(ALTIN in m for _, _, m in duz)
    r = json.loads((tmp_path / "b" / "altyazi_vurgu.json").read_text())
    assert r["karaoke_cumle"] == [] and r["statik_vurgu_cumle"] == ["S2"]
    j = json.loads((tmp_path / "b" / "altyazi.json").read_text())
    assert not any("{" in x["metin"] for x in j)                                     # json'da ASS etiketi yok


def test_kurgu_altyazi_gercek_tts_zamaniyla_kelime_karaokesi(tmp_path):
    from motor.uretim import kurgu
    sen, plan = _altyazi_plan()
    sozcuk = sen["cumleler"][1]["metin"].split()
    zam = [0.0, 0.35, 0.9, 1.5, 2.2, 2.5, 2.9]
    kel = [{"kelime": w, "bas": t, "son": t + 0.3} for w, t in zip(sozcuk, zam)]
    ass = kurgu._altyazi(plan, sen, tmp_path, atm=atmosfer.ayar("shorts"), konu=MALAZGIRT,
                         sureler={"S2": {"kelimeler": kel, "kelime_kaynagi": "tts"}})
    d = [x for x in _diyaloglar(ass) if "Ağustos" in re.sub(r"\{[^}]*\}", "", x[2]) or "kazandı" in x[2]]
    from kaos.sinema import motor as sinema
    baslar = sorted({a for a, _, _ in d})
    assert baslar == sorted({sinema._ass_zaman(3.2 + t) for t in zam})               # her olay gerçek kelime başında
    assert json.loads((tmp_path / "altyazi_vurgu.json").read_text())["karaoke_cumle"] == ["S2"]


def test_uzun_belgesel_gomulu_altyazi_kontur_ve_vurgu(tmp_path):
    from motor.uretim import uzun_kurgu
    plan = {"konu": "malazgirt-1071", "cozunurluk": [1920, 1080], "cekimler": [], "ses": {"cizelge": [], "toplam_sn": 5}}
    sen = {"cumleler": []}
    ass = uzun_kurgu.ekran_ass(plan, sen, tmp_path / "e.ass", [(0.5, 2.0, "1071'de Malazgirt ovası.")],
                               atm=atmosfer.ayar("uzun"), konu=MALAZGIRT)
    t = ass.read_text(encoding="utf-8")
    stil = next(x for x in t.splitlines() if x.startswith("Style: Alt,")).split(",")
    assert stil[15] == "1" and int(stil[16]) >= 2                                    # kutu yok, ince kontur
    assert ALTIN in t and "0:00:00.50" in t
    t2 = uzun_kurgu.ekran_ass(plan, sen, tmp_path / "e2.ass", [(0.5, 2.0, "1071'de Malazgirt ovası.")]).read_text()
    assert ALTIN not in t2 and next(x for x in t2.splitlines() if x.startswith("Style: Alt,")).split(",")[15] == "3"


# ================================================================== 5) overlay: gerçek siyah taban, tek baskın katman

@pytest.mark.parametrize("ad,sure", [("kivilcim_01.mp4", 6.0), ("isik_sizma_01.mp4", 1.6)])
def test_yeni_overlaylar_1080p_25mb_alti_ve_screen_siyahi_temiz(ad, sure):
    p = STUDYO / "overlays" / ad
    b = vk.overlay_bilgisi(p)
    assert (b["genislik"], b["yukseklik"]) == (1920, 1080) and not b["alfa"] and abs(b["sure_sn"] - sure) < 0.1
    assert p.stat().st_size < 25 * 1024 * 1024
    assert vk._etiket(ad, vk.OVERLAY_KATEGORILERI) == ("kivilcim" if "kivilcim" in ad else "isik")
    for W, H in ((1080, 1920), (1920, 1080)):                                        # Shorts ve uzun kırpımı
        ok, o = ge.screen_uygun(p, atmosfer.ayar("shorts")["overlay_dogrulama"], W, H)
        assert ok and o["medyan"] <= 1.0 and o["koyu_ortalama"] <= 1.0, o


def test_isik_sizmasi_basi_ve_sonu_tam_siyah():
    k = list(au.isik_sizma_kareleri(W=320, H=180, fps=10, sure=1.6))
    assert k[0].max() == 0 and k[-1].max() == 0 and max(x.max() for x in k) > 200


@ffmpeg_gerekli
def test_gri_tabanli_overlay_tabani_temizlenir_duz_gri_perde_reddedilir(kutuphane, tmp_path):
    k = {"en_cok_taban_medyan": 2.0, "en_cok_koyu_ortalama": 3.0}
    gri = kutuphane / "overlays" / "dust_gri.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "color=c=0x303030:s=320x180:d=2,geq=lum='48+150*gt(random(1),0.995)':cb=128:cr=128",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(gri)], check=True)
    ok, o = ge.screen_uygun(gri, k)
    assert not ok and o["medyan"] > 20                                                  # ham hâli gri perde
    ok2, o2 = ge.screen_hazirla(gri, k)
    assert ok2 and o2["siyah_nokta"] > 0.15 and o2["medyan"] <= 2                       # Faz-75b: taban sıfıra çekilir
    duz = kutuphane / "overlays" / "dust_duz.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x606060:s=320x180:d=2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(duz)], check=True)
    k_ = _klip(tmp_path / "k.mp4")
    y, r = ge.uygula_klip(k_, tmp_path, None, None, 0.0, {"kategori": "toz"}, duz, 0.2, 0.0, {}, None, k)
    assert y == k_ and "gri perde" in r["overlay_hatasi"]                              # efektsiz düz perde reddedilir


@ffmpeg_gerekli
def test_sahne_basina_tek_baskin_overlay_ve_gecis_suresi(kutuphane, tmp_path):
    k = [str(_klip(tmp_path / f"k{i}.mp4", sure=2.5, kaynak="color=c=0x404850:size=360x640:rate=30:duration=2.5"))
         for i in range(3)]
    plan = {"konu": "t", "cekimler": [{"id": "S1", "cumle": "S1", "tur": "gorsel25d"},
                                      {"id": "S3", "cumle": "S3", "tur": "gorsel25d"},
                                      {"id": "S1b", "cumle": "S1", "tur": "gorsel25d"}]}
    yeni, rap = ge.uygula(tmp_path, plan, _senaryo(), k, {"overlay": {"acik": True}, "lut": {"acik": False},
                                                          "atmosfer": atmosfer.ayar("shorts")},
                          vk.Secici(vk.guncelle(), "t"))
    assert rap[0]["overlay"] is None                                               # ilk çekim: geçiş yok
    assert rap[1]["sahne"] == "savas" and rap[1]["overlay"] == "kivilcim_01.mp4" and "overlay_turu" not in rap[1]
    assert rap[2]["sahne"] == "anlatim" and rap[2]["overlay"] == "isik_sizma_01.mp4" and rap[2]["overlay_turu"] == "gecis"
    assert all(r["grain_yedek"] == 0 or r["overlay"] is None for r in rap)          # tek baskın katman
    a2 = atmosfer.ayar("shorts")
    a2["overlay"]["isik_sizma"]["sahneler"] = ["anlatim", "savas"]                  # savaşta zaten kıvılcım var
    _, rap2 = ge.uygula(tmp_path, {"konu": "t", "cekimler": plan["cekimler"][:2]}, _senaryo(), k[:2],
                        {"overlay": {"acik": True}, "lut": {"acik": False}, "atmosfer": a2}, vk.Secici(vk.guncelle(), "u"))
    assert rap2[1]["overlay"] == "kivilcim_01.mp4" and "overlay_turu" not in rap2[1]  # ikinci (sızma) katmanı eklenmez
    from motor.studyo import ai_klip
    assert abs(ai_klip._probe(Path(yeni[2]))["sure"] - 2.5) < 0.05                   # geçiş kısa: klip kısalmaz
    a, b = _kare(k[2], t=2.2), _kare(yeni[2], t=2.2)
    assert np.abs(a - b).mean() < 1.5                                               # sızma bitince görüntü özgün
    assert np.abs(_kare(k[2], t=0.8) - _kare(yeni[2], t=0.8)).max() > 20            # sızma sırasında ışık var


# ================================================================== 6) ambiyans + ducking

def _dikis_db(y: np.ndarray, sr: int = SR) -> float:
    """Döngü dikişi (son → baş): 9 kHz üstü geçiren süzgeçte dikişteki tepe / sinyalin RMS'i (dB). Basamak (tık)
    geniş bantlı tepe üretir; kusursuz döngüde dikiş sıradan bir an gibidir."""
    from scipy.signal import butter, sosfiltfilt
    L = int(0.25 * sr)
    z = np.concatenate([y[-L:], y[:L]])
    hp = np.abs(sosfiltfilt(butter(4, 9000, btype="highpass", fs=sr, output="sos"), z))
    return 20 * np.log10(hp[L - 48: L + 48].max() / np.sqrt(np.mean(y ** 2)))


@pytest.mark.parametrize("tur", au.AMBIYANSLAR)
def test_ambiyans_dosyalari_dongu_ve_beyaz_gurultu_degil(tur):
    from scipy.signal import welch
    x, sr = sf.read(STUDYO / "ambiyans" / f"ambiyans_{tur}.wav")
    assert sr == 48000 and x.shape[1] == 2 and 15 <= len(x) / sr <= 30
    m = x.mean(1)
    f, P = welch(m, sr, nperseg=8192)
    assert P[f > 8000].sum() / P.sum() < 0.05                                       # beyaz gürültü değil (düz tayf yok)
    assert P.max() / P.sum() < 0.5                                                  # tek sabit ton değil
    bantlar = [P[(f >= a) & (f < b)].sum() / P.sum() for a, b in ((20, 80), (80, 320), (320, 1280))]
    assert sum(b > 0.01 for b in bantlar) >= 2                                      # çok katmanlı
    rms = np.array([np.sqrt(np.mean(m[i:i + sr // 2] ** 2)) for i in range(0, len(m) - sr // 2, sr // 2)])
    assert rms.std() / rms.mean() > 0.05                                            # yavaş modülasyon (sabit değil)
    assert max(_dikis_db(x[:, 0]), _dikis_db(x[:, 1])) < -30                         # döngü noktasında tık/atlama yok
    assert np.abs(np.diff(x[:, 0] - x[:, 1])).mean() > 1e-4                          # sağ/sol ayrışık (stereo)


@pytest.mark.parametrize("tur", au.AMBIYANSLAR)
def test_ambiyans_sentezi_belirlenimci_ve_kusursuz_dongu(tur, monkeypatch):
    a, b = au.ambiyans_sentez(tur, 4.0), au.ambiyans_sentez(tur, 4.0)
    assert np.array_equal(a, b)
    assert max(_dikis_db(a[:, 0]), _dikis_db(a[:, 1])) < -30
    monkeypatch.setattr(au, "_dongu", lambda x, sr, u, g: x[:int(u * sr)].copy())   # kontrol: çapraz geçişsiz kesim
    c = au.ambiyans_sentez(tur, 4.0)
    assert max(_dikis_db(c[:, 0]), _dikis_db(c[:, 1])) > -25                          # ölçüm tıkı gerçekten yakalar


def _anlatim(n, araliklar):
    t = np.arange(n) / SR
    x = np.zeros(n, np.float32)
    for a, b in araliklar:
        m = (t >= a) & (t < b)
        x[m] = (0.4 * np.sin(2 * np.pi * 220 * t[m]) * (0.6 + 0.4 * np.sin(2 * np.pi * 5 * t[m]))).astype(np.float32)
    return x


def test_ambiyans_sahneye_gore_secilir_ducking_ve_orta_bant(tmp_path):
    from scipy.signal import welch
    sen = _senaryo()
    plan = {"cekimler": [{"id": "S1", "cumle": "S1", "tur": "gorsel25d", "sure_sn": 4.0},
                         {"id": "S3", "cumle": "S3", "tur": "gorsel25d", "sure_sn": 4.0}]}
    n = 8 * SR
    an = _anlatim(n, [(0.5, 3.0), (4.5, 7.0)])
    ayar = atmosfer.ayar("shorts")["ambiyans"]
    y, r = ambiyans.katman(plan, sen, an, SR, ayar)
    assert r["durum"] == "eklendi" and [c["dosya"] for c in r["cekimler"]] == \
        ["ambiyans_ruzgar_bozkir.wav", "ambiyans_savas_ugultu.wav"]
    assert r["sessizlikte_rms_db"] - r["anlatimda_rms_db"] >= ayar["ducking_db"] - 1.5   # anlatımda kısılır
    sus = y[int(3.6 * SR): int(4.3 * SR)]
    kon = y[int(5.0 * SR): int(6.5 * SR)]
    def bant(z, a, b):
        f, P = welch(z, SR, nperseg=4096)
        return P[(f >= a) & (f < b)].sum()
    # anlatım varken konuşma bandı (300–3400 Hz) alçak banttan daha fazla bastırılır
    assert bant(kon, 300, 3400) / bant(sus, 300, 3400) < bant(kon, 40, 200) / bant(sus, 40, 200)
    y2, r2 = ambiyans.katman(plan, sen, an, SR, dict(ayar, duzey_db=ayar["duzey_db"] - 6))
    assert np.sqrt(np.mean(y2 ** 2)) < np.sqrt(np.mean(y ** 2)) * 0.6               # sabit dB'ye kilitli değil, ayarlı
    yok, r3 = ambiyans.katman(plan, sen, an, SR, ayar, klasor=tmp_path)
    assert yok is None and r3["durum"] == "yok"                                     # dosya yoksa katman yok (güvenli)


# ================================================================== 7) true peak (−1 dBTP)

def test_true_peak_ornekler_arasi_tepeyi_olcer():
    t = np.arange(SR) / SR
    x = 0.95 * np.sin(2 * np.pi * 12000 * t + np.pi / 4)
    assert 20 * np.log10(np.abs(x).max()) < -2.5 and ss.true_peak(x) > -0.8          # örnek tepesi ≠ gerçek tepe


def test_tp_sinirlayici_tavan_ve_gain_reduction_siniri():
    g = np.random.default_rng(1)
    y = (g.standard_normal(SR * 3) * 0.12).astype(np.float32)
    y[SR: SR + 400] *= 5
    z, r = ss.tp_sinirla(y, SR, -1.5, 3.0)
    assert ss.true_peak(z) <= -1.5 + 1e-6 and r["en_cok_gr_db"] <= 3.0 + 1e-6
    sakin = np.abs(np.arange(len(y)) - SR - 200) > 0.2 * SR
    assert np.allclose(z[sakin], y[sakin] * 10 ** (r["statik_kazanc_db"] / 20), rtol=2e-3, atol=1e-5)   # tepe dışı aynen
    z2, r2 = ss.tp_sinirla(y * 6, SR, -1.5, 3.0)                                     # çok sıcak: limiter ezmez
    assert r2["en_cok_gr_db"] <= 3.0 + 1e-6 and r2["statik_kazanc_db"] < -3 and ss.true_peak(z2) <= -1.5 + 1e-6
    z3, r3 = ss.tp_sinirla(y * 0.3, SR, -1.5, 3.0)
    assert np.array_equal(z3, (y * 0.3).astype(np.float32)) and r3["statik_kazanc_db"] == 0.0


@ffmpeg_gerekli
def test_final_mp4_aac_sonrasi_tavan_dogrulanir_goruntu_kopyalanir(tmp_path):
    w = tmp_path / "s.wav"
    t = np.arange(3 * SR) / SR
    sf.write(w, np.stack([0.99 * np.sin(2 * np.pi * 997 * t)] * 2, -1).astype(np.float32), SR)
    v = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x90:d=3:r=10", "-i", str(w),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", str(v)], check=True)
    def vmd5(p):
        return subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(p), "-map", "0:v", "-c", "copy", "-f", "md5", "-"],
                              capture_output=True, text=True).stdout
    once = vmd5(v)
    r = ss.nihai_dogrula(v, -1.0)
    assert r["once"]["tp_dbtp"] > -1.0 and r["gecti"] and r["sonra"]["tp_dbtp"] <= -1.0
    assert vmd5(v) == once                                                           # görüntü yeniden kodlanmadı


@ffmpeg_gerekli
def test_shorts_karisimi_sinematikte_ambiyans_ve_tp_blender3dde_degismez(tmp_path, monkeypatch):
    from motor.uretim import kurgu
    monkeypatch.setenv("VARLIK_MOTORU", "0")
    t = np.arange(int(1.5 * SR)) / SR
    sureler = {}
    for c in ("S1", "S3"):
        sf.write(tmp_path / f"{c}.wav", (0.9 * np.sin(2 * np.pi * 180 * t)).astype(np.float32), SR)
        sureler[c] = {"wav": str(tmp_path / f"{c}.wav"), "sure_sn": 1.5}
    sen = {"cumleler": [dict(c, amac="olay") for c in _senaryo()["cumleler"] if c["id"] in ("S1", "S3")]}
    plan = {"tohum": 1, "cekimler": [{"id": "S1", "cumleler": ["S1"], "cumle": "S1", "tur": "gorsel25d", "sure_sn": 2.0,
                                      "karakterler": []},
                                     {"id": "S3", "cumleler": ["S3"], "cumle": "S3", "tur": "gorsel25d", "sure_sn": 2.0,
                                      "karakterler": []}],
            "ses": {"cizelge": [{"cumle": "S1", "ses_bas_sn": 0.2, "goruntu_bas_sn": 0.0, "goruntu_son_sn": 2.0},
                                {"cumle": "S3", "ses_bas_sn": 2.2, "goruntu_bas_sn": 2.0, "goruntu_son_sn": 4.0}],
                    "toplam_sn": 4.0}}
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    r = kurgu._ses_karisimi(plan, sen, sureler, tmp_path / "a", sinematik=True)
    assert r["ambiyans"]["durum"] == "eklendi" and r["true_peak"]["sonra_dbtp"] <= -1.5 + 1e-6
    x, _ = sf.read(r["wav"])
    assert ss.true_peak(x) <= -1.5 + 0.01 and r["kirpilan_ornek"] == 0
    r3 = kurgu._ses_karisimi(plan, sen, sureler, tmp_path / "b")
    assert "ambiyans" not in r3 and "true_peak" not in r3                            # blender3d yolu aynen
