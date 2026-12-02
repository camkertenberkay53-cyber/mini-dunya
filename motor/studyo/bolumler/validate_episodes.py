#!/usr/bin/env python3
"""JSON-schema, structural and asset-readiness checks for episode packages."""
import argparse
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

from motor.sahne3d.episode_director import build_plan

ROOT = Path(__file__).resolve().parents[3]
BASE = Path(__file__).resolve().parent
SCHEMA = json.loads((BASE / "episode.schema.json").read_text(encoding="utf-8"))
SCHEMA_VALIDATOR = Draft202012Validator(SCHEMA)
REQUIRED = ("schema_version", "id", "title", "period", "date_or_range", "region",
            "language", "format", "style", "factions", "environment", "assets",
            "shots", "audio_cues", "titles")
ERRORS = []

def fail(path, message):
    ERRORS.append(f"{path}: {message}")

def validate(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        fail(path, f"invalid JSON: {exc}")
        return
    for error in sorted(SCHEMA_VALIDATOR.iter_errors(data), key=lambda e: list(e.path)):
        location = ".".join(str(x) for x in error.path) or "$"
        fail(path, f"schema {location}: {error.message}")
    for key in REQUIRED:
        if key not in data:
            fail(path, f"missing required field: {key}")
    if data.get("schema_version") != "1.0":
        fail(path, "unsupported schema_version")
    fmt = data.get("format", {})
    if fmt.get("aspect_ratio") == "9:16" and fmt.get("height", 0) <= fmt.get("width", 0):
        fail(path, "9:16 episode must have height > width")
    if not data.get("shots"):
        fail(path, "at least one shot is required")
    assets = {a.get("id"): a for a in data.get("assets", [])}
    for faction in data.get("factions", []):
        for asset_id in faction.get("unit_asset_ids", []):
            if asset_id not in assets:
                fail(path, f"faction {faction.get('id')} references undeclared asset {asset_id}")
    for shot in data.get("shots", []):
        engine = shot.get("engine")
        if engine:
            if engine.get("kind") == "3d" and not (engine.get("set") and engine.get("action")):
                fail(path, f"shot {shot.get('id')} has incomplete 3D engine route")
            elif engine.get("kind") == "editorial" and engine.get("template") != "title":
                fail(path, f"shot {shot.get('id')} has unsupported editorial template")
            elif engine.get("kind") not in ("3d", "editorial"):
                fail(path, f"shot {shot.get('id')} has unknown engine kind")
        for asset_id in shot.get("required_asset_ids", []):
            if asset_id not in assets:
                fail(path, f"shot {shot.get('id')} references undeclared asset {asset_id}")
            elif assets[asset_id].get("status") == "missing" and not shot.get("fallback"):
                fail(path, f"shot {shot.get('id')} requires missing asset {asset_id} without fallback")
    for asset in data.get("assets", []):
        ref = asset.get("reference")
        if asset.get("status") == "verified" and ref and ref.startswith("res://"):
            rel = ref.split("#", 1)[0].replace("res://", "")
            if not (ROOT / "motor/godot" / rel).exists() and rel != "varlik/faz3/takimlar.json":
                fail(path, f"verified project asset path does not exist: {ref}")
    for cue in data.get("audio_cues", []):
        ref = cue.get("reference")
        if cue.get("status") == "verified" and ref and not (ROOT / ref).exists():
            fail(path, f"verified audio file does not exist: {ref}")
    total = sum(float(s.get("duration_seconds", 0)) for s in data.get("shots", []))
    target = float(fmt.get("duration_seconds", 0))
    if target and abs(total - target) > max(0.25, target * 0.03):
        fail(path, f"shot durations sum to {total:.2f}s but episode target is {target:.2f}s")

def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate episode structure and report actual production readiness.")
    parser.add_argument("episodes", nargs="*", type=Path, help="Optional episode.json paths")
    parser.add_argument("--require-ready", action="store_true",
                        help="Return exit code 2 unless every episode passes Blender final-profile preflight.")
    args = parser.parse_args(argv)
    paths = args.episodes or sorted(BASE.glob("*/episode.json"))
    if not paths:
        print("No episode packages found.")
        return 1
    for path in paths:
        validate(path)
    if ERRORS:
        print("\\n".join(ERRORS))
        return 1

    not_ready = []
    print(f"EPISODE_PACKAGES_VALID: {len(paths)} package(s)")
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = sum(a.get("status") == "missing" for a in data.get("assets", []))
        limited = sum(a.get("status") == "limited" for a in data.get("assets", []))
        try:
            plan = build_plan(data, profile="final")
            ready = bool(plan["ready_to_render"])
            blockers = plan["blockers"]
        except Exception as exc:
            ready = False
            blockers = [f"preflight exception: {type(exc).__name__}: {exc}"]
        state = "FINAL_PREFLIGHT_READY" if ready else "NOT_RENDER_READY"
        print(f"- {data['id']}: {state}; {len(data['shots'])} shots; {missing} missing assets; {limited} limited assets")
        if not ready:
            not_ready.append((data["id"], blockers))
            for blocker in blockers:
                print(f"    BLOCKER: {blocker}")
    if args.require_ready and not_ready:
        print(f"FINAL_READINESS_FAILED: {len(not_ready)} package(s) blocked.")
        return 2
    if not_ready:
        print(f"STRUCTURE_OK_BUT_RENDER_BLOCKED: {len(not_ready)} package(s) need production work.")
    else:
        print("ALL_EPISODES_PASS_FINAL_PREFLIGHT (render and visual QA still required).")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
