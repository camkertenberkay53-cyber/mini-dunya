"""Faz-91 — ana kanalda günde 2 Shorts: 15:00 belirlenen sistem + 18:00 yalnız harita; İngilizce kanal yalnız harita."""
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))

from motor.studyo import kuyruk_yoneticisi as k  # noqa: E402

HAVUZ = {"shorts": {"a": ["Konu Bir", "Konu İki", "Konu Üç", "Konu Dört", "Konu Beş", "Konu Altı"]}, "uzun": {"a": []}}


def _takvim():
    return {"otomatik": {"acik": True, "ileri_gun": 1, "uzun_gunler": [],
                         "shorts_saatleri": ["15:00", {"saat": "18:00", "tarz": "harita", "baslangic": "2026-12-07"}]}}


def test_harita_slotu_kendi_tarziyla_ve_baslangictan_itibaren():
    gorevler = k.otomatik_gorevler(_takvim(), {}, HAVUZ, datetime(2026, 12, 6, 9, tzinfo=timezone.utc))
    g6 = [g for g in gorevler if "2026-12-06T" in g["yayin_tarihi_saati"]]
    g7 = [g for g in gorevler if "2026-12-07T" in g["yayin_tarihi_saati"]]
    assert len(g6) == 1 and "tarz" not in g6[0]                    # başlangıçtan önce yalnız 15:00
    assert [g.get("tarz") for g in g7] == [None, "harita"]
    assert len({g["konu"] for g in gorevler}) == len(gorevler)      # konu tekrarı yok


def test_gercek_takvim_ve_kanallar():
    t = k.takvim_oku(KOK / "yayin_takvimi.yaml")
    assert k.takvim_denetle(t) == []
    saatler = t["otomatik"]["shorts_saatleri"]
    assert saatler[0]["saat"] == "12:00" and saatler[1] == "15:00" and saatler[2]["saat"] == "18:00"   # Faz-119: 3 Shorts
    assert t["otomatik"]["uzun_gunler"] == [7] and t["otomatik"]["uzun_hafta_araligi"] == 2
    kanallar = yaml.safe_load((KOK / "kanallar.yaml").read_text(encoding="utf-8"))
    assert kanallar["tr"]["tarz"] == "karma" and kanallar["en"]["tarz"] == "harita"
