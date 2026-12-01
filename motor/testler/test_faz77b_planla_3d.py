"""Faz-77b — PLANLA'nın Colab'da '0 ayrı 3D cümle' ile kilitlenmesi; Gemini geçici hata dayanıklılığı; kaldığı yerden devam.

Gerçek koşu (Colab T4, Otlukbeli Shorts): PLANLA 278 sn sonra "0 ayrı 3D cümle" ile düştü. Kök neden: eski Godot oyuncu
kütüphanesi (MOTOR_ONBELLEK/takim, karakter glb'leri) Colab'da yok → 3D rol kataloğu boş → istem Gemini'ye '3d'
niyetini yasaklıyor → 0 3D cümle → kapı. 3D çekimler Faz-76'dan beri sahne3d (Blender) ile render edildiğinden 3D sahne
set/aksiyon/mekân/kamera ile planlanır. Testler ağsız ve deterministiktir; render yapılmaz, gerçekten beklenmez.
"""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from motor.orkestrasyon import gemini as gm
from motor.orkestrasyon.gemini import GercekUretimHatasi
from motor.sahne3d import yonlendirme
from motor.uretim import planlayici, seslendirme, veri
from motor.varlik import tarihi_gorsel

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_77b", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)
PILOT = KOK / "motor/uretim/pilotlar/otlukbeli-1473"
ANAHTAR = "AIzaTEST-faz77b-0123456789"


def _olc(cs):
    """Piper ölçümüne yakın, deterministik süre (≈16 harf/sn)."""
    return {c["id"]: {"metin": c["metin"], "sure_sn": round(len(c["metin"]) / 16.2, 3), "harf_sn": 16.2,
                      "motor": "test"} for c in cs}


@pytest.fixture
def colab(tmp_path, monkeypatch):
    """Colab koşulu: eski oyuncu kütüphanesi YOK (takım listesi boş), görseller lisans kapısından geçmiş sayılır."""
    monkeypatch.delenv("MINI_DUNYA_3D_PLAN", raising=False)
    monkeypatch.setattr(veri, "takimlar", lambda: {})
    monkeypatch.setattr(seslendirme, "olc", _olc)
    monkeypatch.setattr(tarihi_gorsel, "dogrulanmis_dosya", lambda gid, yol=None: (tmp_path / gid, {}))
    monkeypatch.setattr(ou, "GORSEL_KOK", tmp_path / "gorsel")
    return tmp_path


class Coken:
    """Her çağrıda Gemini 503 (tekrarlar tükenmiş hali)."""
    def __init__(self, sinif="asiri_yuk"):
        self.cagri_sayisi, self.kullanilan_model, self.sinif = 0, None, sinif

    def tamamla(self, istem, adim, baglam):
        self.cagri_sayisi += 1
        raise GercekUretimHatasi(f"Gemini {self.sinif} (test)", self.sinif)


def _topla(q, h):
    return {"lisans_turu": "PD-Old", "eser_adi": q.get("eser_adi"), "toplama": {"baslik": f"File:{q['gorsel_id']}.jpg"},
            "sha256": q["gorsel_id"], "kaynak_url": "u"}


def _kayit(i):
    return {"id": f"ark_{i}", "durum": "dogrulanmis", "iddia": f"iddia {i}", "bagimsiz_kaynak_sayisi": 2,
            "kaynaklar": [{"id": f"wp_{i}", "eser": "w", "url": "u", "tur": "ansiklopedi"},
                          {"id": f"tdv_{i}", "eser": "t", "url": "u", "tur": "ansiklopedi"}]}


def _planla(tmp, saglayici, havuz_sayac=None):
    def havuz(k):
        if havuz_sayac is not None:
            havuz_sayac.append(k)
        return {"kayitlar": [_kayit(i) for i in range(1, 4)]}
    return ou.planla("Otlukbeli Savaşı", "shorts", tmp / "is", ANAHTAR, havuz_fn=havuz, saglayici_fn=lambda: saglayici,
                     topla=_topla)


def _yedek(k=None, n=4):
    k = k or ou.konu_kur(PILOT, "Otlukbeli Savaşı", "shorts")
    return ou.yedek_senaryo(PILOT, k, [{"gorsel_id": f"g{i}", "aciklama": f"görsel {i}"} for i in range(1, n + 1)])


# ================================================================== 1) 3D planlama modu

