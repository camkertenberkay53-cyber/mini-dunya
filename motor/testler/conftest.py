"""Ortak test ayarı (Faz-71): haftalık bütçe defteri her testte geçici dosyadır — gerçek defter (Actions Cache /
yerel önbellek) testlerden etkilenmez, testler de birbirinin harcamasını görmez."""
import pytest


@pytest.fixture(autouse=True)
def _gecici_butce_defteri(tmp_path, monkeypatch):
    monkeypatch.setenv("BUTCE_DEFTERI", str(tmp_path / "butce_defteri_test.json"))
    monkeypatch.delenv("MINI_DUNYA_WEEKLY_BUDGET_TL", raising=False)
    yield
    from motor.orkestrasyon import butce
    butce.kapat()
