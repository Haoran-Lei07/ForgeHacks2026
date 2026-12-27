"""Reproducible SiteWatch V13 edit: genuine screen recordings plus labeled editorial cards."""
from __future__ import annotations

import json
import math
import re
import subprocess
import wave
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FFMPEG = ROOT / "tools/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v9.0.2.exe"
WEB = ROOT / "recordings/page@d15719e82a0e0cfda5dcfb33acab449d.webm"
EXT = ROOT / "recordings/page@74a878c8c0ba98da5c6c841cb230d1ec.webm"
EVAL = ROOT / "recordings/page@aeadcf0bf35e37c17673032c41827d18.webm"
PLAN = json.loads((ROOT / "narration.json").read_text(encoding="utf-8"))
PARTS = ROOT / "parts"
PARTS.mkdir(exist_ok=True)

AUDIO = [
    "music-17.5s-5febe6f77c0d.wav",
    "music-15.5s-71aaaba87ca4.wav",
    "music-14s-a3a67e41b8dc.wav",
    "edited-b4.wav",
    "edited-b5.wav",
    "music-16s-d3a1c65b0901.wav",
    "music-16s-f4520f3835ae.wav",
    "edited-b8.wav",
    "music-12s-545c4065bdb9.wav",
    "music-10s-54dbf8cd5267.wav",
    "edited-b11.wav",
    "music-5s-985d47d203dd.wav",
]

SEGMENTS = [
    {"beat": 1, "source": "web", "source_in": 54, "duration": 17.5, "reason": "Orbit Desk alert opening"},
    {"beat": 2, "source": "web", "source_in": 8, "duration": 15.5, "reason": "Sites and add domain"},
    {"beat": 3, "source": "web", "source_in": 29.5, "duration": 14, "reason": "Monitoring and exact domain decision"},
    {"beat": 4, "source": "web", "source_in": 65, "duration": 14, "focus": True, "reason": "Focused alert and fictional source evidence"},
    {"beat": 5, "source": "web", "source_in": 71, "duration": 10, "reason": "Recovery recommendations and personal exposure status"},
    {"beat": 5, "source": "card:05-action", "duration": 4, "reason": "First step visual reminder"},
    {"beat": 6, "source": "web", "source_in": 36, "duration": 5, "reason": "Real monitoring decision"},
    {"beat": 6, "source": "card:07-system-a", "duration": 3, "reason": "System diagram: device"},
    {"beat": 6, "source": "card:07-system-b", "duration": 3, "reason": "System diagram: matching"},
    {"beat": 6, "source": "card:07-system", "duration": 5, "reason": "System diagram: inbox"},
    {"beat": 7, "source": "web", "source_in": 71, "duration": 4, "focus": True, "reason": "Real evidence passage"},
    {"beat": 7, "source": "card:08-risk-a", "duration": 4, "reason": "Risk Agent: inventory"},
    {"beat": 7, "source": "card:08-risk-b", "duration": 4, "reason": "Risk Agent: verification"},
    {"beat": 7, "source": "card:08-risk", "duration": 4, "reason": "Risk Agent: code checks"},
    {"beat": 8, "source": "card:09-mixed-a", "duration": 3, "reason": "Mixed case: supported sentence"},
    {"beat": 8, "source": "card:09-mixed-b", "duration": 4, "reason": "Mixed case: uncertain sentence"},
    {"beat": 8, "source": "card:09-mixed", "duration": 6, "reason": "Mixed case: result"},
    {"beat": 9, "source": "card:10-reject-a", "duration": 5, "reason": "Embedded instruction test"},
    {"beat": 9, "source": "card:10-reject", "duration": 7, "reason": "Rejected outcome"},
    {"beat": 10, "source": "web", "source_in": 45, "duration": 5, "reason": "V13 stored evaluation before acknowledgement"},
    {"beat": 10, "source": "card:10-matching-a", "duration": 2, "reason": "Exact match result"},
    {"beat": 10, "source": "card:10-matching", "duration": 3, "reason": "Verified alias result"},
    {"beat": 11, "source": "web", "source_in": 72, "duration": 3, "focus": True, "reason": "Revisit evidence and first step"},
    {"beat": 11, "source": "web", "source_in": 81, "duration": 7, "reason": "Acknowledge Orbit Desk in dashboard"},
    {"beat": 11, "source": "extension", "source_in": 16, "duration": 3, "reason": "Same acknowledged alert in installed extension"},
    {"beat": 12, "source": "card:11-end", "duration": 5, "reason": "Team credits"},
]


def run(*args: str) -> None:
    command = [str(FFMPEG), "-hide_banner", "-loglevel", "error", "-y", *map(str, args)]
    subprocess.run(command, check=True)


def join_audio() -> Path:
    dest = ROOT / "narration-final.wav"
    params = None
    total_frames = 0
    with wave.open(str(dest), "wb") as output:
        for name, beat in zip(AUDIO, PLAN, strict=True):
            with wave.open(str(ROOT / "audio" / name), "rb") as source:
                current = source.getparams()
                if params is None:
                    params = current
                    output.setparams(current)
                assert (current.nchannels, current.sampwidth, current.framerate) == (
                    params.nchannels, params.sampwidth, params.framerate
                )
                expected = round((beat["end"] - beat["start"]) * current.framerate)
                assert abs(current.nframes - expected) <= 1, (name, current.nframes, expected)
                output.writeframes(source.readframes(current.nframes))
                total_frames += current.nframes
    assert abs(total_frames / params.framerate - PLAN[-1]["end"]) < 0.02
    return dest


