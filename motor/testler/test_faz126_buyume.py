"""Faz-126: büyüme kolları — iki bölümlü Shorts, daha kısa Shorts, daha çok Shorts slotu."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from motor.anlatim import uretim as ur
from motor.studyo import kuyruk_yoneticisi as kq

KOK = Path(__file__).resolve().parents[2]


def _gorevler(takvim, havuz, durum=None):
    t = kq.takvim_oku(KOK / takvim)
    h = kq.havuz_oku(KOK / havuz)
    return kq.otomatik_gorevler(t, durum or {}, h, datetime(2026, 12, 11, 6, tzinfo=timezone.utc))


def test_iki_bolumlu_hikaye_ardisik_gunlerde():
    gs = _gorevler("yayin_takvimi.yaml", "konu_havuzu.yaml")
    p = {g["yayin_tarihi_saati"][:10]: g for g in gs if g["yayin_tarihi_saati"].endswith("T18:00:00+03:00")}
    for a, b in (("2026-12-10", "2026-12-11"), ("2026-12-12", "2026-12-13")):   # 10 Aralık'tan dönüşümlü
        assert p[a]["konu"].startswith("@parca:1:") and "-p1-" in p[a]["kimlik"] and p[a]["kategori"] is not None
        assert p[b]["konu"] == "@parca:2:" + p[a]["konu"].split(":", 2)[2] and "-p2-" in p[b]["kimlik"]


def test_ikinci_bolum_durumdan_kurulur():
    durum = {"s-2026-12-12-p1-mohac-meydan-muharebesi": {"durum": "yuklendi", "publishAt": "2026-12-12T15:00:00Z"}}
    h = kq.havuz_oku(KOK / "konu_havuzu.yaml")
    assert kq.parca2_adayi(durum, [], datetime(2026, 12, 13).date(), "18:00", h) == \
        ("@parca:2:Mohaç Meydan Muharebesi", "p2-mohac-meydan-muharebesi")
    durum["s-2026-12-12-p1-mohac-meydan-muharebesi"]["durum"] = "hata"
    assert kq.parca2_adayi(durum, [], datetime(2026, 12, 13).date(), "18:00", h) is None


def test_slot_sayilari():
    tr = [g for g in _gorevler("yayin_takvimi.yaml", "konu_havuzu.yaml")
          if g["mod"] == "shorts" and g["yayin_tarihi_saati"].startswith("2026-12-12")]
    yo = [g for g in _gorevler("kanallar/yo/yayin_takvimi.yaml", "kanallar/yo/konu_havuzu.yaml")
          if g["mod"] == "shorts" and g["yayin_tarihi_saati"].startswith("2026-12-12")]
    assert len(tr) == 4 and len(yo) == 5
    assert len({g["kimlik"] for g in tr + yo}) == 9


def test_kisa_shorts_ve_parca_istemi():
    assert ur.BICIM["shorts"]["hedef_sn"] == (45, 75) and ur.BICIM["shorts"]["kelime"] == (100, 160)   # Faz-127
    assert "sonucu SÖYLEMEDEN" in ur.parca_odagi(1) and "(1. Bölüm)" in ur.parca_odagi(1)
    assert "Dün o anda kalmıştık" in ur.parca_odagi(2)


def test_saat_eslestirme_ve_bos_kimlik():
    """Gün ortasına yeni saat eklenince kayıtlar kaymaz; durumdaki boş 'kimlik' görev kimliğini ezmez."""
    t = kq.takvim_oku(KOK / "kanallar/yo/yayin_takvimi.yaml")
    h = kq.havuz_oku(KOK / "kanallar/yo/konu_havuzu.yaml")
    durum = {"s-2026-12-09-gundem": {"durum": "yuklendi", "publishAt": "2026-12-09T09:30:00Z"},
             "s-2026-12-09-yarim-kalan": {"durum": "hata", "deneme": 1, "kimlik": ""}}
    simdi = datetime(2026, 12, 9, 9, 15, tzinfo=timezone.utc)
    gs = {g["yayin_tarihi_saati"][11:16]: g for g in kq.birlestir(t, durum, h, simdi)
          if g["yayin_tarihi_saati"].startswith("2026-12-09")}
    assert gs["12:30"]["kimlik"] == "s-2026-12-09-gundem"
    assert gs["16:30"]["kimlik"] == "s-2026-12-09-yarim-kalan"
    assert gs["18:30"]["konu"].startswith("@parca:1:")
    assert kq.siradaki(t, durum, simdi, h)["kimlik"] == "s-2026-12-09-yarim-kalan"
