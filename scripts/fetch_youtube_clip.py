"""Download a short public YouTube road video clip into data/raw_videos/ for Phase 1 testing.

Requires optional dependency: `pip install -e ".[youtube]"` (installs `yt-dlp`).
Note: Use responsibly for local personal testing & research; raw videos are git-ignored.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch a YouTube test clip for BarabaraWatch-KE")
    parser.add_argument("url", help="YouTube video URL")
    parser.add_argument("--out-dir", default="data/raw_videos", help="Destination directory")
    parser.add_argument("--start-sec", type=int, default=0, help="Optional clip start second")
    parser.add_argument(
        "--end-sec",
        type=int,
        default=120,
        help="Optional clip end second (default 120s to keep test clips lightweight)",
    )
    parser.add_argument("--max-height", type=int, default=720, help="Max video resolution height")
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    template = str(out_dir / "%(id)s_%(title).40s.%(ext)s")

    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        "-f",
        f"best[height<={args.max_height}][ext=mp4]/best[ext=mp4]/best",
        "-o",
        template,
        args.url,
    ]
    if args.end_sec > args.start_sec:
        cmd.extend(["--download-sections", f"*{args.start_sec}-{args.end_sec}"])

    print("Running:", " ".join(cmd))
    try:
        return subprocess.call(cmd)
    except FileNotFoundError:
        print("yt-dlp not found. Install it with: pip install -e \".[youtube]\"")
        return 1


if __name__ == "__main__":
    sys.exit(main())
