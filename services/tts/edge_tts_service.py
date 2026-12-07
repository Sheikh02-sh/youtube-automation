"""Free Microsoft Edge neural voices (needs internet). Supports Urdu and Hindi."""
import subprocess
import sys

from utils.jobs import PipelineError

VOICES = {
    "en": [("en-US-AriaNeural", "Aria (English, female)"), ("en-US-GuyNeural", "Guy (English, male)")],
    "ur": [("ur-PK-UzmaNeural", "Uzma (Urdu, female)"), ("ur-PK-AsadNeural", "Asad (Urdu, male)"),
           ("ur-IN-GulNeural", "Gul (Urdu India, female)"), ("ur-IN-SalmanNeural", "Salman (Urdu India, male)")],
    "hi": [("hi-IN-SwaraNeural", "Swara (Hindi, female)"), ("hi-IN-MadhurNeural", "Madhur (Hindi, male)")],
}


def list_voices(lang=None):
    langs = [lang] if lang in VOICES else list(VOICES)
    return [{"id": v, "name": n} for l in langs for v, n in VOICES[l]]


def synthesize(text, voice, out_path, lang="en"):
    lang = lang if lang in VOICES else "en"
    if not voice or not voice.startswith(lang + "-"):
        voice = VOICES[lang][0][0]  # voice does not match language -> use default for the language
    cmd = [sys.executable, "-m", "edge_tts", "--voice", voice, "--text=" + text, "--write-media", str(out_path)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    except subprocess.TimeoutExpired:
        raise PipelineError("Edge TTS timed out. Check your internet connection.")
    err = (p.stderr or "")
    if "No module named" in err:
        raise PipelineError("Edge TTS is not installed. Run update.bat (or: pip install edge-tts inside the venv).")
    if p.returncode != 0 or not out_path.exists():
        raise PipelineError("Edge TTS failed (internet needed): " + err[-300:])
