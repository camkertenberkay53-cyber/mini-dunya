"""Faz-76B — Çok Modlu 3D Sahne Yönetmeni çekirdeği: yönetmen planı (ritim, match-on-action, ters ışık, yakın yüz
yasağı), kalabalık dağıtıcı, QA kapısı, varlık seçimi, Godot hattı kapısı, final CLI ve (bpy varsa) test-proxy ile
6 karelik gerçek önizleme animatiği."""
from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

from motor.sahne3d import kurallar, onizleme, qa3d, render_blender, varlik_deposu as vd, yonetmen

SETLER = ("acik_arazi", "kale_surlari", "saray_salonu")
ORNEK = Path(__file__).resolve().parents[1] / "uretim" / "ornekler"


# ------------------------------------------------------------------ yönetmen: tarif, ritim, kamera, ışık
@pytest.mark.parametrize("set_adi", SETLER)
def test_tarif_anti_warband_kurallarindan_gecer(set_adi):
    t = yonetmen.sahne_tarifi(set_adi)
    aw = kurallar.ayar()["anti_warband"]
    assert t["hatalar"] == []
    for c in t["cekimler"]:
        assert c["lens_mm"] >= aw["lens"]["en_az_mm"] and c["f_stop"] <= aw["alan_derinligi"]["f_stop_en_cok"]
        assert c["mesafe_m"] >= aw["kadraj"]["en_az_kamera_ozne_mesafesi_m"]
        d = c["denetim_tarifi"]
        assert d["render"]["view_transform"] == "AgX" and d["render"]["motion_blur"] is True
        assert d["isiklar"][0]["kamera_aci_derece"] >= aw["isik"]["ters_isik_en_az_aci_derece"]   # ters ışık
        assert d["plan_turu"] not in aw["kadraj"]["yasak_plan_turleri"]
        if t["ozne"]["tur"] == "insan":
            assert d["ozne"]["kadraj_orani"] <= aw["kadraj"]["insan_ozne_en_cok_kadraj_orani"]
        assert {"ruzgar", "perde_ruzgari"} & set(d["fizik"]) and {"toz", "duman", "toz_huzmede"} & set(d["fizik"])


@pytest.mark.parametrize("sure", [4.0, 6.0, 8.0, 12.0])
def test_kurgu_ritmi_kirilmaya_dogru_daralir_ve_match_on_action(sure):
    t = yonetmen.sahne_tarifi("acik_arazi", sure_sn=sure)
    cs = t["cekimler"]
    kir = t["olaylar"]["kirilma"]
    assert cs[0]["tur"] == "genis" and cs[1]["tur"] == "omuz_ustu" and cs[-1]["tur"] == "kirilma_genis"
    assert cs[-1]["bas_kare"] == kir and cs[-1]["kesme_olayi"] == "kirilma"       # kesme tam kırılmada
    assert cs[1]["match_on_action"] and cs[1]["kesme_olayi"] == "adim"           # geniş → aksiyon içi: adım karesinde
    taban = kurallar.ayar()["kamera_yonetmeni"]["ritim"]["en_kisa_cekim_sn"] * t["fps"]
    once = [c["son_kare"] - c["bas_kare"] + 1 for c in cs if c["son_kare"] < kir]
    assert all(b <= a or b <= taban * 1.1 for a, b in zip(once, once[1:])), once
    assert once[0] > once[-1] and min(once) >= int(taban * 0.95)
    assert cs[0]["bas_kare"] == 1 and cs[-1]["son_kare"] == t["olaylar"]["toplam_kare"]
    assert all(a["son_kare"] + 1 == b["bas_kare"] for a, b in zip(cs, cs[1:]))     # boşluk/örtüşme yok


def test_kurgu_ritmi_saf_fonksiyon():
    k = yonetmen.kurgu_ritmi(6.0, 4.75, 2.2, 0.7, 0.68)
    uz = [b - a for a, b in zip([0.0] + k, k)]
    assert k[-1] == 4.75 and all(y < x for x, y in zip(uz, uz[1:]))
    assert yonetmen.olaya_kaydir(53, [46, 56, 66], 5) == 56 and yonetmen.olaya_kaydir(30, [46], 5) == 30


