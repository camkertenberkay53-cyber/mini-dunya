"""Faz-75b — PR #40 düzeltmeleri (offline): bozuk medya kurtarma, EXIF/yön Hard QA, savaşta zorunlu ve çok evreli
taktik harita, 9:16 overlay görünürlüğü + kasıtlı fade'i siyah saymayan QA, ilk 2.5 sn kancası ve ölü boşluk."""
from __future__ import annotations

import io
import json
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np
import pytest
import soundfile as sf

from motor.studyo import atmosfer, gorsel_efekt as ge, varlik_katalogu as vk
from motor.uretim import anlati, harita, konu_profili as kp, kunye, sahne_bolucu, veri
from motor.varlik import ai_gorsel as ag, goruntu_yonu as gy

KOK = Path(__file__).resolve().parents[2]
STUDYO = KOK / "motor" / "studyo"
ffmpeg_gerekli = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg yok")
KURTARILAN_OVERLAY = ("sis_katmani_01", "sis_toz_bulutu_01", "toz_partikul_01", "toz_partikul_02", "toz_partikul_03")
KURTARILAN_SFX = ("drone_axe_on_fire", "drone_foreign_signal", "drone_holy_megalony", "drone_ocean_cave",
                  "impact_braam_distorted_warps", "impact_braam_show_title", "impact_braam_sneaky_cello")


@pytest.fixture
def onb(tmp_path, monkeypatch):
    from motor import ayar
    monkeypatch.setattr(ayar, "ONBELLEK", tmp_path / "onb")
    return tmp_path


# ================================================================== 1) bozuk medya kurtarıldı

def test_depoda_kirik_medya_dosyasi_yok():
    kirik = [p.relative_to(KOK).as_posix() for d in ("overlays", "sfx_kutuphanesi", "ambiyans", "luts")
             for p in (STUDYO / d).rglob("*") if p.is_file() and p.name != ".gitkeep" and p.stat().st_size < 1024]
    assert kirik == []
    for ad in KURTARILAN_SFX:
        b = vk.ses_bilgisi(STUDYO / "sfx_kutuphanesi" / f"{ad}.wav")
        assert b["sure_sn"] > 5 and b["kanal"] == 2 and b["sample_rate"] == 44100
        x, _ = sf.read(STUDYO / "sfx_kutuphanesi" / f"{ad}.wav", frames=44100 * 5)
        assert np.abs(x).max() > 0.05                                                  # gerçek ses (sessiz değil)
    for ad in KURTARILAN_OVERLAY:
        b = vk.overlay_bilgisi(STUDYO / "overlays" / f"{ad}.mp4")
        assert b["genislik"] >= 1280 and b["sure_sn"] > 5 and not b["alfa"]


@ffmpeg_gerekli
@pytest.mark.parametrize("ad", KURTARILAN_OVERLAY)
def test_kurtarilan_overlay_9_16_screen_icin_hazirlanir(ad, onb):
    k = atmosfer.ayar("shorts")["overlay_dogrulama"]
    p = STUDYO / "overlays" / f"{ad}.mp4"
    ham_ok, ham = ge.screen_uygun(p, k, 1080, 1920)
    ok, o = ge.screen_hazirla(p, k, 1080, 1920)
    assert not ham_ok and ham["medyan"] > 2                                            # özgün dosya gri tabanlı
    assert ok and o["medyan"] <= 2 and o["koyu_ortalama"] <= 3 and o["siyah_nokta"] > 0   # taban sıfıra çekildi
    assert o["tepe"] >= 40                                                              # efekt hâlâ görünür


