"""Deterministic tests for the collision recoil envelope used by battle blocking."""
from motor.sahne3d.yonetmen import animasyon_adi_sec, carpisma_geri_adim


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



def test_walk_request_never_falls_back_to_idle_before_movement():
    names = ["Idle", "Run", "Death"]
    assert animasyon_adi_sec(names, ("Walk",)) == "Run"


def test_gallop_request_prefers_run_over_idle_when_gallop_missing():
    names = ["Idle", "Run", "Stand"]
    assert animasyon_adi_sec(names, ("Gallop", "Run", "Horse")) == "Run"


def test_attack_request_does_not_select_death_or_unrelated_kick():
    names = ["Idle", "Death", "Kick", "Attack"]
    assert animasyon_adi_sec(names, ("Attack",)) == "Attack"


def test_strict_animation_selection_does_not_silently_substitute():
    assert animasyon_adi_sec(["Idle", "Run"], ("Attack",), kati=True) is None



def test_hit_reaction_is_only_selected_when_a_real_hit_clip_exists():
    names = ["Idle", "Walk", "Death", "HitReact"]
    assert animasyon_adi_sec(names, ("hit", "damage", "stagger", "react"), kati=True) == "HitReact"
    assert animasyon_adi_sec(["Idle", "Walk", "Death"], ("hit", "damage", "stagger", "react"), kati=True) is None

def test_cavalry_motion_decelerates_smoothly_after_impact():
    from motor.sahne3d.yonetmen import suvari_hucum_mesafesi

    impact, entry_speed, exit_speed, brake = 2.0, 8.0, 2.0, 0.3
    before = suvari_hucum_mesafesi(impact, impact, entry_speed, exit_speed, brake)
    at_start = suvari_hucum_mesafesi(impact + 1e-6, impact, entry_speed, exit_speed, brake)
    at_end = suvari_hucum_mesafesi(impact + brake, impact, entry_speed, exit_speed, brake)
    after = suvari_hucum_mesafesi(impact + brake + 0.2, impact, entry_speed, exit_speed, brake)

    assert abs((at_start - before) / 1e-6 - entry_speed) < 1e-3
    assert abs((after - at_end) / 0.2 - exit_speed) < 1e-6
    assert before < at_start < at_end < after

def test_invalid_cavalry_motion_parameters_fail_closed_before_and_after_impact():
    from motor.sahne3d.yonetmen import suvari_hucum_mesafesi

    assert suvari_hucum_mesafesi(1.0, 2.0, -1.0, 2.0, 0.3) == 0.0
    assert suvari_hucum_mesafesi(1.0, 2.0, 8.0, -1.0, 0.3) == 0.0
    assert suvari_hucum_mesafesi(1.0, 2.0, 8.0, 2.0, 0.0) == 0.0


def test_blender_cavalry_helper_rejects_invalid_speed_before_impact():
    import ast
    from pathlib import Path

    source = Path(__file__).parents[1] / "sahne3d" / "blender_sahne.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    helper = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                  and node.name == "suvari_hucum_mesafesi")
    module = ast.Module(body=[helper], type_ignores=[])
    namespace = {}
    exec(compile(module, str(source), "exec"), namespace)
    assert namespace["suvari_hucum_mesafesi"](1.0, 2.0, -1.0, 2.0, 0.3) == 0.0


def test_cavalry_blender_scene_uses_smooth_impact_deceleration():
    import ast
    from pathlib import Path

    source = Path(__file__).parents[1] / "sahne3d" / "blender_sahne.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    helper = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                  and node.name == "suvari_hucum_mesafesi")
    scene = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name == "set_acik_arazi")
    assert any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
               and node.func.id == "suvari_hucum_mesafesi" for node in ast.walk(scene))
    assert any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
               and node.func.id == "min" for node in ast.walk(helper))


def test_shape_key_channel_never_receives_armature_hit_reaction():
    """Shape-key animation must not reuse the armature-only hit reaction clip."""
    import ast
    from pathlib import Path

    source = Path(__file__).parents[1] / "sahne3d" / "blender_sahne.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    kalabalik = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "kalabalik_kur"
    )
    shape_key_calls = []
    for node in ast.walk(kalabalik):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name) or node.func.id != "nla_ata":
            continue
        if node.args and isinstance(node.args[0], ast.Attribute) and node.args[0].attr == "shape_keys":
            shape_key_calls.append(node)
    assert shape_key_calls, "shape-key NLA call not found"
    for call in shape_key_calls:
        tepki = next((kw.value for kw in call.keywords if kw.arg == "tepki"), None)
        assert isinstance(tepki, ast.Constant) and tepki.value is None

def test_infantry_hit_reaction_starts_on_cavalry_impact_frame():
    """The walk strip must end immediately before the impact-frame hit strip."""
    import ast
    from pathlib import Path

    source = Path(__file__).parents[1] / "sahne3d" / "blender_sahne.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Name) and node.func.id == "kalabalik_kur"]
    battle_call = next(
        node for node in calls
        if any(kw.arg == "tepki_kare" and isinstance(kw.value, ast.Name) and kw.value.id == "kir"
               for kw in node.keywords)
    )
    bitis = next(kw.value for kw in battle_call.keywords if kw.arg == "bitis")
    assert isinstance(bitis, ast.BinOp)
    assert isinstance(bitis.left, ast.Name) and bitis.left.id == "kir"
    assert isinstance(bitis.op, ast.Sub)
    assert isinstance(bitis.right, ast.Constant) and bitis.right.value == 1
