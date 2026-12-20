"""Faz-77c — uzun final render dayanıklılığı (Colab T4: S5, 119 karenin 118'inde ~49 dk sonra 'final render başarısız').

Kod incelemesindeki kök nedenler (testler bunları kilitler):
1. Her deneme çıktı klasörünü SİLİYORDU (shutil.rmtree) → bitmiş kareler kayboluyordu; kare bazlı devam yoktu.
2. Kare ölçümleri yalnız sonda rapor.json'a yazılıyordu → son karede/çıkışta çökme her şeyi geçersiz kılıyordu; çıkış
   kodu ≠ 0 ise rapor ve tüm kareler varken bile HATA sayılıyordu.
3. Geometri/görüntü QA'sı ancak 119 kare bittikten SONRA çalışıyordu → tek karedeki ihlal 49 dk sonra görülüyordu.
4. Yeniden deneme / güvenli mod yoktu; zaman aşımı sabit 3600 sn (119 kare × ~25 sn ≈ sınırda); takılma bekçisi yoktu.
5. Hata mesajında gerçek neden (aşama/sınıf/QA hataları/son satırlar) kayboluyordu.
Testler Blender çalıştırmaz (alt süreç sahtelenir); render yapılmaz.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from motor.sahne3d import qa3d, render_blender as rb, yonlendirme

KAREL = list(range(1, 7))
KAPKARA: set = set()


def _png(yol: Path, ort=0.25):
    ort = -1.0 if yol.name in KAPKARA else ort
    import numpy as np
    from PIL import Image
    rng = np.random.default_rng(1)
    a = np.clip(rng.normal(ort, 0.12, (96, 54, 3)), 0, 1)
    Image.fromarray((a * 255).astype("uint8")).save(yol)


def _olcum(f):
    return {"kare": f, "kamera": "k", "lens_mm": 85.0, "f_stop": 2.8, "gunes_kamera_aci": 140.0,
            "ozne_kadraj_orani": 0.3, "ozne_derinlik_m": 20.0}


class SahteBlender:
    """_blender_calistir yerine: is.json'u okur, var olan kareleri ATLAR (gerçek betik gibi), senaryoya göre çöker."""

    def __init__(self, senaryo):
        self.senaryo, self.cagri, self.render_edilen, self.guvenli = senaryo, 0, [], []

    def __call__(self, komut, zaman_asimi, d, toplam, gozcu=None):
        self.cagri += 1
        is_ = json.loads(Path(komut[-1]).read_text())
        self.guvenli.append(is_.get("guvenli"))
        d.mkdir(parents=True, exist_ok=True)
        (d / "olcum.json").write_text(json.dumps([_olcum(f) for f in is_["kareler"]]))
        cokme_karesi = self.senaryo.get(self.cagri)
        for f in is_["kareler"]:
            if (d / f"kare_{f:04d}.json").exists():
                continue
            if cokme_karesi == f:
                return subprocess.CompletedProcess(komut, -11, "KARE ...\n", "CUDA error: an illegal memory access "
                                                                               "was encountered\n")
            _png(d / f"kare_{f:04d}.png")
            (d / f"kare_{f:04d}.json").write_text(json.dumps(dict(_olcum(f), render_sn=25.0)))
            self.render_edilen.append(f)
            if gozcu is not None and gozcu.bak():
                return subprocess.CompletedProcess(komut, -9, "", "")
        (d / "rapor.json").write_text(json.dumps({"kareler": [json.loads((d / f"kare_{f:04d}.json").read_text())
                                                              for f in is_["kareler"]]}))
        return subprocess.CompletedProcess(komut, self.senaryo.get("cikis", 0), "", "")


@pytest.fixture
def ortam(tmp_path, monkeypatch):
    monkeypatch.setattr(rb, "blender_komutu", lambda y: ["blender", str(y)])
    monkeypatch.setattr(rb, "varlik_sec", lambda *a, **k: {"insan": []})
    monkeypatch.setattr(rb, "doku_sec", lambda *a, **k: {})
    monkeypatch.setattr(rb, "kalabalik_plani", lambda *a, **k: [])
    monkeypatch.setattr(rb.qa3d, "on_denetim", lambda *a, **k: [])
    monkeypatch.setattr(rb.yonetmen, "sahne_tarifi", lambda *a, **k: {
        "set": "deniz_savasi", "fps": 24, "sure_sn": 0.25, "olaylar": {"toplam_kare": len(KAREL)}, "tohum": k.get("tohum"),
        "cesitlilik": {"profil": "bozkir_safak", "doku": {}}, "ozne": {"tur": "at"}})
    monkeypatch.setattr(rb, "birlestir", lambda d, k, t, p, v, pr: Path(v).write_bytes(b"mp4"))
    son = {"hatalar": []}
    monkeypatch.setattr(rb.qa3d, "son_denetim", lambda *a, **k: son)
    return tmp_path, son