@ffmpeg_gerekli
def test_overlay_9_16_kadraja_sikistirmadan_oturur(tmp_path):
    img = np.zeros((360, 640, 3), np.uint8)
    cv2.circle(img, (320, 180), 60, (255, 255, 255), -1)                               # yatay (16:9) videoda daire
    p = tmp_path / "o.png"
    cv2.imwrite(str(p), img)
    ov = tmp_path / "ov.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-i", str(p), "-t", "1", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", str(ov)], check=True)
    fg = ge.filtre(None, None, 0, {"kategori": "toz"}, 1.0, 360, 640)
    assert "crop=360:640" in fg and "force_original_aspect_ratio=increase" in fg
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=360x640:d=1", "-i", str(ov),
                        "-filter_complex", fg, "-map", "[v]", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       capture_output=True, check=True)
    g = np.frombuffer(r.stdout, np.uint8).reshape(640, 360) > 128
    ys, xs = np.nonzero(g)
    assert g.shape == (640, 360)
    assert abs((xs.max() - xs.min()) / (ys.max() - ys.min()) - 1.0) < 0.06              # daire daire kaldı (sıkışma yok)


# ================================================================== 2) EXIF + yön/en-boy Hard QA

def _exifli_jpeg(dik: np.ndarray, yon: int = 6) -> bytes:
    """dik görüntü (doğru yön) → piksel verisi yan kaydedilmiş + EXIF 'Orientation' etiketi (kamera gibi)."""
    from PIL import Image
    ham = {6: np.rot90(dik, 1), 8: np.rot90(dik, -1), 3: np.rot90(dik, 2)}[yon]           # ekranda dik görünmesi için
    im = Image.fromarray(np.ascontiguousarray(ham[..., ::-1]))
    ex = im.getexif()
    ex[0x0112] = yon
    b = io.BytesIO()
    im.save(b, "JPEG", quality=95, exif=ex.tobytes())
    return b.getvalue()


def _desen(w, h):
    img = np.full((h, w, 3), 90, np.uint8)
    img[: h // 4] = (40, 40, 220)                                                       # üst bant kırmızı (BGR)
    img[:, :: 37] = 200
    return img


@pytest.mark.parametrize("yon", [6, 8, 3])
def test_exif_yonu_dik_konuma_getirilir(yon):
    dik = _desen(1920, 1080)
    b, bilgi = gy.bayt_normalize(_exifli_jpeg(dik, yon))
    img = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    assert bilgi["duzeltildi"] and bilgi["exif_yonu"] == yon and img.shape[:2] == (1080, 1920)
    assert img[: 1080 // 4 - 10, :, 2].mean() > 180 and img[-200:, :, 2].mean() < 150    # üst bant yine üstte
    b2, bilgi2 = gy.bayt_normalize(cv2.imencode(".png", dik)[1].tobytes())
    assert not bilgi2["duzeltildi"]


def test_shorts_yatay_exifli_gorsel_dondurulmez_kirpilir():
    dik = _desen(1920, 1080)                                                            # gerçekte YATAY sahne
    png, o = ag.kalite(_exifli_jpeg(dik, 6), "9:16")
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    assert img.shape[:2] == (1920, 1080) and o["exif"]["exif_yonu"] == 6
    assert o.get("tam_ekran") or o.get("yonelim")                                       # merkezden kırpıldı (döndürme yok)
    assert img[:400, :, 2].mean() > 170                                                 # üst bant üstte: 90° döndürülmedi


def test_g25_kaynak_exif_kopyasi(tmp_path):
    from motor.uretim import render
    p = tmp_path / "g.jpg"
    p.write_bytes(_exifli_jpeg(_desen(1080, 1920), 6))
    y, bilgi = render._g25_kaynak(p, tmp_path / "k")
    img = cv2.imread(str(y), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    assert y != p and img.shape[:2] == (1920, 1080) and bilgi["exif_yonu"] == 6 and bilgi["donusum"]
    assert p.read_bytes()[:2] == b"\xff\xd8"                                            # özgüne dokunulmadı


@ffmpeg_gerekli
def test_video_yon_denetimi_hard_qa(tmp_path):
    def v(ad, s, ek=()):
        y = tmp_path / ad
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *ek, "-f", "lavfi", "-i", f"testsrc2=s={s}:d=0.5:r=10",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(y)], check=True)
        return y
    assert gy.yon_denetle(v("ok.mp4", "108x192"), [108, 192]) == []
    assert any("en-boy" in h for h in gy.yon_denetle(v("yatay.mp4", "192x108"), [108, 192]))
    d = v("d.mp4", "108x192")
    r = tmp_path / "r.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-display_rotation", "90", "-i", str(d), "-c", "copy", str(r)],
                   check=True)
    yv = gy.video_yonu(r)
    assert yv["rotasyon"] in (90, 270) and yv["gorunen"] == [192, 108]
    assert any("döndürme" in h for h in gy.yon_denetle(r, [108, 192]))


