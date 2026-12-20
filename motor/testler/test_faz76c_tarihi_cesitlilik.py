"""Faz-76C — tarihî varlık paketi + indirici, coğrafya/iklim çeşitlilik motoru, ana üretim hattı yönlendirmesi."""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from motor.sahne3d import cesitlilik, kurallar, render_blender, varlik_deposu as vd, yonetmen, yonlendirme

REPO = Path(__file__).resolve().parents[2]
ORNEK = REPO / "motor" / "uretim" / "ornekler"
BPY = importlib.util.find_spec("bpy") is not None and shutil.which("ffmpeg") is not None


def _indirici():
    sp = importlib.util.spec_from_file_location("otomatik_varlik_indir", REPO / "scripts" / "otomatik_varlik_indir.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# ------------------------------------------------------------------ 1. tarihî varlık paketi + indirici
def test_indirici_tarihi_liste_ve_cografya_dokulari():
    """Faz-76E: indirici yalnız gerçekçi (stilize/low-poly olmayan) kaynakları bağlar; kategoriler yeni düzende."""
    m = _indirici()
    ids = {x[1] for x in m.MODELLER}
    assert not ids & {"soldier_threejs", "xbot_threejs", "cesium_man", "horse_threejs"}       # modern/köşeli yok
    assert not any("quaternius" in i or "kenney" in i for i in ids)                         # stilize yok
    kat = {}
    for k, i, urller, _, ek in m.MODELLER:
        assert k in vd.KATEGORILER
        kat.setdefault(k, []).append(i)
        for url in ((urller,) if isinstance(urller, str) else urller):   # Faz-76F: aday bağlantı listesi
            assert url.startswith(("https://media.githubusercontent.com/", "https://raw.githubusercontent.com/"))
        assert not ek.get("stilize")
    assert "at_gercekci" in kat["hayvanlar"] and any("saray" in i for i in kat["mimari"])
    assert {"agac_karli_cam", "agac_palmiye", "cimen_obegi"} <= set(kat["doga"])
    assert set(m.DOKULAR) == {"bozkir_topragi", "islak_camur", "kar", "col_kumu", "kale_tasi", "koyu_ahsap",
                              "cimen_ortusu", "kaya_yuzeyi", "mermer"}
    assert set(m.YEREL_YEDEK) == set(m.DOKULAR)


def test_indirici_agsiz_yerel_onbellek_ve_durust_red(tmp_path, monkeypatch):
    m = _indirici()

    def kapali(*a, **k):
        raise OSError("ağ kapalı")
    monkeypatch.setattr(m, "json_al", kapali)
    r = {x["hedef"]: x for x in m.dokular(tmp_path)}
    for rol in ("bozkir_topragi", "col_kumu", "kale_tasi", "koyu_ahsap"):
        assert r[rol]["durum"] == "EKLENDI" and r[rol]["kaynak"] == "yerel_onbellek"
        assert (tmp_path / "dokular_pbr" / rol).is_dir()                       # rol adıyla kayıt
    for rol in ("kar", "islak_camur", "mermer"):                               # sahte doku yok: açık RED
        assert r[rol]["durum"] == "RED" and "ulaşılamadı" in r[rol]["hatalar"][0]


def test_eskiyi_temizle(tmp_path):
    m = _indirici()
    for g in ("insan/soldier_threejs.glb", "at/horse_threejs.glb"):
        (tmp_path / g).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / g).write_bytes(b"x")
    (tmp_path / "dokular_pbr" / "rocky_terrain_02").mkdir(parents=True)
    (tmp_path / "kayit.json").write_text(json.dumps({"varliklar": [{"id": "insan-soldier_threejs",
                                                                   "dosya": "insan/soldier_threejs.glb"}]}))
    sil = m.eskiyi_temizle(tmp_path)
    assert set(sil) == {"insan/soldier_threejs.glb", "at/horse_threejs.glb", "dokular_pbr/rocky_terrain_02"}
    assert vd.kayit_oku(tmp_path)["varliklar"] == []


