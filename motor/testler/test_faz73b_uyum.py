"""PR #37 devamı — Shorts harita ritim bölünmesi (harita ≤ 5.5 sn → devamı 2.5D/AI sahnede) uyum/plan kapısından geçer.

Gerçek koşu hatası: "shorts çekim planı kapıdan geçmedi: {'uyum': ['S2: S4 görsel türü — istenen harita, planlanan
gorsel25d', ...]}". Beklenen bölünme artık uyum hatası değildir; gerçek uyumsuzluklar hâlâ yakalanır."""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from motor.uretim import plan_denetim, sahne_bolucu, uretim_hatti, uyum, veri

KOK = Path(__file__).resolve().parents[2]
PILOT = KOK / "motor/uretim/pilotlar/otlukbeli-1473"
BOS = {"cekimler": {}}


def _g25(gid):
    return {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": gid, "hareket": "zoom_in"}, "aciklama": gid}


def _sen(fmt="shorts"):
    n = [_g25("g1"), {"tur": "harita", "evre": "E1", "metin": "Düğüm"}, {"tur": "harita", "evre": "E2", "metin": "İkinci"},
         _g25("g4"), _g25("g5")]
    return {"format": fmt, "kanca": "S1", "final": "S5",
            "cumleler": [{"id": f"S{i + 1}", "metin": f"Cümle {i + 1}.", "amac": a, "niyet": x}
                         for i, (x, a) in enumerate(zip(n, ["kanca", "baglam", "olay", "donum", "final"]))]}


def _plan_from_taslak(sen, sureler):
    t, cz = 0.0, []
    for i, s in enumerate(sureler):
        cz.append({"cumle": f"S{i + 1}", "ses_bas_sn": t, "ses_sure_sn": s - 0.3, "goruntu_bas_sn": t,
                   "goruntu_son_sn": round(t + s, 3)})
        t = round(t + s, 3)
    ts = sahne_bolucu.cekimlere_bol(sen, cz)
    return {"cozunurluk": [1080, 1920], "cekimler": [
        {"id": x["id"], "tur": x["niyet"]["tur"], "sure_sn": x["sure_sn"],
         "cumleler": [x["cumle"]] + list(x.get("ek_cumleler") or [])} for x in ts]}


# ================================================================== uyum birimi

def test_harita_ritim_bolunmesi_uyum_hatasi_degil():
    sen = _sen()
    plan = _plan_from_taslak(sen, [2.6, 6.8, 5.2, 4.0, 4.4])                         # 12 sn harita → 5.5 + aktarım
    assert [(c["id"], c["tur"], c["cumleler"]) for c in plan["cekimler"]] == [
        ("S1", "gorsel25d", ["S1"]), ("S2", "harita", ["S2"]), ("S4", "gorsel25d", ["S4", "S2", "S3"]),
        ("S5", "gorsel25d", ["S5"])]
    h, satir = uyum.denetle(sen, plan, BOS)
    assert h == []
    k2 = {x["kontrol"]: x for x in next(r for r in satir if r["cumle"] == "S2")["kontroller"]}
    assert k2["S2 görsel türü"]["gecti"] and k2["S4 harita ritim aktarımı"]["gecti"]
    assert "5.50 sn haritada" in k2["S4 harita ritim aktarımı"]["ayrinti"]
    k3 = {x["kontrol"]: x for x in next(r for r in satir if r["cumle"] == "S3")["kontroller"]}
    assert "tek taktik harita" in k3["S4 harita ritim aktarımı"]["ayrinti"]
    assert all(r["gecti"] for r in satir)


def test_gercek_uyumsuzluklar_hala_yakalanir():
    sen = _sen()
    plan = _plan_from_taslak(sen, [2.6, 6.8, 5.2, 4.0, 4.4])
    kotu = copy.deepcopy(plan)                                                        # harita sınırı aşılmış
    kotu["cekimler"][1]["sure_sn"] = 6.8
    assert any("S4 görsel türü" in x for x in uyum.denetle(sen, kotu, BOS)[0])
    birincil = copy.deepcopy(plan)                                                    # harita cümlesi birincil 2.5D
    birincil["cekimler"][1] = {"id": "S2", "tur": "gorsel25d", "sure_sn": 5.5, "cumleler": ["S2"]}
    assert "S2: S2 görsel türü — istenen harita, planlanan gorsel25d" in uyum.denetle(sen, birincil, BOS)[0]
    ters = copy.deepcopy(sen)                                                         # 2.5D cümlesi harita çekiminde
    ters["cumleler"][3]["niyet"] = {"tur": "harita", "evre": "E3"}
    ters["cumleler"][1]["niyet"] = _g25("gx")
    assert uyum.denetle(ters, plan, BOS)[0]
    uzun = _sen("uzun")                                                               # kural yalnız Shorts
    assert any("görsel türü" in x for x in uyum.denetle(uzun, plan, BOS)[0])


def test_kural_kapaliysa_aktarim_kabul_edilmez(monkeypatch):
    sen = _sen()
    plan = _plan_from_taslak(sen, [2.6, 6.8, 5.2, 4.0, 4.4])
    asil = veri.kural
    monkeypatch.setattr(veri, "kural", lambda ad: {**asil(ad), "harita": {}} if ad == "shorts" else asil(ad))
    assert any("görsel türü" in x for x in uyum.denetle(sen, plan, BOS)[0])


# ================================================================== gerçek planlayıcı + plan_denetim + uyum kapısı

def _onbellek_var() -> bool:
    try:
        return bool(veri.kitler()) and bool(veri.takimlar())
    except Exception:   # noqa: BLE001
        return False


@pytest.mark.skipif(not _onbellek_var(), reason="varlık önbelleği yok (gerçek planlayıcı testi)")
@pytest.mark.parametrize("sinir", [5.5, 3.0])   # 3.0: Düğüm anlatımı (4.5 sn) sınırı aşar → devamı da aktarılır
def test_harita_ritimli_sinematik_shorts_plani_kapidan_gecer(tmp_path, monkeypatch, sinir):
    from motor.varlik import tarihi_gorsel
    asil = veri.kural
    monkeypatch.setattr(veri, "kural", lambda ad: {**asil(ad), "harita": {"en_cok_sure_sn": sinir, "tek_harita": True}}
                        if ad == "shorts" else asil(ad))
    monkeypatch.setattr(tarihi_gorsel, "dogrulanmis_dosya", lambda gid: (tmp_path / f"{gid}.jpg", {}))
    d = tmp_path / "is"
    shutil.copytree(PILOT, d)
    s = json.loads((d / "senaryo.json").read_text())
    k = json.loads((d / "konu.json").read_text())
    k["kimlik"] = s["konu"] = "f73b"
    k["hedef_sure_sn"] = [20, 120]
    for i, c in enumerate(s["cumleler"]):                                             # sinematik: 2.5D + 2 harita
        c["niyet"] = ({"tur": "harita", "evre": ["E1", "E2"][i - 1], "metin": f"Evre {i}"} if i in (1, 2)
                      else _g25(f"g-{i}"))
    (d / "senaryo.json").write_text(json.dumps(s, ensure_ascii=False))
    (d / "konu.json").write_text(json.dumps(k, ensure_ascii=False))
    (d / "uretim_ayari.json").write_text(json.dumps({"gorsel_motoru": "sinematik"}))
    r = uretim_hatti.planla(d)
    plan = json.loads((d / "cekim_plani.json").read_text())
    haritalar = [c for c in plan["cekimler"] if c["tur"] == "harita"]
    assert len(haritalar) == 1 and haritalar[0]["sure_sn"] <= sinir
    alici = next(c for c in plan["cekimler"] if "S3" in c["cumleler"])                # ikinci harita cümlesi aktarıldı
    assert alici["tur"] == "gorsel25d" and alici["cumleler"][0] != "S3"
    if sinir == 3.0:                                                                   # gerçek koşudaki 'S2: S4 …' durumu
        assert haritalar[0]["sure_sn"] == 3.0 and alici["cumleler"] == ["S4", "S2", "S3"]
    assert r["hatalar"]["uyum"] == [], r["hatalar"]["uyum"]
    assert r["hatalar"]["plan_denetimi"] == [] and r["hatalar"]["ortu"] == []
    assert plan_denetim.denetle(plan)["gecti"] is True
    assert r["gecti"] is True, {a: b for a, b in r["hatalar"].items() if b}
