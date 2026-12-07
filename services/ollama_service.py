import json
import re
import requests
from utils.jobs import PipelineError

PROMPT = """You are a viral YouTube Shorts scriptwriter.
Write a Short about this topic: "{topic}"
{lang_rule}

Return ONLY a JSON object with exactly these keys:
{{
  "title": "catchy title, max 70 characters, no hashtags",
  "description": "2-3 sentence YouTube description",
  "tags": ["8 to 12 relevant tags without #"],
  "script": "the voiceover narration",
  "keywords": ["5 short visual search terms (1-2 words each) for stock video footage, e.g. 'laptop typing', 'city night'"]
}}

Script rules:
- MUST be between 95 and 115 words long (about 38-45 seconds when spoken). Count carefully; 8 to 10 sentences.
- Start with a strong hook in the first sentence.
- Short, simple, spoken sentences. End with a call to action.
- Plain text only: no emojis, no hashtags, no stage directions, no scene labels, no quotation marks around the whole script.
"""


LANG_RULES = {
    "en": "Write everything in English.",
    "ur": "LANGUAGE: Write the title, description, tags and script in URDU, using Urdu script (اردو), simple spoken "
          "Pakistani Urdu - not Hindi, not Roman Urdu. The 'keywords' list must stay in ENGLISH (for stock video search).",
    "hi": "LANGUAGE: Write the title, description, tags and script in HINDI, using Devanagari script (हिन्दी), simple "
          "spoken Hindi. The 'keywords' list must stay in ENGLISH (for stock video search).",
}


def _base(url):
    return (url or "").rstrip("/")


def list_models(base_url):
    r = requests.get(_base(base_url) + "/api/tags", timeout=5)
    r.raise_for_status()
    return [m["name"] for m in r.json().get("models", [])]


def _call(base_url, model, prompt):
    try:
        r = requests.post(_base(base_url) + "/api/generate", timeout=600, json={
            "model": model, "prompt": prompt, "stream": False, "format": "json",
            "options": {"temperature": 0.8},
        })
    except requests.exceptions.ConnectionError:
        raise PipelineError(f"Ollama is not reachable at {base_url}. Start it with 'ollama serve' "
                            "(or open the Ollama app) and check the Base URL in Settings.")
    except requests.exceptions.Timeout:
        raise PipelineError("Ollama timed out. The model may still be loading - try again.")
    if r.status_code == 404:
        raise PipelineError(f"Ollama model '{model}' is not installed. Run: ollama pull {model}")
    if r.status_code != 200:
        raise PipelineError(f"Ollama error {r.status_code}: {r.text[:300]}")
    return r.json().get("response", "")


def _parse(raw):
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        if m:
            return json.loads(m.group(0))
        raise


def _build(data, script, topic):
    tags = data.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",")]
    keywords = data.get("keywords") or []
    if isinstance(keywords, str):
        keywords = [k.strip() for k in keywords.split(",")]
    return {
        "title": str(data.get("title") or topic).strip()[:95],
        "description": str(data.get("description") or "").strip(),
        "tags": [str(t).lstrip("#").strip() for t in tags if str(t).strip()][:15],
        "script": script,
        "keywords": [str(k).strip() for k in keywords if str(k).strip()][:8],
    }


def generate_content(topic, base_url, model, job, lang="en"):
    last = ""
    best = None
    for attempt in (1, 2, 3, 4):
        job.log(f"Asking Ollama ({model}) for script - attempt {attempt}...")
        raw = _call(base_url, model, PROMPT.format(topic=topic, lang_rule=LANG_RULES.get(lang, LANG_RULES['en'])))
        try:
            data = _parse(raw)
        except Exception:
            last = "Ollama returned invalid JSON"
            job.log(last + ", retrying...", "warn")
            continue
        script = re.sub(r"\s+", " ", str(data.get("script", ""))).strip().strip('"')
        words = len(script.split())
        if words < 80:
            last = f"script too short ({words} words, need 80+)"
            if words >= 55 and (best is None or words > best[0]):
                best = (words, data, script)
            job.log(f"Script {last}, retrying...", "warn")
            continue
        return _build(data, script, topic)
    if best:
        job.log("Using the longest script found (a bit short).", "warn")
        return _build(best[1], best[2], topic)
    raise PipelineError(f"Ollama could not produce a usable script ({last}). Try a larger model or rephrase the topic.")