def test_kutuphane_tarihi_ve_gecerli():
    assert vd.depo_denetle(dosya_kontrol=True) == []
    v = {x["id"]: x for x in vd.tara()}
    assert not any(k.endswith(("soldier_threejs", "xbot_threejs", "cesium_man", "horse_threejs")) for k in v)
    s = v["karakterler-sovalye_quaternius"]   # Faz-76E: kategorize klasörler
    assert s["iskelet"] and any("Walking" in a for a in s["animasyonlar"]) and s["stilize"]   # önizleme yedeği
    for at in ("hayvanlar-at_quaternius", "hayvanlar-beyaz_at_quaternius"):
        assert v[at]["iskelet"] and any("Gallop" in a for a in v[at]["animasyonlar"])   # rig'li, dörtnala
    assert sum(1 for x in v.values() if x["rol"] == "insan") >= 4
    assert sum(1 for x in v.values() if x["kategori"] == "silah_kusatma") >= 4
    assert {"dokular_pbr-bozkir_topragi", "dokular_pbr-col_kumu", "dokular_pbr-kale_tasi", "dokular_pbr-koyu_ahsap"} <= set(v)
    assert (vd.KOK / "mimari" / "Textures" / "colormap.png").exists()               # otağın dış dokusu


# ------------------------------------------------------------------ 2. çeşitlilik motoru
def test_bes_profil_ve_sinirlar():
    assert cesitlilik.PROFILLER == tuple(kurallar.ayar()["cesitlilik"]["profiller"])
    for p in cesitlilik.PROFILLER:
        for t in range(12):
            v = cesitlilik.sahne_varyasyonu(p, t)
            assert cesitlilik.denetle(v) == [], (p, t)
            assert v == cesitlilik.sahne_varyasyonu(p, t)                                   # belirlenimci
        assert cesitlilik.sahne_varyasyonu(p, 1)["anahtar"] != cesitlilik.sahne_varyasyonu(p, 2)["anahtar"]
    g = cesitlilik.sahne_varyasyonu("gece_baskini", 3)
    assert g["anahtar"]["tur"] == "ay" and g["mesale"] and g["anahtar"]["renk"][2] > g["anahtar"]["renk"][0]
    k = cesitlilik.sahne_varyasyonu("kis_seferi", 3)
    assert k["zemin_donusum"] == "kar_ortusu" and k["parcacik"]["yagis"] == "kar" and k["doku"]["zemin"][0] == "kar"
    f = cesitlilik.sahne_varyasyonu("kusatma_firtina", 3)
    assert f["zemin_donusum"] == "islaklik" and f["parcacik"]["yagis"] == "yagmur" and f["ruzgar_carpan"] > 1
    c = cesitlilik.sahne_varyasyonu("col_seferi", 3)
    assert c["doku"]["zemin"][0] == "col_kumu" and c["anahtar"]["renk"][2] < 0.3                # kızıl ışık
    assert set(c["at_tuy_renkleri"]) == {"yagiz", "kir", "doru", "al"}


def test_profil_secimi_ipucu_ve_tekrarsiz():
    assert cesitlilik.profil_sec(1, "Sarıkamış'ta karlı dağlarda donan ordu") == "kis_seferi"
    assert cesitlilik.profil_sec(1, "Ridaniye'de çöl sıcağında Memlükler") == "col_seferi"
    assert cesitlilik.profil_sec(1, "Gece baskınıyla ordugâh basıldı") == "gece_baskini"
    assert cesitlilik.profil_sec(1, "Fırtına altında kuşatma sürdü, surlar çamura gömüldü") == "kusatma_firtina"
    assert cesitlilik.profil_sec(1, "Malazgirt ovasında şafak") == "bozkir_safak"
    gecmis = []
    for t in range(5):                                       # ipucusuz ardışık 5 video: 5 farklı görünüm
        gecmis.append(cesitlilik.profil_sec(100 + t, "", gecmis))
    assert len(set(gecmis)) == 5
    assert {cesitlilik.profil_sec(t) for t in range(40)} == set(cesitlilik.PROFILLER)


@pytest.mark.parametrize("profil", cesitlilik.PROFILLER)
def test_her_profil_her_sette_anti_warband(profil):
    for s in ("acik_arazi", "kale_surlari", "saray_salonu"):
        t = yonetmen.sahne_tarifi(s, profil=profil, tohum=9)
        assert t["hatalar"] == [], (profil, s, t["hatalar"])
        assert t["cesitlilik"]["profil"] == profil
        assert all(c["denetim_tarifi"]["isiklar"][0]["kamera_aci_derece"] >= 120 for c in t["cekimler"])
    a = yonetmen.sahne_tarifi("acik_arazi", profil="kis_seferi", tohum=9)
    b = yonetmen.sahne_tarifi("acik_arazi", profil="col_seferi", tohum=9)
    assert a["isiklar"]["anahtar"]["renk"] != b["isiklar"]["anahtar"]["renk"]
    assert a["atmosfer"]["renk"] != b["atmosfer"]["renk"] and a["render"]["pozlama_ev"] != b["render"]["pozlama_ev"]


