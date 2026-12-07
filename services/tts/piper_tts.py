import shlex
import subprocess
import sys
from pathlib import Path

import config
from utils.jobs import PipelineError


def list_voices():
    d = config.PIPER_VOICES_DIR
    voices = [{"id": p.stem, "name": p.stem} for p in sorted(d.glob("*.onnx"))] if d.exists() else []
    if config.PIPER_MODEL and Path(config.PIPER_MODEL).exists():
        voices.insert(0, {"id": Path(config.PIPER_MODEL).stem, "name": Path(config.PIPER_MODEL).stem + " (default)"})
    return voices


def _resolve(voice):
    cands = []
    if voice:
        cands += [Path(voice), config.PIPER_VOICES_DIR / voice, config.PIPER_VOICES_DIR / (voice + ".onnx")]
    if config.PIPER_MODEL:
        cands.append(Path(config.PIPER_MODEL))
    for c in cands:
        if c.is_file():
            return str(c)
    raise PipelineError("No Piper voice model found. Download a voice (.onnx + .onnx.json) into the "
                        "'piper_voices' folder (or set PIPER_MODEL in .env), then pick it in Settings.")


def synthesize(text, voice, out_wav):
    model = _resolve(voice)
    parts = shlex.split(config.PIPER_EXE, posix=False)
    if parts and parts[0].strip('"').lower() in ("python", "python.exe", "py"):
        parts[0] = sys.executable  # use the SAME python (the venv) that runs this app
    cmd = parts + ["--model", model, "--output_file", str(out_wav)]
    try:
        p = subprocess.run(cmd, input=text, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        raise PipelineError(f"Piper executable not found ('{config.PIPER_EXE}'). Install Piper and set "
                            "PIPER_EXE in .env to its full path.")
    if p.returncode != 0 or not Path(out_wav).exists():
        raise PipelineError(f"Piper failed: {(p.stderr or '')[-400:]}")
