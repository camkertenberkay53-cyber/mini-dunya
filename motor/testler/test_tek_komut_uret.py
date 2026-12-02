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
        ("plan", "Gizli bir tarihî savaş", "blender3d"),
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