def test_profil_doku_tercihi_ve_yedek_isareti():
    k = render_blender.doku_sec(None, False, cesitlilik.sahne_varyasyonu("kis_seferi", 1)["doku"])
    assert k["zemin"]["tercih"] == "kar"
    assert k["zemin"]["yedek"] is (not (vd.KOK / "dokular_pbr" / "kar").is_dir())   # bulutta kar yok → yedek + örtü
    c = render_blender.doku_sec(None, False, cesitlilik.sahne_varyasyonu("col_seferi", 1)["doku"])
    assert c["zemin"]["id"] == "dokular_pbr-col_kumu" and c["zemin"]["yedek"] is False
    ins = [{"id": i} for i in ("insan-sovalye_quaternius", "insan-kral_quaternius", "insan-maceraci_quaternius",
                               "insan-koylu_asker_quaternius", "insan-ortacag_kadin_quaternius")]
    sav = {x["id"] for x in render_blender.kalabalik_insanlari("acik_arazi", ins)}
    assert sav == {"insan-sovalye_quaternius", "insan-maceraci_quaternius", "insan-koylu_asker_quaternius"}
    assert len(render_blender.kalabalik_insanlari("saray_salonu", ins)) == 5


# ------------------------------------------------------------------ 3. ana üretim hattı yönlendirmesi
def _plan_senaryo():
    plan = json.loads((ORNEK / "test_cekimi.json").read_text())
    c0 = plan["cekimler"][0]
    plan["cekimler"] = [dict(c0, id="K1", cumleler=["S1"]), dict(c0, id="K2", cumleler=["S2"]),
                        dict(c0, id="K3", cumleler=["S3"]), dict(c0, id="K4", cumleler=["S4"], tur="harita")]
    sen = {"cumleler": [{"id": "S1", "metin": "Ordu surları kuşattı; mancınıklar gece gündüz taş attı."},
                        {"id": "S2", "metin": "Sultan tahtında divanı topladı ve kararını verdi."},
                        {"id": "S3", "metin": "Süvariler meydan muharebesinde hücuma kalktı."},
                        {"id": "S4", "metin": "Ordu ovada ilerledi."}]}
    return plan, sen


def test_sahne_sinifi():
    assert yonlendirme.sahne_sinifi("İstanbul surları kuşatıldı") == "kale_surlari"
    assert yonlendirme.sahne_sinifi("Padişah divanda tahtına oturdu") == "saray_salonu"
    assert yonlendirme.sahne_sinifi("Akıncı süvarileri hücuma geçti") == "acik_arazi"
    assert yonlendirme.sahne_sinifi("Bir tüccar kervanla yola çıktı") is None


def test_yonlendirme_plani_ve_tablo(tmp_path):
    plan, sen = _plan_senaryo()
    y = yonlendirme.yonlendirme_plani(plan, sen, {"kimlik": "test"})
    assert {k: v["set"] for k, v in y["cekimler"].items()} == {"K1": "kale_surlari", "K2": "saray_salonu",
                                                                "K3": "acik_arazi"}
    assert any(a["cekim"] == "K4" for a in y["atlanan"])                               # harita çekimi yönlenmez
    assert y["atmosfer"] == "gece_baskini"                                               # "gece gündüz" ipucu
    assert len({v["atmosfer"] for v in y["cekimler"].values()}) == 1                      # video içinde tutarlı
    r = yonlendirme.yaz(tmp_path, plan, sen, {"kimlik": "test"})
    assert r["mod"] == "kapali" and "test" in r["neden"]                                # test/CPU → hızlı akış
    assert json.loads((tmp_path / yonlendirme.DOSYA).read_text())["cekimler"]["K2"]["set"] == "saray_salonu"


