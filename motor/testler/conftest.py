"""Ortak test ayarı (Faz-71): haftalık bütçe defteri her testte geçici dosyadır — gerçek defter (Actions Cache /
yerel önbellek) testlerden etkilenmez, testler de birbirinin harcamasını görmez."""
import pytest


@pytest.fixture(autouse=True)
def _gecici_butce_defteri(tmp_path, monkeypatch):
    monkeypatch.setenv("BUTCE_DEFTERI", str(tmp_path / "butce_defteri_test.json"))
    monkeypatch.delenv("MINI_DUNYA_WEEKLY_BUDGET_TL", raising=False)
    # Faz-72: varlık indeksi ve kullanım günlüğü de geçici (depodaki indeks testlerden değişmez)
    monkeypatch.setenv("VARLIK_INDEKSI", str(tmp_path / "varlik_indeksi_test.json"))
    monkeypatch.setenv("VARLIK_KULLANIMI", str(tmp_path / "varlik_kullanimi_test.json"))
    yield
    from motor.orkestrasyon import butce
    butce.kapat()
