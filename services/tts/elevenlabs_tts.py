import requests
import config
from utils.jobs import PipelineError

API = "https://api.elevenlabs.io/v1"


def _key():
    if not config.ELEVENLABS_API_KEY:
        raise PipelineError("ELEVENLABS_API_KEY is missing in .env (needed for the ElevenLabs engine).")
    return config.ELEVENLABS_API_KEY


def list_voices():
    r = requests.get(API + "/voices", headers={"xi-api-key": _key()}, timeout=20)
    if r.status_code == 401:
        raise PipelineError("ElevenLabs rejected the API key (401). Check ELEVENLABS_API_KEY.")
    r.raise_for_status()
    return [{"id": v["voice_id"], "name": v["name"]} for v in r.json().get("voices", [])]


def synthesize(text, voice, out_path):
    voice = voice or config.ELEVENLABS_VOICE_ID
    r = requests.post(f"{API}/text-to-speech/{voice}", timeout=120,
                      headers={"xi-api-key": _key(), "Accept": "audio/mpeg"},
                      json={"text": text, "model_id": config.ELEVENLABS_MODEL})
    if r.status_code == 401:
        raise PipelineError("ElevenLabs rejected the API key (401). Check ELEVENLABS_API_KEY.")
    if r.status_code == 429:
        raise PipelineError("ElevenLabs quota/rate limit reached (429).")
    if r.status_code != 200:
        raise PipelineError(f"ElevenLabs error {r.status_code}: {r.text[:300]}")
    with open(out_path, "wb") as f:
        f.write(r.content)