def test_plan_modu_eski_kutuphane_yoksa_sahne3d_varsa_eski(monkeypatch):
    monkeypatch.delenv("MINI_DUNYA_3D_PLAN", raising=False)
    monkeypatch.setattr(veri, "takimlar", lambda: {})
    assert yonlendirme.plan_modu()["mod"] == "sahne3d"
    monkeypatch.setattr(veri, "takimlar", lambda: {"osmanli_piyade": {}})
    assert yonlendirme.plan_modu()["mod"] == "eski"                       # CI / yerel davranış değişmez
    monkeypatch.setenv("MINI_DUNYA_3D_PLAN", "sahne3d")
    assert yonlendirme.plan_modu()["mod"] == "sahne3d"
    monkeypatch.setenv("MINI_DUNYA_3D_PLAN", "eski")
    monkeypatch.setattr(veri, "takimlar", lambda: {})
    assert yonlendirme.plan_modu()["mod"] == "eski"


def test_istem_bos_katalogda_3d_yi_yasaklamaz_sahne3d_katalogu_verir(colab):
    p = ou.gorsel_kurallari(ou.konu_kur(PILOT, "Otlukbeli Savaşı", "shorts"), [])
    assert "'3d' niyeti KULLANMA" not in p and "3D ROL KATALOĞU" not in p
    for x in ("3D SAHNE (zorunlu)", "3–5 AYRI 3D sahne", "en az 25 sn", "acik_arazi", "kosan_suvari", "yuruyen_ordu",
              "kurulus_genis", "\"sahne3d\"", "Fotoğraf (gorsel25d) 3D sayılmaz", "3d ≈%60"):
        assert x in p, x


def test_niyet_cozumu_blok_metin_konu_sirasi_ve_gecersiz_aksiyon():
    assert yonlendirme.niyet_cozumu({"sahne3d": {"set": "deniz_savasi", "aksiyon": "gemi_seferi"}})[:2] == \
        ("deniz_savasi", "gemi_seferi")
    assert yonlendirme.niyet_cozumu({}, "Süvari hücumu başladı")[0] == "acik_arazi"
    assert yonlendirme.niyet_cozumu({}, "Herkes bekledi", "Otlukbeli Savaşı")[0] == "acik_arazi"   # konudan
    s, a, h = yonlendirme.niyet_cozumu({"sahne3d": {"set": "acik_arazi", "aksiyon": "gemi_seferi"}})
    assert s == "acik_arazi" and a is None and "gemi_seferi" in h[0]
    s, a, h = yonlendirme.niyet_cozumu({}, "Herkes bekledi", "Bir antlaşma")
    assert s is None and h                                                # uydurulmaz: dürüst hata


def test_sahne3d_cekimi_oyuncusuz_ama_gercek_ortam_ve_kamera_ile_kurulur(colab):
    t = {"id": "S5", "cumle": "S5", "sure_sn": 4.2, "metin": "Süvari hücumu",
         "niyet": {"tur": "3d", "mesafe": "orta", "sahne3d": {"sahne": "C", "set": "acik_arazi", "aksiyon": "kosan_suvari"}}}
    c, eks, kayit = planlayici.cekim_kur(t, "osmanli-15yy", 1080 / 1920, [], 11)
    assert not eks and c["karakterler"] == [] and c["sahne3d"]["set"] == "acik_arazi"
    assert c["kamera"]["plan"] == "orta" and set(c["kamera"]) >= {"plan", "hareket", "bas", "son"}
    assert c["ortam"]["arazi"] in veri.kural("arazi")["araziler"] and c["ortam"]["isik"] in veri.kural("arazi")["isiklar"]
    assert kayit["dizilis"] == "sahne3d" and kayit["tur"] in veri.kural("kamera")["cekimler"]


# ================================================================== 2) senaryo kapısı (≥25 sn 3D, 3–5 sahne)

def test_yerel_sablon_45_sn_shorts_kapidan_gecer_ve_25_sn_den_fazla_3d(colab):
    k = ou.konu_kur(PILOT, "Otlukbeli Savaşı", "shorts")
    sen, ara = _yedek(k)
    assert ou.senaryo_denetle(sen, ara, k, [{"gorsel_id": f"g{i}"} for i in range(1, 5)], olc=_olc) == []
    sure = _olc(sen["cumleler"])
    from motor.uretim import sahne_bolucu
    toplam = sahne_bolucu.toplam_sure(sahne_bolucu.zaman_cizelgesi(sen, sure))
    assert 40 <= toplam <= 50 and ou.uc_d_suresi(sen, sure) >= ou.EN_AZ_3D_SN == 25.0
    sahneler = {c["niyet"]["sahne3d"]["sahne"] for c in sen["cumleler"] if c["niyet"]["tur"] == "3d"}
    assert 3 <= len(sahneler) <= 5


