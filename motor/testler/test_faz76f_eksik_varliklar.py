"""Faz-76F — eksik üç varlığın (zırhlı asker/şövalye, mızrak, yelkenli tarihî gemi) otomasyonu: girişsiz GitHub LFS
kaynakları + ulaşılamazsa Blender üretim yedeği; dört setin final ön denetimi; insansı yürü/koş/dur döngüsü.

Ağ gerektirmez (indirme taklit edilir). Blender: üretim yedeği 3 model × 64 px doku (~30 sn)."""
from __future__ import annotations

import importlib.util
import io
import json
import struct
from pathlib import Path

import numpy as np
import pytest

from motor.sahne3d import gltf_bilgi, qa3d, render_blender, yonetmen
from motor.sahne3d import varlik_deposu as vd

KOK = Path(__file__).resolve().parents[2]
BS = (KOK / "motor" / "sahne3d" / "blender_sahne.py").read_text()


def _yukle(ad: str):
    sp = importlib.util.spec_from_file_location(ad, KOK / "scripts" / f"{ad}.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def _glb_goruntu_ortalamalari(yol: Path) -> list[float]:
    from PIL import Image
    b = yol.read_bytes()
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    ikili = b[20 + jl + 8:]
    out = []
    for im in j.get("images", []):
        bv = j["bufferViews"][im["bufferView"]]
        o = bv.get("byteOffset", 0)
        out.append(float(np.asarray(Image.open(io.BytesIO(ikili[o:o + bv["byteLength"]]))).mean()) / 255)
    return out


# ------------------------------------------------------------------ 1. indirici kaynakları
def test_indirici_uc_eksik_rol_ve_yedek_tanimli():
    m = _yukle("otomatik_varlik_indir")
    roller = {}
    for k, i, urller, _, ek in m.MODELLER:
        urller = (urller,) if isinstance(urller, str) else urller
        assert all(u.startswith("https://") for u in urller)
        roller.setdefault(k, []).append((i, urller, ek))
    assert any("sovalye" in i for i, *_ in roller["karakterler"])
    assert any(e.get("rol") == "mizrak" for *_, e in roller["silah_kusatma"])
    assert any(e.get("rol") == "gemi" for *_, e in roller["deniz_gemi"])
    assert any(e.get("rol") == "top" for *_, e in roller["silah_kusatma"])                # kale: top
    assert any(e.get("rol") == "kaya" for *_, e in roller["doga"])                        # kale: gülle kayası
    assert m.URETIM_YEDEGI == {"insan": "karakterler", "mizrak": "silah_kusatma", "gemi": "deniz_gemi"}
    assert m.ELLE_GEREKEN == {}                                                           # elle iş kalmadı
    assert "uretim_yedek" in vd.KAYNAK_TURLERI


@pytest.mark.skipif(not (vd.KOK / "deniz_gemi" / "kalyon_nao_victoria.glb").exists(),
                    reason="indirilen modeller yok (önce scripts/otomatik_varlik_indir.py)")
def test_dort_set_final_on_denetimden_gecer():
    for s in ("acik_arazi", "kale_surlari", "saray_salonu", "deniz_savasi"):
        assert vd.set_hazir_mi(s, final=True) == {"hazir": True, "eksik": []}, s
        assert qa3d.on_denetim(yonetmen.sahne_tarifi(s), "final") == [], s
    v = render_blender.varlik_sec(None, False, final=True)
    assert v["insan"] and all(not x.get("stilize") for x in v["insan"] + v["at"])
    for rol in ("mizrak", "gemi", "top", "kaya", "agac", "saray"):
        assert v.get(rol), rol
    k = {x["id"]: x for x in vd.tara()}["karakterler-sovalye_zirhli"]
    assert k["iskelet"] and not k.get("stilize")


@pytest.mark.skipif(not (vd.KOK / "deniz_gemi" / "kalyon_nao_victoria.glb").exists(),
                    reason="indirilen modeller yok (önce scripts/otomatik_varlik_indir.py)")
@pytest.mark.parametrize("set_adi,atmosfer", [("acik_arazi", "bozkir_safak"), ("kale_surlari", "kusatma_firtina"),
                                              ("saray_salonu", "gece_baskini"), ("deniz_savasi", "bozkir_safak")])
def test_final_sahne_kurulumu_eksiksiz(tmp_path, set_adi, atmosfer):
    """FINAL profilde tam sahne kurulumu (render yok): eksik varlık / ilkel yer tutucu / stilize / eyer hatası yok."""
    r = render_blender.calistir(set_adi, "final", kare=1, cikti=tmp_path / "c", atmosfer=atmosfer,
                                yalniz_kurulum=True)
    assert r["durum"] == "KURULUM_TAMAM", json.dumps(r, ensure_ascii=False)[:2000]
    rp = json.loads(Path(r["rapor"]).read_text())
    assert not rp.get("ilkel_yer_tutucu")
    if set_adi == "acik_arazi":
        assert rp["binici_eyer"] and all(abs(b["fark_m"]) <= 0.15 for b in rp["binici_eyer"])
        assert "karakterler-sovalye_zirhli" in rp.get("insansi_dongu", {})               # yürü/koş/dur üretildi
    if set_adi == "deniz_savasi":
        assert any(x["rol"] == "gemi" and not x["stilize"] for x in rp["statik_modeller"])


# ------------------------------------------------------------------ 2. Blender üretim yedeği
def test_doku_seti_2k_pbr_duzeni():
    m = _yukle("varlik_uret_blender")
    for tur in ("celik", "ahsap", "kumas", "deri", "yelken"):
        d = m.doku_seti(tur, 64)
        assert set(d) == {"albedo", "normal", "roughness"}
        for x in d.values():
            assert x.shape == (64, 64, 3) and 0.0 <= x.min() and x.max() <= 1.0
        assert d["albedo"].std() > 0.005 and d["normal"][..., 2].mean() > 0.6   # desenli; normal +Z ağırlıklı


@pytest.fixture(scope="module")
def uretim(tmp_path_factory):
    """İndirmeler başarısız → modeller() üç rolü Blender'da üretir (64 px doku: hızlı)."""
    m = _yukle("otomatik_varlik_indir")
    kok = tmp_path_factory.mktemp("lib")

    def yok(*a, **k):
        raise OSError("ağ kapalı")
    eski = (m.indir, m.json_al)
    m.indir, m.json_al = yok, yok
    try:
        sonuc = m.modeller(kok, uret_doku=64)
    finally:
        m.indir, m.json_al = eski
    return kok, sonuc


def test_ulasilamazsa_blender_yedegi_uretilir(uretim):
    kok, sonuc = uretim
    r = {x["hedef"]: x for x in sonuc}
    for rol in ("insan", "mizrak", "gemi"):
        assert r[f"{rol}_uretim"]["durum"] == "EKLENDI", r[f"{rol}_uretim"]
    v = {x["id"]: x for x in vd.tara(kok)}
    assert v["karakterler-sovalye_uretim"]["rol"] == "insan"
    assert v["silah_kusatma-mizrak_uretim"]["rol"] == "mizrak"
    assert v["deniz_gemi-kalyon_uretim"]["rol"] == "gemi"
    assert all(x["kaynak_turu"] == "uretim_yedek" for x in v.values())
    # Yedek varlıklar önizlemede görünebilir; yayın finalinde gerçek kaynaklı model olmadan set hazır sayılmaz.
    assert "gemi" not in vd.set_hazir_mi("deniz_savasi", kok, final=False)["eksik"]
    assert "gemi" in vd.set_hazir_mi("deniz_savasi", kok, final=True)["eksik"]
    assert "insan" not in vd.set_hazir_mi("acik_arazi", kok, final=False)["eksik"]
    assert "insan" in vd.set_hazir_mi("acik_arazi", kok, final=True)["eksik"]
    assert not [x for x in sonuc if x["hedef"].endswith("_uretim") and x["durum"] != "EKLENDI"]


def test_uretilen_modeller_dokulu_iskeletli_olcekli(uretim):
    kok, _ = uretim
    sv = kok / "karakterler" / "sovalye_uretim.glb"
    oz = gltf_bilgi.ozet(sv)
    assert oz["iskelet"]
    j = json.loads(sv.read_bytes()[20:20 + struct.unpack("<I", sv.read_bytes()[12:16])[0]])
    adlar = {n.get("name", "") for n in j["nodes"]}
    assert {"mixamorig:Hips", "mixamorig:LeftUpLeg", "mixamorig:RightForeArm", "mixamorig:Head"} <= adlar
    assert len(j["skins"][0]["joints"]) >= 20
    malz = {x["name"] for x in j["materials"]}
    assert {"celik_zirh", "kumas_cubbe", "deri_kemer"} <= malz                         # çelik + kumaş + deri
    for yol in (sv, kok / "silah_kusatma" / "mizrak_uretim.glb", kok / "deniz_gemi" / "kalyon_uretim.glb"):
        ort = _glb_goruntu_ortalamalari(yol)
        assert len(ort) >= 9 and min(ort) > 0.03, (yol.name, ort)                      # siyah/boş doku yok
    g = json.loads((kok / "deniz_gemi" / "kalyon_uretim.glb").read_bytes()[20:20 + struct.unpack(
        "<I", (kok / "deniz_gemi" / "kalyon_uretim.glb").read_bytes()[12:16])[0]])
    assert {"mese_kaplama", "guverte", "direk", "yelken_bezi", "kendir_halat"} <= {x["name"] for x in g["materials"]}
    gm = gltf_bilgi.ozet(kok / "deniz_gemi" / "kalyon_uretim.glb")
    assert not gm["iskelet"]


# ------------------------------------------------------------------ 3. motor: insansı döngü + öncelik
def test_motor_insansi_dongu_ve_yedek_onceligi():
    assert "def insansi_dongu" in BS and "INSANSI_KEMIK" in BS
    assert 'kaynak_turu") == "uretim_yedek"' in BS                                     # statik seçimde yedek sonra
    rb = (KOK / "motor" / "sahne3d" / "render_blender.py").read_text()
    assert "uretim_yedek" in rb and "final DOĞRULAMA" in rb
    qa = (KOK / "motor" / "sahne3d" / "qa3d.py").read_text()
    assert "uyarilar" in qa and 'if profil == "final" and uyarilar' in qa

    # Blender ile geometrik olarak üretilen insan yedeği finalde kabul edilmez.
    yedek = {"id": "test-insan-yedek", "kategori": "karakterler", "dosya": "karakterler/yedek.glb",
             "rol": "insan", "kaynak_turu": "uretim_yedek", "iskelet": True, "animasyonlar": ["Idle", "Run"]}
    assert any("final 3D için kabul edilmez" in x for x in vd.varlik_denetle(yedek, final=True))
    assert not any("final 3D için kabul edilmez" in x for x in vd.varlik_denetle(yedek, final=False))


# ------------------------------------------------------------------ 4. Colab: final.mp4 → GitHub Release
def test_colab_indir_hucresi_github_release():
    """Faz-77: İNDİR doğrudan files.download; süre/çözünürlük denetlenir; GitHub Release/YouTube yok."""
    nb = json.loads((KOK / "colab" / "sahne3d_final.ipynb").read_text())
    son = "".join(nb["cells"][-1]["source"])
    compile(son, "indir_hucresi", "exec")
    assert 'files.download(v["mp4"])' in son and "ffprobe" in son and "FileNotFoundError" in son
    assert "/releases" not in son and "youtube" not in son.lower()
