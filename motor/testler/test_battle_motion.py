"""Deterministic tests for the collision recoil envelope used by battle blocking."""
from motor.sahne3d.yonetmen import carpisma_geri_adim


def test_recoil_is_zero_before_at_and_after_impact_window():
    assert carpisma_geri_adim(9, 10) == 0.0
    assert carpisma_geri_adim(10, 10) == 0.0
    assert carpisma_geri_adim(22, 10, sure_kare=12) == 0.0


def test_recoil_peaks_then_returns_smoothly_to_zero():
    values = [carpisma_geri_adim(frame, 100, 0.7, 15) for frame in range(100, 116)]
    assert max(values) <= 0.7
    assert values[0] == 0.0
    assert values[5] == 0.7
    assert values[-1] == 0.0
    assert values[1] < values[2] < values[3] < values[4] < values[5]
    assert values[5] > values[6] > values[7] > values[8] > values[9]


def test_invalid_recoil_parameters_fail_closed_to_zero():
    assert carpisma_geri_adim(105, 100, mesafe_m=-1) == 0.0
    assert carpisma_geri_adim(105, 100, sure_kare=1) == 0.0
