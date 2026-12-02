"""Final assembly for topic-driven episode manifests."""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from motor.sahne3d import render_blender

ROOT = Path(__file__).resolve().parents[2]


def _title_card(episode: dict[str, Any], path: Path, width: int, height: int,
                title_text: str | None = None, subtitle: str | None = None) -> None:
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for y in range(height):
        t = y / max(1, height - 1)
        color = (int(8 + 20 * t), int(13 + 17 * t), int(23 + 13 * t))
        for x in range(width):
            pixels[x, y] = color
    draw = ImageDraw.Draw(image)
    title = str(title_text or episode.get("title", "TARİH")).upper()
    date = str(subtitle if subtitle is not None else episode.get("date_or_range", ""))
    try:
        title_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", max(28, int(width * .064)))
        date_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(18, int(width * .026)))
    except OSError:
        title_font = date_font = ImageFont.load_default()
    for value, font, y, fill in ((title, title_font, .43, (235, 219, 185)),
                                 (date, date_font, .51, (190, 195, 205))):
        box = draw.textbbox((0, 0), value, font=font)
        draw.text(((width - box[2] + box[0]) / 2, int(height * y)), value, font=font, fill=fill)
    line_y = int(height * .57)
    draw.line((int(width * .18), line_y, int(width * .82), line_y), fill=(157, 126, 83), width=max(1, width // 700))
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)



def _srt_zamani(seconds: float) -> str:
    ms = max(0, int(round(float(seconds) * 1000)))
    saat, kalan = divmod(ms, 3_600_000)
    dakika, kalan = divmod(kalan, 60_000)
    saniye, milisaniye = divmod(kalan, 1000)
    return f"{saat:02d}:{dakika:02d}:{saniye:02d},{milisaniye:03d}"


def narration_srt(episode: dict[str, Any], timeline_seconds: float) -> str:
    """Create a sidecar SRT from explicitly timed, verified narration cues."""
    entries = []
    for cue in episode.get("audio_cues", []):
        if cue.get("kind") != "narration":
            continue
        if cue.get("status") != "verified" or not cue.get("reference"):
            raise ValueError(f"{cue.get('id', 'narration')}: narration audio must be verified and have a reference")
        if not str(cue.get("text") or "").strip():
            raise ValueError(f"{cue.get('id', 'narration')}: narration subtitle text is required")
        if cue.get("at_seconds") is None or cue.get("duration_seconds") is None:
            raise ValueError(f"{cue.get('id', 'narration')}: subtitle start and duration are required")
        start = float(cue["at_seconds"])
        end = start + float(cue["duration_seconds"])
        if start < 0 or end <= start or end > float(timeline_seconds) + 0.05:
            raise ValueError(f"{cue.get('id', 'narration')}: subtitle timing is outside the episode timeline")
        entries.append((start, end, str(cue["text"]).strip()))
    entries.sort(key=lambda x: (x[0], x[1]))
    blocks = []
    for index, (start, end, text) in enumerate(entries, 1):
        blocks.append(f"{index}\n{_srt_zamani(start)} --> {_srt_zamani(end)}\n{text}")
    return ("\n\n".join(blocks) + "\n") if blocks else ""

def render_episode(episode: dict[str, Any], plan: dict[str, Any], library: Path, output: Path) -> dict[str, Any]:
    fmt = plan["format"]
    width, height, fps = int(fmt["width"]), int(fmt["height"]), int(fmt["fps"])
    output.mkdir(parents=True, exist_ok=True)
    # Validate audio and subtitle inputs before starting expensive Blender renders.
    cues = [x for x in episode.get("audio_cues", []) if x.get("status") == "verified" and x.get("reference")]
    if not cues:
        raise RuntimeError("No verified audio cues; refusing to create a silent master.")
    for cue in cues:
        source = ROOT / cue["reference"]
        if not source.is_file():
            raise RuntimeError(f"{cue.get('id', 'audio')}: verified audio file not found: {source}")
    srt_text = narration_srt(episode, plan["timeline_seconds"])
    clips: list[Path] = []
    reports: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="md-episode-") as temp:
        work = Path(temp)
        for job in plan["jobs"]:
            clip = output / "clips" / f"{job['shot_id']}.mp4"
            clip.parent.mkdir(parents=True, exist_ok=True)
            if job["kind"] == "editorial":
                still = work / f"{job['shot_id']}.png"
                title_entry = next((x for x in episode.get("titles", [])
                                    if float(job["start_seconds"]) - 0.05 <= float(x.get("at_seconds", -1))
                                    < float(job["start_seconds"]) + float(job["duration_seconds"]) + 0.05), None)
                _title_card(episode, still, width, height,
                            title_text=(title_entry or {}).get("text", episode.get("title")),
                            subtitle=episode.get("date_or_range", ""))
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(still),
                                "-t", f"{job['duration_seconds']:.3f}", "-r", str(fps), "-vf", "format=yuv420p",
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(clip)],
                               check=True, timeout=300)
                reports.append({"shot_id": job["shot_id"], "kind": "editorial", "status": "TAMAM"})
            else:
                result = render_blender.calistir(
                    job["set"], plan["profile"], cikti=output / "renders" / job["shot_id"],
                    kok=library, test_modu=False, sure_sn=job["duration_seconds"],
                    aksiyon=job["action"], tohum=job["seed"], ipucu=job["atmosphere_hint"],
                    cozunurluk=[width, height], fps=fps
                )
                reports.append({"shot_id": job["shot_id"], "kind": "3d", "status": result.get("durum"),
                                "qa": (result.get("qa") or {}).get("hatalar", []),
                                "error": result.get("hatalar") or result.get("son_satirlar")})
                accepted = ("TAMAM",) if plan["profile"] == "final" else ("TAMAM", "QA_RED")
                if result.get("durum") not in accepted or not result.get("video") or not Path(result["video"]).exists():
                    raise RuntimeError(f"{job['shot_id']} render failed: {result}")
                if plan["profile"] == "final" and result.get("qa", {}).get("hatalar"):
                    raise RuntimeError(f"{job['shot_id']} final QA failed: {result['qa']['hatalar']}")
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", result["video"],
                                "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                                       f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},format=yuv420p",
                                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(clip)],
                               check=True, timeout=900)
            clips.append(clip)
        concat_list = work / "clips.txt"
        concat_list.write_text("".join("file '" + str(p) + "'" + chr(10) for p in clips), encoding="utf-8")
        silent = work / "picture.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i",
                        str(concat_list), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                        "-pix_fmt", "yuv420p", "-r", str(fps), "-an", str(silent)], check=True, timeout=900)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(silent)]
        filters, labels = [], []
        for i, cue in enumerate(cues, start=1):
            source = ROOT / cue["reference"]
            if cue.get("kind") == "ambience":
                cmd += ["-stream_loop", "-1", "-i", str(source)]
                filters.append(f"[{i}:a]volume=0.24,atrim=duration={plan['timeline_seconds']:.3f}[a{i}]")
            else:
                cmd += ["-i", str(source)]
                delay = max(0, int(float(cue.get("at_seconds", 0)) * 1000))
                gain = 1.0 if cue.get("kind") == "narration" else 0.55
                filters.append(f"[{i}:a]volume={gain:.2f},adelay={delay}|{delay},atrim=duration={plan['timeline_seconds']:.3f}[a{i}]")
            labels.append(f"[a{i}]")
        filters.append("".join(labels) + f"amix=inputs={len(labels)}:duration=longest:dropout_transition=0,alimiter=limit=0.94[aout]")
        master = output / ("final.mp4" if plan["profile"] == "final" else "preview.mp4")
        cmd += ["-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[aout]",
                "-t", f"{plan['timeline_seconds']:.3f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", str(master)]
        subprocess.run(cmd, check=True, timeout=900)
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                "stream=codec_type,codec_name,width,height,r_frame_rate",
                                "-show_entries", "format=duration", "-of", "json", str(master)],
                               capture_output=True, text=True, check=True, timeout=60)
        media = json.loads(probe.stdout)
        streams = media.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), {})
        audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
        duration = float(media.get("format", {}).get("duration", 0))
        if (video.get("width"), video.get("height")) != (width, height):
            raise RuntimeError(f"master resolution mismatch: {video}")
        if video.get("r_frame_rate") != f"{fps}/1":
            raise RuntimeError(f"master FPS mismatch: {video}")
        if not audio or audio.get("codec_name") != "aac":
            raise RuntimeError(f"master audio missing or not AAC: {audio}")
        if abs(duration - plan["timeline_seconds"]) > .35:
            raise RuntimeError(f"master duration mismatch: {duration}")
    srt_path = output / "narration.srt"
    if srt_text:
        srt_path.write_text(srt_text, encoding="utf-8")
    report = {"episode_id": plan["episode_id"], "video": str(master), "duration_seconds": duration,
              "resolution": [width, height], "fps": fps, "video_codec": video.get("codec_name"),
              "audio_codec": audio.get("codec_name"), "shots": reports,
              "narration_cues": sum(1 for x in episode.get("audio_cues", []) if x.get("kind") == "narration"),
              "subtitles": str(srt_path) if srt_text else None, "publication_ready": False,
              "publication_note": "Narration/subtitle synchronization, historical review and full playback review remain mandatory."}
    (output / "render_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    return report
