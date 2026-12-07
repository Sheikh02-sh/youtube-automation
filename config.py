import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

MEDIA_DIR = BASE_DIR / "media"
AUDIO_DIR = MEDIA_DIR / "audio"
DOWNLOADS_DIR = MEDIA_DIR / "downloads"
OUTPUT_DIR = MEDIA_DIR / "output"
TEMP_DIR = MEDIA_DIR / "temp"
for _d in (AUDIO_DIR, DOWNLOADS_DIR, OUTPUT_DIR, TEMP_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def _path(value):
    p = Path(value)
    return p if p.is_absolute() else BASE_DIR / p


PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "").strip()
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").strip()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2").strip()
FFMPEG_BIN = os.getenv("FFMPEG_BIN", "ffmpeg").strip()
FFPROBE_BIN = os.getenv("FFPROBE_BIN", "ffprobe").strip()
PIPER_EXE = os.getenv("PIPER_EXE", "piper").strip()
PIPER_VOICES_DIR = _path(os.getenv("PIPER_VOICES_DIR", "piper_voices"))
PIPER_MODEL = os.getenv("PIPER_MODEL", "").strip()
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "").strip()
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM").strip()
ELEVENLABS_MODEL = os.getenv("ELEVENLABS_MODEL", "eleven_multilingual_v2").strip()
YOUTUBE_CLIENT_SECRETS = _path(os.getenv("YOUTUBE_CLIENT_SECRETS", "client_secret.json"))
YOUTUBE_TOKEN_FILE = BASE_DIR / "youtube_token.json"
YOUTUBE_REDIRECT_URI = os.getenv("YOUTUBE_REDIRECT_URI", "http://localhost:5000/api/youtube/callback").strip()
HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "5000"))
USED_CLIPS_FILE = MEDIA_DIR / "used_clips.json"

DEFAULT_SETTINGS = {
    "ollama_url": OLLAMA_URL,
    "ollama_model": OLLAMA_MODEL,
    "language": "en",
    "tts_engine": "piper",
    "voice": "",
    "caption_theme": "classic",
    "font_family": "Arial",
    "font_size": 64,
    "text_color": "#FFFFFF",
    "box_color": "#000000",
    "box_opacity": 0.85,
    "border_color": "#FFFFFF",
    "border_width": 3,
    "corner_radius": 24,
    "animation": "pop",
    "transition": "random",
    "transition_duration": 0.6,
    "upload_youtube": False,
    "yt_privacy": "private",
    "yt_schedule": "",
}
