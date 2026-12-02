"""Offline tests for the topic-driven episode adapter."""
from motor.sahne3d.episode_director import build_plan, _route

def _episode():
    return {
        "schema_version": "1.0", "id": "test-episode", "title": "A Siege",
        "period": "medieval", "region": "Anatolia", "language": "tr",
        "format": {"aspect_ratio": "9:16", "width": 1080, "height": 1920, "fps": 24, "duration_seconds": 8},
        "environment": {"biome": "upland"},
        "assets": [{"id": "infantry", "kind": "character", "status": "verified",
                    "reference": "assets/3d_library/karakterler/infantry.glb", "notes": "test"}],
        "shots": [
            {"id": "s1", "duration_seconds": 4, "shot_type": "wide",
             "description": "The army approaches the castle walls", "required_asset_ids": ["infantry"], "fallback": "map", "engine": {"kind": "3d", "set": "kale_surlari", "action": "mancinik_atisi"}},
            {"id": "s2", "duration_seconds": 4, "shot_type": "title",
             "description": "Title card", "required_asset_ids": [], "fallback": "title", "engine": {"kind": "editorial", "template": "title"}}
        ]
    }

def test_editorial_shots_do_not_fake_3d():
    p = _route({"shot_type": "title", "description": "title"}, _episode())
    assert p is None

def test_topic_plan_preserves_timeline_and_creates_jobs():
    plan = build_plan(_episode(), profile="cpu_onizleme", library=None)
    assert plan["timeline_seconds"] == 8
    assert len(plan["jobs"]) == 2
    assert plan["jobs"][0]["kind"] == "3d"
    assert plan["jobs"][1]["kind"] == "editorial"

def test_missing_required_asset_blocks_render():
    e = _episode()
    e["assets"][0]["status"] = "missing"
    plan = build_plan(e, profile="cpu_onizleme", library=None)
    assert not plan["ready_to_render"]
    assert any("not verified" in x for x in plan["blockers"])

def test_duration_mismatch_blocks_render():
    e = _episode()
    e["format"]["duration_seconds"] = 12
    plan = build_plan(e, profile="cpu_onizleme", library=None)
    assert not plan["ready_to_render"]
    assert any("does not match" in x for x in plan["blockers"])

def test_unsupported_historical_action_blocks_render():
    e = _episode()
    e["shots"][0]["engine"]["action"] = "cannon_volley"
    plan = build_plan(e, profile="cpu_onizleme", library=None)
    assert not plan["ready_to_render"]
    assert any("not implemented" in x for x in plan["blockers"])


def test_unimplemented_editorial_template_blocks_render():
    e = _episode()
    e["shots"][1]["engine"]["template"] = "map"
    plan = build_plan(e, profile="cpu_onizleme", library=None)
    assert not plan["ready_to_render"]
    assert any("director capability not implemented" in x for x in plan["blockers"])


def test_unclassified_scene_is_blocked_instead_of_faking_generic_army():
    e = _episode()
    e["title"] = "A Scientific Discovery"
    e["shots"][0]["description"] = "A scholar studies an astronomical instrument"
    e["shots"][0].pop("engine")
    plan = build_plan(e, profile="cpu_onizleme", library=None)
    assert not plan["ready_to_render"]
    assert any("unclassified_wide" in x for x in plan["blockers"])


def test_limited_required_asset_blocks_final_render():
    e = _episode()
    e["assets"][0]["status"] = "limited"
    plan = build_plan(e, profile="cpu_onizleme", library=None)
    assert not plan["ready_to_render"]
    assert any("not verified" in x and "infantry=limited" in x for x in plan["blockers"])


def test_missing_required_asset_reference_is_not_treated_as_verified():
    e = _episode()
    e["assets"][0]["status"] = "missing"
    plan = build_plan(e, profile="cpu_onizleme", library=None)
    assert not plan["ready_to_render"]
    assert any("not verified" in x for x in plan["blockers"])


def test_real_otlukbeli_demo_is_blocked_until_blender_assets_and_actions_are_verified():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    episode_path = root / "motor/studyo/bolumler/otlukbeli-1473/episode.json"
    episode = json.loads(episode_path.read_text(encoding="utf-8"))
    plan = build_plan(episode, profile="cpu_onizleme", library=None)

    assert episode["format"]["duration_seconds"] == 10  # technical prototype, not a publishable episode
    assert plan["ready_to_render"] is False
    assert any("Godot res:// asset is not a verified Blender library asset" in item
               for item in plan["blockers"])
    assert any("not verified" in item and "osm_yeniceri_kilic" in item
               for item in plan["blockers"])
    assert any("director capability not implemented: acik_arazi/top_atisi" in item
               for item in plan["blockers"])


def test_otlukbeli_validator_distinguishes_valid_package_from_render_readiness():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    episode = json.loads((root / "motor/studyo/bolumler/otlukbeli-1473/episode.json").read_text(encoding="utf-8"))
    plan = build_plan(episode, profile="final", library=root / "assets/3d_library")

    assert plan["ready_to_render"] is False
    assert plan["publication_ready"] is False
    assert any("osm_yeniceri_kilic=missing" in item for item in plan["blockers"])
    assert any("director capability not implemented: acik_arazi/top_atisi" in item
               for item in plan["blockers"])

 
def test_long_form_episode_requires_15_to_20_minutes():
    e = _episode()
    e["format"].update(aspect_ratio="16:9", width=1920, height=1080, duration_seconds=960)
    e["shots"][0]["duration_seconds"] = 480
    e["shots"][1]["duration_seconds"] = 480
    plan = build_plan(e, profile="cpu_onizleme", library=None)
    assert not any("long-form 16:9 episode must be" in item for item in plan["blockers"])

    e["format"]["duration_seconds"] = 600
    plan = build_plan(e, profile="cpu_onizleme", library=None)
    assert any("long-form 16:9 episode must be 900-1200 seconds" in item for item in plan["blockers"])


def test_independent_vertical_shorts_must_not_exceed_60_seconds():
    e = _episode()
    e["format"]["duration_seconds"] = 61
    e["shots"][0]["duration_seconds"] = 30
    e["shots"][1]["duration_seconds"] = 31
    plan = build_plan(e, profile="cpu_onizleme", library=None)
    assert any("independent vertical Shorts episode must be at most 60 seconds" in item
               for item in plan["blockers"])
