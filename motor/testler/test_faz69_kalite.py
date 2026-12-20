"""Faz-69 — hikâye anlatımı, sahne yönetmenliği ve ölçülebilir kalite optimizasyonu (offline; yeni API yok).

Kapsam: anlatı denetimi (kanca/final/sayı yığını/tekrar/dolgu) ve istem kuralları (Shorts + uzun); yönetmenlik alanları
ve 3+ ardışık aynı açı; dHash/pHash + histogram benzerliği ve karşıt kamera; koşullu harita + üç ölçek; dinamik tempo;
kalite_raporu.json + kalite_gecmisi.json + kritik kapı; iş akışı bağlantıları."""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from motor.studyo import kalite, yayin_isi
from motor.uretim import veri
from motor.uretim import harita, kurgu, planlayici, sahne_bolucu, sozlesme

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_69", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)
FFMPEG = subprocess.run(["which", "ffmpeg"], capture_output=True).returncode == 0
ffmpeg_gerekli = pytest.mark.skipif(not FFMPEG, reason="ffmpeg yok")
OTLUKBELI = json.loads((KOK / "motor/uretim/pilotlar/otlukbeli-1473/konu.json").read_text())
SAVAS = {"kartlar": [{"id": "C1", "iddia": "Osmanlı ordusu Otlukbeli'de Akkoyunlu ordusunu yendi.", "guven": "kesin"},
                     {"id": "C2", "iddia": "Akkoyunlu süvarisi kanat saldırısıyla cepheyi zorladı.", "guven": "kesin"}]}
ANTLASMA = {"kartlar": [{"id": "C1", "iddia": "Antlaşma sarayda imzalandı ve iki hükümdar barıştı.", "guven": "kesin"},
                        {"id": "C2", "iddia": "Elçiler vergi ve ticaret maddelerini tartıştı.", "guven": "kesin"}]}


# ================================================================== 1) hikâye anlatımı

def _s(metinler, amaclar=None):
    cs = [{"id": f"S{i}", "metin": m, "amac": (amaclar or [None] * len(metinler))[i - 1]} for i, m in enumerate(metinler, 1)]
    return {"kanca": "S1", "final": f"S{len(cs)}", "cumleler": cs}


def test_anlati_hatalari_ve_uyarilari():
    k = ou.anlati_kontrolu(_s(["1473'te 70 bin asker neden durdu?", "Ordular karşılaştı.", "Kısacası savaş bitti."]))
    assert any("kancada sayı/yıl yığını" in x for x in k["hatalar"]) and any("final yalnız özetliyor" in x for x in k["hatalar"])
    k = ou.anlati_kontrolu(_s(["Neden durdu?", "1453, 1473 ve 1514 yılları arka arkaya geldi.", "Bir ironi kaldı."]))
    assert any("3 sayı/yıl" in x for x in k["hatalar"])
    k = ou.anlati_kontrolu(_s(["Neden?", "1473 ve 1474 geçti.", "1475 ve 1476 geldi.", "İroni."]))
    assert any("ardışık cümleler yıl/sayı listesi" in x for x in k["hatalar"])
    k = ou.anlati_kontrolu(_s(["Neden durdu?", "Osmanlı ordusu ilerledi.", "Osmanlı ordusu durdu.", "Aslında kimse kazanmadı."]))
    assert k["hatalar"] == [] and any("aynı kalıpla" in x for x in k["uyarilar"]) and any("dolgu" in x for x in k["uyarilar"])
    assert ou.anlati_kontrolu({"cumleler": []}) == {"hatalar": [], "uyarilar": []}


def test_hikaye_kurallari_istemlerde():
    assert "SORU, ÇELİŞKİ" in ou.HIKAYE_SHORTS and "tarihî ironi" in ou.HIKAYE_SHORTS and "tahminen" in ou.HIKAYE_SHORTS
    assert "MERAK KÖPRÜSÜ" in ou.HIKAYE_UZUN and "KIRILMA ANI" in ou.HIKAYE_UZUN
    konu = {"baslik": "X"}
    ara = {"kartlar": [{"id": "C1", "guven": "kesin", "iddia": "a"}]}
    assert ou.HIKAYE_UZUN in ou.taslak_istemi(konu, ara, [])
    src = (KOK / "otonom_uret.py").read_text()
    assert '("\\n" + HIKAYE_SHORTS + "\\n" + KONUSMA_DILI if motor == "sinematik" else "")' in src   # Faz-70
    assert "Bölümün SON cümlesi bir sonraki bölüme merak köprüsü kurar" in src and "tarihî ironi (yeni bilgi" in src


def test_sinematik_kapisi_anlati_hatasini_geri_besler(monkeypatch):
    monkeypatch.setattr(sozlesme, "senaryo_denetle", lambda s, a: [])
    monkeypatch.setattr(ou, "EN_AZ_GORSEL", {"shorts": 0, "uzun": 0})
    s = _s(["1473 ve 1474'te ne oldu?", "Ordular karşılaştı.", "Bir ironi kaldı."], ["kanca", "olay", "final"])
    for c in s["cumleler"]:
        c["niyet"] = {"tur": "gorsel25d", "aciklama": "x", "gorsel25d": {"gorsel_id": "g"}}
    h = ou.senaryo_denetle(s, {}, {"hedef_sure_sn": [20, 60]}, [{"gorsel_id": "g"}], motor="sinematik")
    assert any("kancada sayı/yıl yığını" in x for x in h)


