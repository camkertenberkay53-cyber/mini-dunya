"""Generate verified, free-first narration WAVs for a topic-driven episode manifest.

Run: python -m motor.sahne3d.episode_narration path/to/episode.json
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


def generate_episode_narration(episode_path: Path, repo_root: Path = ROOT,
                               motor: str | None = None) -> dict[str, Any]:
    episode_path = Path(episode_path).resolve()
    repo_root = Path(repo_root).resolve()
    try:
        episode_path.relative_to(repo_root)
    except ValueError as exc:
        raise ValueError("episode.json must be inside the repository so audio references stay portable") from exc

    episode = json.loads(episode_path.read_text(encoding="utf-8"))
    cues = [x for x in episode.get("audio_cues", []) if x.get("kind") == "narration"]
    if not cues:
        raise ValueError("episode has no narration audio_cues")
    ids = [str(x.get("id") or "") for x in cues]
    if any(not x for x in ids) or len(ids) != len(set(ids)):
        raise ValueError("narration cue ids must be present and unique")
    if any(not str(x.get("text") or "").strip() for x in cues):
        raise ValueError("every narration cue needs non-empty text")

    from motor.uretim import seslendirme
    if motor is None:
        total = float(episode.get("format", {}).get("duration_seconds", 0))
        motor = seslendirme.uzun_tercihi() if total > 60 else seslendirme.tercih()
    sentences = [{"id": str(x["id"]), "metin": str(x["text"]).strip(),
                  **({"okunus": x["okunus"]} if x.get("okunus") else {})} for x in cues]
    measured = seslendirme.olc(sentences, konusan="anlatici", motor=motor, yedek=True)

    filenames = [re.sub(r"[^a-zA-Z0-9_-]+", "-", cue_id).strip("-") or "narration" for cue_id in ids]
    if len(filenames) != len(set(filenames)):
        raise ValueError("narration cue ids collide after safe filename normalization")
    audio_dir = episode_path.parent / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    updated = json.loads(json.dumps(episode, ensure_ascii=False))
    updated_cues = {str(x["id"]): x for x in updated["audio_cues"] if x.get("kind") == "narration"}
    outputs = []
    for cue_id, filename in zip(ids, filenames):
        result = measured[cue_id]
        target = audio_dir / f"{filename}.wav"
        shutil.copy2(Path(result["wav"]), target)
        relative = target.relative_to(repo_root).as_posix()
        cue = updated_cues[cue_id]
        cue.update(reference=relative, status="verified", duration_seconds=float(result["sure_sn"]),
                    tts_motor=result["motor"])
        if result.get("yedek_nedeni"):
            cue["tts_fallback_reason"] = result["yedek_nedeni"]
        outputs.append({"id": cue_id, "reference": relative, "duration_seconds": result["sure_sn"],
                        "motor": result["motor"], "fallback": result.get("yedek_nedeni")})

    temp_path = episode_path.with_suffix(episode_path.suffix + ".tmp")
    temp_path.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp_path.replace(episode_path)
    return {"episode": str(episode_path), "motor_requested": motor, "narration": outputs}


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) not in (1, 2):
        print("Kullanım: python -m motor.sahne3d.episode_narration episode.json [piper|edge|chirp3hd|elevenlabs]")
        return 2
    try:
        report = generate_episode_narration(Path(args[0]), motor=args[1] if len(args) == 2 else None)
    except Exception as exc:
        print(f"NARRATION_FAILED: {type(exc).__name__}: {exc}")
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
