"""Faz-73 — Shorts taktik harita süresi (≤ 5.5 sn, yalnız 'Düğüm'), harita etiket çakışması, final hareketi ve ses
uyumu, binek artifact koşulu (offline)."""
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
import pytest
import soundfile as sf
import yaml

from motor.uretim import gorsel25d, harita, planlayici, sahne_bolucu, sozlesme, veri

KOK = Path(__file__).resolve().parents[2]
OTL = json.loads((KOK / "motor/uretim/pilotlar/otlukbeli-1473/konu.json").read_text())["harita"]


def _g25(gid, hareket="zoom_in"):
    return {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": gid, "hareket": hareket}}


def _sen(niyetler, amaclar=None):
    amaclar = amaclar or ["kanca", "baglam", "olay", "donum", "final", "final"][:len(niyetler)]
    return {"format": "shorts", "kanca": "S1", "final": f"S{len(niyetler)}",
            "cumleler": [{"id": f"S{i + 1}", "metin": f"Cümle {i + 1}.", "amac": a, "niyet": n}
                         for i, (n, a) in enumerate(zip(niyetler, amaclar))]}


def _cz(sureler):
    t, out = 0.0, []
    for i, s in enumerate(sureler):
        out.append({"cumle": f"S{i + 1}", "ses_bas_sn": t, "ses_sure_sn": s - 0.3, "goruntu_bas_sn": t,
                    "goruntu_son_sn": round(t + s, 3)})
        t = round(t + s, 3)
    return out


HARITA = {"tur": "harita", "evre": "E1"}


# ================================================================== 1) taktik harita süresi

def test_iki_ardisik_harita_12_sn_yerine_tek_dugum_5_5_sn():
    sen = _sen([_g25("a"), dict(HARITA), {"tur": "harita", "evre": "E2"}, _g25("b"), _g25("c")])
    cz = _cz([2.6, 6.8, 5.2, 4.0, 4.4])                                              # haritalar toplam 12 sn
    c = sahne_bolucu.cekimlere_bol(sen, cz)
    haritalar = [x for x in c if x["niyet"]["tur"] == "harita"]
    assert len(haritalar) == 1 and haritalar[0]["cumle"] == "S2" and haritalar[0]["sure_sn"] == 5.5
    assert all(x["sure_sn"] <= 5.5 for x in haritalar)
    s4 = next(x for x in c if x["cumle"] == "S4")                                   # bir sonraki sinematik sahne
    assert s4["sure_sn"] == pytest.approx(4.0 + 1.3 + 5.2) and s4["ek_cumleler"] == ["S2", "S3"]
    assert s4["aktarilan_sn"] == pytest.approx(6.5)
    assert sum(x["sure_sn"] for x in c) == pytest.approx(sahne_bolucu.toplam_sure(cz))   # toplam süre korunur
    t = 0.0
    for x in c:                                                                        # ardışık zaman çizgisi
        assert x["bas_sn"] == pytest.approx(t)
        t += x["sure_sn"]
    assert [x["id"] for x in sen["cumleler"]] == ["S1", "S2", "S3", "S4", "S5"]    # senaryo değişmedi
    assert sen["cumleler"][3]["niyet"] == _g25("b")


def test_her_cumle_yine_bir_cekimde_gorunur_plan_ortusu():
    sen = _sen([_g25("a"), dict(HARITA), {"tur": "harita", "evre": "E2"}, _g25("b"), _g25("c")])
    c = sahne_bolucu.cekimlere_bol(sen, _cz([2.6, 6.8, 5.2, 4.0, 4.4]))
    plan = {"cekimler": [{"id": t["id"], "cumleler": [t["cumle"]] + list(t.get("ek_cumleler") or [])} for t in c]}
    assert sozlesme.plan_ortusu(plan, sen) == []
    alici, _, _ = planlayici.cekim_kur(dict(next(t for t in c if t["cumle"] == "S4"), metin="x"), "osmanli-15yy",
                                       9 / 16, [], 1, harita=OTL)
    assert alici["cumleler"] == ["S4", "S2", "S3"] and alici["sure_sn"] == pytest.approx(10.5)
    kur, eks, _ = planlayici.cekim_kur(dict(next(t for t in c if t["cumle"] == "S2"), metin="x"), "osmanli-15yy",
                                       9 / 16, [], 1, harita=OTL)
    assert kur["sure_sn"] == 5.5 and kur["harita"]["evre"] == "E1" and not eks


def test_harita_sonda_ise_onceki_sinematik_sahne_uzar_kisa_harita_aynen():
    sen = _sen([_g25("a"), _g25("b"), dict(HARITA)], ["kanca", "olay", "final"])
    c = sahne_bolucu.cekimlere_bol(sen, _cz([2.5, 4.0, 8.0]))
    assert [x["sure_sn"] for x in c] == [2.5, pytest.approx(6.5), 5.5]
    assert c[1]["ek_cumleler"] == ["S3"]
    kisa = sahne_bolucu.cekimlere_bol(_sen([_g25("a"), dict(HARITA), _g25("b")], ["kanca", "baglam", "final"]),
                                      _cz([2.5, 4.8, 4.0]))
    assert [x["sure_sn"] for x in kisa] == [2.5, 4.8, 4.0] and "ek_cumleler" not in kisa[2]


def test_sinematik_olmayan_planda_harita_dokunulmaz():
    sen = _sen([{"tur": "3d"}, dict(HARITA), {"tur": "harita", "evre": "E2"}, {"tur": "3d"}], ["kanca", "baglam", "olay", "final"])
    c = sahne_bolucu.cekimlere_bol(sen, _cz([2.5, 6.8, 5.2, 4.0]))
    assert [x["sure_sn"] for x in c if x["niyet"]["tur"] == "harita"] == [6.8, 5.2]   # blender3d planı aynen


def test_kural_dosyasi_ve_sema():
    k = veri.kural("shorts")
    assert k["harita"] == {"en_cok_sure_sn": 5.5, "tek_harita": True} and k["final_hareket_dogrusal"] is True
    plan_cekimi = {"gorsel25d": {"gorsel_id": "x", "hareket": "zoom_in", "ease": "lin"}}
    sema = json.loads((KOK / "motor/uretim/semalar/cekim_plani.schema.json").read_text())
    g25 = json.dumps(sema)
    assert '"ease": {"enum": ["inout", "lin", "in", "out"]' in g25.replace("\n", "") or "\"ease\"" in g25
    assert plan_cekimi["gorsel25d"]["ease"] in gorsel25d.EASE_TURLERI


# ================================================================== 2) final hareketi

def test_final_cekim_dogrusal_kamera_ve_senaryo_degismez():
    sen = _sen([_g25("a"), dict(HARITA), _g25("b"), _g25("c", "sabit")], ["kanca", "baglam", "olay", "final"])
    once = copy.deepcopy(sen)
    c = sahne_bolucu.cekimlere_bol(sen, _cz([2.5, 4.0, 4.0, 7.5]))
    assert c[-1]["niyet"]["gorsel25d"]["ease"] == "lin" and c[-1]["niyet"]["gorsel25d"]["hareket"] == "zoom_in"
    assert all("ease" not in (x["niyet"].get("gorsel25d") or {}) for x in c[:-1])
    assert sen == once
    y = gorsel25d.yumusat(c[-1]["niyet"]["gorsel25d"])
    assert y["hareket"]["ease"] == "lin" and gorsel25d.yumusat({"gorsel_id": "x"})["hareket"]["ease"] == "inout"


def test_dogrusal_kamera_son_kareye_dek_surer():
    from kaos.sinema import kamera
    h = gorsel25d.yumusak_kamera("zoom_in")
    sure, fps = 9.0, 30
    n = int(sure * fps)
    for ease, beklenen in (("lin", True), ("inout", False)):
        z = [kamera.konum(dict(h, ease=ease), i / (n - 1))[2] for i in range(n)]
        son_adim = z[-1] - z[-2]
        ort = (z[-1] - z[0]) / (n - 1)
        son_15 = z[-1] - z[-1 - int(1.5 * fps)]
        if beklenen:
            assert son_adim == pytest.approx(ort, rel=1e-6) and son_15 >= 0.16 * (z[-1] - z[0])
        else:
            assert son_adim < 0.05 * ort and son_15 < 0.08 * (z[-1] - z[0])            # eski: sonda neredeyse durur


def test_render_son_1_5_sn_hareketli(tmp_path):
    from kaos.sinema import motor
    img = cv2.GaussianBlur(cv2.resize(np.random.default_rng(1).integers(0, 255, (24, 14, 3), dtype=np.uint8),
                                      (540, 960), interpolation=cv2.INTER_CUBIC), (31, 31), 0)
    cv2.imwrite(str(tmp_path / "g.png"), img)
    farklar = {}
    for ease in ("lin", "inout"):
        s = {"id": "x", "gorsel": str(tmp_path / "g.png"), "sure_render": 6.0, "titresimsiz": True, "guc": 1.0,
             "sarsinti": 0.0, "yorunge": 0.0, "nefes_aktif": False,
             "kamera": dict(gorsel25d.yumusak_kamera("zoom_in"), ease=ease)}
        v = tmp_path / f"{ease}.mp4"
        motor.sahne_render(s, str(v), 270, 480, 30, log=lambda *a: None)
        kareler = []
        for t in (4.5, 5.95):
            p = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", str(v), "-frames:v", "1", "-f",
                                "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
            kareler.append(np.frombuffer(p.stdout[: 270 * 480], np.uint8).astype(np.int16))
        farklar[ease] = float(np.abs(kareler[1] - kareler[0]).mean())
    assert farklar["lin"] > 1.3 * farklar["inout"] and farklar["lin"] > 0.3          # sonda yavaşlamaz


# ================================================================== 3) harita etiketleri

def _cakisma(a, b):
    return harita._kesisim(a, b) > 0


@pytest.mark.parametrize("evre", [e["id"] for e in OTL["evreler"]])
def test_etiketler_kutu_ok_ve_birbirinin_ustune_binmez(evre):
    h = harita.Harita(OTL)
    ev = harita.evre_bul(OTL, evre)[0]
    y = h.etiket_yerlesimi(ev)
    kutular = {b["id"]: h.birlik_kutusu(b, b["konum"]) for b in ev["birlikler"]}
    etiket = list(y["kutular"].items())
    for i, (ad, r) in enumerate(etiket):
        for _, r2 in etiket[i + 1:]:
            assert not _cakisma(r, r2), f"{evre}: {ad} başka bir etiketle çakışıyor"
        for bid, kb in kutular.items():
            assert not _cakisma(r, kb), f"{evre}: {ad} etiketi {bid} kutusunun üstünde"
        for o in ev.get("oklar", []):
            noktalar, yar = h.ok_noktalari(o)
            assert min(harita._nokta_kutu_uzaklik(q, r) for q in noktalar) >= yar, f"{evre}: {ad} ok üstünde"
        for e in h._sabit_engeller:
            assert not _cakisma(r, e), f"{evre}: {ad} sabit yazıyla çakışıyor"
        alan = h.gorunur_alan(ev)
        assert r[0] >= alan[0] and r[2] <= alan[2] and r[1] >= alan[1] and r[3] <= alan[3], f"{evre}: {ad} görünmüyor"


def test_kenardaki_birligin_etiketi_gorunur_alanda_kalir():
    v = copy.deepcopy(OTL)
    ev = v["evreler"][0]
    ev["birlikler"] = [dict(ev["birlikler"][0], id="kenar", konum=[5.0, 0.05], ad="Uzun Bir Kenar Birliği Adı")]
    ev["oklar"] = []
    h = harita.Harita(v)
    r = h.etiket_yerlesimi(ev)["kutular"]["kenar"]
    alan = h.gorunur_alan(ev)
    assert r[1] >= alan[1] and r[3] <= alan[3] and r[0] >= alan[0] and r[2] <= alan[2]


def test_eski_yerlesim_cakisiyordu_ve_yeni_belirlenimci():
    h = harita.Harita(OTL)
    ev = harita.evre_bul(OTL, "E2")[0]
    eski = []                                                                          # Faz-72: hep kutunun 24 px altı
    for b in ev["birlikler"]:
        px, py = h.p(b["konum"])
        _, hh = h.kutu_boyu(b)
        eski.append(h.metin_kutusu((px, py + hh / 2 + 24 * harita.S), b["ad"], harita.ETIKET_BOY))
    tepe = OTL["arazi"]["tepeler"][0]
    c = h.p(tepe["merkez"])
    eski.append(h.metin_kutusu((c[0], c[1] - tepe["yaricap_km"] * h.olcek * 0.35), tepe["ad"], 28, harita.FONT_I))
    kutular = [h.birlik_kutusu(b, b["konum"]) for b in ev["birlikler"]]
    oklar = [h.ok_noktalari(o) for o in ev["oklar"]]
    cakisan = sum(1 for r in eski if any(_cakisma(r, k) for k in kutular) or
                  any(min(harita._nokta_kutu_uzaklik(q, r) for q in n) < y for n, y in oklar))
    assert cakisan >= 1                                                                # sorun gerçekten vardı
    assert harita.Harita(OTL).etiket_yerlesimi(ev) == h.etiket_yerlesimi(ev)


def test_etiket_birlikle_kayar_ve_render_calisir(tmp_path):
    h = harita.Harita(OTL)
    ev, on = harita.evre_bul(OTL, "E2")
    a = harita.kare(h, ev, on, 0.0, None)
    b = harita.kare(h, ev, on, 1.0, None)
    assert a.size == b.size == (1080, 1920)
    yer = h.etiket_yerlesimi(ev)
    assert set(yer["birlik"]) == {x["id"] for x in ev["birlikler"] if x.get("ad")}
    r = harita.render(OTL, "E2", 0.4, tmp_path / "h.mp4", boyut=(540, 960))
    assert r["kare"] == 12 and (tmp_path / "h.mp4").stat().st_size > 0


# ================================================================== 4) final sesi

def _ks():
    return veri.kural("kurgu")["kayit_sesleri"]


def test_sinematik_finalde_kus_civiltisi_yok_blender3dde_aynen():
    from motor.uretim import kurgu
    plan = {"tohum": 3, "cekimler": [{"id": "S1", "cumleler": ["S1"], "sure_sn": 4.0},
                                     {"id": "S2", "cumleler": ["S2"], "sure_sn": 6.0}],
            "ses": {"cizelge": [{"cumle": "S1", "goruntu_bas_sn": 0, "goruntu_son_sn": 4},
                                {"cumle": "S2", "goruntu_bas_sn": 4, "goruntu_son_sn": 10}]}}
    amac = {"S1": "olay", "S2": "final"}
    tiz = {}
    for sin in (True, False):
        alt = np.zeros(int(10 * kurgu.SR), np.float32)
        kurgu._eylem_sesleri(alt, plan, _ks(), amac, sinematik=sin)
        tiz[sin] = float(np.abs(alt[int(4 * kurgu.SR):]).max())
    assert tiz[True] == 0.0 and tiz[False] > 0.01


def test_outro_neseli_ses_elenir_ruzgar_atmosfer_tercih_edilir(tmp_path, monkeypatch):
    from motor.studyo import sinematik_ses as ss, varlik_katalogu as vk
    from motor.uretim import ses_yonetmeni
    k = tmp_path / "kut"
    (k / "sfx_kutuphanesi").mkdir(parents=True)
    monkeypatch.setenv("VARLIK_KUTUPHANESI", str(k))
    monkeypatch.setenv("VARLIK_INDEKSI", str(k / "i.json"))
    ss._ONB.clear()
    sr = 48000
    t = np.arange(8 * sr) / sr
    kus = (np.sin(2 * np.pi * 4200 * t) * (np.sin(2 * np.pi * 6 * t) > 0.6)).astype(np.float32) * 0.5
    ruzgar = np.convolve(np.random.default_rng(2).standard_normal(len(t)), np.ones(600) / 600, "same").astype(np.float32) * 8
    sf.write(k / "sfx_kutuphanesi" / "birds_chirping_outro_ambience.wav", kus, sr)
    sf.write(k / "sfx_kutuphanesi" / "calm_outro_ambience.wav", kus, sr)              # adı masum ama tiz (kuş)
    sf.write(k / "sfx_kutuphanesi" / "low_wind_outro_atmosphere.wav", ruzgar, sr)
    sf.write(k / "sfx_kutuphanesi" / "soft_outro_ambience.wav", ruzgar * 0.9, sr)      # uygun ama 'rüzgâr' adı yok
    assert ss.tiz_payi(kus, sr) > 0.9 and ss.tiz_payi(ruzgar, sr) < 0.05
    sen = ses_yonetmeni.yonet({"format": "shorts", "kanca": "S1", "final": "S2", "cumleler": [
        {"id": "S1", "metin": "Neden?", "amac": "kanca", "niyet": {"tur": "gorsel25d"}},
        {"id": "S2", "metin": "Bir çağ kapandı.", "amac": "final", "niyet": {"tur": "gorsel25d"}}]})
    plan = {"format": "shorts", "ses": {"cizelge": [
        {"cumle": "S1", "goruntu_bas_sn": 0, "goruntu_son_sn": 3, "ses_bas_sn": 0},
        {"cumle": "S2", "goruntu_bas_sn": 3, "goruntu_son_sn": 9, "ses_bas_sn": 3}]}}
    for uretim in ("u1", "u2", "u3"):
        y = ss.Yonetmen(plan, sen, sr, vk.Secici(vk.guncelle(), uretim), {})
        y.uygula(np.zeros(10 * sr, np.float32), None)
        outro = [r["dosya"] for r in y.rapor if r["kategori"] == "outro_ambient"]
        assert outro == ["low_wind_outro_atmosphere.wav"]                              # rüzgâr/atmosfer önce
        assert all(x["dosya"] != "birds_chirping_outro_ambience.wav" for x in y.yedek)  # adı neşeli: hiç denenmez
    (k / "sfx_kutuphanesi" / "low_wind_outro_atmosphere.wav").unlink()
    (k / "sfx_kutuphanesi" / "soft_outro_ambience.wav").unlink()
    y = ss.Yonetmen(plan, sen, sr, vk.Secici(vk.guncelle(), "u4"), {})
    alt = np.zeros(10 * sr, np.float32)
    y.uygula(alt, None)
    assert not [r for r in y.rapor if r["kategori"] == "outro_ambient"]             # kuş yerine hiç outro
    assert any("tiz/neşeli" in x["neden"] for x in y.yedek) and float(np.abs(alt).max()) == 0.0
    assert [x["dosya"] for x in y.yedek] == ["calm_outro_ambience.wav"]                 # kuş adlı dosya hiç yüklenmez


# ================================================================== 5) iş akışı

def test_binek_artifact_indirmesi_kosullu():
    w = yaml.safe_load((KOK / ".github/workflows/belgesel_uret.yml").read_text())
    plan = w["jobs"]["plan"]
    assert plan["outputs"]["binek_var"] == "${{ steps.binek.outputs.var }}"
    adim = next(s for s in plan["steps"] if s.get("id") == "binek")
    assert adim["if"] == "always()" and "/tmp/motor_onbellek/binek" in adim["run"]
    for is_ in ("render", "kurgu"):
        d = [s for s in w["jobs"][is_]["steps"] if (s.get("with") or {}).get("name") == "binek"]
        assert len(d) == 1 and d[0]["if"] == "${{ needs.plan.outputs.binek_var == 'true' }}" and d[0]["continue-on-error"]
