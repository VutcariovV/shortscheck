import argparse
import json
import sys
from pathlib import Path
from .core import Rules, analyze, collect, write_csv

def main(argv=None):
    parser = argparse.ArgumentParser(description="ShortsCheck: local preflight for vertical videos. Targets are configurable, not platform guarantees.")
    parser.add_argument("paths", nargs="*", help="Video files or folders (recursive)")
    parser.add_argument("--gui", action="store_true", help="Open desktop app")
    parser.add_argument("--min-seconds", type=float, default=60)
    parser.add_argument("--max-seconds", type=float, default=180)
    parser.add_argument("--min-width", type=int, default=1080)
    parser.add_argument("--min-height", type=int, default=1920)
    parser.add_argument("--min-fps", type=float, default=24)
    parser.add_argument("--require-srt", action="store_true")
    parser.add_argument("--srt", type=Path, help="Explicit subtitle file (one video only)")
    parser.add_argument("--json", type=Path, help="Write JSON report")
    parser.add_argument("--csv", type=Path, help="Write CSV report")
    args = parser.parse_args(argv)
    if args.gui or not args.paths:
        from .gui import launch
        launch()
        return 0
    try:
        rules = Rules(args.min_seconds, args.max_seconds, args.min_width, args.min_height, args.min_fps, args.require_srt)
    except ValueError as e:
        parser.error(str(e))
    paths = collect(args.paths)
    if not paths:
        parser.error("No videos found.")
    if args.srt and len(paths) != 1:
        parser.error("--srt requires exactly one video.")
    for output in (args.json, args.csv):
        if output and output.exists():
            parser.error(f"Report destination already exists: {output}. Choose a new filename.")
    if args.json and args.csv and args.json.resolve() == args.csv.resolve():
        parser.error("JSON and CSV must have different paths.")
    reports = [analyze(p, rules, args.srt) for p in paths]
    for report in reports:
        print(f"{report.status:4}  {report.file}")
        for f in report.findings:
            print(f"  {f.level:4} {f.check}: {f.detail}")
    if args.json:
        args.json.write_text(json.dumps([r.to_dict() for r in reports], indent=2, ensure_ascii=False), encoding="utf-8")
    if args.csv:
        write_csv(reports, args.csv)
    print(f"\n{len(reports)} checked | {sum(r.status == 'PASS' for r in reports)} pass | {sum(r.status == 'WARN' for r in reports)} warn | {sum(r.status == 'FAIL' for r in reports)} fail")
    return int(any(r.status == "FAIL" for r in reports))

if __name__ == "__main__":
    sys.exit(main())
