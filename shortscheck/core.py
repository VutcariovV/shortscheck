from __future__ import annotations

import csv
import json
import math
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}

@dataclass(frozen=True)
class Rules:
    min_seconds: float = 60.0
    max_seconds: float = 180.0
    min_width: int = 1080
    min_height: int = 1920
    min_fps: float = 24.0
    require_srt: bool = False

    def __post_init__(self):
        if not all(math.isfinite(v) and v > 0 for v in (
            self.max_seconds, self.min_width, self.min_height, self.min_fps
        )) or not math.isfinite(self.min_seconds) or not 0 <= self.min_seconds < self.max_seconds:
            raise ValueError("Use positive thresholds and 0 <= minimum duration < maximum.")

@dataclass(frozen=True)
class Finding:
    level: str
    check: str
    detail: str

@dataclass
class Report:
    file: str
    metadata: dict[str, Any]
    findings: list[Finding]

    @property
    def status(self):
        levels = {f.level for f in self.findings}
        return "FAIL" if "FAIL" in levels else "WARN" if "WARN" in levels else "PASS"

    def to_dict(self):
        return {"file": self.file, "status": self.status, "metadata": self.metadata,
                "findings": [asdict(f) for f in self.findings]}

def finite_number(value, default=0.0):
    try:
        x = float(value)
        return x if math.isfinite(x) else default
    except (ValueError, TypeError):
        return default

def rate(value):
    try:
        x = float(Fraction(str(value)))
        return x if math.isfinite(x) and x > 0 else 0.0
    except (ValueError, ZeroDivisionError, TypeError, OverflowError):
        return 0.0

def probe(path: Path, ffprobe: str | None = None):
    exe = ffprobe or shutil.which("ffprobe")
    if not exe:
        raise RuntimeError("FFprobe not found. Install FFmpeg and add its bin folder to PATH.")
    # Pass arguments as a list; never execute a shell or read a network URL.
    result = subprocess.run(
        [exe, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path.resolve())],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip()[:400] or "FFprobe could not read this file.")
    return json.loads(result.stdout)

def _timestamp(s):
    m = re.fullmatch(r"(\d{2,}):(\d{2}):(\d{2})[,.](\d{3})", s)
    if not m:
        raise ValueError("Invalid SRT timestamp")
    h, mi, sec, ms = map(int, m.groups())
    if mi >= 60 or sec >= 60:
        raise ValueError("Invalid minutes or seconds in SRT timestamp")
    return h * 3600 + mi * 60 + sec + ms / 1000

def check_subtitles(srt: Path, duration: float):
    if srt.stat().st_size > 10 * 1024 * 1024:
        return [Finding("FAIL", "Subtitles", "SRT exceeds 10 MB safety limit.")]
    text = srt.read_text(encoding="utf-8-sig")
    blocks = re.split(r"\n\s*\n", text.strip())
    if not text.strip():
        return [Finding("FAIL", "Subtitles", "Empty SRT file.")]
    malformed = overlaps = out_of_order = bounds = 0
    max_end = 0.0
    previous_start = -1.0
    previous_end = -1.0
    valid = 0
    for block in blocks:
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].strip().isdigit() or not any(x.strip() for x in lines[2:]):
            malformed += 1
            continue
        m = re.fullmatch(r"\s*(\S+)\s+-->\s+(\S+)(?:\s+.*)?\s*", lines[1])
        if not m:
            malformed += 1
            continue
        try:
            start, end = map(_timestamp, m.groups())
        except ValueError:
            malformed += 1
            continue
        if end <= start:
            malformed += 1
            continue
        valid += 1
        if start < previous_start:
            out_of_order += 1
        if start < previous_end - 0.01:
            overlaps += 1
        if duration and end > duration + 0.1:
            bounds += 1
        previous_start, previous_end = start, max(previous_end, end)
        max_end = max(max_end, end)
    fs = []
    if malformed or not valid:
        fs.append(Finding("FAIL", "Subtitles", f"{malformed} malformed cues; {valid} valid."))
    if out_of_order:
        fs.append(Finding("FAIL", "Subtitles", f"{out_of_order} cues out of order."))
    if bounds:
        fs.append(Finding("FAIL", "Subtitles", f"{bounds} cues beyond the video duration."))
    if overlaps:
        fs.append(Finding("WARN", "Subtitles", f"{overlaps} overlapping cues."))
    if not fs:
        fs.append(Finding("PASS", "Subtitles", f"{valid} valid cues; last cue ends at {max_end:.2f}s."))
    return fs