def test_mod_cpu_testte_kapali_final_acikca(monkeypatch):
    monkeypatch.delenv("MINI_DUNYA_SAHNE3D", raising=False)
    assert yonlendirme.mod()["mod"] == "kapali"
    monkeypatch.setenv("MINI_DUNYA_SAHNE3D", "kapali")
    assert yonlendirme.mod()["mod"] == "kapali"
    monkeypatch.setenv("MINI_DUNYA_SAHNE3D", "final")
    monkeypatch.setattr(yonlendirme, "blender_var", lambda: True)
    assert yonlendirme.mod()["mod"] == "final"
    monkeypatch.setattr(yonlendirme, "blender_var", lambda: False)
    assert yonlendirme.mod()["mod"] == "kapali"


def test_render_kancasi_cpu_eski_akis_gpu_sahne3d(tmp_path, monkeypatch):
    from motor.uretim import render
    plan, sen = _plan_senaryo()
    (tmp_path / "senaryo.json").write_text(json.dumps(sen))
    y = tmp_path / "cekim_plani.json"
    y.write_text(json.dumps(plan))
    # bu test yalnız yönlendirme kancasını sınar: (korunan) plan denetimi değişmez, burada geçmiş sayılır
    monkeypatch.setattr(render.plan_denetim, "denetle", lambda p: {"gecti": True, "hatalar": [], "uyarilar": [],
                                                                     "cekimler": {}})
    monkeypatch.delenv("MINI_DUNYA_SAHNE3D", raising=False)
    monkeypatch.delenv("GODOT_UYUMLULUK", raising=False)
    r = render.render(str(y), "K1", onbellek=False)                     # CPU/test: eski akış (Godot kapısı)
    assert r["durum"] == "REDDEDİLDİ" and "Godot" in r["neden"]
    monkeypatch.setenv("MINI_DUNYA_SAHNE3D", "final")
    monkeypatch.setattr(yonlendirme, "blender_var", lambda: True)
    monkeypatch.setenv("MOTOR_ONBELLEK", str(tmp_path / "onb"))
    from motor import ayar
    monkeypatch.setattr(ayar, "ONBELLEK", tmp_path / "onb")
    cagri = {}

    def sahte(set_adi, profil, **kw):
        cagri.update(kw, set=set_adi, profil=profil)
        v = Path(kw["cikti"]) / "final.mp4"
        v.parent.mkdir(parents=True, exist_ok=True)
        v.write_bytes(b"mp4")
        return {"durum": "TAMAM", "video": str(v), "kareler": list(range(1, 181)), "atmosfer": kw["atmosfer"]}
    monkeypatch.setattr(render_blender, "calistir", sahte)
    r = render.render(str(y), "K1", onbellek=False)
    assert r["durum"] == "TAMAM" and r["motor"] == "sahne3d" and r["sahne3d"]["set"] == "kale_surlari"
    assert cagri["profil"] == "final" and cagri["cozunurluk"] == plan["cozunurluk"] and cagri["fps"] == plan["fps"]
    assert r["olculen"]["kare"] == 180
    monkeypatch.setattr(render_blender, "calistir", lambda *a, **k: {"durum": "QA_RED", "qa": {"hatalar": ["x"]}})
    r = render.render(str(y), "K2", onbellek=False)
    assert r["durum"] == "HATA" and "sessiz geri düşüş yok" in r["neden"]