def test_el_kamerasi_takipte_guclu_ve_isik_geometrisi():
    t = yonetmen.sahne_tarifi("kale_surlari")
    g = next(c for c in t["cekimler"] if c["tur"] == "genis")["el_kamerasi"]["genlik_derece"]
    o = next(c for c in t["cekimler"] if c["tur"] == "omuz_ustu")["el_kamerasi"]["genlik_derece"]
    assert 0 < g < o <= 1.0
    yon = yonetmen.gunes_yonu(10)
    assert yon[1] < 0 and yon[2] < 0                                     # güneş +Y uzağında, kameraya doğru, alçak
    assert yonetmen.isik_kamera_acisi(yon, (0.0, 1.0)) > 160
    assert yonetmen.isik_kamera_acisi(yon, (0.0, -1.0)) < 30             # kameranın arkasından = düz ışık


def test_yakin_yuz_ve_kisa_mesafe_reddedilir():
    t = yonetmen.sahne_tarifi("saray_salonu")
    d = json.loads(json.dumps(t["cekimler"][1]["denetim_tarifi"]))
    d["plan_turu"] = "yakin"
    d["kamera"]["mesafe_m"] = 3.0
    d["ozne"]["kadraj_orani"] = 0.8
    h = " | ".join(kurallar.cekim_denetle(d))
    assert "yakın yüz" in h and "mesafesi" in h and "kadrajın" in h
    t["cekimler"][1]["mesafe_m"] = 3.0
    assert any("yakın yüz riski" in x for x in qa3d.on_denetim(t, "onizleme"))


def test_anahtar_kareler_her_cekimi_ve_kirilmayi_kapsar():
    t = yonetmen.sahne_tarifi("acik_arazi")
    for n in (6, 12, 15):
        k = yonetmen.anahtar_kareler(t, n)
        assert len(k) == n and k == sorted(set(k)) and 1 <= k[0] and k[-1] <= t["olaylar"]["toplam_kare"]
        assert t["olaylar"]["kirilma"] in k
        for c in t["cekimler"]:
            assert any(c["bas_kare"] <= f <= c["son_kare"] for f in k), (n, c["tur"])


# ------------------------------------------------------------------ kalabalık
def test_kalabalik_klon_yok_komsu_farkli_zaman_kaymali():
    p = yonetmen.kalabalik_plani(4, 7, ["a", "b", "c"], tohum=3)
    assert len(p) == 28 and yonetmen.kalabalik_denetle(p) == []
    assert len({x["zaman_kaydirma"] for x in p}) >= 6 and len({x["olcek"] for x in p}) > 10
    k = kurallar.ayar()["kalabalik"]
    assert all(k["yukseklik_olcek"][0] <= x["olcek"] <= k["yukseklik_olcek"][1] for x in p)
    with pytest.raises(ValueError):
        yonetmen.kalabalik_plani(2, 2, ["a", "b", "a"])                      # < 3 varyant
    kotu = [dict(x, varyant="a") for x in p]
    assert any("komşu aynı" in h for h in yonetmen.kalabalik_denetle(kotu))
    sabit = [dict(x, zaman_kaydirma=0) for x in p]
    assert any("zaman kaydırma" in h for h in yonetmen.kalabalik_denetle(sabit))


def test_saray_muhafizlari_koridora_donuk_iki_sira():
    ins = [{"id": f"insan-{c}"} for c in "abc"]
    p = render_blender.kalabalik_plani("saray_salonu", ins, 76, True)
    sol = [x for x in p if x["x"] < 0]
    sag = [x for x in p if x["x"] > 0]
    assert len(sol) == len(sag) == 5
    assert all(-100 < x["donus_derece"] < -80 for x in sol) and all(80 < x["donus_derece"] < 100 for x in sag)
    assert yonetmen.kalabalik_denetle(p) == []


# ------------------------------------------------------------------ varlık seçimi + QA kapısı
def test_doku_rolleri_kutuphaneden_ve_eksikse_red(tmp_path):
    d = render_blender.doku_sec(None, False)
    assert {"zemin", "tas", "ahsap"} <= set(d) <= {"zemin", "tas", "ahsap", "cimen", "kaya"}   # Faz-76E: cimen/kaya isteğe bağlı
    for rol in d.values():
        assert {"albedo", "normal", "roughness"} <= set(rol)
        assert Path(rol["albedo"]).exists() and Path(rol["roughness"].split("#")[0]).exists()
    with pytest.raises(ValueError):
        render_blender.doku_sec(tmp_path, False)


