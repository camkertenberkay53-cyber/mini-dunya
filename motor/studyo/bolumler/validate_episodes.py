#!/usr/bin/env python3
"""Dependency-free structural and asset-readiness checks for episode packages."""
import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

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

def main():
    paths = [Path(p) for p in sys.argv[1:]] if len(sys.argv) > 1 else sorted(BASE.glob("*/episode.json"))
    if not paths:
        print("No episode packages found.")
        return 1
    for path in paths:
        validate(path)
    if ERRORS:
        print("\n".join(ERRORS))
        return 1
    print(f"EPISODE_PACKAGES_OK: {len(paths)} package(s)")
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        missing = sum(a.get("status") == "missing" for a in data.get("assets", []))
        print(f"- {data['id']}: {len(data['shots'])} shots, {missing} missing assets")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
