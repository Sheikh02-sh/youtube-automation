import shutil
import subprocess
from pathlib import Path

import config
from utils.jobs import PipelineError


def check_ffmpeg():
    for name, binary in (("FFmpeg", config.FFMPEG_BIN), ("FFprobe", config.FFPROBE_BIN)):
        if not shutil.which(binary):
            raise PipelineError(
                f"{name} not found ('{binary}'). Install FFmpeg, add its 'bin' folder to PATH, "
                "restart the terminal, and verify with: ffmpeg -version"
            )


def run(cmd, cwd=None, what="Command"):
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise PipelineError(f"{what} failed: executable '{cmd[0]}' not found.")
    if p.returncode != 0:
        tail = "\n".join((p.stderr or "").strip().splitlines()[-12:])
        raise PipelineError(f"{what} failed (exit {p.returncode}):\n{tail}")
    return p


def probe_duration(path):
    p = run([config.FFPROBE_BIN, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(path)], what="ffprobe")
    try:
        return float(p.stdout.strip())
    except ValueError:
        raise PipelineError(f"Could not read duration of {path}")


def dir_size(path):
    path = Path(path)
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) if path.exists() else 0


def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{int(n)} B"
        n /= 1024


def clear_dir(path):
    path = Path(path)
    freed = 0
    if not path.exists():
        return 0
    for child in path.iterdir():
        if child.name == ".gitkeep":
            continue
        if child.is_dir():
            freed += dir_size(child)
            shutil.rmtree(child, ignore_errors=True)
        else:
            freed += child.stat().st_size
            child.unlink(missing_ok=True)
    return freed
