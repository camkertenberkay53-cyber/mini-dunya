"""Tests for the one-command topic-to-video orchestrator."""
import json
from pathlib import Path

import pytest

from otonom_uret import UretimHatasi, tek_komut_uret


def _plan(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    return {
        "kimlik": "topic-shorts",
        "arastirma": {"kayit": 12},
        "isler": [{
            "kimlik": "topic-shorts",
            "bicim": "shorts",
            "is": str(work),
            "parcalar": [{"parca": 1}, {"parca": 0}],
        }],
    }


def test_one_command_renders_every_part_in_order_then_assembles(tmp_path):
    calls = []

    def plan(*args, **kwargs):
        calls.append(("plan", args[0], kwargs["gorsel_motoru"]))
        return _plan(tmp_path)

    def render(work, part):
        calls.append(("render", part))
        return {"parca": part, "gecti": True}

    def assemble(work, output):
        calls.append(("assemble", output.name))
        return {"gecti": True, "mp4": {"yol": str(output / "topic.mp4")}}

    report = tek_komut_uret(
        "Gizli bir tarihî savaş", "shorts", tmp_path / "jobs", tmp_path / "out",
        "test-key", planla_fn=plan, render_fn=render, kurgu_fn=assemble,
    )

    assert report["gecti"] is True
    assert calls == [
        ("plan", "Gizli bir tarihî savaş", "sinematik"),
        ("render", 0),
        ("render", 1),
        ("assemble", "topic-shorts"),
    ]
    saved = json.loads((tmp_path / "out" / "otonom_uret_raporu.json").read_text())
    assert saved["gecti"] is True
    assert saved["isler"][0]["render_parcalari"][0]["parca"] == 0


def test_one_command_stops_before_assembly_when_render_fails(tmp_path):
    calls = []

    def plan(*args, **kwargs):
        return _plan(tmp_path)

    def render(work, part):
        calls.append(("render", part))
        return {"parca": part, "gecti": False}

    def assemble(work, output):
        calls.append(("assemble", output.name))
        return {"gecti": True}

    with pytest.raises(UretimHatasi, match="render"):
        tek_komut_uret(
            "Tarihî bir kuşatma", "shorts", tmp_path / "jobs", tmp_path / "out",
            "test-key", planla_fn=plan, render_fn=render, kurgu_fn=assemble,
        )
    assert calls == [("render", 0)]


def test_one_command_defaults_to_commons_only_image_mode(tmp_path, monkeypatch):
    monkeypatch.delenv("AI_GORSEL_URET", raising=False)
    calls = []

    def plan(*args, **kwargs):
        calls.append(__import__("os").environ.get("AI_GORSEL_URET"))
        return _plan(tmp_path)

    def render(work, part):
        return {"parca": part, "gecti": True}

    def assemble(work, output):
        return {"gecti": True}

    tek_komut_uret(
        "Bir tarihî muharebe", "shorts", tmp_path / "jobs", tmp_path / "out",
        "test-key", planla_fn=plan, render_fn=render, kurgu_fn=assemble,
    )
    assert calls == ["0"]


def test_ai_image_generation_can_be_explicitly_enabled(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_GORSEL_URET", "1")
    calls = []

    def plan(*args, **kwargs):
        calls.append(__import__("os").environ.get("AI_GORSEL_URET"))
        return _plan(tmp_path)

    def render(work, part):
        return {"parca": part, "gecti": True}

    def assemble(work, output):
        return {"gecti": True}

    tek_komut_uret(
        "Bir tarihî muharebe", "shorts", tmp_path / "jobs", tmp_path / "out",
        "test-key", planla_fn=plan, render_fn=render, kurgu_fn=assemble,
    )
    assert calls == ["1"]



def test_one_command_defaults_to_free_tts_engines(tmp_path, monkeypatch):
    monkeypatch.delenv("MOTOR_TTS", raising=False)
    monkeypatch.delenv("MOTOR_TTS_UZUN", raising=False)
    captured = []

    def plan(*args, **kwargs):
        import os
        captured.append((os.environ.get("MOTOR_TTS"), os.environ.get("MOTOR_TTS_UZUN")))
        return _plan(tmp_path)

    tek_komut_uret(
        "Bir tarihî muharebe", "her_ikisi", tmp_path / "jobs", tmp_path / "out",
        "test-key", planla_fn=plan,
        render_fn=lambda work, part: {"gecti": True},
        kurgu_fn=lambda work, output: {"gecti": True},
    )
    assert captured == [("piper", "edge")]


def test_one_command_preserves_explicit_tts_choices(tmp_path, monkeypatch):
    monkeypatch.setenv("MOTOR_TTS", "elevenlabs")
    monkeypatch.setenv("MOTOR_TTS_UZUN", "chirp3hd")
    captured = []

    def plan(*args, **kwargs):
        import os
        captured.append((os.environ.get("MOTOR_TTS"), os.environ.get("MOTOR_TTS_UZUN")))
        return _plan(tmp_path)

    tek_komut_uret(
        "Bir tarihî muharebe", "shorts", tmp_path / "jobs", tmp_path / "out",
        "test-key", planla_fn=plan,
        render_fn=lambda work, part: {"gecti": True},
        kurgu_fn=lambda work, output: {"gecti": True},
    )
    assert captured == [("elevenlabs", "chirp3hd")]