# ================================================================== 3) savaşta zorunlu, çok evreli taktik harita

def _taraflar():
    b = [{"tur": "suvari", "ad": "Süvari", "harita": "suvari"}, {"tur": "piyade", "ad": "Piyade", "harita": "piyade"}]
    return [{"anahtar": a, "ad": a.title(), "renk": [0.3, 0.4, 0.5], "sozluk": a, "birlikler": b} for a in ("selcuklu", "bizans")]


def _harita(taktik_=True):
    return kp.harita_kur("Malazgirt", {"metin": "1071", "kesinlik": "kesin"}, _taraflar(),
                         {"kesinlik": "kesin", "kazanan": "selcuklu"}, ["K"],
                         kunye.taktik(kunye.bul("Malazgirt")) if taktik_ else None)


def test_kunye_taktigi_donemli_profil_taraf_kimligine_eslenir():
    taraflar = _taraflar()
    for t in taraflar:
        t["anahtar"] += "-11yy"  # konu profili gerçek anahtarları dönem eki taşır

    ham = kunye.taktik(kunye.bul("Malazgirt"))
    assert ham and ham["kazanan"] == "selcuklu"  # künye sözlük anahtarı
    eslenen = kp.taktik_harita_kimligi(ham, taraflar)
    assert eslenen and eslenen["kazanan"] == "selcuklu-11yy"

    v = kp.harita_kur("Malazgirt", {"metin": "1071", "kesinlik": "kesin"}, taraflar,
                      {"kesinlik": "kesin", "kazanan": "selcuklu-11yy"}, ["K"], eslenen)
    e3 = next(e for e in v["evreler"] if e["id"] == "E3")
    assert sum(o.get("tur") == "hilal" for o in e3["oklar"]) == 2


def test_savas_konusu_tespiti_ve_istem_kurali():
    assert kunye.savas_konusu_mu({"baslik": "Malazgirt Meydan Muharebesi"})
    assert kunye.savas_konusu_mu({"baslik": "İstanbul Kuşatması"}) and kunye.savas_konusu_mu("Battle of Hastings")
    assert not kunye.savas_konusu_mu({"baslik": "Roma Lejyon Kartalı"})
    assert "HARİTA ZORUNLU" in kunye.harita_kurali({"baslik": "Mohaç Savaşı"})
    assert kunye.harita_kurali({"baslik": "Mimar Sinan"}) == ""


def test_evre_dizisi_dogrulanmis_taktikte_carpisma_ve_kusatma():
    v = _harita()
    assert harita.taktik_evresi(v) == "E3"
    assert harita.evre_dizisi(v, "E2") == ["E2", "E3"]
    assert harita.evre_dizisi(v, "E3") == ["E2", "E3"]                                 # çarpışma evresi önüne eklenir
    assert harita.evre_dizisi(v, "E1") == ["E1", "E2", "E3"]
    yok = _harita(False)
    assert harita.taktik_evresi(yok) is None and harita.evre_dizisi(yok, "E2") == ["E2"]


def test_harita_zorunlulugu_hard_qa():
    v = _harita()
    konu = {"baslik": "Malazgirt Meydan Muharebesi", "harita": v}

    def plan(*cekimler):
        return {"cekimler": list(cekimler)}
    g = {"id": "S1", "tur": "gorsel25d"}
    assert "harita sahnesi yok" in harita.harita_zorunlulugu(plan(g), konu)[0]
    tek = {"id": "S2", "tur": "harita", "harita": {"evre": "E2", "veri": v}}
    assert "tek kare yetmez" in harita.harita_zorunlulugu(plan(g, tek), konu)[0]
    cok = {"id": "S2", "tur": "harita", "harita": {"evre": "E2", "evreler": ["E2", "E3"], "veri": v}}
    assert harita.harita_zorunlulugu(plan(g, cok), konu) == []
    assert harita.harita_zorunlulugu(plan(g, tek), dict(konu, harita=_harita(False))) == []   # taktik yok: tek evre yeter
    assert "verisi yok" in harita.harita_zorunlulugu(plan(g), {"baslik": "Mohaç Savaşı"})[0]
    assert harita.harita_zorunlulugu(plan(g), {"baslik": "Roma Lejyon Kartalı"}) == []   # savaş değil


