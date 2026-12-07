import json
import random
import requests

import config
from utils.jobs import PipelineError

API = "https://pixabay.com/api/videos/"


def _load_used():
    try:
        return json.loads(config.USED_CLIPS_FILE.read_text())
    except Exception:
        return []


def _save_used(ids):
    config.USED_CLIPS_FILE.write_text(json.dumps(ids[-150:]))


def search(query, per_page=40):
    if not config.PIXABAY_API_KEY:
        raise PipelineError("PIXABAY_API_KEY is missing. Add it to your .env file (get one free at pixabay.com/api/docs).")
    try:
        r = requests.get(API, timeout=30, params={
            "key": config.PIXABAY_API_KEY, "q": query, "per_page": per_page, "safesearch": "true"})
    except requests.exceptions.RequestException as e:
        raise PipelineError(f"Could not reach Pixabay: {e}")
    if r.status_code in (401, 403) or (r.status_code == 400 and "key" in r.text.lower()):
        raise PipelineError("Pixabay rejected the API key (invalid). Check PIXABAY_API_KEY in .env.")
    if r.status_code == 429:
        raise PipelineError("Pixabay rate limit reached (429). Wait a minute and try again.")
    if r.status_code != 200:
        raise PipelineError(f"Pixabay error {r.status_code}: {r.text[:200]}")
    return r.json().get("hits", [])


def _pick_file(hit):
    for size in ("medium", "large", "small", "tiny"):
        v = hit.get("videos", {}).get(size) or {}
        if v.get("url"):
            return v["url"]
    return None


def _download(url, dest):
    with requests.get(url, stream=True, timeout=60) as r:
        if r.status_code != 200:
            raise PipelineError(f"Clip download failed (HTTP {r.status_code}).")
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 16):
                f.write(chunk)


def fetch_clips(job, keywords, topic, n, dest_dir):
    dest_dir.mkdir(parents=True, exist_ok=True)
    used = _load_used()
    chosen_ids, paths = [], []
    queries = keywords or [topic]
    for i in range(n):
        q = queries[i % len(queries)]
        hit = None
        for attempt_q in (q, topic, "nature", "city"):
            hits = [h for h in search(attempt_q) if _pick_file(h) and h.get("duration", 10) >= 3]
            if not hits:
                job.log(f"No clips for '{attempt_q}', trying a broader search...", "warn")
                continue
            fresh = [h for h in hits if h["id"] not in used and h["id"] not in chosen_ids] or \
                    [h for h in hits if h["id"] not in chosen_ids] or hits
            fresh.sort(key=lambda h: 0 if h["videos"].get("medium", {}).get("height", 0) >
                       h["videos"].get("medium", {}).get("width", 1) else 1)
            top = fresh[:max(5, len(fresh) // 2)] if len(fresh) > 5 else fresh
            hit = random.choice(top)
            job.log(f"Clip {i + 1}/{n}: '{attempt_q}' -> Pixabay #{hit['id']}")
            break
        if not hit:
            raise PipelineError("Pixabay returned no video clips for this topic. Try a different topic.")
        dest = dest_dir / f"clip_{i}.mp4"
        _download(_pick_file(hit), dest)
        chosen_ids.append(hit["id"])
        paths.append(dest)
    _save_used(used + chosen_ids)
    return paths
