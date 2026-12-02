"""Topic-driven episode adapter for the existing Blender 3D scene director.

This module is deliberately bpy-free. It converts an episode package into deterministic,
auditable render jobs and blocks jobs whose declared historical assets are missing.
It does not invent models, uniforms, props, or historical facts.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from motor.sahne3d import kurallar, qa3d, varlik_deposu, yonetmen

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIBRARY = ROOT / "assets" / "3d_library"

# Explicit, conservative mappings to capabilities already implemented by the director.
# Unsupported shot types (map/title) are handled by the editorial layer, not faked as 3D.
RULES = (
    (("deniz", "gemi", "donanma", "çıkarma", "cikarma", "filo", "liman", "sea", "ship", "fleet", "landing", "harbor"), "deniz_savasi", "gemi_seferi"),
    (("kuşatma", "kusatma", "kale", "sur", "mancınık", "mancinik", "topçu", "topcu", "siege", "castle", "wall", "catapult", "cannon"), "kale_surlari", "mancinik_atisi"),
    (("taht", "saray", "divan", "hükümdar", "hukumdar", "taç", "tac", "palace", "throne", "ruler", "court"), "saray_salonu", "yuruyus"),
    (("süvari", "suvari", "atlı", "atli", "hücum", "hucum", "akın", "akin", "cavalry", "charge", "mounted"), "acik_arazi", "kosan_suvari"),
)
SHOT_OVERRIDES = {
    "aerial": ("acik_arazi", "yuruyen_ordu"),
    "establishing": ("acik_arazi", "yuruyen_ordu"),
    "tracking": ("acik_arazi", "kosan_suvari"),
    "wide": ("acik_arazi", "yuruyen_ordu"),
    "medium": ("acik_arazi", "yuruyen_ordu"),
    "aftermath": ("acik_arazi", "yuruyen_ordu"),
    "closeup": ("acik_arazi", "yuruyen_ordu"),  # Director converts to compliant medium/long framing.
}
EDITORIAL_TYPES = {"title"}


def _norm(value: str) -> str:
    value = value.casefold().replace("ı", "i")
    return re.sub(r"\s+", " ", value)


def _route(shot: dict[str, Any], episode: dict[str, Any]) -> tuple[str, str] | None:
    shot_type = str(shot.get("shot_type", "")).casefold()
    if shot_type in EDITORIAL_TYPES:
        return None
    if shot_type == "map":
        return ("__unsupported__", "__map_compositor__")
    haystack = _norm(" ".join((str(episode.get("title", "")), str(episode.get("region", "")),
                               str(episode.get("environment", {}).get("biome", "")),
                               str(shot.get("description", "")))))
    for keywords, set_name, action in RULES:
        if any(_norm(word) in haystack for word in keywords):
            return set_name, action
    if shot_type in SHOT_OVERRIDES:
        return SHOT_OVERRIDES[shot_type]
    # Never silently replace an unclassified historical scene with a generic marching army.
    # The episode package must explicitly select a supported director set/action instead.
    return "__unsupported__", f"unclassified_{shot_type or 'unknown'}"


def build_plan(episode: dict[str, Any], profile: str = "final", library: Path | None = None) -> dict[str, Any]:
    """Create an auditable episode plan; never starts a render."""
    if episode.get("schema_version") != "1.0":
        raise ValueError("episode schema_version must be 1.0")
    fmt = episode.get("format") or {}
    fps = int(fmt.get("fps", 24))
    total = float(fmt.get("duration_seconds", 0))
    if fps not in (24, 25, 30, 50, 60) or total <= 0:
        raise ValueError("invalid fps or duration")
    assets = {a["id"]: a for a in episode.get("assets", [])}
    jobs, blockers, warnings = [], [], []
    for cue in episode.get("audio_cues", []):
        if cue.get("status") == "verified":
            ref = cue.get("reference")
            if not ref or not (ROOT / ref).is_file():
                blockers.append(f"verified audio cue missing on disk: {cue.get('id')}: {ref}")
    for asset in assets.values():
        if asset.get("status") == "verified":
            ref = str(asset.get("reference") or "")
            if not ref:
                blockers.append(f"{asset['id']}: verified asset has no reference")
            elif ref.startswith("res://"):
                blockers.append(f"{asset['id']}: Godot res:// asset is not a verified Blender library asset")
            elif ref and not (ROOT / ref.split("#", 1)[0]).exists():
                blockers.append(f"{asset['id']}: verified Blender asset path does not exist: {ref}")
    elapsed = 0.0
    for index, shot in enumerate(episode.get("shots", []), start=1):
        duration = float(shot.get("duration_seconds", 0))
        if duration <= 0:
            blockers.append(f"{shot.get('id', index)}: duration must be positive")
            continue
        shot_id = str(shot.get("id", f"shot-{index:02d}"))
        missing_refs = [asset_id for asset_id in shot.get("required_asset_ids", []) if asset_id not in assets]
        # A declared asset is not production-ready merely because it is present in the package.
        # "limited" is a review state, not permission to use it in a final historical shot.
        unavailable = [asset_id for asset_id in shot.get("required_asset_ids", [])
                       if asset_id in assets and assets[asset_id].get("status") != "verified"]
        if missing_refs:
            blockers.append(f"{shot_id}: undeclared assets: {', '.join(missing_refs)}")
        if unavailable:
            states = ", ".join(f"{asset_id}={assets[asset_id].get('status')}" for asset_id in unavailable)
            blockers.append(f"{shot_id}: required historical assets are not verified: {states}")
        explicit = shot.get("engine")
        if explicit:
            if explicit.get("kind") == "editorial" and explicit.get("template") == "title":
                route = None
            elif explicit.get("kind") == "3d":
                route = (str(explicit.get("set", "")), str(explicit.get("action", "")))
            else:
                route = ("__unsupported__", str(explicit.get("template", explicit.get("kind", "unknown"))))
        else:
            route = _route(shot, episode)
        job = {"shot_id": shot_id, "start_seconds": round(elapsed, 3),
               "duration_seconds": duration, "shot_type": shot.get("shot_type"),
               "description": shot.get("description", ""),
               "required_asset_ids": list(shot.get("required_asset_ids", [])),
               "fallback": shot.get("fallback", "")}
        if route is None:
            job.update(kind="editorial", renderer="editorial_compositor")
            jobs.append(job)
            elapsed += duration
            continue
        set_name, action = route
        known_sets = kurallar.ayar()["setler"]
        known_actions = kurallar.ayar()["kamera_yonetmeni"]["aksiyonlar"]
        allowed_actions = set(known_sets.get(set_name, {}).get("aksiyonlar", [])) if set_name in known_sets else set()
        if set_name not in known_sets or action not in known_actions or action not in allowed_actions:
            blockers.append(f"{shot_id}: director capability not implemented: {set_name}/{action}")
            job.update(kind="3d", set=set_name, action=action, status="unsupported")
        else:
            seed = int(episode.get("seed", 1473)) + index * 101
            hint = " ".join((episode.get("period", ""), episode.get("region", ""),
                             episode.get("environment", {}).get("biome", ""),
                             shot.get("description", "")))
            tariff = yonetmen.sahne_tarifi(set_name, action, duration, fps=fps, tohum=seed, ipucu=hint)
            preflight = qa3d.on_denetim(tariff, profile, library)
            if preflight:
                blockers.extend(f"{shot_id}: {problem}" for problem in preflight)
            job.update(kind="3d", renderer="blender_scene_director", set=set_name, action=action,
                       seed=seed, atmosphere_hint=hint, director_shots=len(tariff["cekimler"]),
                       director_preflight=preflight, status="blocked" if preflight or unavailable or missing_refs else "planned")
        jobs.append(job)
        elapsed += duration
    if abs(elapsed - total) > max(0.25, total * 0.03):
        blockers.append(f"shot duration sum {elapsed:.2f}s does not match episode duration {total:.2f}s")
    if not jobs:
        blockers.append("episode contains no renderable or editorial shots")
    return {
        "episode_id": episode.get("id"),
        "title": episode.get("title"),
        "profile": profile,
        "format": fmt,
        "jobs": jobs,
        "timeline_seconds": round(elapsed, 3),
        "blockers": sorted(set(blockers)),
        "warnings": warnings,
        "ready_to_render": not blockers and all(j.get("status") != "blocked" for j in jobs),
        "publication_ready": False,
        "publication_note": "Only a completed render, final QA, audio/subtitle mix and human visual review can mark a video publishable."
    }


def load_episode(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert a topic episode package into a Blender scene-director plan.")
    parser.add_argument("episode", type=Path)
    parser.add_argument("--profile", choices=("onizleme", "cpu_onizleme", "hizli", "final"), default="final")
    parser.add_argument("--library", type=Path, default=DEFAULT_LIBRARY)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--render", action="store_true", help="Render only after every preflight gate passes.")
    args = parser.parse_args(argv)
    episode = load_episode(args.episode)
    plan = build_plan(episode, args.profile, args.library)
    if args.render and not plan["ready_to_render"]:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        print("RENDER BLOCKED: preflight gates did not pass.")
        return 2
    if args.render:
        if args.profile == "final":
            from motor.sahne3d.final_cli import gpu_var
            if not gpu_var().get("var"):
                print("RENDER BLOCKED: final profile requires a detected GPU runner.")
                return 2
        try:
            from motor.sahne3d.episode_render import render_episode
            report = render_episode(episode, plan, args.library, args.output or (ROOT / "out" / plan["episode_id"]))
        except Exception as exc:
            print(f"EPISODE_RENDER_FAILED: {type(exc).__name__}: {exc}")
            return 1
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    rendered = json.dumps(plan, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + chr(10), encoding="utf-8")
    print(rendered)
    return 0 if plan["ready_to_render"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