def test_on_denetim_final_proxy_yasak_ve_kutuphane_hazir():
    t = yonetmen.sahne_tarifi("acik_arazi")
    assert qa3d.on_denetim(t, "onizleme") == []                    # önizleme: depodaki GLB + PBR yeterli
    # Faz-76E: final yalnız gerçekçi (stilize olmayan) insan/mızrak kabul eder → eksik açıkça raporlanır
    fh = qa3d.on_denetim(t, "final")
    assert fh == [] or any("insan" in h for h in fh)
    assert any("test proxy" in h for h in qa3d.on_denetim(t, "final", test_modu=True))
    t["cekimler"][1]["match_on_action"] = False
    assert any("match-on-action" in h for h in qa3d.on_denetim(t, "onizleme"))


def _sahte_rapor(set_adi="acik_arazi"):
    return {"render": {"view_transform": "AgX", "look": "AgX - Medium High Contrast", "pozlama_ev": -0.9,
                       "cozunurluk": onizleme.profil("onizleme")["cozunurluk"], "hareket_bulanikligi": False},
            "karakterler": [{"id": "insan-a", "kategori": "insan", "kaynak_turu": "modelleme"}],
            "kameralar": [{"ad": "k1", "lens_mm": 135.0, "f_stop": 4.0, "dof": True},
                          {"ad": "k2", "lens_mm": 85.0, "f_stop": 2.8, "dof": True}],
            "markerlar": [{"kare": 1, "kamera": "k1"}, {"kare": 56, "kamera": "k2"}],
            "kareler": [{"kare": f, "kamera": "k1", "lens_mm": 135.0, "gunes_kamera_aci": 150.0,
                         "ozne_kadraj_orani": 0.3, "ozne_derinlik_m": 30.0} for f in (1, 70)],
            "hacim_kutusu": {"yogunluk": 0.004}, "ruzgar": [{"guc": 9}], "kumas": [{"ad": "s"}],
            "parcacik": [{"ad": "toynak_tozu"}, {"ad": "carpisma_kivilcim"}],
            "kalabalik": [{"id": "abc"[(c + 2 * r) % 3], "anim": "Walk", "satir": r, "sutun": c, "zaman_kaydirma": r + c}
                          for r in range(2) for c in range(3)]}


def _kareler(d: Path, parlak=False):
    import numpy as np
    from PIL import Image
    W, H = onizleme.profil("onizleme")["cozunurluk"]
    for i, f in enumerate((1, 70)):
        y = np.linspace(0, 1, H)[:, None] * np.ones((1, W))
        a = (0.95 + 0.05 * y) if parlak else (0.08 + 0.5 * y * (0.7 + 0.3 * i))
        Image.fromarray((np.clip(np.stack([a] * 3, -1), 0, 1) * 255).astype("uint8")).save(d / f"kare_{f:04d}.png")


def test_son_denetim_gercek_olgulari_ve_goruntuyu_olcer(tmp_path):
    t = yonetmen.sahne_tarifi("acik_arazi")
    _kareler(tmp_path)
    r = qa3d.son_denetim(_sahte_rapor(), tmp_path, None, "onizleme", t)
    assert r["hatalar"] == [], r["hatalar"]
    kotu = _sahte_rapor()
    kotu["kameralar"][1]["lens_mm"] = 35.0
    kotu["kareler"][0]["gunes_kamera_aci"] = 60.0
    kotu["kareler"][1]["ozne_derinlik_m"] = 2.5
    kotu["ruzgar"] = []
    kotu["hacim_kutusu"] = {}
    h = " | ".join(qa3d.son_denetim(kotu, tmp_path, None, "onizleme", t)["hatalar"])
    for parca in ("lens 35", "ters ışık yok", "yakın yüz riski", "rüzgâr", "hacimsel"):
        assert parca in h, parca
    parlak = tmp_path / "p"
    parlak.mkdir()
    _kareler(parlak, parlak=True)
    h = " | ".join(qa3d.son_denetim(_sahte_rapor(), parlak, None, "onizleme", t)["hatalar"])
    assert "high-key" in h and "kırpılma" in h
    f = _sahte_rapor()
    f["render"]["cozunurluk"] = onizleme.profil("final")["cozunurluk"]
    h = " | ".join(qa3d.son_denetim(f, tmp_path, None, "final", t)["hatalar"])
    assert "motion blur" in h


