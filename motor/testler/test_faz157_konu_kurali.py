"""Faz-157: Türkiye'yi bir ülkeyle savaş/askerî güç karşılaştırmasına sokan konu üretilmez."""
from motor.studyo import konu_kurali as kk, kuyruk_yoneticisi as kq
from motor.anlatim import gz_ortak


def test_hassas():
    for k in ("Türkiye ile İran savaşsa ne olurdu", "Rusya ile Türkiye'nin askerî gücü karşılaştırması",
              "turkiye ile iran savassa ne olurdu", "Bulgaristan Türkiye'ye saldırsaydı ne olurdu"):
        assert kk.hassas(k), k
    for k in ("Çanakkale Savaşı", "Osmanlı I. Dünya Savaşı'na girmeseydi", "Türkiye'nin komşularıyla nüfus karşılaştırması",
              "Avrupa'nın en güçlü 5 ordusu", "Kurtuluş Savaşı'nda Sakarya"):
        assert not kk.hassas(k), k


def test_havuz_ve_istem_suzer():
    h = {"shorts": {"a": ["Türkiye ile Mısır savaşsa ne olurdu", "Şili neden bu kadar uzun"]}}
    assert [x for _, x in kq.konular(h, "shorts")] == ["Şili neden bu kadar uzun"]
    assert "YASAK KONU" in gz_ortak.oncelik("dunya") and "YASAK KONU" in gz_ortak.oncelik("tarih")


def test_yo_havuzunda_kalmadi():
    import yaml
    h = yaml.safe_load(open("kanallar/yo/konu_havuzu.yaml", encoding="utf-8"))
    for mod in ("shorts", "uzun"):
        v = h.get(mod) or []
        hepsi = [x for xs in (v.values() if isinstance(v, dict) else [v]) for x in xs or []]
        assert not [x for x in hepsi if kk.hassas(str(x))]
