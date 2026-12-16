#!/usr/bin/env python3
"""One command: idea -> episode -> video -> YouTube -> GitHub.

    python auto.py "In this town, every time you yawn, you float"

Steps: town.py all (claude -p script + voice + render), upload.py (skipped if clips are placeholders
or YouTube keys are missing), then git commit + push of the episode and the video.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sh(*cmd: str, check: bool = True) -> int:
    print("\033[96m$ " + " ".join(cmd) + "\033[0m", flush=True)
    return subprocess.run(cmd, cwd=ROOT, check=check).returncode


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit('usage: python auto.py "your idea"')
    idea = " ".join(sys.argv[1:])
    py = sys.executable
    sh(py, "town.py", "all", idea)
    videos = sorted((ROOT / "output").glob("*.mp4"), key=lambda p: p.stat().st_mtime)
    if videos:
        sh(py, "upload.py", str(videos[-1]), check=False)  # needs YT_* keys in .env
    sh("git", "add", "episodes", "output")
    if sh("git", "commit", "-m", f"Episode: {idea[:60]}", check=False) == 0:
        sh("git", "push", check=False)


if __name__ == "__main__":
    main()