def test_planlayici_cok_evreli_harita_cekimi_kurar():
    from motor.uretim import planlayici
    v = _harita()
    t = {"id": "S2", "cumle": "S2", "sure_sn": 5.0, "amac": "baglam", "niyet": {"tur": "harita", "evre": "E2"}}
    c, eks, _ = planlayici.cekim_kur(t, "evrensel", 9 / 16, [], 1, set(), ["evrensel"], v, None)
    assert eks == [] and c["harita"]["evreler"] == ["E2", "E3"]
    c2, _, _ = planlayici.cekim_kur(t, "evrensel", 9 / 16, [], 1, set(), ["evrensel"], _harita(False), None)
    assert "evreler" not in c2["harita"]


@ffmpeg_gerekli
def test_cok_evreli_render_once_carpisma_sonra_hilal(tmp_path, monkeypatch):
    v = _harita()
    cizilen = []
    asil = harita.Harita.ok
    monkeypatch.setattr(harita.Harita, "ok", lambda self, d, o, il: (cizilen.append(o.get("tur")), asil(self, d, o, il)))
    halka = []
    asil_p = harita.pulse_cemberleri
    monkeypatch.setattr(harita, "pulse_cemberleri", lambda *a, **k: (halka.append(1), asil_p(*a, **k))[1])
    r = harita.render(v, ["E2", "E3"], 2.0, tmp_path / "h.mp4", 10, (216, 384))
    assert r == {"kare": 20, "evre": ["E2", "E3"]}
    assert cizilen.index("hilal") > cizilen.index("saldiri") and halka                  # önce çarpışma halkası, sonra hilal
    assert harita.render(_harita(False), "E2", 1.0, tmp_path / "h2.mp4", 10, (216, 384))["evre"] == "E2"


# ================================================================== 4) overlay görünürlüğü + kasıtlı fade QA

@ffmpeg_gerekli
def test_shorts_overlay_gozle_secilir_ve_gri_perde_yok(onb, monkeypatch):
    k = onb / "kutuphane"
    for d in ("sfx_kutuphanesi", "overlays", "luts"):
        (k / d).mkdir(parents=True)
    shutil.copy2(STUDYO / "overlays" / "toz_partikul_03.mp4", k / "overlays")
    monkeypatch.setenv("VARLIK_KUTUPHANESI", str(k))
    monkeypatch.setenv("VARLIK_INDEKSI", str(k / "i.json"))
    monkeypatch.setenv("VARLIK_KULLANIMI", str(onb / "u.json"))
    klip = onb / "k.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x202428:s=360x640:r=30:d=1.5",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(klip)], check=True)
    sen = {"cumleler": [{"id": "S3", "metin": "Süvariler hücum etti, kılıçlar çekildi."}]}
    plan = {"konu": "t", "cekimler": [{"id": "S3", "cumle": "S3", "tur": "gorsel25d"}]}
    yeni, rap = ge.uygula(onb, plan, sen, [str(klip)], {"overlay": {"acik": True}, "lut": {"acik": False},
                                                        "atmosfer": atmosfer.ayar("shorts")}, vk.Secici(vk.guncelle(), "t"))
    r = rap[0]
    assert r["durum"] == "uygulandi" and r["overlay"] == "toz_partikul_03.mp4"
    assert r["overlay_siyah_taban"]["siyah_nokta"] > 0 and r["opaklik"] >= 0.38
    assert r["overlay_gorunurluk"] >= atmosfer.ayar("shorts")["overlay"]["gorunurluk_en_az"] - 1e-6
    farklar = [(ge._kare(Path(yeni[0]), t, 360, 640).astype(int) - ge._kare(klip, t, 360, 640).astype(int)).max(axis=-1)
               for t in (0.2, 0.5, 0.8, 1.1, 1.4)]
    assert max(np.median(f) for f in farklar) <= 2                                     # gri perde yok
    assert max(f.max() for f in farklar) >= 20                                         # parçacıklar gözle seçilir


