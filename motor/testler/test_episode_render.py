"""Offline tests for narration timing and SRT sidecar generation."""
import pytest

from motor.sahne3d.episode_render import narration_srt


def _cue(identifier, start, duration, text):
    return {
        "id": identifier,
        "kind": "narration",
        "reference": f"assets/audio/{identifier}.wav",
        "status": "verified",
        "at_seconds": start,
        "duration_seconds": duration,
        "text": text,
    }


def test_narration_srt_is_sorted_and_uses_millisecond_timestamps():
    episode = {"audio_cues": [
        _cue("second", 2.25, 1.5, "İkinci cümle."),
        _cue("first", 0, 2.25, "İlk cümle."),
    ]}
    result = narration_srt(episode, 4)
    assert result == (
        "1\n00:00:00,000 --> 00:00:02,250\nİlk cümle.\n\n"
        "2\n00:00:02,250 --> 00:00:03,750\nİkinci cümle.\n"
    )


def test_narration_srt_rejects_missing_transcript():
    episode = {"audio_cues": [_cue("line", 0, 2, " ")]}
    with pytest.raises(ValueError, match="subtitle text is required"):
        narration_srt(episode, 3)


def test_narration_srt_rejects_cue_outside_timeline():
    episode = {"audio_cues": [_cue("line", 2, 2, "Cümle.")]}
    with pytest.raises(ValueError, match="outside the episode timeline"):
        narration_srt(episode, 3)


def test_non_narration_cues_do_not_create_subtitles():
    episode = {"audio_cues": [{"id": "amb", "kind": "ambience", "status": "verified",
                               "reference": "assets/audio/ambience.wav"}]}
    assert narration_srt(episode, 10) == ""