# ================================================================== 2) yönetmenlik ve açı tekrarı

def test_ardisik_tekrar():
    assert kalite.ardisik_tekrarlar(["a", "a", "b"]) == []
    assert kalite.ardisik_tekrarlar(["a", "a", "a", "b", "b", "b", "b"]) == [{"deger": "a", "bas": 0, "uzunluk": 3},
                                                                           {"deger": "b", "bas": 3, "uzunluk": 4}]
    assert kalite.ardisik_tekrarlar(["a", "a", None, "a"]) == []


def test_sahne_plani_yonetmenlik_alanlari_ve_3_ardisik_aci():
    ham = [{"aciklama": f"s{i}", "istem_en": f"scene {i}", "kamera_acisi": a, "isik_atmosfer": "dawn mist",
            "anlati_amaci": "gerilim kurar", "olcek": "genis"}
           for i, a in enumerate(["close_up", "close_up", "close_up", "wide_shot", "uydurma_aci"], 1)]
    s = ou.sahneleri_normalle(ham, "k-oto", 5)
    assert [x.get("kamera_acisi") for x in s] == ["close_up", "close_up", "wide_shot", "wide_shot", None]
    assert s[2]["aci_onerisi"] == "close_up → wide_shot (3 ardışık aynı açı)" and s[2]["olcek"] == "genis"
    assert s[0]["olcek"] == "yakin"                                                    # ölçek açıdan türetilir
    assert s[4]["olcek"] == "genis" and "Camera" not in s[4]["istem_en"]               # geçersiz açı yok sayılır
    assert s[0]["istem_en"].endswith("Camera: close-up. Atmosphere: dawn mist.") and s[0]["anlati_amaci"] == "gerilim kurar"
    stil = {"metin": "STYLE"}
    ist = ou.sahne_plani_istemi({"baslik": "X"}, {"kartlar": []}, 4, stil)
    assert all(a in ist for a in ou.KAMERA_ACILARI) and "üç ardışık aynı açı" in ist


# ================================================================== 3) görsel benzerliği

