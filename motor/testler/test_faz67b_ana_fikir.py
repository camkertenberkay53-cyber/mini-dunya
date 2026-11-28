"""Faz-67b — sinematik Shorts senaryosunda tek 'ana_fikir' garantisi (offline; Gemini taklit).

Kök neden (Kadeş gerçek koşusu, 2026-11-28): düzeltme turunun 'ÖNCEKİ SENARYO' JSON'u yalnız 'cumleler'i taşıyordu;
Gemini kökteki 'ana_fikir' alanını (şemada isteğe bağlı) yanıtta düşürdü → anlati.shorts_denetle her turda
"Shorts senaryosunun tek bir 'ana_fikir' cümlesi olmalı" hatasıyla durdu."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("otonom_uret_67b", KOK / "otonom_uret.py")
ou = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ou)

KONU = {"kimlik": "kades-mo1274-oto", "format": "shorts", "baslik": "Kadeş", "ozet": "o", "hedef_sure_sn": [45, 60],
        "harita": {"evreler": [{"id": "E1", "baslik": "Dizilış"}]}}
GORSEL = [{"gorsel_id": "g1", "aciklama": "ordugâh"}]
AF = "Kadeş'te iki büyük ordu çarpıştı ama kesin bir galip çıkmadı."


def _sen(ana_fikir=AF, isaretli=()):
    cs = [{"id": f"S{i}", "metin": f"cümle {i}", "amac": "ana_fikir" if f"S{i}" in isaretli else a, "kartlar": ["C1"],
           "niyet": {"tur": "harita", "evre": "E1", "metin": f"b{i}"}}
          for i, a in enumerate(("kanca", "olay", "final"), 1)]
    s = {"baslik": "Kadeş", "kanca": "S1", "final": "S3", "cumleler": cs}
    if ana_fikir is not None:
        s["ana_fikir"] = ana_fikir
    return s


def test_sinematik_istemde_tek_ana_fikir_kurali():
    k = ou.sinematik_kurallari(KONU, GORSEL)
    assert ou.ANA_FIKIR_KURALI in k
    assert "tam olarak BİR 'ana_fikir'" in k and "Ne 0 ne 2" in k and "KÖKÜNDE" in k
    assert ou.ANA_FIKIR_KURALI in ou.gorsel_kurallari(KONU, GORSEL, "sinematik")


def test_blender3d_istemi_degismedi():
    assert ou.ANA_FIKIR_KURALI not in ou.gorsel_kurallari(KONU, GORSEL)
    gb = ou.geri_besleme_kurali([ou.ANA_FIKIR_HATASI], _sen(None))
    assert "ANA FİKİR" not in gb and "ana_fikir" not in gb.split("ÖNCEKİ SENARYO")[1]   # yalnız cumleler


def test_hata_metni_dogrulayiciyla_ayni():
    from motor.uretim import anlati
    assert ou.ANA_FIKIR_HATASI in (KOK / "motor/uretim/anlati.py").read_text()
    h, _ = anlati.shorts_denetle({"format": "shorts", "cumleler": [{"id": "S1", "metin": "a", "amac": "kanca"}],
                                  "kanca": "S1", "final": "S1"}, {"S1": {"sure_sn": 1.0}})
    assert ou.ANA_FIKIR_HATASI in h


def test_sayim():
    assert ou.ana_fikir_sayimi(_sen()) == {"kok": "gecerli", "cumleler": []}
    assert ou.ana_fikir_sayimi(_sen(None, ("S2",))) == {"kok": "yok", "cumleler": ["S2"]}
    assert ou.ana_fikir_sayimi(_sen(["a", "b"]))["kok"] == "gecersiz (list)"
    assert ou.ana_fikir_sayimi(_sen("kısa"))["kok"] == "gecersiz (str)"
    assert ou.ana_fikir_sayimi(None) == {"kok": "yok", "cumleler": []}


def test_geri_beslemede_sayim_ve_yerel_duzeltme_0():
    gb = ou.geri_besleme_kurali([ou.ANA_FIKIR_HATASI], _sen(None), "sinematik")
    assert "önceki senaryoda 0 ana fikir işareti var (kök 'ana_fikir' alanı: yok; 'ana_fikir' olarak işaretlenmiş " \
           "cümle sayısı: 0)" in gb
    assert "TAM OLARAK 1 olmalı" in gb and "başka hiçbir cümleyi değiştirme" in gb
    assert any("TEK 'ana_fikir'" in x for x in ou.GERI_BESLEME_SINEMATIK) and ou.GERI_BESLEME_SINEMATIK[-1] in gb


def test_geri_beslemede_sayim_2_isaretli_cumle():
    gb = ou.geri_besleme_kurali([ou.ANA_FIKIR_HATASI], _sen(AF, ("S2",)), "sinematik")
    assert "önceki senaryoda 2 ana fikir işareti var" in gb and "işaretlenmiş cümle sayısı: 1 — S2" in gb
    assert "işaretini kaldırıp" in gb
    gb = ou.geri_besleme_kurali([ou.ANA_FIKIR_HATASI], None, "sinematik")   # önceki senaryo yoksa da yön verilir
    assert "0 ana fikir işareti" in gb


def test_onceki_senaryo_json_kok_alanlari_tasir():
    gb = ou.geri_besleme_kurali(["S2: x"], _sen(), "sinematik")
    j = json.loads(gb.split("ÖNCEKİ SENARYO (temel al; yalnız düzeltilecek cümleleri değiştir):\n")[1])
    assert j["ana_fikir"] == AF and j["kanca"] == "S1" and j["final"] == "S3" and j["baslik"] == "Kadeş"
    assert "ANA FİKİR DÜZELTMESİ" not in gb                                        # hata yoksa sayım satırı yok


def _uret(monkeypatch, yanitlar, denetle):
    from motor.uretim import senaryo_uretici
    monkeypatch.setattr(senaryo_uretici, "istem", lambda k, a, h: "TEMEL")
    monkeypatch.setattr(ou, "kaynak_ihtiyati_kurali", lambda a, b: "")
    monkeypatch.setattr(ou, "rol_adlarini_esle", lambda s, k: [])
    monkeypatch.setattr(ou, "senaryo_denetle", denetle)
    istemler = []

    class G:
        def tamamla(self, istem, adim, baglam):
            istemler.append(istem)
            return json.dumps(yanitlar.pop(0))
    return G(), istemler


def test_duzeltme_turunda_dusen_ana_fikir_korunur_ve_isteme_girer(monkeypatch):
    tur = {"n": 0}

    def denetle(s, ara, konu, gorseller, olc=None, motor="blender3d"):
        tur["n"] += 1
        if not ou.ana_fikir_sayimi(s)["kok"] == "gecerli":
            return [ou.ANA_FIKIR_HATASI]
        return ["S2: 'tartismali' karta dayanıyor"] if tur["n"] == 1 else []
    g, istemler = _uret(monkeypatch, [_sen(), _sen(None)], denetle)
    s, gecmis = ou.senaryo_uret(g, KONU, {}, GORSEL, motor="sinematik")
    assert s["ana_fikir"] == AF and len(gecmis) == 2 and gecmis[-1]["hatalar"] == []
    assert ou.ANA_FIKIR_KURALI in istemler[0] and f'"ana_fikir": "{AF}"' in istemler[1]


def test_isaretli_cumle_varsa_kopyalanmaz_geri_beslenir(monkeypatch):
    tur = {"n": 0}

    def denetle(s, ara, konu, gorseller, olc=None, motor="blender3d"):
        tur["n"] += 1
        say = ou.ana_fikir_sayimi(s)
        if say["kok"] != "gecerli" or say["cumleler"]:
            return [ou.ANA_FIKIR_HATASI]
        return ["S3: x"] if tur["n"] == 1 else []
    g, istemler = _uret(monkeypatch, [_sen(), _sen(None, ("S2",)), _sen()], denetle)
    s, gecmis = ou.senaryo_uret(g, KONU, {}, GORSEL, motor="sinematik")
    assert [x["hatalar"] for x in gecmis] == [["S3: x"], [ou.ANA_FIKIR_HATASI], []]   # işaretli cümle varken kopyalanmaz
    assert "önceki senaryoda 1 ana fikir işareti var (kök 'ana_fikir' alanı: yok; " in istemler[2]
    assert "işaretlenmiş cümle sayısı: 1 — S2" in istemler[2]


def test_blender3d_senaryo_uret_ana_fikir_kopyalamaz(monkeypatch):
    def denetle(s, ara, konu, gorseller, olc=None):
        return [] if s.get("ana_fikir") else [ou.ANA_FIKIR_HATASI]
    g, _ = _uret(monkeypatch, [dict(_sen(), cumleler=[]), _sen(None), _sen(None), _sen(None)],
                 lambda s, *a: ["x"] if not s["cumleler"] else denetle(s, *a))
    monkeypatch.setattr(ou, "gorsel_kurallari", lambda k, g_: "")
    try:
        ou.senaryo_uret(g, KONU, {}, GORSEL)
        assert False, "blender3d davranışı değişti"
    except ou.UretimHatasi as e:
        assert ou.ANA_FIKIR_HATASI in str(e)
