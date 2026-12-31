# Verification for v0.1.0

- Python 3.12 and FFprobe/FFmpeg tested on Linux.
- 13 automated tests passed, including real generated MP4 and CSV/JSON export.
- Additional private creator workflow smoke test passed: 70-second 1080×1920 H.264/AAC video, 30 fps, 22 UTF-8 SRT cues. The creator's actual video and subtitles are deliberately **not** included.
- The desktop GUI source compiles; interactive GUI and Windows launcher have not yet been verified on Windows. A display was not available in the test environment.
- No external services or paid credentials are needed. No original media is modified.
