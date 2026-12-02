"""Faz-77 — üretim ölçekleme: 45 sn Shorts / 15 dk belgesel profilleri, 3D çekim yönlendirmesinde tekrar azaltma,
GPU'suz CPU önizleme 3D çekimi (plan çözünürlüğü/fps'ine ölçekli), kısa çekimde iç kurgu kuralı, kapasite tahmini,
üretim hattını çağıran 3 hücreli Colab notebook'u. Ağ ve Blender gerektirmez (render taklit edilir)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

import otonom_uret as ou
from motor.sahne3d import kapasite, kurallar, qa3d, yonetmen, yonlendirme, varlik_deposu
from motor.uretim import uretim_hatti, veri

KOK = Path(__file__).resolve().parents[2]
PILOT = KOK / "motor" / "uretim" / "pilotlar" / "otlukbeli-1473"


def test_format_profilleri_uretim_hedefi():
    f = veri.kural("format")["profiller"]
    assert f["shorts"]["cozunurluk"] == [1080, 1920] and f["shorts"]["fps"] == 24
    assert f["uzun"]["cozunurluk"] == [1920, 1080] and f["uzun"]["fps"] == 24
    a, b = ou.hedef_sure("shorts")
    assert a <= 45 <= b and b - a <= 10                                                   # ≈45 sn
    a, b = ou.hedef_sure("uzun")
    assert a <= 900 <= b and a >= 840 and abs(ou.UZUN_PLAN_SN - 900) <= 60                 # ≈15 dk
    assert uretim_hatti.format_profili({"format": "uzun"})[1]["fps"] == 24


def _plan_tablo():
    plan = json.loads((PILOT / "cekim_plani.json").read_text())
    sen = json.loads((PILOT / "senaryo.json").read_text())
    return plan, sen, yonlendirme.yonlendirme_plani(plan, sen, json.loads((PILOT / "konu.json").read_text()))


def test_tekrar_azaltma_aksiyon_dongusu_ve_tohum():
    plan, sen, t = _plan_tablo()
    c = list(t["cekimler"].values())
    acik = [x for x in c if x["set"] == "acik_arazi"]
    assert len(acik) >= 4 and len({x["aksiyon"] for x in acik}) == 2                     # tanımlı iki aksiyon dönüşümlü
    assert len({x["tohum"] for x in c}) == len(c)                                         # her çekim kendi varyasyonu
    r = t["tekrar"]
    assert r["birebir_tekrar"] == 0 and r["cekim_3d"] == len(c) and sum(r["dagilim"].values()) == len(c)
    tanimli = set(kurallar.ayar()["kamera_yonetmeni"]["aksiyonlar"])
    assert all(x["aksiyon"] in tanimli for x in c)                                        # yalnız zamanlaması olan


def test_kisa_uretim_cekimi_tek_plan_kabul():
    ky = kurallar.ayar()
    for s, v in ky["setler"].items():
        for a in [x for x in v["aksiyonlar"] if x in ky["kamera_yonetmeni"]["aksiyonlar"]]:
            for d in (2.4, 3.4, 4.0, 6.0):
                h = [x for x in qa3d.on_denetim(yonetmen.sahne_tarifi(s, a, d, fps=24, tohum=7), "final")
                     if "set varlık" not in x]
                assert h == [], (s, a, d, h)
    assert ky["kamera_yonetmeni"]["ritim"]["ic_kurgu_en_az_sn"] == 4.0


def test_mod_gpu_yoksa_cpu_onizleme(monkeypatch):
    monkeypatch.setattr(yonlendirme, "_pytest", lambda: False)
    monkeypatch.delenv("MINI_DUNYA_SAHNE3D", raising=False)
    from motor.sahne3d import final_cli
    monkeypatch.setattr(final_cli, "gpu_var", lambda: {"var": False})
    monkeypatch.setattr(yonlendirme, "blender_var", lambda: True)
    assert yonlendirme.mod()["mod"] == "onizleme"
    monkeypatch.setattr(final_cli, "gpu_var", lambda: {"var": True, "ad": "T4"})
    assert yonlendirme.mod()["mod"] == "final"
    monkeypatch.setattr(yonlendirme, "blender_var", lambda: False)
    monkeypatch.setattr(final_cli, "gpu_var", lambda: {"var": False})
    assert yonlendirme.mod()["mod"] == "kapali"


def test_render_et_cpu_onizleme_olcekli_ve_onbellek(tmp_path, monkeypatch):
    plan, sen, _ = _plan_tablo()
    plan = dict(plan, fps=24)
    (tmp_path / "cekim_plani.json").write_text(json.dumps(plan))
    yonlendirme.yaz(tmp_path, plan, sen, None)
    monkeypatch.setenv("MINI_DUNYA_SAHNE3D", "onizleme")
    monkeypatch.setattr(yonlendirme, "blender_var", lambda: True)
    from motor import ayar
    monkeypatch.setattr(ayar, "ONBELLEK", tmp_path / "ob")
    cagri = []

    def sahte(set_adi, profil, cikti, cozunurluk, sure_sn, fps, **k):
        cagri.append((profil, tuple(cozunurluk), k.get("aksiyon")))
        Path(cikti).mkdir(parents=True, exist_ok=True)
        v = Path(cikti) / "onizleme_cpu.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        f"testsrc=s={cozunurluk[0]}x{cozunurluk[1]}:r=24:d={sure_sn + 0.3}", "-pix_fmt", "yuv420p",
                        str(v)], check=True)
        return {"durum": "QA_RED", "video": str(v), "kareler": list(range(12)), "atmosfer": "bozkir_safak"}
    from motor.sahne3d import render_blender
    monkeypatch.setattr(render_blender, "calistir", sahte)
    c = next(x for x in plan["cekimler"] if x["id"] == "S2")
    r = yonlendirme.render_et(str(tmp_path / "cekim_plani.json"), plan, c)
    assert r["durum"] == "TAMAM" and r["kalite"].startswith("cpu_onizleme") and cagri[0][:2] == ("cpu_onizleme", (240, 426))
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height,r_frame_rate:format=duration",
                          "-of", "json", r["video"]], capture_output=True, text=True).stdout
    j = json.loads(out)
    assert (j["streams"][0]["width"], j["streams"][0]["height"]) == (1080, 1920) and j["streams"][0]["r_frame_rate"] == "24/1"
    assert abs(float(j["format"]["duration"]) - c["sure_sn"]) < 0.1                    # plan süresine kırpılır
    r2 = yonlendirme.render_et(str(tmp_path / "cekim_plani.json"), plan, c)
    assert r2["onbellekten"] and len(cagri) == 1                                          # oturumlar arası önbellek


def test_kapasite_olcumsuz_tahmin_vermez_ve_kararlar():
    assert kapasite.tahmin("shorts", None)["karar"] == "OLCUM_GEREKLI"
    uzun_varsayilan = kapasite.tahmin("uzun", None)
    assert uzun_varsayilan["sure_3d_sn"] == pytest.approx(360.0)
    assert uzun_varsayilan["karar"] == "OLCUM_GEREKLI"
    s = kapasite.tahmin("shorts", 3.0, 60, sure_3d_sn=16, cekim_3d=5)
    assert s["kare_3d"] == 384 and s["karar"] == "TEK_OTURUM" and s["render_3d_dk"] == pytest.approx(24.2, 0.1)
    u = kapasite.tahmin("uzun", 6.0, 90, sure_3d_sn=135, cekim_3d=20)
    assert u["kare_3d"] == 3240 and u["karar"] in ("TEK_OTURUM", "COK_OTURUM")
    assert kapasite.tahmin("uzun", 60.0, 120)["karar"] == "GERCEKCI_DEGIL"


def test_kapasite_plandan(tmp_path):
    plan, sen, _ = _plan_tablo()
    (tmp_path / "cekim_plani.json").write_text(json.dumps(plan))
    yonlendirme.yaz(tmp_path, plan, sen, None)
    p = kapasite.plan_3d(tmp_path / "cekim_plani.json")
    assert p["cekim"] == 7 and 20 < p["sure_sn"] < 30 and p["tekrar"]["birebir_tekrar"] == 0


def test_notebook_uretim_arayuzu():
    nb = json.loads((KOK / "colab" / "sahne3d_final.ipynb").read_text())
    kod = [("".join(c["source"])) for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(kod) == 3
    h, u, d = kod
    for k in kod:
        compile(k, "hucre", "exec")
    assert 'DAL = "main"' in h and "GEMINI_API_KEY" in h
    assert "DRIVE_RUNTIME" in h and 'drive.mount("/content/drive")' in h
    assert "PIP_CACHE_DIR" in h and "pip-cache" in h
    assert "MODEL_ARSIV" in h and "blender_arsiv" in h
    assert 'VIDEO_TURU = "SHORTS"' in u and 'KONU = "Otlukbeli Savaşı"' in u
    assert "RENDER_ONAYI = False" in u and "URETIM_ONAYI = False" in u
    assert '"IKISI": "her_ikisi"' in u and '"SHORTS": "shorts"' in u and '"BELGESEL": "uzun"' in u
    assert 'os.environ["MINI_DUNYA_SAHNE3D"] = "final"' in u and "kapasite_" in u
    assert 'for is_ in enumerate(isler' not in u and 'for no, is_ in enumerate(isler, 1)' in u
    assert 'son_videolar.json' in u and 'kalite kapısı GEÇMEDİ' in u
    assert "otonom_uret.py" in u and "def planla" not in u and "import bpy" not in u      # motor kopyalanmaz
    assert "RENDER_ONAYI = False" in u and "if not RENDER_ONAYI" in u
    assert "URETIM_ONAYI = False" in u and "COK_OTURUM" in u and "GERCEKCI_DEGIL" in u and "GPU bulunamadı" in u
    assert 'files.download(v["mp4"])' in d and '"uzun": ((1920, 1080), (900, 1200))' in d
    assert "kalite_gecti" in d and "audio" in d and "SRT altyazısı eksik" in d
    # No 180-second total-3D cap: scene timing is read from the plan and output duration is checked at download.
    nb = json.loads((KOK / "colab" / "sahne3d_final.ipynb").read_text())
    aciklama = "".join(nb["cells"][0]["source"])
    assert "3D için 180 saniyelik toplam süre sınırı yoktur" in aciklama
    assert "%40 3D/Blender" in aciklama
    # otonom_uret.kurgu_yap gerçek sözleşmesi: mp4.yol / srt_dosyasi / gecti.
    assert 'mp4 = (kr.get("mp4") or {}).get("yol")' in u
    assert 'srt = kr.get("srt_dosyasi")' in u
    assert 'kalite = kr.get("kalite") or {}' in u
    assert 'kr.get("gecti") is not True' in u
    assert 'kr.get("durum") != "TAMAM"' in u
    # Önizleme yedeği final yayın varlığı sayılmaz; Colab ADIM 1 burada durmalı.
    assert 'if not hazir_final["hazir"]' in h and "düşük kaliteli yedek modelle yayın render'ı başlatılmayacak" in h



def _faz79_kamera_katalogu():
    return {
        "yan_takip": {"mesafeler": ["orta", "uzak"], "hareket": "takip", "aciklama": "Yandan takip"},
        "capraz_yorunge": {"mesafeler": ["orta", "uzak"], "hareket": "yorunge", "aciklama": "Çapraz yörünge"},
        "arkadan_uzak": {"mesafeler": ["uzak"], "hareket": "sabit", "aciklama": "Arkadan uzak"},
        "drone_gecis": {"mesafeler": ["uzak"], "hareket": "drone", "aciklama": "Yüksek drone geçişi"},
        "tele_kalabalik": {"mesafeler": ["uzak"], "hareket": "sabit_suzulme", "aciklama": "Tele kalabalık"},
        "kurulus_genis": {"mesafeler": ["uzak"], "hareket": "genis_suzulme", "aciklama": "Kuruluş geniş"},
        "yuksek_genis": {"mesafeler": ["uzak"], "hareket": "yukselme", "aciklama": "Yüksek geniş"},
        "alcak_yaklasma": {"mesafeler": ["orta"], "hareket": "yaklasma", "aciklama": "Alçak yaklaşma"},
        "el_kamerasi": {"mesafeler": ["orta"], "hareket": "el", "aciklama": "El kamerası"},
        "orta_konusma": {"mesafeler": ["orta"], "hareket": "sabit_suzulme", "aciklama": "Orta konuşma"},
    }


def test_uzun_3d_katalogu_yalniz_final_hazir_setleri_farkli_kameralarla_sunar(monkeypatch):
    monkeypatch.setattr(yonlendirme, "plan_modu", lambda: {"mod": "sahne3d"})
    monkeypatch.setattr(yonlendirme, "katalog", lambda: {
        "acik_arazi": {"aciklama": "Bozkır/ova", "aksiyonlar": ["kosan_suvari", "yuruyen_ordu"]},
        "kale_surlari": {"aciklama": "Kale ve hendek", "aksiyonlar": ["mancinik_atisi"]},
    })
    monkeypatch.setattr(
        varlik_deposu, "set_hazir_mi",
        lambda set_id, final=False: {"hazir": bool(final and set_id == "acik_arazi"), "eksik": []},
    )
    monkeypatch.setattr(veri, "kural", lambda ad: {"cekimler": _faz79_kamera_katalogu()} if ad == "kamera" else {})

    katalog = ou._sahne3d_katalogu_final()
    kimlikler = [x["katalog"] for x in katalog]
    assert len(katalog) == 9  # 5 süvari hücumu + 4 ordu hareketi kamerası
    assert len(kimlikler) == len(set(kimlikler))
    assert all(x["niyet"]["sahne3d"]["set"] == "acik_arazi" for x in katalog)
    assert len({x["niyet"]["sahne3d"]["kamera"] for x in katalog}) >= 5
    assert not any("kale_surlari" in x["katalog"] for x in katalog)


def test_final_icin_hazir_olmayan_set_3d_senaryo_kataloguna_girmez(monkeypatch):
    monkeypatch.setattr(yonlendirme, "katalog", lambda: {
        "acik_arazi": {"aciklama": "Bozkır/ova", "aksiyonlar": ["kosan_suvari"]},
    })
    monkeypatch.setattr(
        varlik_deposu, "set_hazir_mi",
        lambda set_id, final=False: {"hazir": False, "eksik": ["insan", "at"]},
    )
    monkeypatch.setattr(veri, "kural", lambda ad: {"cekimler": _faz79_kamera_katalogu()} if ad == "kamera" else {})
    assert ou._sahne3d_katalogu_final() == []