def measure(path: Path, data: dict, rules: Rules, srt: Path | None = None) -> Report:
    findings: list[Finding] = []
    meta = {}
    def check(ok, label, detail, fail="FAIL"):
        findings.append(Finding("PASS" if ok else fail, label, detail))
    fmt = data.get("format", {})
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not video:
        return Report(str(path), meta, [Finding("FAIL", "Video", "No moving video stream found.")])
    duration = finite_number(video.get("duration")) or finite_number(fmt.get("duration"))
    width, height = int(video.get("width") or 0), int(video.get("height") or 0)
    rotations = [s.get("rotation") for s in video.get("side_data_list", []) if "rotation" in s]
    rotation = finite_number(rotations[0] if rotations else video.get("tags", {}).get("rotate"))
    if abs(rotation) % 180 == 90:
        width, height = height, width
    fps = rate(video.get("avg_frame_rate")) or rate(video.get("r_frame_rate"))
    sar = str(video.get("sample_aspect_ratio") or "1:1")
    pixel_ratio = rate(sar.replace(":", "/")) or 1
    if abs(rotation) % 180 == 90:
        pixel_ratio = 1 / pixel_ratio
    aspect = width * pixel_ratio / height if height else 0
    meta.update(duration=round(duration, 3), width=width, height=height, fps=round(fps, 3),
                video_codec=video.get("codec_name", "unknown"), audio_codec=(audio or {}).get("codec_name"),
                audio_channels=(audio or {}).get("channels"), audio_sample_rate=(audio or {}).get("sample_rate"),
                size_bytes=int(finite_number(fmt.get("size"))), container=fmt.get("format_name", "unknown"))
    check(rules.min_seconds < duration <= rules.max_seconds, "Duration",
          f"{duration:.2f}s (target > {rules.min_seconds:g}s and ≤ {rules.max_seconds:g}s)")
    check(abs(aspect - 9/16) <= 0.015, "Aspect ratio", f"{width} × {height}; display ratio {aspect:.3f} (9:16 target)")
    check(width >= rules.min_width and height >= rules.min_height, "Resolution",
          f"{width} × {height} (target ≥ {rules.min_width} × {rules.min_height})")
    check(fps >= rules.min_fps, "Frame rate", f"{fps:.2f} fps (target ≥ {rules.min_fps:g})")
    check(path.suffix.lower() == ".mp4" and "mp4" in meta["container"].split(","),
          "Container", f"{path.suffix.upper() or 'Unknown extension'} / {meta['container']}; preferred MP4", "WARN")
    check(meta["video_codec"] == "h264", "Video codec", f"{meta['video_codec']}; preferred H.264", "WARN")
    check(audio is not None, "Audio track", "Present (content/loudness not measured)" if audio else "No audio track found.")
    if audio:
        audio_duration = finite_number(audio.get("duration"))
        check(meta["audio_codec"] == "aac", "Audio codec", f"{meta['audio_codec']}; preferred AAC", "WARN")
        if audio_duration and duration:
            check(abs(audio_duration - duration) <= 0.5, "Audio duration",
                  f"Video {duration:.2f}s / audio {audio_duration:.2f}s", "WARN")
    if srt is None:
        srt = path.with_suffix(".srt")
        if not srt.is_file() and path.stem.lower().endswith("_final"):
            srt = path.with_name(path.stem[:-6] + "_RO.srt")
    if srt.is_file():
        try:
            findings.extend(check_subtitles(srt, duration))
        except (OSError, UnicodeError) as e:
            findings.append(Finding("FAIL", "Subtitles", f"Cannot read UTF-8 SRT: {e}"))
    else:
        findings.append(Finding("FAIL" if rules.require_srt else "WARN", "Subtitles",
                                "No matching SRT; burned-in captions are not detected."))
    return Report(str(path), meta, findings)

def analyze(path: Path, rules: Rules = Rules(), srt: Path | None = None, ffprobe: str | None = None):
    path = Path(path)
    try:
        if not path.is_file():
            raise RuntimeError("File does not exist or is not a regular file.")
        return measure(path, probe(path, ffprobe), rules, srt)
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired, TypeError) as e:
        return Report(str(path), {}, [Finding("FAIL", "Read video", str(e))])

def collect(paths):
    result = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            result.extend(sorted((x for x in p.rglob("*") if x.is_file() and x.suffix.lower() in VIDEO_EXTENSIONS),
                                 key=lambda x: str(x).casefold()))
        else:
            result.append(p)
    return list(dict.fromkeys(p.resolve() for p in result))

def write_csv(reports, dest):
    # Protect spreadsheet readers against formula injection from filenames/findings.
    def safe(text):
        text = str(text)
        return "'" + text if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else text
    with Path(dest).open("w", encoding="utf-8-sig", newline="") as f:
        out = csv.writer(f)
        out.writerow(["file", "status", "duration_s", "width", "height", "fps", "video_codec", "audio_codec", "findings"])
        for r in reports:
            out.writerow([safe(r.file), r.status, *(r.metadata.get(k, "") for k in
              ("duration", "width", "height", "fps", "video_codec", "audio_codec")),
              safe(" | ".join(f"{x.level}: {x.check}: {x.detail}" for x in r.findings))])
