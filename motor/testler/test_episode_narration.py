"""Offline tests for episode-level narration synthesis orchestration."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from motor.sahne3d.episode_narration import generate_episode_narration


def test_episode_narration_uses_free_tts_and_writes_verified_wav_references(tmp_path, monkeypatch):
    episode_dir = tmp_path / "motor" / "studyo" / "bolumler" / "demo"
    episode_dir.mkdir(parents=True)
    wav = tmp_path / "cached.wav"
    wav.write_bytes(b"RIFF-test")
    episode_path = episode_dir / "episode.json"
    episode_path.write_text(json.dumps({
        "format": {"duration_seconds": 45},
        "audio_cues": [{
            "id": "line-1", "kind": "narration", "text": "Ordu yola çıktı.",
            "at_seconds": 0, "duration_seconds": 1, "reference": None, "status": "missing"
        }]
    }), encoding="utf-8")
    calls = []
    fake = SimpleNamespace(
        tercih=lambda: "piper",
        uzun_tercihi=lambda: "edge",
        olc=lambda sentences, **kwargs: (
            calls.append((sentences, kwargs)) or
            {"line-1": {"wav": str(wav), "sure_sn": 2.35, "motor": "piper"}}
        ),
    )
    monkeypatch.setitem(sys.modules, "motor.uretim.seslendirme", fake)

    report = generate_episode_narration(episode_path, repo_root=tmp_path)

    saved = json.loads(episode_path.read_text(encoding="utf-8"))
    cue = saved["audio_cues"][0]
    assert cue["status"] == "verified"
    assert cue["reference"] == "motor/studyo/bolumler/demo/audio/line-1.wav"
    assert cue["duration_seconds"] == 2.35
    assert cue["tts_motor"] == "piper"
    assert (tmp_path / cue["reference"]).read_bytes() == b"RIFF-test"
    assert calls[0][1] == {"konusan": "anlatici", "motor": "piper", "yedek": True}
    assert report["narration"][0]["motor"] == "piper"


def test_long_episode_selects_free_edge_default(tmp_path, monkeypatch):
    episode_dir = tmp_path / "episode"
    episode_dir.mkdir()
    wav = tmp_path / "cached.wav"
    wav.write_bytes(b"RIFF-test")
    episode_path = episode_dir / "episode.json"
    episode_path.write_text(json.dumps({
        "format": {"duration_seconds": 900},
        "audio_cues": [{"id": "n1", "kind": "narration", "text": "Anlatım.",
                        "at_seconds": 0, "duration_seconds": 1, "reference": None, "status": "missing"}]
    }), encoding="utf-8")
    calls = []
    fake = SimpleNamespace(
        tercih=lambda: "piper",
        uzun_tercihi=lambda: "edge",
        olc=lambda sentences, **kwargs: (
            calls.append(kwargs) or {"n1": {"wav": str(wav), "sure_sn": 1.2, "motor": "edge"}}
        ),
    )
    monkeypatch.setitem(sys.modules, "motor.uretim.seslendirme", fake)
    generate_episode_narration(episode_path, repo_root=tmp_path)
    assert calls[0]["motor"] == "edge"


def test_episode_narration_rejects_paths_outside_repository(tmp_path):
    outside = tmp_path / "episode.json"
    outside.write_text('{"audio_cues": []}', encoding="utf-8")
    with pytest.raises(ValueError, match="inside the repository"):
        generate_episode_narration(outside, repo_root=tmp_path / "repo")