def _calistir(tmp):
    return rb.calistir("deniz_savasi", "final", cikti=tmp / "S5", sure_sn=0.25, cozunurluk=[54, 96])


def test_son_karede_cokme_bitmis_kareleri_silmez_yeniden_denemede_yalniz_eksik_kare_render_edilir(ortam, monkeypatch):
    tmp, _ = ortam
    b = SahteBlender({1: 6})            # 1. deneme 6. karede (son kare) CUDA hatasıyla çöker
    monkeypatch.setattr(rb, "_blender_calistir", b)
    r = _calistir(tmp)
    assert r["durum"] == "TAMAM" and b.cagri == 2
    assert b.render_edilen == [1, 2, 3, 4, 5, 6]          # her kare TAM BİR kez render edildi (5 kare kurtarıldı)
    assert r["denemeler"][0]["sinif"] == "cuda" and r["denemeler"][0]["bitmis_kare"] == 5
    assert b.guvenli[0] == {} and b.guvenli[1]["aygitlar"][0] == "CUDA"   # güvenli mod: OptiX yerine CUDA + OIDN
    assert "OPENIMAGEDENOISE" in b.guvenli[1]["gurultu_giderici"]
    assert not list((tmp / "S5" / "kareler").glob("kare_*.png"))         # başarıdan sonra checkpoint PNG'leri silinir


def test_colab_kapanirsa_ayni_komut_kaldigi_yerden_devam_eder(ortam, monkeypatch):
    tmp, _ = ortam
    monkeypatch.setattr(rb, "EN_COK_DENEME", 1)
    b1 = SahteBlender({1: 4})
    monkeypatch.setattr(rb, "_blender_calistir", b1)
    r1 = _calistir(tmp)
    assert r1["durum"] == "HATA" and r1["bitmis_kare"] == 3 and (tmp / "S5" / "hata.json").exists()
    b2 = SahteBlender({})               # yeni oturum, aynı iş: imza aynı → kareler silinmez
    monkeypatch.setattr(rb, "_blender_calistir", b2)
    assert _calistir(tmp)["durum"] == "TAMAM" and b2.render_edilen == [4, 5, 6]


def test_is_degisirse_eski_kareler_kullanilmaz(ortam, monkeypatch):
    tmp, _ = ortam
    monkeypatch.setattr(rb, "EN_COK_DENEME", 1)
    monkeypatch.setattr(rb, "_blender_calistir", SahteBlender({1: 4}))
    _calistir(tmp)
    b = SahteBlender({})
    monkeypatch.setattr(rb, "_blender_calistir", b)
    rb.calistir("deniz_savasi", "final", cikti=tmp / "S5", sure_sn=0.25, cozunurluk=[54, 96], tohum=99)   # yeni iş
    assert b.render_edilen == KAREL


def test_cikista_cokme_tum_kareler_ve_rapor_varsa_basari_sayilir(ortam, monkeypatch):
    tmp, _ = ortam
    b = SahteBlender({"cikis": -11})
    monkeypatch.setattr(rb, "_blender_calistir", b)
    r = _calistir(tmp)
    assert r["durum"] == "TAMAM" and b.cagri == 1 and "çıkış kodu -11" in r["uyarilar"][0]


def test_en_cok_3_deneme_sonra_durust_hata_ve_ayrintili_neden(ortam, monkeypatch):
    tmp, _ = ortam
    b = SahteBlender({1: 2, 2: 3, 3: 4})
    monkeypatch.setattr(rb, "_blender_calistir", b)
    r = _calistir(tmp)
    assert r["durum"] == "HATA" and b.cagri == 3 and r["bitmis_kare"] == 3
    assert b.guvenli[2].get("doku_siniri") == "2048"                      # son deneme en güvenli ayar
    oz = yonlendirme.hata_ozeti(r, tmp / "S5")
    assert "sınıf=cuda" in oz and "bitmiş kare 3/6 (korundu)" in oz and "3 deneme" in oz and "illegal memory" in oz


def test_erken_qa_gorunturu_ihlalinde_render_ilk_kanitta_durur_yeniden_denenmez(ortam, monkeypatch):
    tmp, _ = ortam
    b = SahteBlender({})
    KAPKARA.add("kare_0002.png")
    monkeypatch.setattr(rb, "_blender_calistir", b)
    try:
        r = _calistir(tmp)
    finally:
        KAPKARA.clear()
    assert r["durum"] == "QA_RED" and r["asama"].startswith("kare_goruntu") and b.cagri == 1
    assert b.render_edilen == [1, 2] and any("parlaklık" in h for h in r["hatalar"])


