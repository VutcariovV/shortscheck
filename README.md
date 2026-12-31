# ShortsCheck

**Local, read-only preflight for vertical short-form videos.** A small open-source tool for creators who want to catch technical mistakes before uploading to several platforms.

ShortsCheck checks duration, display orientation and 9:16 aspect ratio, resolution, frame rate, MP4/H.264/AAC compatibility, the presence and duration of an audio track, and matching SRT subtitle timing. It supports batch folders and exports CSV or JSON reports. No cloud account, API key or uploads.

## Quick start

Requirements: Python 3.10+ (with Tk for the desktop GUI) and FFmpeg's **ffprobe** on PATH. No Python packages are needed. Download FFmpeg from [ffmpeg.org/download.html](https://ffmpeg.org/download.html). Run `ffprobe -version` to verify installation.

- **Windows:** double-click `Start_ShortsCheck.bat` after extracting the folder.
- **macOS/Linux:** from the project directory, run `python3 -m shortscheck --gui`.
- Select one or more videos, or scan an entire folder. Click a row to see individual findings and export CSV for review.

### CLI

```sh
python -m shortscheck ./exports --require-srt --csv report.csv
python -m shortscheck clip.mp4 --srt captions.srt --json report.json
python -m shortscheck clip.mp4 --min-seconds 0 --max-seconds 90 --min-width 720 --min-height 1280
```

The default creator preset uses **strictly more than 60 seconds**, at most 180 seconds, 9:16, at least 1080×1920 and 24 fps. These are configurable production targets, not platform policies or monetization guarantees. Container/codec mismatches and missing optional SRT yield warnings. Missing audio, unsuitable dimensions, out-of-range duration or invalid cues fail. Exit status: 0 for completed checks with no failures, 1 if any fail, 2 for invalid CLI usage.

Subtitle sidecars are detected as `clip.srt` or `PC_01_RO.srt` for `PC_01_Final.mp4`. Use `--srt` for other single-video names. Subtitle text must be UTF-8.

## Privacy and limitations

Only the specified files are inspected locally. Original media is never modified. No network requests are made. CSV exports contain local file paths; review before sharing. Audio checks detect stream presence and duration, not silence, intelligibility, rights, or loudness. Captions are checked for SRT formatting and time bounds, not semantic correctness or burnt-in text. FFprobe metadata checks do not guarantee complete decode integrity, visual quality, platform acceptance, or copyright compliance.

## Development

```sh
python -m unittest discover -s tests -v
```

Tests include subtitle validation, duration and rotation edge cases, missing audio, malformed input and real FFmpeg-generated sample videos when FFmpeg is available.

## Roadmap

- Optional loudness and silence analysis using FFmpeg.
- User-selectable validation presets and custom subtitle suffixes.
- Portable builds and cross-platform CI.
- Collect public issues and reproducible bug reports.

Contributions should include a small reproducible case and tests. Never submit private footage, tokens, or client information. Synthetic samples are preferred. This is an early release maintained by Victor Vutcariov (VutcariovV). It has been tested on a real creator workflow; no usage or adoption metrics are claimed. See LICENSE (MIT).
