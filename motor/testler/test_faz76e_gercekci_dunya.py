"""Faz-76E — fotogerçekçi dünya: kategorize kütüphane, rol sistemi, final'de stilize/ilkel yasağı, gerçekçi indirici
(zaten var olanı indirmez), yerel tarayıcı, deniz savaşı seti (Ocean + gemi), eyere oturan binici, Colab Drive önbelleği.

Ağ gerektirmez. Tek Blender çalıştırması: test vekili gemiyle 4 karelik deniz önizlemesi (~30 sn)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from motor.sahne3d import qa3d, render_blender, test_proxy, yonetmen, yonlendirme
from motor.sahne3d import varlik_deposu as vd

KOK = Path(__file__).resolve().parents[2]
BS = (KOK / "motor" / "sahne3d" / "blender_sahne.py").read_text()


def _gemi_glb(hedef: Path, tmp: Path) -> Path:
    """Test vekili gemiyi üretip istenen ada taşır (proxy_gemi kütüphane köküne yazar)."""
    yol = test_proxy.proxy_gemi(tmp / "_uret")
    hedef.parent.mkdir(parents=True, exist_ok=True)
    yol.rename(hedef)
    return hedef


def _yukle(ad: str):
    sp = importlib.util.spec_from_file_location(ad, KOK / "scripts" / f"{ad}.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


# ------------------------------------------------------------------ 1. klasör yapısı + rol sistemi
def test_kategorize_klasorler_ve_roller():
    for k in ("karakterler", "hayvanlar", "mimari", "deniz_gemi", "silah_kusatma", "doga"):
        assert k in vd.KATEGORILER and (vd.KOK / k).is_dir()
    assert vd.rol_bul("hayvanlar", "Horse") == "at" and vd.rol_bul("hayvanlar", "fox") == "hayvan"
    assert vd.rol_bul("mimari", "saray_sponza") == "saray" and vd.rol_bul("mimari", "castle_wall") == "sur"
    assert vd.rol_bul("mimari", "kule_1") == "kule" and vd.rol_bul("mimari", "gate") == "kapi"
    assert vd.rol_bul("silah_kusatma", "bronze_cannon") == "top" and vd.rol_bul("silah_kusatma", "kilic") == "kilic"
    assert vd.rol_bul("silah_kusatma", "spear_long") == "mizrak" and vd.rol_bul("silah_kusatma", "banner") == "sancak"
    assert vd.rol_bul("doga", "WhiteOakTree") == "agac" and vd.rol_bul("doga", "boulder_01") == "kaya"
    assert vd.rol_bul("deniz_gemi", "kadirga") == "gemi" and vd.rol_bul("karakterler", "x") == "insan"


def test_elle_eklenen_glb_otomatik_taninir(tmp_path):
    _gemi_glb(tmp_path / "deniz_gemi" / "benim_kadirgam.glb", tmp_path / "t")   # kayıt yok, yalnız klasöre bırakıldı
    v = {x["id"]: x for x in vd.tara(tmp_path)}
    assert v["deniz_gemi-benim_kadirgam"]["rol"] == "gemi"
    assert vd.rol_varliklari("gemi", tmp_path)[0]["id"] == "deniz_gemi-benim_kadirgam"


def test_eski_yapidan_tasima(tmp_path):
    for g in ("insan/a.glb", "at/b.glb", "yapi/sur.glb", "silah_ekipman/kilic.glb", "dogal/kaya.glb"):
        (tmp_path / g).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / g).write_bytes(b"x")
    (tmp_path / "kayit.json").write_text(json.dumps({"varliklar": [
        {"id": "insan-a", "kategori": "insan", "dosya": "insan/a.glb", "stilize": True}]}))
    vd.eski_yapidan_tasi(tmp_path)
    for g in ("karakterler/a.glb", "hayvanlar/b.glb", "mimari/sur.glb", "silah_kusatma/kilic.glb", "doga/kaya.glb"):
        assert (tmp_path / g).exists(), g
    k = vd.kayit_oku(tmp_path)["varliklar"][0]
    assert k["id"] == "karakterler-a" and k["kategori"] == "karakterler" and k["dosya"] == "karakterler/a.glb"
    assert k["stilize"]                                                         # ek alanlar korunur
    vd.eski_yapidan_tasi(tmp_path)                                              # tekrar çağrı güvenli
    assert (tmp_path / "karakterler" / "a.glb").exists()


def test_final_stilize_reddeder_onizleme_kabul_eder():
    v = {"id": "karakterler-k", "kategori": "karakterler", "dosya": "karakterler/k.glb", "iskelet": True,
         "animasyonlar": ["Walk"], "stilize": True, "kaynak_turu": "modelleme"}
    assert vd.varlik_denetle(v) == []
    assert any("stilize" in h for h in vd.varlik_denetle(v, final=True))
    at = {"id": "hayvanlar-h", "kategori": "hayvanlar", "dosya": "hayvanlar/horse.glb", "iskelet": False,
          "animasyonlar": []}
    assert any("hareketsiz" in h for h in vd.varlik_denetle(at))
    assert vd.varlik_denetle(dict(at, oto_rig="dortayakli"), final=True) == []   # statik gerçekçi at: oto rig
    eski = {"id": "insan-01", "kategori": "insan", "dosya": "insan/a.glb", "iskelet": True, "animasyonlar": ["W"]}
    assert vd.varlik_denetle(eski) == []                                         # eski kayıt geriye uyumlu


def test_final_eksik_gercekci_varlikta_acik_hata():
    """Kütüphanede yalnız stilize insan/mızrak var: final hazır değildir ve eksik rol adıyla söylenir."""
    for set_adi, rol in (("acik_arazi", "insan"), ("saray_salonu", "insan")):
        h = vd.set_hazir_mi(set_adi, final=True)
        if not vd.rol_varliklari(rol, final=True):
            assert not h["hazir"] and rol in h["eksik"]
    if not vd.rol_varliklari("gemi", final=True):
        assert "gemi" in vd.set_hazir_mi("deniz_savasi", final=True)["eksik"]
    # çağrı düzeyi: final render başlamadan reddedilir (sessiz ilkel blok yok)
    if not vd.rol_varliklari("insan", final=True):
        r = render_blender.calistir("acik_arazi", "final", kare=1, cikti=Path("/tmp/f76e_red"))
        assert r["durum"] == "REDDEDİLDİ" and any("insan" in h for h in r["hatalar"])
    # önizleme mevcut kütüphaneyle hazırdır
    assert vd.set_hazir_mi("acik_arazi")["hazir"]


def test_blender_sahne_final_korumalari_ve_kafa_yamasi_kalkti():
    assert "binici_kafa_olcegi" not in BS and "kafa_olcek" not in BS and "0.63" not in BS
    assert "def ilkel_yasak" in BS and "def metrik_olcek" in BS and "def binici_dogrula" in BS
    assert "def deniz_kur" in BS and '"OCEAN"' in BS and "def yesillik_dagit" in BS and "def arazi_malzemesi" in BS
    assert 'displacement_method' in BS or "ShaderNodeDisplacement" in BS
    # final'de kodla çizilen yer tutucu yalnız ilkel_yasak'tan geçerek (FINAL ise hata) oluşabilir
    assert BS.count("ilkel_yasak(") >= 4


def test_cycles_ayarlari_degismedi():   # commit 3aaf783 (T4 hız/denoiser/ışık) korunur
    from motor.sahne3d import kurallar
    c = kurallar.ayar().get("cycles") or {}
    assert c, "cycles bölümü yok"
    assert "def anahtar_ve_kenar_isigi" in BS and "OPTIX" in BS


# ------------------------------------------------------------------ 2. indirici + yerel tarayıcı
def test_indirici_gercekci_ve_zaten_var_olani_indirmez(tmp_path, monkeypatch):
    m = _yukle("otomatik_varlik_indir")
    assert all(not e.get("stilize") for *_, e in m.MODELLER)
    assert {"top", "kilic", "kalkan", "sancak", "gemi", "kaya", "cali"} <= set(m.PH_MODEL_ROLLERI)
    assert any("gemi" in k for k in m.ELLE_GEREKEN) and any("karakter" in k for k in m.ELLE_GEREKEN)
    assert "displacement" in m.DOSYA_ADI                                        # 2K PBR + displacement
    # var olan model: ağa hiç gidilmez
    kat, vid = m.MODELLER[0][0], m.MODELLER[0][1]
    _gemi_glb(tmp_path / kat / f"{vid}.glb", tmp_path / "t")
    cagri = []
    monkeypatch.setattr(m, "indir", lambda *a, **k: cagri.append(a) or (_ for _ in ()).throw(OSError("ağ yok")))
    monkeypatch.setattr(m, "json_al", lambda *a, **k: (_ for _ in ()).throw(OSError("ağ yok")))
    r = {x["hedef"]: x for x in m.modeller(tmp_path)}
    assert r[vid]["kaynak"] == "ZATEN_VAR"
    assert not any(str(vid) in str(a) for a in cagri)


def test_yerel_tarayici_kopyalar_ve_tekrarlamaz(tmp_path):
    t = _yukle("yerel_varlik_tara")
    assert t.kategori_tahmin(Path("Downloads/ottoman_galley.glb")) == "deniz_gemi"
    assert t.kategori_tahmin(Path("x/medieval_knight_rigged.glb")) == "karakterler"
    assert t.kategori_tahmin(Path("x/bronze_cannon.glb")) == "silah_kusatma"
    assert t.kategori_tahmin(Path("x/arabian_horse.glb")) == "hayvanlar"
    assert t.kategori_tahmin(Path("x/castle_wall_tower.glb")) == "mimari"
    assert t.kategori_tahmin(Path("x/oak_tree_01.glb")) == "doga"
    assert t.kategori_tahmin(Path("x/qwerty.glb")) is None
    ind = tmp_path / "Downloads"
    _gemi_glb(ind / "venedik_galley.glb", tmp_path / "t1")
    _gemi_glb(ind / "bilinmeyen_xyz.glb", tmp_path / "t2")
    (ind / "bilinmeyen_xyz.glb").write_bytes((ind / "bilinmeyen_xyz.glb").read_bytes() + b" ")   # farklı içerik
    kok = tmp_path / "lib"
    s = t.tara([ind], kok)
    assert [k["kategori"] for k in s["kopyalanan"]] == ["deniz_gemi"]
    assert s["siniflanamadi"] and (kok / "deniz_gemi" / "venedik_galley.glb").exists()
    s2 = t.tara([ind], kok)
    assert not s2["kopyalanan"] and s2["zaten_var"]                              # aynı içerik ikinci kez yok


def test_colab_drive_onbellegi():
    nb = json.loads((KOK / "colab" / "sahne3d_final.ipynb").read_text())
    kod = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")
    assert "/content/drive/MyDrive/mini-dunya-assets" in kod and "drive.mount" in kod
    assert kod.count("--ignore-existing") >= 2 and "DRIVE_ONBELLEK = False" in kod   # isteğe bağlı, iki yönlü
    assert "otomatik_varlik_indir.py" in kod and "--cycles-gpu" in kod
    i_drive = kod.index("drive.mount")
    assert i_drive < kod.index("otomatik_varlik_indir.py")                      # önce önbellek, sonra indirici


# ------------------------------------------------------------------ 3. deniz savaşı seti
def test_deniz_yonlendirme_ve_tarif():
    assert yonlendirme.sahne_sinifi("Preveze'de donanma haçlı filosunu bozdu") == "deniz_savasi"
    assert yonlendirme.sahne_sinifi("Otlukbeli'nde süvari hücumu") == "acik_arazi"
    t = yonetmen.sahne_tarifi("deniz_savasi")
    assert t["set"] == "deniz_savasi" and t["ozne"]["tur"] == "gemi"


def test_deniz_onizleme_proxy_gemi(tmp_path):
    kok = tmp_path / "lib"
    test_proxy.kutuphane_kur(kok)
    assert vd.set_hazir_mi("deniz_savasi", kok, test_modu=True)["hazir"]
    r = render_blender.calistir("deniz_savasi", "onizleme", kare=4, cikti=tmp_path / "c", kok=kok, test_modu=True,
                                atmosfer="bozkir_safak", tohum=5)
    assert r["durum"] == "TAMAM", json.dumps(r, ensure_ascii=False)[:2500]
    rp = json.loads(Path(r["rapor"]).read_text())
    assert rp["deniz"]["kopuk"] and rp["deniz"]["ior"] == pytest.approx(1.333)
    g = [x for x in rp["statik_modeller"] if x["rol"] == "gemi"]
    assert g and g[0]["taban_z"] == 0.0 and max(g[0]["boyut_m"][:2]) == pytest.approx(30.0, abs=0.5)
    assert g[0]["boyut_m"][1] >= g[0]["boyut_m"][0]                              # uzun eksen +Y
    assert not rp.get("kalabalik")