@ffmpeg_gerekli
def test_kivilcim_shorts_opakligi_eski_022_tavanina_takilmaz(onb, monkeypatch):
    k = onb / "kutuphane"
    for d in ("sfx_kutuphanesi", "overlays", "luts"):
        (k / d).mkdir(parents=True)
    shutil.copy2(STUDYO / "overlays" / "kivilcim_01.mp4", k / "overlays")
    monkeypatch.setenv("VARLIK_KUTUPHANESI", str(k))
    monkeypatch.setenv("VARLIK_INDEKSI", str(k / "i.json"))
    monkeypatch.setenv("VARLIK_KULLANIMI", str(onb / "u.json"))
    klip = onb / "k.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x202428:s=360x640:r=30:d=1",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(klip)], check=True)
    sen = {"cumleler": [{"id": "S3", "metin": "Süvariler hücum etti, kılıçlar çekildi."}]}
    _, rap = ge.uygula(onb, {"konu": "t", "cekimler": [{"id": "S3", "cumle": "S3", "tur": "gorsel25d"}]}, sen, [str(klip)],
                       {"overlay": {"acik": True}, "lut": {"acik": False}, "atmosfer": atmosfer.ayar("shorts")},
                       vk.Secici(vk.guncelle(), "t"))
    assert rap[0]["overlay"] == "kivilcim_01.mp4"
    assert rap[0]["opaklik"] == atmosfer.ayar("shorts")["overlay"]["opaklik"]["savas"] > 0.22   # yapılandırılan opaklık


@ffmpeg_gerekli
def test_duz_gri_perde_gorunmez_reddedilir(tmp_path, onb):
    duz = tmp_path / "duz.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x606060:s=320x180:d=2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(duz)], check=True)
    ok, o = ge.screen_hazirla(duz, atmosfer.ayar("shorts")["overlay_dogrulama"])
    assert not ok and o.get("gorunmez")


@ffmpeg_gerekli
def test_uzun_qa_kasitli_kapanis_fadei_siyah_saymaz_govdeyi_sayar(tmp_path):
    from motor.uretim import uzun_kurgu
    k = veri.kural("uzun")["kurgu"]

    def v(ad, vf):
        y = tmp_path / ad
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x1a1a1a:s=160x90:r=30:d=8",
                        "-vf", vf, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(y)], check=True)
        return y
    koyu_fade = v("f.mp4", f"fade=t=in:st=0:d={k['giris_sn']},fade=t=out:st={8 - k['cikis_sn']}:d={k['cikis_sn']}")
    govde, kasitli = uzun_kurgu.siyah_bolumler(koyu_fade, 8.0)
    assert govde == [] and kasitli                                                     # koyu final + fade: kasıtlı
    ortada = v("o.mp4", f"drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(t,3,4)',"
                        f"fade=t=out:st={8 - k['cikis_sn']}:d={k['cikis_sn']}")
    govde2, _ = uzun_kurgu.siyah_bolumler(ortada, 8.0)
    assert len(govde2) == 1 and 2.9 < govde2[0][0] < 3.1                              # içerik gövdesindeki siyah yakalanır


# ================================================================== 5) ilk 2.5 sn kancası + ölü boşluk

@pytest.mark.parametrize("metin", ["1071 yılında Malazgirt'te iki ordu karşılaştı.", "26 Ağustos 1071'de ordular karşılaştı.",
                                   "Fatih Sultan Mehmed 1432 yılında doğdu.", "Malazgirt, 1071'de yapılan bir savaştır.",
                                   "Bu videoda Malazgirt'i anlatacağım.", "MÖ 480'de Persler Yunanistan'a girdi."])
def test_kuru_tarih_ansiklopedi_acilisi_reddedilir(metin):
    assert anlati.kuru_acilis(metin) and any("kuru" in h for h in anlati.kanca_ilk_saniye(metin, 2.4))