def _gorsel(tohum, kaydir=0, W=96, H=160):
    rng = np.random.default_rng(tohum)
    a = (rng.random((H // 8, W // 8, 3)) * 255).astype(np.uint8)
    im = Image.fromarray(a).resize((W, H), Image.BICUBIC)
    if kaydir:
        im = im.transform(im.size, Image.AFFINE, (1, 0, kaydir, 0, 1, 0))
    return im


def test_benzerlik_olcumu():
    a, a2, b = kalite.imza(_gorsel(1)), kalite.imza(_gorsel(1, 1)), kalite.imza(_gorsel(2))
    assert kalite.benzerlik(a, kalite.imza(_gorsel(1))) == 1.0
    assert kalite.benzerlik(a, a2) > kalite.BENZER_ESIK > kalite.benzerlik(a, b)
    assert a["dhash"].size == 64 and a["phash"].size == 64 and abs(a["hist"].sum() - 1) < 1e-6


def test_benzer_ardisik_gorselde_karsit_kamera(tmp_path, monkeypatch):
    monkeypatch.setattr(ou, "GORSEL_KOK", tmp_path)
    _gorsel(1).save(tmp_path / "g1.png")
    _gorsel(1, 1).save(tmp_path / "g2.png")
    _gorsel(5).save(tmp_path / "g3.png")
    sen = {"cumleler": [{"id": f"S{i}", "amac": a, "niyet": {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": f"g{i}"}}}
                        for i, a in ((1, "olay"), (2, "gerilim"), (3, "olay"))]}
    benzer = ou.benzer_gorseller(sen)
    assert benzer == {"g2"}
    gl = [{"gorsel_id": f"g{i}", "olcek": "orta"} for i in (1, 2, 3)]
    h = [c["niyet"]["gorsel25d"]["hareket"] for c in ou.kamera_ata(sen, gl, benzer)["cumleler"]]
    assert h[0] in ou.ZOOM_HAREKETLERI and h[1] not in ou.ZOOM_HAREKETLERI               # zoom → pan (kompozisyon ayrılır)
    h0 = [c["niyet"]["gorsel25d"]["hareket"] for c in ou.kamera_ata(sen, gl)["cumleler"]]
    assert h0[1] in ou.ZOOM_HAREKETLERI                                                # benzerlik yoksa eski davranış


# ================================================================== 4) koşullu harita ve ölçek

def test_harita_yalniz_katki_sagliyorsa():
    assert kalite.harita_gerekli(OTLUKBELI, SAVAS) is True
    assert kalite.harita_gerekli(OTLUKBELI, ANTLASMA) is False
    assert kalite.harita_gerekli({"harita": {"evreler": []}}, SAVAS) is False
    k = dict(OTLUKBELI, hedef_sure_sn=[20, 60])
    assert "'harita' niyeti KULLANMA" in ou.sinematik_kurallari(k, [], ANTLASMA)
    assert "Bütün cümlelerde 'gorsel25d'" in ou.sinematik_kurallari(k, [], ANTLASMA)
    sav = ou.sinematik_kurallari(k, [], SAVAS)
    assert '"olcek"' in sav and "taktik_detay" in sav and "KULLANMA" not in sav.split("gorsel25d niyeti")[0]


def test_gereksiz_harita_sinematik_kapida(monkeypatch):
    monkeypatch.setattr(sozlesme, "senaryo_denetle", lambda s, a: [])
    monkeypatch.setattr(ou, "EN_AZ_GORSEL", {"shorts": 0, "uzun": 0})
    s = _s(["Neden barıştılar?", "Elçiler geldi.", "Bir ironi kaldı."], ["kanca", "olay", "final"])
    for c in s["cumleler"]:
        c["niyet"] = {"tur": "harita", "evre": OTLUKBELI["harita"]["evreler"][0]["id"], "metin": c["id"]}
    baris = dict(OTLUKBELI, hedef_sure_sn=[20, 60], baslik="Kasr-ı Şirin Antlaşması", kimlik="kasr-i-sirin-1639",
                 ozet="İki devlet arasında barış antlaşması.")   # Faz-75b: savaş konusunda harita zaten zorunlu
    h = ou.senaryo_denetle(s, ANTLASMA, baris, [], motor="sinematik")
    assert sum("katkı sağlamıyor" in x for x in h) == 3


def test_harita_olcegi_varsayilanlari_ve_veri_donusumu():
    ids = [e["id"] for e in OTLUKBELI["harita"]["evreler"]]
    sen = {"cumleler": [{"id": f"S{i}", "niyet": {"tur": "harita", "evre": e}} for i, e in enumerate(ids)]
           + [{"id": "X", "niyet": {"tur": "harita", "evre": ids[0], "olcek": "taktik_detay"}}]}
    o = ou.harita_olcekleri(sen, OTLUKBELI)
    ol = [c["niyet"]["olcek"] for c in o["cumleler"]]
    assert ol[0] == "stratejik_genel" and ol[len(ids) - 1] == "taktik_detay" and ol[-1] == "taktik_detay"
    assert all(x == "ordu_hareketi" for x in ol[1:len(ids) - 1]) and "olcek" not in sen["cumleler"][0]["niyet"]
    h = OTLUKBELI["harita"]
    assert planlayici.harita_olcegi(h, ids[1], None) is h and planlayici.harita_olcegi(h, ids[1], "ordu_hareketi") is h
    t = planlayici.harita_olcegi(h, ids[1], "taktik_detay")
    st = planlayici.harita_olcegi(h, ids[1], "stratejik_genel")
    b0 = [b["konum"] for b in h["evreler"][1]["birlikler"]]

    def yayilim(e):
        k = np.array([b["konum"] for b in e["birlikler"]])
        return float(np.ptp(k[:, 0]) + np.ptp(k[:, 1]))
    assert yayilim(t["evreler"][1]) > yayilim(h["evreler"][1]) > yayilim(st["evreler"][1])
    assert [b["konum"] for b in h["evreler"][1]["birlikler"]] == b0 and t["olcek_adi"] == "taktik_detay"   # özgün veri bozulmaz
    hh = harita.Harita(t, boyut=(180, 320))
    assert harita.kare(hh, t["evreler"][1], t["evreler"][0], 0.5, "x").size == (180, 320)
    n, hata = ou.niyet_normalle({"tur": "harita", "evre": ids[0], "metin": "a", "olcek": "taktik_detay"}, [], [], OTLUKBELI)
    assert hata is None and n["olcek"] == "taktik_detay"
    n, _ = ou.niyet_normalle({"tur": "harita", "evre": ids[0], "metin": "a", "olcek": "uydurma"}, [], [], OTLUKBELI)
    assert "olcek" not in n


def test_planlayici_harita_cekimi_olcekle():
    ids = [e["id"] for e in OTLUKBELI["harita"]["evreler"]]
    c, eks, _ = planlayici.cekim_kur({"id": "S1", "cumle": "S1", "sure_sn": 3.0, "niyet": {"tur": "harita", "evre": ids[1],
                                     "olcek": "taktik_detay", "metin": "m"}}, "osmanli-15yy", 9 / 16, [], 1,
                                     harita=OTLUKBELI["harita"])
    assert not eks and c["harita"]["veri"]["olcek_adi"] == "taktik_detay"
    c, _, _ = planlayici.cekim_kur({"id": "S1", "cumle": "S1", "sure_sn": 3.0, "niyet": {"tur": "harita", "evre": ids[1],
                                   "metin": "m"}}, "osmanli-15yy", 9 / 16, [], 1, harita=OTLUKBELI["harita"])
    assert c["harita"]["veri"] is OTLUKBELI["harita"]                                  # ölçeksiz: eski plan aynen


# ================================================================== 5) dinamik tempo

def _tempo_sen(fmt="shorts", tempo=True):
    amac = ["kanca", "baglam", "baglam", "olay", "gerilim", "olay", "final"]
    s = {"format": fmt, "cumleler": [{"id": f"S{i}", "metin": "x", "amac": a} for i, a in enumerate(amac, 1)]}
    s["cumleler"][5]["alinti"] = {"metin": "a", "kaynak": "b"}
    if tempo:
        s["tempo"] = "dinamik"
    return s, {f"S{i}": {"sure_sn": 2.0} for i in range(1, 8)}


def test_dinamik_tempo_agir_uzun_hafif_seri_eski_aynen():
    s0, sr = _tempo_sen(tempo=False)
    eski = sahne_bolucu.zaman_cizelgesi(s0, sr)
    s, _ = _tempo_sen()
    yeni = sahne_bolucu.zaman_cizelgesi(s, sr)
    dur = {z["cumle"]: z["goruntu_son_sn"] - z["goruntu_bas_sn"] for z in yeni}
    dur0 = {z["cumle"]: z["goruntu_son_sn"] - z["goruntu_bas_sn"] for z in eski}
    # Faz-75b: kırılma + alıntı yine eskisinden uzun kalır, ama ölü boşluk tavanı (kısa kasıtlı nefes, 0,9 sn) ile
    dra = veri.kural("shorts")["olu_bosluk"]["dramatik_en_cok_sn"]
    assert dur["S5"] > dur0["S5"] and dur["S6"] > dur0["S6"]
    assert dur["S5"] == pytest.approx(2.0 + dra) and dur["S6"] == pytest.approx(2.0 + dra)
    assert dur["S2"] < dur0["S2"] and abs(dur["S2"] - 2.2) < 1e-6                      # kurulum seri
    assert dur["S4"] == pytest.approx(dur0["S4"]) and dur["S1"] == pytest.approx(dur0["S1"])   # normal ve kanca değişmez
    assert sahne_bolucu.agirlik(s, 4) == "agir" and sahne_bolucu.agirlik(s, 1) == "hafif"


def test_shorts_tempo_60_sn_tavani():
    s, _ = _tempo_sen()
    sr = {f"S{i}": {"sure_sn": 8.0} for i in range(1, 8)}
    sr["S5"] = sr["S6"] = {"sure_sn": 1.0}
    z = sahne_bolucu.zaman_cizelgesi(s, sr)
    taban = sahne_bolucu.zaman_cizelgesi(dict(s, tempo=None), sr)
    assert sahne_bolucu.toplam_sure(z) <= max(59.0 + 2.0, sahne_bolucu.toplam_sure(taban))
    s2, _ = _tempo_sen()
    sr2 = {f"S{i}": {"sure_sn": 8.4} for i in range(1, 8)}
    sr2["S5"] = {"sure_sn": 1.0}
    z2 = sahne_bolucu.zaman_cizelgesi(s2, sr2)
    d5 = next(x for x in z2 if x["cumle"] == "S5")
    assert d5["goruntu_son_sn"] - d5["goruntu_bas_sn"] < 5.0                           # bütçe yoksa ek yok


def test_uzun_tempo_kirilma_ve_butce():
    cs = [{"id": f"S{i}", "metin": "x", "bolum": b} for i, b in enumerate(["B1", "B1", "B2", "B2", "B3"], 1)]
    s = {"format": "uzun", "tempo": "dinamik", "cumleler": cs,
         "bolumler": [{"id": "B1", "roller": ["baglam"]}, {"id": "B2", "roller": ["savas"]}, {"id": "B3", "roller": ["sonuc"]}]}
    sr = {c["id"]: {"sure_sn": 2.0} for c in cs}
    assert sahne_bolucu.agirlik(s, 3) == "agir" and sahne_bolucu.agirlik(s, 0) == "hafif"
    z = sahne_bolucu.zaman_cizelgesi(s, sr)
    z0 = sahne_bolucu.zaman_cizelgesi(dict(s, tempo=None), sr)
    t, t0 = sahne_bolucu.toplam_sure(z), sahne_bolucu.toplam_sure(z0)
    assert t - t0 <= 0.03 * t0 + 1e-6 and t != t0


def test_agir_cumle_bolunmez():
    s, _ = _tempo_sen()
    sr = {f"S{i}": {"sure_sn": 2.0} for i in range(1, 8)}
    sr["S5"] = {"sure_sn": 6.5}
    for c in s["cumleler"]:
        c["niyet"] = {"tur": "3d"}
    z = sahne_bolucu.zaman_cizelgesi(s, sr)
    ck = sahne_bolucu.cekimlere_bol(s, z)
    assert [c["id"] for c in ck if c["cumle"] == "S5"] == ["S5"]
    s.pop("tempo")
    assert [c["id"] for c in sahne_bolucu.cekimlere_bol(s, sahne_bolucu.zaman_cizelgesi(s, sr)) if c["cumle"] == "S5"] == ["S5a", "S5b"]


# ================================================================== 6) kalite karnesi ve kritik kapı

def _uretim(tmp_path, *, ses=True, siyah=False, kisa_ses=False, ayni_gorsel=False, W=108, H=192, uzun=False,
            uzun_kelime=False, cozunurluk=None):
    is_, kd = tmp_path / "is", tmp_path / "kd"
    is_.mkdir()
    kd.mkdir()
    kaynaklar = ["testsrc=size={W}x{H}:rate=25", "smptebars=size={W}x{H}:rate=25", "rgbtestsrc=size={W}x{H}:rate=25"]
    if siyah:
        kaynaklar[1] = "color=c=black:size={W}x{H}:rate=25"
    parcalar = []
    for i, k in enumerate(kaynaklar):
        p = kd / f"p{i}.mp4"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", k.format(W=W, H=H) + ":duration=2.4",
                        "-pix_fmt", "yuv420p", "-c:v", "libx264", str(p)], check=True)
        parcalar.append(p)
    (kd / "l.txt").write_text("".join(f"file '{p}'\n" for p in parcalar))
    v = kd / "k-oto.mp4"
    k = ["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(kd / "l.txt")]
    if ses:
        k += ["-f", "lavfi", "-i", f"sine=frequency=300:duration={5.0 if kisa_ses else 7.2}", "-c:a", "aac", "-shortest" if not kisa_ses else "-y"]
    subprocess.run(k + ["-c:v", "copy", str(v)], check=True)
    g = ["g1", "g1" if ayni_gorsel else "g2", None]
    cek = [{"id": f"S{i + 1}", "tur": "gorsel25d" if g[i] else "harita", "sure_sn": 2.4, "cumleler": [f"S{i + 1}"],
            **({"gorsel25d": {"gorsel_id": g[i]}} if g[i] else {})} for i in range(3)]
    cz = [{"cumle": f"S{i}", "ses_bas_sn": (i - 1) * 2.4 + 0.2, "ses_sure_sn": 2.0, "goruntu_bas_sn": (i - 1) * 2.4,
           "goruntu_son_sn": i * 2.4} for i in (1, 2, 3)]
    plan = {"konu": "k-oto", "cozunurluk": cozunurluk or [W, H], "cekimler": cek, "ses": {"cizelge": cz, "toplam_sn": 7.2},
            **({"format": "uzun"} if uzun else {})}
    metin = ["Neden durdular?", "Ordular kuşatma hattına yürüdü ve bekledi.",
             "Sonunda kazanan " + ("Çokuzunbirkelimeburadataşmayaratacakkadaruzunbirsözcük" if uzun_kelime else "belli oldu.")]
    sen = {"kanca": "S1", "final": "S3", "cumleler": [{"id": f"S{i}", "metin": m} for i, m in enumerate(metin, 1)]}
    for f, d in (("cekim_plani.json", plan), ("senaryo.json", sen), ("konu.json", OTLUKBELI)):
        (is_ / f).write_text(json.dumps(d, ensure_ascii=False))
    if not uzun:
        kurgu._altyazi(plan, sen, kd)
    else:
        (kd / "k-oto.srt").write_text("1\n00:00:00,000 --> 00:00:02,000\nNeden durdular?\n")
    return is_, kd, v


@ffmpeg_gerekli
def test_saglam_uretim_karnesi_ve_gecmis(tmp_path):
    is_, kd, v = _uretim(tmp_path)
    c = tmp_path / "cikti"
    r = kalite.uret(is_, v, kd, c, SAVAS)
    assert r["gecti"], r["kritik_hatalar"]
    assert set(r["puanlar"]) == {"gorsel_cesitlilik", "kurgu_tempo", "harita", "ses_senkron", "altyazi"}
    assert all(0 <= x <= 100 for x in r["puanlar"].values()) and 0 <= r["toplam"] <= 100
    assert "gerçek YouTube izleyici verisi DEĞİLDİR" in r["not"] and "tarihsel" not in json.dumps(r["puanlar"])
    m = r["metrikler"]
    assert m["cekim"] == 3 and m["ardisik_benzer_oran"] == 0 and m["harita_gerekli"] is True and m["altyazi_bandi"] == 0.135
    assert abs(m["video_sn"] - 7.2) < 0.2 and m["kelime_saniye"] == round(12 / 6.0, 2)
    assert json.loads((is_ / "kalite_raporu.json").read_text())["toplam"] == r["toplam"]
    assert r["gecmis"]["karsilastirma"] == "ilk kayıt (geçmiş yok)"
    g = json.loads((c / "kalite_gecmisi.json").read_text())
    assert len(g) == 1 and g[0]["bicim"] == "shorts"
    r2 = kalite.uret(is_, v, kd, c, SAVAS)                                                # geçmişle kıyas
    assert r2["gecmis"]["onceki_sayisi"] == 1 and r2["gecmis"]["metrikler"]["toplam"]["sonuc"] == "ayni"


@ffmpeg_gerekli
@pytest.mark.parametrize("ayar,parca", [({"ses": False}, "ses izi yok"), ({"siyah": True}, "boş/siyah kare"),
                                        ({"kisa_ses": True}, "ses/görüntü süre uyuşmazlığı"),
                                        ({"ayni_gorsel": True}, "aynı görsel dosyası ardışık"),
                                        ({"cozunurluk": [1080, 1920]}, "yanlış çözünürlük"),
                                        ({"uzun_kelime": True}, "altyazı taşması"),
                                        ({"uzun": True}, "thumbnail.png yok")])
def test_kritik_kapi(tmp_path, ayar, parca):
    is_, kd, v = _uretim(tmp_path, **ayar)
    r = kalite.uret(is_, v, kd, tmp_path / "c", SAVAS)
    assert not r["gecti"] and any(parca in x for x in r["kritik_hatalar"]), r["kritik_hatalar"]


@ffmpeg_gerekli
def test_uyarilar_gereksiz_harita_aci_tekrari_anlati(tmp_path):
    is_, kd, v = _uretim(tmp_path)
    (is_ / "gorsel_raporu.json").write_text(json.dumps({"sahne_plani": [{"gorsel_id": "g1", "kamera_acisi": "close_up"},
                                                                         {"gorsel_id": "g2", "kamera_acisi": "close_up"}]}))
    plan = json.loads((is_ / "cekim_plani.json").read_text())
    plan["cekimler"][2] = {"id": "S3", "tur": "gorsel25d", "sure_sn": 2.4, "cumleler": ["S3"], "gorsel25d": {"gorsel_id": "g3"}}
    (is_ / "cekim_plani.json").write_text(json.dumps(plan))
    gr = json.loads((is_ / "gorsel_raporu.json").read_text())
    gr["sahne_plani"].append({"gorsel_id": "g3", "kamera_acisi": "close_up"})
    (is_ / "gorsel_raporu.json").write_text(json.dumps(gr))
    r = kalite.uret(is_, v, kd, tmp_path / "c", ANTLASMA, anlati={"hatalar": [], "uyarilar": ["S1–S2: aynı kalıpla"]})
    assert r["gecti"] and any("3 ardışık çekim aynı açı" in x for x in r["uyarilar"])
    assert r["metrikler"]["aci_dagilimi"] == {"close_up": 3} and any("anlatı: S1–S2" in x for x in r["uyarilar"])
    plan["cekimler"][2] = {"id": "S3", "tur": "harita", "sure_sn": 2.4, "cumleler": ["S3"]}
    (is_ / "cekim_plani.json").write_text(json.dumps(plan))
    r = kalite.uret(is_, v, kd, tmp_path / "c2", ANTLASMA)
    assert any("gereksiz harita" in x for x in r["uyarilar"]) and r["puanlar"]["harita"] < 100


@ffmpeg_gerekli
def test_altyazi_bandi_disi_uyari(tmp_path):
    import re
    is_, kd, v = _uretim(tmp_path)
    a = kd / "altyazi.ass"
    a.write_text(re.sub(r"^(Style: Ana,(?:[^,]*,){20})\d+", lambda m: m.group(1) + str(int(192 * 0.22)), a.read_text(encoding="utf-8"),
                        flags=re.M), encoding="utf-8")
    r = kalite.uret(is_, v, kd, tmp_path / "c", SAVAS)
    assert any("alt güvenli bant dışında" in x for x in r["uyarilar"]) and r["puanlar"]["altyazi"] <= 70


def test_olcum_hatasi_basari_sayilmaz(tmp_path):
    r = kalite.uret(tmp_path / "yok", tmp_path / "v.mp4", tmp_path, tmp_path / "c")
    assert r["gecti"] is False and "kalite ölçümü yapılamadı" in r["kritik_hatalar"][0]


def test_gecmis_karsilastirma_yonleri(tmp_path):
    r = {"bicim": "shorts", "konu": "k", "tarih": "t", "toplam": 80, "gecti": True,
         "metrikler": {"ardisik_benzer_oran": 0.1, "sure_cv": 0.4, "kelime_saniye": 4.0, "uzun_sessizlik": 0, "altyazi_tasma": 0}}
    g = [{"bicim": "shorts", "toplam": 70, "ardisik_benzer_oran": 0.3, "sure_cv": 0.1, "kelime_saniye": 2.5,
          "uzun_sessizlik": 1, "altyazi_tasma": 0}, {"bicim": "uzun", "toplam": 10}]
    k = kalite.gecmis_karsilastir(r, g)["metrikler"]
    assert k["toplam"]["sonuc"] == "iyilesti" and k["ardisik_benzer_oran"]["sonuc"] == "iyilesti"
    assert k["sure_cv"]["sonuc"] == "iyilesti" and k["kelime_saniye"]["sonuc"] == "kotulesti"
    assert k["altyazi_tasma"]["sonuc"] == "ayni" and kalite.gecmis_karsilastir(r, g)["onceki_sayisi"] == 1
    p = tmp_path / "g.json"
    for _ in range(kalite.GECMIS_EN_COK * 2 + 5):
        kalite.gecmise_ekle(r, p)
    assert len(json.loads(p.read_text())) == kalite.GECMIS_EN_COK * 2


def test_kurgu_yap_kalite_kapisi_baglantisi():
    src = (KOK / "otonom_uret.py").read_text()
    assert "kalite_kapisi_uygula(r, kalite_karnesi(is_, cikti, r, mp4))" in src
    r = ou.kalite_kapisi_uygula({"gecti": True, "uretim_ozeti": {"gecti": True}}, {"gecti": False, "kritik_hatalar": ["ses izi yok"]})
    assert r["gecti"] is False and r["uretim_ozeti"]["hatalar"] == ["kalite: ses izi yok"] and not r["uretim_ozeti"]["gecti"]
    assert ou.kalite_kapisi_uygula({"gecti": True}, {"gecti": True, "kritik_hatalar": []})["gecti"] is True
    assert "anlati=anlati_kontrolu(sen)" in src and '"arastirma_kartlari.json"' in src


def test_yayin_isi_kalite_gecmisini_durum_dalina_kopyalar(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    c = tmp_path / "c"
    (c / "video").mkdir(parents=True)
    (c / "video" / "kalite_gecmisi.json").write_text("[1]")
    d = tmp_path / "yayin" / "durum.json"
    yayin_isi.isle("g", "k-oto", "failure", c, tmp_path, None, d, lambda *a: None)
    assert (tmp_path / "yayin" / "kalite_gecmisi.json").read_text() == "[1]"


def test_is_akisi_baglantilari_ve_korunanlar():
    import yaml
    w = yaml.safe_load((KOK / ".github/workflows/belgesel_uret.yml").read_text())
    adim = {s.get("name"): s for s in w["jobs"]["kurgu"]["steps"] if s.get("name")}
    assert adim["Kurgu"]["env"]["KALITE_GECMISI"] == "/tmp/yayin/kalite_gecmisi.json"
    assert "git show origin/yayin-durumu:yayin/kalite_gecmisi.json" in adim["Kalite geçmişi (Faz-69; yayin-durumu dalında varsa, salt okunur)"]["run"]
    d = subprocess.run(["git", "diff", "--stat", "origin/main", "--", ".github/workflows/yayin_yukle.yml",   # Faz-73: harita.py hariç
                        "motor/uretim/plan_denetim.py", "kaos", "motor/studyo/youtube_yukle.py"], cwd=KOK,
                       capture_output=True, text=True)
    if d.returncode:
        pytest.skip("origin/main yok")
    assert d.stdout.strip() == ""


def test_sinematik_shorts_isteminde_hikaye_tempo_ve_blender3d_aynen(monkeypatch):
    from motor.uretim import senaryo_uretici
    istemler, denetlenen = [], []
    monkeypatch.setattr(senaryo_uretici, "istem", lambda k, a, h: "TEMEL")
    monkeypatch.setattr(ou, "kaynak_ihtiyati_kurali", lambda a, b: "")
    monkeypatch.setattr(ou, "rol_adlarini_esle", lambda s, k: [])
    monkeypatch.setattr(ou, "senaryo_denetle", lambda s, *a, **k: denetlenen.append(dict(s)) or [])

    class G:
        def tamamla(self, istem, adim, b):
            istemler.append(istem)
            return json.dumps(_s(["Neden?", "Olay.", "İroni."], ["kanca", "olay", "final"]))
    konu = {"kimlik": "k-oto", "format": "shorts", "baslik": "K", "hedef_sure_sn": [20, 60], "harita": {"evreler": []}}
    ou.senaryo_uret(G(), konu, {}, [], motor="sinematik")
    assert ou.HIKAYE_SHORTS in istemler[0] and denetlenen[0]["tempo"] == "dinamik"
    monkeypatch.setattr(ou, "gorsel_kurallari", lambda k, g: "")
    ou.senaryo_uret(G(), konu, {}, [])
    assert ou.HIKAYE_SHORTS not in istemler[1] and "tempo" not in denetlenen[1]


# ================================================================== Faz-69b: 'olcek' senaryo şemasında (canlı koşu hatası)

def _harita_senaryosu(fmt: str, olcek):
    s = json.loads((KOK / "motor/uretim/pilotlar/otlukbeli-1473/senaryo.json").read_text())
    s["format"] = fmt
    n = {"tur": "harita", "evre": OTLUKBELI["harita"]["evreler"][0]["id"], "metin": "Dizilış"}
    if olcek is not None:
        n["olcek"] = olcek
    s["cumleler"][2]["niyet"] = n
    return s


@pytest.mark.parametrize("fmt", ["shorts", "uzun"])
@pytest.mark.parametrize("olcek", list(planlayici.HARITA_OLCEKLERI))
def test_sema_harita_olcegini_kabul_eder(fmt, olcek):
    h = sozlesme.sema_hatalari("senaryo", _harita_senaryosu(fmt, olcek))
    assert not [x for x in h if "niyet" in x], h                                       # canlı koşu: 'olcek' was unexpected


def test_sema_gecersiz_olcegi_reddeder_ve_olceksiz_gecer():
    assert any("cumleler/2/niyet/olcek" in x for x in sozlesme.sema_hatalari("senaryo", _harita_senaryosu("shorts", "dev_olcek")))
    assert not [x for x in sozlesme.sema_hatalari("senaryo", _harita_senaryosu("shorts", None)) if "niyet" in x]
    n = sozlesme.sema("senaryo")["$defs"]["niyet"]["properties"]["olcek"]
    assert n["enum"] == list(planlayici.HARITA_OLCEKLERI)


def test_gemini_yanit_semalari_olcegi_tasir():
    assert "taktik_detay" in json.dumps(ou.shorts_api_semasi(), ensure_ascii=False)
    assert "taktik_detay" in json.dumps(ou.BOLUM_API_SEMASI, ensure_ascii=False)        # uzun bölüm yanıtı


# ================================================================== Faz-69c: kanca süresi 2.8 sn + hedefli kanca onarımı

def test_kanca_ust_siniri_2_8_hedef_2_3():
    from motor.uretim import anlati, veri
    assert veri.kural("shorts")["kanca"]["en_cok_sure_sn"] == 2.8 and ou.KANCA_HEDEF_SN == 2.3
    s = {"format": "shorts", "kanca": "S1", "final": "S2", "ana_fikir": "Tek bir gün her şeyi değiştirdi.",
         "cumleler": [{"id": "S1", "metin": "Neden kimse kazanmadı?", "amac": "kanca"}, {"id": "S2", "metin": "x", "amac": "final"}]}
    h, _ = anlati.shorts_denetle(s, {"S1": {"sure_sn": 2.4}, "S2": {"sure_sn": 2.0}})
    assert not [x for x in h if "kanca seslendirmesi" in x]                          # canlı koşudaki 2.40 sn artık geçer
    h, _ = anlati.shorts_denetle(s, {"S1": {"sure_sn": 2.9}, "S2": {"sure_sn": 2.0}})
    assert "kanca seslendirmesi 2.90 sn sürüyor (ölçülen); en çok 2.8 sn" in h


def test_yalniz_kanca_suresi_tespiti():
    m = "kanca seslendirmesi 2.93 sn sürüyor (ölçülen); en çok 2.8 sn"
    assert ou.yalniz_kanca_suresi([m, ou.KANCA_KISALT]) and ou.yalniz_kanca_suresi([m])
    assert not ou.yalniz_kanca_suresi([m, "S3: başka hata"]) and not ou.yalniz_kanca_suresi([ou.KANCA_KISALT])


def _kanca_sen():
    return {"format": "shorts", "kanca": "S1", "final": "S3", "cumleler": [
        {"id": "S1", "metin": "Bir imparatorluğun kaderini değiştiren o gün neden hâlâ tartışılıyor?", "amac": "kanca",
         "okunus": "eski"},
        {"id": "S2", "metin": "Ordular karşılaştı.", "amac": "olay"}, {"id": "S3", "metin": "İroni kaldı.", "amac": "final"}]}


def test_kanca_onarim_istemi_3_4_kelime():
    ist = ou.kanca_onarim_istemi(_kanca_sen())
    assert "3–4 KELİMEYE kısalt" in ist and "2.3 saniyenin altında" in ist and "üst sınır 2.8 sn" in ist
    assert "YALNIZCA kanca cümlesi (S1)" in ist and '"id": "S1"' in ist


def test_kanca_onarimi_yalniz_kancayi_degistirir():
    class G:
        def __init__(self, y):
            self.y, self.baglam = y, None

        def tamamla(self, istem, adim, b):
            self.baglam = b
            return json.dumps(self.y)
    g = G({"cumleler": [{"id": "S1", "metin": "Kim kazandı?"}]})
    o, h = ou.kanca_onar(g, _kanca_sen(), 2)
    assert h == [] and o["cumleler"][0]["metin"] == "Kim kazandı?" and "okunus" not in o["cumleler"][0]
    assert o["cumleler"][1:] == _kanca_sen()["cumleler"][1:] and g.baglam["bolum"] == "deneme2-onarim"
    assert ou.kanca_onar(G({"cumleler": [{"id": "S1", "metin": "bir iki üç dört beş"}]}), _kanca_sen(), 1)[1][0].endswith("(en çok 4)")
    assert "yalnız S1" in ou.kanca_onar(G({"cumleler": [{"id": "S2", "metin": "x"}]}), _kanca_sen(), 1)[1][0]


def test_senaryo_uret_kanca_hatasinda_hedefli_onarim(monkeypatch):
    from motor.uretim import senaryo_uretici
    monkeypatch.setattr(senaryo_uretici, "istem", lambda k, a, h: "TEMEL")
    monkeypatch.setattr(ou, "kaynak_ihtiyati_kurali", lambda a, b: "")
    monkeypatch.setattr(ou, "rol_adlarini_esle", lambda s, k: [])
    monkeypatch.setattr(ou, "gorsel_kurallari", lambda k, g: "")
    m = "kanca seslendirmesi 2.93 sn sürüyor (ölçülen); en çok 2.8 sn"
    monkeypatch.setattr(ou, "senaryo_denetle", lambda s, *a, **k: [] if len(s["cumleler"][0]["metin"].split()) <= 4
                        else [m, ou.KANCA_KISALT])
    adimlar = []

    class G:
        def tamamla(self, istem, adim, b):
            adimlar.append(b.get("bolum") if isinstance(b, dict) else None)
            if "Kısaltılacak kanca" in istem:
                return json.dumps({"cumleler": [{"id": "S1", "metin": "Kim kazandı?"}]})
            return json.dumps(_kanca_sen())
    s, gecmis = ou.senaryo_uret(G(), {"kimlik": "k-oto", "format": "shorts"}, {}, [])
    assert s["cumleler"][0]["metin"] == "Kim kazandı?" and len(gecmis) == 1
    assert gecmis[0]["hedefli_onarim"] == {"cumleler": ["S1"], "tur": "kanca", "hatalar": []}
    assert "deneme1-onarim" in adimlar