# ------------------------------------------------------------------ bpy: Object Info Random + gerçek önizleme
@pytest.mark.skipif(not BPY, reason="bpy/ffmpeg yok")
def test_object_info_random_at_tuyu_nesne_basina_farkli(tmp_path):
    betik = tmp_path / "rnd.py"
    betik.write_text(textwrap.dedent(f"""
        import bpy, sys
        sys.path.insert(0, {str(REPO)!r})
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 1
        sc.view_settings.view_transform = "Standard"
        sc.render.resolution_x, sc.render.resolution_y = 160, 20
        from motor.sahne3d import cesitlilik
        renk = list(cesitlilik.sahne_varyasyonu("bozkir_safak", 1)["at_tuy_renkleri"].values())
        m = bpy.data.materials.new("Main")
        nt = m.node_tree; b = nt.nodes["Principled BSDF"]
        em = nt.nodes.new("ShaderNodeEmission"); out = nt.nodes["Material Output"]
        oi = nt.nodes.new("ShaderNodeObjectInfo"); r = nt.nodes.new("ShaderNodeValToRGB")
        cr = r.color_ramp; cr.interpolation = "CONSTANT"
        while len(cr.elements) < 4: cr.elements.new(0.5)
        for i, (e, c) in enumerate(zip(cr.elements, renk)): e.position = i / 4; e.color = (*c, 1)
        nt.links.new(oi.outputs["Random"], r.inputs["Fac"]); nt.links.new(r.outputs["Color"], em.inputs["Color"])
        nt.links.new(em.outputs[0], out.inputs["Surface"])
        me = bpy.data.meshes.new("k"); me.from_pydata([(-.5,0,-.5),(.5,0,-.5),(.5,0,.5),(-.5,0,.5)], [], [(0,1,2,3)])
        me.materials.append(m)
        for i in range(16):
            o = bpy.data.objects.new(f"at_{{i}}", me); sc.collection.objects.link(o); o.location = (i - 7.5, 0, 0)
        cd = bpy.data.cameras.new("c"); cd.type = "ORTHO"; cd.ortho_scale = 16
        c = bpy.data.objects.new("c", cd); sc.collection.objects.link(c); c.location = (0, -5, 0)
        c.rotation_euler = (1.5708, 0, 0); sc.camera = c
        sc.render.filepath = {str(tmp_path / "r.png")!r}; bpy.ops.render.render(write_still=True)
    """))
    subprocess.run([sys.executable, str(betik)], check=True, capture_output=True, timeout=180)
    from PIL import Image
    im = Image.open(tmp_path / "r.png").convert("RGB")
    renkler = {im.getpixel((5 + 10 * i, 10)) for i in range(16)}
    assert len(renkler) >= 3, renkler          # aynı malzeme, nesne başına farklı tüy rengi


@pytest.mark.skipif(not BPY, reason="bpy/ffmpeg yok")
def test_gercek_tarihi_varliklarla_kis_seferi_onizlemesi(tmp_path):
    r = render_blender.calistir("acik_arazi", "onizleme", kare=6, cikti=tmp_path / "c", atmosfer="kis_seferi", tohum=11)
    assert r["durum"] == "TAMAM", json.dumps(r, ensure_ascii=False)[:2500]
    assert r["atmosfer"] == "kis_seferi" and r["qa"]["hatalar"] == []
    rp = json.loads(Path(r["rapor"]).read_text())
    assert rp["atmosfer_profili"]["profil"] == "kis_seferi" and rp["yagis"] == "kar"
    assert rp["zemin_donusum"]["tur"] == "kar_ortusu"
    g = rp["cesitlilik_golgelendirici"]
    # Faz-76F: gerçekçi şövalye tek dokulu malzeme (Paladin_MAT): giysi ya da zırh varyasyonundan biri uygulanır
    assert g["at_tuyu"] >= 1 and g["kumas"] + g["zirh"] >= 1   # Faz-76E: gerçekçi at tek tüy malzemesi olabilir
    # mızrak + kalkan takılı; yürü/koş/dur ya aktarıldı ya da (Faz-76F, mixamo şövalye) iskeletten üretildi
    assert rp["ekipman"]["takilan"] >= 2 and (rp.get("animasyon_aktarimi") or rp.get("insansi_dongu"))
    assert all(c["kaynak_turu"] != "test_proxy" for c in rp["karakterler"])
    # Faz-76E: gerçekçi at varsa yalnız o kullanılır (stilize atlarla karışık sürü yok); oto rig + eyere oturan binici
    atlar = [c for c in rp["karakterler"] if c["kategori"] == "at"]
    if (vd.KOK / "hayvanlar" / "at_gercekci.glb").exists():
        assert {c["id"] for c in atlar} == {"hayvanlar-at_gercekci"} and atlar[0]["oto_rig"]
    else:
        assert {c["id"] for c in atlar} == {"hayvanlar-at_quaternius", "hayvanlar-beyaz_at_quaternius"}
    # Faz-76D: key + rim ışığı, yumuşatma
    assert rp["isik_duzeni"]["anahtar"]["enerji"] > 0 and rp["isik_duzeni"]["kenar"]["enerji"] > 0
    assert rp["yumusatma"] and all(n >= 1 for n in rp["yumusatma"].values())
    assert "binici_kafa_olcegi" not in rp                                              # Faz-76E: 0.63 yaması kalktı
    assert rp["binici_eyer"] and all(abs(b["fark_m"]) <= 0.15 for b in rp["binici_eyer"])  # binici eyerde
