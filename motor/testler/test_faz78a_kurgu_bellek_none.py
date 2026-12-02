"""Faz-78a — kurgu raporunda isteğe bağlı render bellek ölçümleri."""
from motor.uretim.kurgu import _tepe_bellek_gb


def test_tepe_bellek_none_degerlerini_atlar_ve_olculen_maksimumu_dondurur():
    cekimler = [
        {"cekim": "S1", "tepe_bellek_gb": None},
        {"cekim": "S2", "tepe_bellek_gb": 2.4},
        {"cekim": "S3", "tepe_bellek_gb": None},
        {"cekim": "S4", "tepe_bellek_gb": 3.1},
    ]
    assert _tepe_bellek_gb(cekimler) == 3.1


def test_hicbir_cekim_bellek_olcmediyse_none_dondurur():
    cekimler = [
        {"cekim": "S1", "tepe_bellek_gb": None},
        {"cekim": "S2"},
    ]
    assert _tepe_bellek_gb(cekimler) is None


def test_gercek_sifir_olcumu_none_ile_karistirilmaz():
    cekimler = [
        {"cekim": "S1", "tepe_bellek_gb": None},
        {"cekim": "S2", "tepe_bellek_gb": 0.0},
    ]
    assert _tepe_bellek_gb(cekimler) == 0.0


def test_bos_cekim_listesi_none_dondurur():
    assert _tepe_bellek_gb([]) is None