def test_profiller_ve_butce_plani_durust():
    o = onizleme.profil_plani("onizleme", 6.0)
    a, b = onizleme.profil("onizleme")["anahtar_kare"]
    assert a <= len(o["kareler"]) <= b and o["butce_icinde"] is (o["tahmini_sn"] <= 30)
    f = onizleme.profil_plani("final", 6.0)
    assert f["kip"] == "tam_hareket" and len(f["kareler"]) == 144
    fp = onizleme.profil("final")
    assert fp["hareket_bulanikligi"] and fp["hacim_golge"] and fp["fps"] == 24 and fp["cozunurluk"] == [1080, 1920]
    assert kurallar.ayar()["motor"] == {"ad": "BLENDER_EEVEE", "view_transform": "AgX",
                                        "look": "AgX - Medium High Contrast", "godot_uyumluluk_hatti": "kapali"}


# ------------------------------------------------------------------ eski Godot hattı kapısı + final CLI
def test_godot_uyumluluk_hatti_varsayilan_kapali(tmp_path, monkeypatch):
    from motor.uretim import render
    monkeypatch.delenv("GODOT_UYUMLULUK", raising=False)
    assert render.godot_uyumluluk_acik() is False
    plan = json.loads((ORNEK / "test_cekimi.json").read_text())
    y = tmp_path / "p.json"
    y.write_text(json.dumps(plan))
    r = render.render(str(y), plan["cekimler"][0]["id"], onbellek=False)
    assert r["durum"] == "REDDEDİLDİ" and "Godot" in r["neden"] and "render_blender" in r["hatalar"][0]
    monkeypatch.setenv("GODOT_UYUMLULUK", "1")
    assert render.godot_uyumluluk_acik() is True


def test_final_cli_gpusuz_reddeder(monkeypatch, capsys):
    from motor.sahne3d import final_cli
    monkeypatch.setattr(final_cli, "gpu_var", lambda: {"var": False})
    assert final_cli.main(["--set", "acik_arazi"]) == 2
    assert "GPU bulunamadı" in capsys.readouterr().out


def test_blender_komutu_ikili_ya_da_modul(monkeypatch, tmp_path):
    monkeypatch.setenv("MINI_DUNYA_BLENDER", "/opt/blender/blender")
    k = render_blender.blender_komutu(tmp_path / "is.json")
    assert k[:3] == ["/opt/blender/blender", "-b", "--factory-startup"] and k[-2] == "--"
    monkeypatch.delenv("MINI_DUNYA_BLENDER")
    if importlib.util.find_spec("bpy"):
        assert render_blender.blender_komutu(tmp_path / "is.json")[1].endswith("blender_sahne.py")


# ------------------------------------------------------------------ gerçek bpy: test proxy + 6 karelik animatik
BPY = importlib.util.find_spec("bpy") is not None and shutil.which("ffmpeg") is not None