def test_3d_suresi_25_sn_altindaysa_reddedilir_fotograf_3d_sayilmaz(colab):
    k = ou.konu_kur(PILOT, "Otlukbeli Savaşı", "shorts")
    sen, ara = _yedek(k)
    gor = [{"gorsel_id": f"g{i}", "aciklama": f"görsel {i}"} for i in range(1, 6)]
    for c, gid in zip([c for c in sen["cumleler"] if c["id"] in ("S9", "S10")], ("g4", "g5")):   # 3D → fotoğraf
        c["niyet"] = {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": gid}, "aciklama": "fotoğraf"}
    assert ou.uc_d_suresi(sen, _olc(sen["cumleler"])) < 25.0
    h = ou.senaryo_denetle(sen, ara, k, gor, olc=_olc)
    assert any("3D görüntü toplamı" in x and "en az 25 sn" in x for x in h), h


@pytest.mark.parametrize("sahne_sayisi, hata", [(2, "2 ayrı 3D sahne"), (6, "en çok 5")])
def test_3_5_sahne_kurali(colab, sahne_sayisi, hata):
    k = ou.konu_kur(PILOT, "Otlukbeli Savaşı", "shorts")
    sen, _ = _yedek(k)
    uc = [c for c in sen["cumleler"] if c["niyet"]["tur"] == "3d"]
    for i, c in enumerate(uc):
        c["niyet"]["sahne3d"]["sahne"] = "ABCDEFG"[min(i, sahne_sayisi - 1)] if sahne_sayisi > 5 else "AB"[i % 2]
    assert any(hata in x for x in ou.sahne3d_hatalari(sen, k))


def test_gecersiz_aksiyon_kapida_yakalanir(colab):
    k = ou.konu_kur(PILOT, "Otlukbeli Savaşı", "shorts")
    sen, _ = _yedek(k)
    next(c for c in sen["cumleler"] if c["niyet"]["tur"] == "3d")["niyet"]["sahne3d"]["aksiyon"] = "uydurma"
    assert any("'uydurma'" in x for x in ou.sahne3d_hatalari(sen, k))


# ================================================================== 3) uçtan uca PLANLA (Colab koşulu + Gemini 503)

def test_planla_gemini_503_te_yerel_sablonla_bir_sonraki_asamaya_gecer(colab):
    g = Coken()
    r = _planla(colab, g)
    ri = r["isler"][0]
    assert ri["plan"]["gecti"] and 40 <= ri["plan"]["toplam_sure_sn"] <= 50
    assert ri["senaryo"]["denemeler"][0]["kaynak"] == "yerel_sablon" and "asiri_yuk" in ri["senaryo"]["denemeler"][0]["neden"]
    assert ri["senaryo"]["turler"]["3d"] >= ou.EN_AZ_3D_CUMLE and r["parcalar"]
    is_ = Path(ri["is"])
    plan = json.loads((is_ / "cekim_plani.json").read_text())
    uc = [c for c in plan["cekimler"] if c["tur"] == "3d"]
    assert sum(c["sure_sn"] for c in uc) >= 25.0
    assert all(c["karakterler"] == [] and c["sahne3d"]["set"] for c in uc)
    y = json.loads((is_ / "sahne3d_yonlendirme.json").read_text())
    assert {c["id"] for c in uc} <= set(y["cekimler"])                     # her 3D çekim sahne yönetmenine gider
    assert all(y["cekimler"][c["id"]]["aksiyon"] == c["sahne3d"]["aksiyon"] for c in uc)
    assert g.cagri_sayisi == 2                                             # görsel sorgusu + senaryo; sonsuz tekrar yok


def test_planla_ikinci_kosuda_kaldigi_yerden_devam_eder_gemini_ve_ag_yok(colab):
    _planla(colab, Coken())

    class Yasak:
        cagri_sayisi, kullanilan_model = 0, None

        def tamamla(self, *a):
            raise AssertionError("devam koşusunda Gemini çağrılmamalı")
    sayac = []
    indirilen = []
    r = ou.planla("Otlukbeli Savaşı", "shorts", colab / "is", ANAHTAR, havuz_fn=lambda k: sayac.append(k),
                  saglayici_fn=lambda: Yasak(), topla=lambda q, h: indirilen.append(q))
    assert r["isler"][0]["plan"]["gecti"] and not sayac and not indirilen
    assert r["isler"][0]["senaryo"]["denemeler"][0]["kaynak"] == "devam"


def test_butce_kilidi_ve_yetki_hatasinda_yerel_sablona_gecilmez(colab):
    from motor.orkestrasyon import butce
    assert not ou._yedeklenebilir(butce.ButceKilidiAsildi("x", "senaryo", 299.0, 5.0, 300.0))
    assert not ou._yedeklenebilir(GercekUretimHatasi("yetki", "yetki"))
    assert ou._yedeklenebilir(GercekUretimHatasi("503", "asiri_yuk"))
    assert ou._yedeklenebilir(ou.UretimHatasi("senaryo", "3 deneme"))
    assert not ou._yedeklenebilir(ou.UretimHatasi("gorsel", "yetersiz"))


def test_sablonu_olmayan_konuda_durust_hata(colab):
    k = dict(ou.konu_kur(PILOT, "Otlukbeli Savaşı", "shorts"))
    with pytest.raises(GercekUretimHatasi):
        ou.senaryo_veya_yedek(Coken(), k, {"kartlar": []}, [], None, olc=_olc)


# ================================================================== 4) Gemini üretim tekrar profili

def _g(davranis, **kw):
    istek, uyku = [], []

    def t(url, govde, bas, zaman):
        istek.append(url.split("/models/")[1].split(":")[0])
        r = davranis(len(istek))
        if isinstance(r, Exception):
            raise r
        return r
    g = gm.GeminiLLMProvider(tasiyici=t, uyku=uyku.append, anahtar=ANAHTAR, yedek_503=False,
                             **gm.URETIM_TEKRAR_PROFILI)
    return g, istek, uyku


def _ok(metin="tamam"):
    return 200, json.dumps({"candidates": [{"content": {"parts": [{"text": metin}]}}]})


def test_uretim_profili_503_ustel_en_cok_3_tekrar_sonra_kontrollu_durur():
    g, istek, uyku = _g(lambda n: (503, "high demand"))
    with pytest.raises(GercekUretimHatasi):
        g.tamamla("x", "senaryo", {})
    assert uyku == [4.0, 8.0, 16.0] and len(istek) == 4


def test_uretim_profili_503_sonra_basarir_ve_retry_after_30_sn_ile_sinirli():
    g, istek, uyku = _g(lambda n: (503, "x", {"retry-after": "600"}) if n == 1 else _ok())
    assert g.tamamla("x", "senaryo", {}) == "tamam" and uyku == [30.0]


def test_uretim_profili_429_dakika_sinirinda_ustel_tekrar_basarir():
    g, istek, uyku = _g(lambda n: (429, "rate limit per minute") if n <= 2 else _ok())
    assert g.tamamla("x", "senaryo", {}) == "tamam" and uyku == [5.0, 10.0] and not g.kota_doldu


def test_uretim_profili_429_en_cok_3_tekrar_ve_gunluk_kota_aninda_durur():
    g, istek, uyku = _g(lambda n: (429, "rate limit"))
    with pytest.raises(gm.GeminiKotaHatasi):
        g.tamamla("x", "senaryo", {})
    assert uyku == [5.0, 10.0, 20.0] and len(istek) == 4 and g.kota_doldu
    g, istek, uyku = _g(lambda n: (429, "Quota exceeded for metric GenerateRequestsPerDay"))
    with pytest.raises(gm.GeminiKotaHatasi):
        g.tamamla("x", "senaryo", {})
    assert uyku == [] and len(istek) == 1


def test_uretim_profili_zaman_asimi_en_cok_3_tekrar():
    g, istek, uyku = _g(lambda n: TimeoutError("timed out"))
    with pytest.raises(GercekUretimHatasi):
        g.tamamla("x", "senaryo", {})
    assert len(istek) == 4 * len(g.modeller) and max(uyku) <= 4


def test_otonom_uret_gemini_uretim_profilini_kullanir(monkeypatch):
    g = ou.gemini(ANAHTAR, 420.0)
    assert g.beklemeler_503 == (4.0, 8.0, 16.0) and g.beklemeler_429 == (5.0, 10.0, 20.0)
    assert g.en_cok_tekrar == 3 and g.bekleme_tavani == 30.0


def test_sinif_varsayilanlari_degismedi():   # diğer çağıranlar (canlı dry-run vb.) eski davranışta
    assert gm.BEKLEMELER_503 == (15.0, 30.0)
    g = gm.GeminiLLMProvider(tasiyici=lambda *a: _ok(), uyku=lambda s: None, anahtar=ANAHTAR)
    assert g.beklemeler_429 == () and g.en_cok_tekrar == 2 and g.bekleme_tavani is None


# ================================================================== 5) not defteri

def test_not_defteri_uc_hucre_ve_devam():
    nb = json.loads((KOK / "colab/sahne3d_final.ipynb").read_text())
    kod = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(kod) == 3
    assert 'os.environ.setdefault("MINI_DUNYA_3D_PLAN", "sahne3d")' in kod[1] and "BASTAN = False" in kod[1]
    assert "YOUTUBE" not in kod[1].upper() or "YOUTUBE_YAYIN" not in kod[1]