def render_video() -> Path:
    assert abs(sum(s["duration"] for s in SEGMENTS) - PLAN[-1]["end"]) < 0.01
    timeline = []
    elapsed = 0.0
    part_paths = []
    for index, segment in enumerate(SEGMENTS, start=1):
        duration = segment["duration"]
        part = PARTS / f"part-{index:02d}.mp4"
        previous = SEGMENTS[index - 2] if index > 1 else None
        following = SEGMENTS[index] if index < len(SEGMENTS) else None
        def mode(item):
            return "card" if item and item["source"].startswith("card:") else item["source"] if item else None
        fade_in = previous is not None and (previous["beat"] != segment["beat"] or mode(previous) != mode(segment))
        fade_out = following is not None and (following["beat"] != segment["beat"] or mode(following) != mode(segment))
        fades = []
        if fade_in:
            fades.append("fade=t=in:st=0:d=0.18")
        if fade_out:
            fades.append(f"fade=t=out:st={duration - 0.18}:d=0.18")
        if segment["source"].startswith("card:"):
            card = ROOT / "cards" / (segment["source"].split(":", 1)[1] + ".png")
            run("-loop", "1", "-framerate", "25", "-i", card,
                "-t", duration, "-an", "-vf", ",".join(fades) if fades else "null",
                "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "21", "-pix_fmt", "yuv420p", "-r", "25", part)
        else:
            source = {"web": WEB, "extension": EXT, "evaluation": EVAL}[segment["source"]]
            filters = ["fps=25"]
            if segment.get("focus"):
                filters.extend(["crop=1500:844:320:170", "scale=1920:1080:flags=lanczos"])
            else:
                filters.append("scale=1920:1080:flags=lanczos")
            filters.extend(fades)
            filters.append("format=yuv420p")
            run("-ss", segment["source_in"], "-i", source, "-t", duration,
                "-an", "-vf", ",".join(filters),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", "25", part)
        part_paths.append(part)
        timeline.append({**segment, "output_in": elapsed, "output_out": elapsed + duration, "part": part.name})
        elapsed += duration
        print(f"Rendered {index}/{len(SEGMENTS)}: {segment['reason']}", flush=True)
    (ROOT / "timeline.json").write_text(json.dumps(timeline, indent=2), encoding="utf-8")
    listing = PARTS / "concat.txt"
    listing.write_text("".join(f"file '{part.name}'\n" for part in part_paths), encoding="utf-8")
    silent = ROOT / "SiteWatch-silent.mp4"
    run("-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", silent)
    return silent


def timestamp(seconds: float) -> str:
    hours, rem = divmod(seconds, 3600)
    minutes, sec = divmod(rem, 60)
    return f"{int(hours):02d}:{int(minutes):02d}:{sec:06.3f}".replace(".", ",")


def wrap_two_lines(text: str, width: int = 52) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        next_line = (current + " " + word).strip()
        if len(next_line) > width and current:
            lines.append(current)
            current = word
        else:
            current = next_line
    if current:
        lines.append(current)
    return ["\n".join(lines[i:i + 2]) for i in range(0, len(lines), 2)]


def speech_bounds(filename: str) -> tuple[float, float]:
    """Estimate first and last voiced samples for subtitle placement."""
    with wave.open(str(ROOT / "audio" / filename), "rb") as source:
        assert source.getsampwidth() == 2
        rate = source.getframerate()
        channels = source.getnchannels()
        window = round(rate * 0.05)
        levels = []
        while chunk := source.readframes(window):
            samples = array("h")
            samples.frombytes(chunk)
            if not samples:
                break
            rms = math.sqrt(sum(v * v for v in samples) / len(samples))
            levels.append(rms)
        threshold = 32768 * 10 ** (-39 / 20)
        active = [i for i, level in enumerate(levels) if level >= threshold]
        if not active:
            return 0.0, source.getnframes() / rate
        return max(0, active[0] * 0.05 - 0.08), min(source.getnframes() / rate, (active[-1] + 1) * 0.05 + 0.12)


def captions() -> None:
    cues = []
    for beat, filename in zip(PLAN, AUDIO, strict=True):
        sentences = re.split(r"(?<=[.!?])\s+", beat["text"])
        fragments = [fragment for sentence in sentences for fragment in wrap_two_lines(sentence)]
        weights = [max(len(fragment.replace("\n", "")), 12) for fragment in fragments]
        total = sum(weights)
        speech_start, speech_end = speech_bounds(filename)
        cursor = beat["start"] + speech_start
        span = speech_end - speech_start
        for fragment, weight in zip(fragments, weights, strict=True):
            end = cursor + span * weight / total
            cues.append((cursor, end, fragment))
            cursor = end
    lines = []
    for index, (start, end, text) in enumerate(cues, start=1):
        lines.extend([str(index), f"{timestamp(start)} --> {timestamp(end)}", text, ""])
    (ROOT / "SiteWatch-Demo.en.srt").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    audio = join_audio()
    captions()
    silent = render_video()
    output = ROOT / "SiteWatch-Demo.mp4"
    run("-i", silent, "-i", audio, "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-ar", "48000",
        "-af", "loudnorm=I=-16:TP=-1:LRA=11", "-shortest", "-movflags", "+faststart", output)
    print(output, flush=True)


if __name__ == "__main__":
    main()