@pytest.mark.skipif(not BPY, reason="bpy/ffmpeg yok")
def test_proxy_ile_6_karelik_onizleme_animatigi(tmp_path):
    from motor.sahne3d import test_proxy
    kok = tmp_path / "kutuphane"
    test_proxy.kutuphane_kur(kok)
    assert vd.set_hazir_mi("acik_arazi", kok, test_modu=True)["hazir"]
    assert all("test vekili" in " ".join(vd.varlik_denetle(v, kok)) for v in vd.tara(kok)
               if v["rol"] in ("insan", "at"))                              # proxy üretimde reddedilir
    r = render_blender.calistir("acik_arazi", "onizleme", kare=6, cikti=tmp_path / "cikti", kok=kok, test_modu=True)
    assert r["durum"] == "TAMAM", json.dumps(r, ensure_ascii=False)[:3000]
    assert len(r["kareler"]) == 6 and r["qa"]["hatalar"] == []
    v = r["qa"]["video"]
    assert v["fps"] == 24.0 and abs(v["sure_sn"] - 6.0) <= 0.35 and [v["genislik"], v["yukseklik"]] == [288, 512]
    rp = json.loads(Path(r["rapor"]).read_text())
    assert rp["render"]["view_transform"] == "AgX" and rp["render"]["motor"] == "BLENDER_EEVEE"
    assert len(rp["markerlar"]) == 4 and {c["tur"] for c in rp["kameralar"]} >= {"genis", "omuz_ustu"}
    assert all(c["lens_mm"] >= 85 and c["dof"] and c["f_stop"] <= 4 for c in rp["kameralar"])
    assert all(k["gunes_kamera_aci"] >= 120 for k in rp["kareler"])
    assert rp["ruzgar"] and rp["kumas"] and {"toynak_tozu", "carpisma_kivilcim"} <= {p["ad"] for p in rp["parcacik"]}
    assert all(c["kaynak_turu"] == "test_proxy" for c in rp["karakterler"])
    yaya = [k for k in rp["kalabalik"] if not k.get("suvari")]
    assert len({k["id"] for k in yaya}) >= 3 and len({k["zaman_kaydirma"] for k in yaya}) > 3
    assert sum(1 for k in rp["kalabalik"] if k.get("suvari")) == 5


# ------------------------------------------------------------------ varlık ekleme + otomatik indirici (ağsız)
def test_varlik_ekle_lisanssiz_kabul_bozuk_dosya_red(tmp_path):
    from motor.sahne3d import gltf_bilgi, varlik_ekle
    asker = vd.KOK / "karakterler" / "sovalye_quaternius.glb"   # Faz-76E: kategorize klasör
    oz = gltf_bilgi.ozet(asker)
    assert oz["iskelet"] and all(any(k in a for a in oz["animasyonlar"]) for k in ("Walking", "Run", "Idle"))
    r = varlik_ekle.ekle(asker, "karakterler", tmp_path, "asker_test")
    assert r["durum"] == "EKLENDI", r
    v = next(x for x in vd.kayit_oku(tmp_path)["varliklar"] if x["id"] == "karakterler-asker_test")
    assert len(v["sha256"]) == 64 and not v.get("lisans")                 # lisans alanı gerekmez
    bozuk = tmp_path / "bozuk.glb"
    bozuk.write_bytes(b"degil-gltf" * 10)
    r = varlik_ekle.ekle(bozuk, "karakterler", tmp_path, "bozuk")
    assert r["durum"] == "RED" and not (tmp_path / "karakterler" / "bozuk.glb").exists()


def _indirici():
    sp = importlib.util.spec_from_file_location("otomatik_varlik_indir",
                                                Path(__file__).resolve().parents[2] / "scripts" / "otomatik_varlik_indir.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def test_indirici_api_cozumleme_ve_ag_kapaliyken_yerel_onbellek(tmp_path, monkeypatch):
    m = _indirici()
    api = {"Diffuse": {"2k": {"jpg": {"url": "https://dl.polyhaven.org/a_diff_2k.jpg"}}},
           "nor_gl": {"2k": {"jpg": {"url": "https://dl.polyhaven.org/a_nor_gl_2k.jpg"}}},
           "Rough": {"2k": {"jpg": {"url": "https://dl.polyhaven.org/a_rough_2k.jpg"}}}}
    assert set(m.ph_haritalar(api)) == {"albedo", "normal", "roughness"}

    def kapali(*a, **k):
        raise OSError("ağ kapalı")
    monkeypatch.setattr(m, "json_al", kapali)
    sonuc = m.dokular(tmp_path)   # Faz-76E: 9 rol; önbellekte karşılığı olmayan (kar, çamur, mermer) açık RED
    ek = [r for r in sonuc if r["durum"] == "EKLENDI"]
    assert len(ek) == 6 and all(r["kaynak"] == "yerel_onbellek" for r in ek)
    assert {r["hedef"] for r in sonuc if r["durum"] == "RED"} == {"kar", "islak_camur", "mermer"}
    assert all("api_hatasi" in r for r in sonuc)                       # sessiz değil: API hatası raporda
    assert {"zemin", "tas", "ahsap"} <= set(render_blender.doku_sec(tmp_path, False))