def test_geometri_ihlali_render_baslamadan_yakalanir(tmp_path):
    d = tmp_path / "k"
    d.mkdir()
    (d / "olcum.json").write_text(json.dumps([dict(_olcum(1), gunes_kamera_aci=40.0)]))
    g = rb.KareGozcusu({"ozne": {"tur": "at"}, "cesitlilik": {}}, [54, 96], d, [1])
    h = g.bak()
    assert h and h[0].startswith("on_olcum") and "ters ışık yok" in h[1][0]


@pytest.mark.parametrize("kod, metin, sinif", [
    (-11, "[MD]   OPTIX: Tesla T4\n[MD] cihaz taraması\nSegmentation fault", "cokme"),
    (1, "CUDA error: out of memory in cuMemAlloc", "gpu_bellek"),
    (1, "OPTIX_ERROR_LAUNCH_FAILURE in optixLaunch", "optix"),
    (1, "Traceback (most recent call last):\n  KeyError: 'x'", "kurtarilamaz"),
    (-9, "ZAMAN_ASIMI: takıldı", "takilma"),
    (0, "[MD] OPTIX: Tesla T4 error-free", "bilinmiyor"),
])
def test_hata_sinifi_durum_satirlarini_hata_saymaz(kod, metin, sinif):
    assert rb.hata_sinifi(kod, metin) == sinif


def test_zaman_asimi_kare_sayisiyla_olceklenir_ve_takilma_bekcisi_var():
    assert rb.zaman_asimi_hesapla(3600, 119) >= 1800 + 90 * 119 > 3600
    assert rb.TAKILMA_SN <= 900


def test_qa_kurallari_ayni_kaldi_son_denetim_ortak_fonksiyonlari_kullanir():
    t = {"ozne": {"tur": "insan"}, "cesitlilik": {}}
    assert qa3d.kare_geometri_hatalari([dict(_olcum(1), ozne_kadraj_orani=0.5)], t)   # insan sınırı 0.45
    assert not qa3d.kare_geometri_hatalari([_olcum(1)], t)
    assert qa3d.kare_goruntu_hatalari([{"kare": "a", "boyut": [54, 96], "ort": 0.7, "std": 0.2, "kirpilma": 0}], t,
                                      [54, 96])


def test_t4_hiz_ayarlari_kaliteyi_degistirmez():
    from motor.sahne3d import kurallar
    c = kurallar.ayar()["cycles"]
    p = kurallar.ayar()["profiller"]["final"]
    assert p["cycles_ornek"] == 32 and c["adaptive_threshold"] == 0.05 and c["max_bounces"] == 4   # 3aaf783 aynı
    assert c["gurultu_giderici"][0] == "OPTIX" and p["hareket_bulanikligi"] and p["cozunurluk"] == [1080, 1920]
    assert c["kalici_veri"] is True and c["doku_siniri"] == "4096"
    betik = Path(rb.BETIK).read_text()
    for x in ("use_persistent_data", "caustics_reflective", "olcum.json", "yaziliyor_", "os.replace(gecici, png)"):
        assert x in betik


def test_parca_render_bir_cekim_dusse_de_digerlerini_render_eder(tmp_path, monkeypatch):
    import importlib.util
    kok = Path(__file__).resolve().parents[2]
    sp = importlib.util.spec_from_file_location("ou77c", kok / "otonom_uret.py")
    ou = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(ou)
    (tmp_path / "parcalar.json").write_text(json.dumps([{"parca": 0, "cekimler": ["S4", "S5", "S6"]}]))
    monkeypatch.setattr(ou, "render_kapisi", lambda is_: {})
    from motor.uretim import render
    gelen = []
    monkeypatch.setattr(render, "render", lambda p, c: gelen.append(c) or (
        {"durum": "HATA", "neden": "sahne yönetmeni final render başarısız: aşama=blender · sınıf=cuda"} if c == "S5"
        else {"durum": "TAMAM"}))
    with pytest.raises(ou.UretimHatasi) as e:
        ou.parca_render(tmp_path, 0)
    assert gelen == ["S4", "S5", "S6"] and "sınıf=cuda" in str(e.value) and "1/3" in str(e.value)


def test_not_defteri_render_onbellegi_drivede():
    kok = Path(__file__).resolve().parents[2]
    nb = json.loads((kok / "colab/sahne3d_final.ipynb").read_text())
    kod = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(kod) == 3 and "DRIVE_ONBELLEK = True" in kod[0]