@pytest.mark.parametrize("metin,sure", [("Bir imparator nasıl esir düştü?", 1.9), ("İki Türk ordusu, tek kazanan.", 2.0),
                                        ("Neden bir imparator, binlerce askerinin önünde esir düştü?", 4.2)])
def test_kirilma_ikilem_kancasi_gecer(metin, sure):
    assert anlati.kanca_ilk_saniye(metin, sure) == []


def test_merak_ani_ilk_2_5_saniyede_olmali():
    h = anlati.kanca_ilk_saniye("Bir Bizans imparatoru, binlerce askerinin önünde nasıl esir düştü?", 4.4)
    assert h and "2.5" in h[0]


def test_shorts_denetimi_kuru_kancayi_yakalar():
    sen = {"format": "shorts", "ana_fikir": "x", "kanca": "S1", "final": "S2", "cumleler": [
        {"id": "S1", "metin": "1071 yılında iki ordu karşılaştı.", "amac": "kanca"},
        {"id": "S2", "metin": "Sonuç belliydi.", "amac": "final"}]}
    h, _ = anlati.shorts_denetle(sen, {"S1": {"sure_sn": 2.2}, "S2": {"sure_sn": 1.0}}, sinematik=True)
    assert any("kuru" in x for x in h)


def _wav(yol: Path, bas: float, konusma: float, son: float, sr: int = 24000) -> str:
    t = np.arange(int(konusma * sr)) / sr
    x = np.concatenate([np.zeros(int(bas * sr)), 0.5 * np.sin(2 * np.pi * 200 * t), np.zeros(int(son * sr))])
    sf.write(yol, x.astype(np.float32), sr)
    return str(yol)


def test_olu_bosluk_045_sn_ustu_sikistirilir(tmp_path):
    sen = {"format": "shorts", "kanca": "S1", "final": "S3", "cumleler": [
        {"id": "S1", "metin": "a", "amac": "kanca"}, {"id": "S2", "metin": "b", "amac": "olay"},
        {"id": "S3", "metin": "c", "amac": "final"}]}
    sureler = {c: {"wav": _wav(tmp_path / f"{c}.wav", 0.1, 1.0, 0.25), "sure_sn": 1.35} for c in ("S1", "S2", "S3")}
    z = sahne_bolucu.zaman_cizelgesi(sen, sureler)
    for a, b in zip(z, z[1:]):
        ara = b["ses_bas_sn"] - a["ses_bas_sn"] - a["ses_sure_sn"]
        assert 0.05 <= ara and 0.25 + ara + 0.1 <= 0.45 + 2e-3                         # gerçek ölü sessizlik ≤ 0,45 sn
    son = z[-1]["goruntu_son_sn"] - z[-1]["ses_bas_sn"] - z[-1]["ses_sure_sn"]
    assert son == pytest.approx(veri.kural("shorts")["duraklama_sn"]["kapanis"], abs=2e-3)   # kapanış dokunulmaz


def test_uzun_bolum_gecisi_kasitli_duraklama_korunur(tmp_path):
    sen = {"format": "uzun", "kanca": "S1", "final": "S4", "bolumler": [{"id": "B1"}, {"id": "B2"}], "cumleler": [
        {"id": "S1", "metin": "a", "bolum": "B1"}, {"id": "S2", "metin": "b", "bolum": "B1"},
        {"id": "S3", "metin": "c", "bolum": "B2"}, {"id": "S4", "metin": "d", "bolum": "B2"}]}
    sureler = {c: {"wav": _wav(tmp_path / f"{c}.wav", 0.05, 1.0, 0.1), "sure_sn": 1.15} for c in ("S1", "S2", "S3", "S4")}
    z = sahne_bolucu.zaman_cizelgesi(sen, sureler)
    ara = [b["ses_bas_sn"] - a["ses_bas_sn"] - a["ses_sure_sn"] for a, b in zip(z, z[1:])]
    d = veri.kural("uzun")["duraklama_sn"]
    assert ara[1] == pytest.approx(d["bolum_arasi"], abs=2e-3)                         # bölüm geçişi korunur
    assert ara[0] + 0.15 <= 0.45 + 2e-3 and ara[2] + 0.15 <= 0.45 + 2e-3
