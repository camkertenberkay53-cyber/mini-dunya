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


def test_otlukbeli_package_uses_only_supported_scene_actions():
    from pathlib import Path
    from motor.sahne3d.episode_director import load_episode

    root = Path(__file__).resolve().parents[2]
    episode = load_episode(root / "motor/studyo/bolumler/otlukbeli-1473/episode.json")
    plan = build_plan(episode, profile="onizleme", library=root / "assets/3d_library")

    assert plan["timeline_seconds"] == 10
    assert plan["ready_to_render"], plan["blockers"]
    assert all(job.get("status") == "planned" for job in plan["jobs"] if job["kind"] == "3d")
    assert all(job.get("status") != "unsupported" for job in plan["jobs"])
    assert not any("director capability not implemented" in item for item in plan["blockers"])
    assert all(job.get("action") in ("yuruyen_ordu", "kosan_suvari")
               for job in plan["jobs"] if job["kind"] == "3d")
    assert all(asset.get("status") != "verified" or not str(asset.get("reference", "")).startswith("res://")
               for asset in episode["assets"])
    title_impact = next(cue for cue in episode["audio_cues"] if cue["id"] == "title_impact")
    assert title_impact["at_seconds"] == 8.25


def test_asset_selection_requires_named_locomotion_and_idle_clips():
    from motor.sahne3d.render_blender import hareket_klibi_uygun

    assert hareket_klibi_uygun({
        "animasyonlar": ["HumanArmature|Idle", "HumanArmature|Walking", "HumanArmature|Run"]
    }, "insan")
    assert not hareket_klibi_uygun({
        "animasyonlar": ["Armature|mixamo.com|Layer0"]
    }, "insan")
    assert hareket_klibi_uygun({
        "animasyonlar": ["AnimalArmature|Idle", "AnimalArmature|Gallop"]
    }, "at")
    assert not hareket_klibi_uygun({"animasyonlar": []}, "at")


def test_asset_preflight_rejects_unusable_human_and_horse_clips():
    from motor.sahne3d.varlik_deposu import varlik_denetle

    human = {"id": "human-no-actions", "kategori": "karakterler", "dosya": "human.glb",
             "iskelet": True, "animasyonlar": ["Armature|mixamo.com|Layer0"],
             "kaynak_turu": "modelleme"}
    horse = {"id": "horse-no-gallop", "kategori": "hayvanlar", "dosya": "horse.glb",
             "iskelet": True, "animasyonlar": ["Horse|Idle"], "kaynak_turu": "modelleme"}
    assert any("Walk/Run and Idle/Stand" in x for x in varlik_denetle(human))
    assert any("Gallop/Run" in x for x in varlik_denetle(horse))


def test_registered_otlukbeli_preview_models_have_required_named_clips():
    import json
    from pathlib import Path
    from motor.sahne3d.render_blender import hareket_klibi_uygun

    root = Path(__file__).resolve().parents[2]
    registry = json.loads((root / "assets/3d_library/kayit.json").read_text(encoding="utf-8"))
    by_id = {item["id"]: item for item in registry["varliklar"]}
    infantry = by_id["karakterler-sovalye_quaternius"]
    horse = by_id["hayvanlar-at_quaternius"]
    assert hareket_klibi_uygun(infantry, "insan")
    assert hareket_klibi_uygun(horse, "at")
    assert not hareket_klibi_uygun(by_id["karakterler-sovalye_zirhli"], "insan")
    assert not hareket_klibi_uygun(by_id["hayvanlar-at_gercekci"], "at")


def test_asset_preflight_accepts_models_with_required_scene_clips():
    from motor.sahne3d.varlik_deposu import varlik_denetle

    human = {"id": "human-ready", "kategori": "karakterler", "dosya": "human.glb",
             "iskelet": True, "animasyonlar": ["HumanArmature|Idle", "HumanArmature|Walking"],
             "kaynak_turu": "modelleme"}
    horse = {"id": "horse-ready", "kategori": "hayvanlar", "dosya": "horse.glb",
             "iskelet": True, "animasyonlar": ["AnimalArmature|Idle", "AnimalArmature|Gallop"],
             "kaynak_turu": "modelleme"}
    assert varlik_denetle(human) == []
    assert varlik_denetle(horse) == []

def test_asset_selector_excludes_rigged_but_incompatible_models(tmp_path, monkeypatch):
    from motor.sahne3d import render_blender

    assets = [
        {"id": "human-bad", "kategori": "karakterler", "rol": "insan", "dosya": "human_bad.glb",
         "animasyonlar": ["Armature|mixamo.com|Layer0"], "stilize": False},
        {"id": "human-good", "kategori": "karakterler", "rol": "insan", "dosya": "human_good.glb",
         "animasyonlar": ["Human|Idle", "Human|Walking"], "stilize": True},
        {"id": "horse-bad", "kategori": "hayvanlar", "rol": "at", "dosya": "horse_bad.glb",
         "animasyonlar": ["Horse|Idle"], "stilize": False},
        {"id": "horse-good", "kategori": "hayvanlar", "rol": "at", "dosya": "horse_good.glb",
         "animasyonlar": ["Animal|Idle", "Animal|Gallop"], "stilize": True},
    ]
    for asset in assets:
        (tmp_path / asset["dosya"]).touch()

    monkeypatch.setattr(render_blender.vd, "tara", lambda _root: assets)
    monkeypatch.setattr(render_blender.vd, "varlik_denetle", lambda *_args, **_kwargs: [])

    selected = render_blender.varlik_sec(tmp_path, test_modu=False)

    assert [item["id"] for item in selected["insan"]] == ["human-good"]
    assert [item["id"] for item in selected["at"]] == ["horse-good"]

