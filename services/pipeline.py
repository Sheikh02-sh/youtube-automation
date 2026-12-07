import json
import re
import shutil
import time
import random

import config
from services import ollama_service, pixabay_service, audio_service, video_service, youtube_service
from utils import video_utils as vu
from utils.caption_utils import build_ass, THEMES, ANIMATIONS
from utils.jobs import PipelineError

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def normalize_settings(raw):
    s = dict(config.DEFAULT_SETTINGS)
    s.update({k: v for k, v in (raw or {}).items() if k in s and v not in (None,)})
    for k in ("text_color", "box_color", "border_color"):
        if not _HEX.match(str(s[k])):
            s[k] = config.DEFAULT_SETTINGS[k]
    s["font_family"] = re.sub(r"[^\w \-]", "", str(s["font_family"])) or "Arial"
    s["font_size"] = max(24, min(140, int(float(s["font_size"]))))
    s["border_width"] = max(0, min(12, float(s["border_width"])))
    s["corner_radius"] = max(0, min(80, float(s["corner_radius"])))
    s["box_opacity"] = max(0.0, min(1.0, float(s["box_opacity"])))
    s["transition_duration"] = max(0.2, min(1.5, float(s["transition_duration"])))
    if s["animation"] not in ANIMATIONS:
        s["animation"] = "pop"
    if s["caption_theme"] not in THEMES:
        s["caption_theme"] = "classic"
    s["upload_youtube"] = bool(s["upload_youtube"])
    if s["language"] not in ("en", "ur", "hi"):
        s["language"] = "en"
    if s["tts_engine"] not in ("piper", "elevenlabs", "edge"):
        s["tts_engine"] = "piper"
    # default font Arial has no good Urdu/Hindi shaping -> pick a Windows font that does
    if s["font_family"].lower() == "arial":
        s["font_family"] = {"ur": "Segoe UI", "hi": "Nirmala UI"}.get(s["language"], "Arial")
    return s


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "short"


def run_pipeline(job, topic, raw_settings):
    s = normalize_settings(raw_settings)
    workdir = config.TEMP_DIR / job.id
    workdir.mkdir(parents=True, exist_ok=True)
    job.log(f"Topic: {topic}  |  Language: {s['language']}")

    job.step(3, "Step 1/8 - Checking FFmpeg")
    vu.check_ffmpeg()

    job.step(8, "Step 2/8 - Generating script, title, description, tags (Ollama)")
    content = ollama_service.generate_content(topic, s["ollama_url"], s["ollama_model"], job, s["language"])
    job.log(f"Title: {content['title']}")
    job.log(f"Script ({len(content['script'].split())} words): {content['script']}")
    job.log(f"Tags: {', '.join(content['tags'])}")
    job.log(f"Footage keywords: {', '.join(content['keywords'])}")

    job.step(25, f"Step 3/8 - Creating voiceover ({s['tts_engine']})")
    audio, dur, timings = audio_service.create_voiceover(job, content["script"], s["tts_engine"], s["voice"], workdir, s["language"])
    job.log(f"Voiceover length: {dur:.1f}s")
    if dur < 20 or dur > 58:
        job.log(f"Voiceover is {dur:.0f}s - outside the ideal 30-45s Shorts range.", "warn")

    n = max(2, min(6, round(dur / 8)))
    job.step(40, f"Step 4/8 - Downloading {n} Pixabay clips")
    clips = pixabay_service.fetch_clips(job, content["keywords"], topic, n, config.DOWNLOADS_DIR / job.id)

    job.step(55, "Step 5/8 - Building captions")
    (workdir / "captions.ass").write_text(build_ass(timings, s), encoding="utf-8")

    job.step(60, "Step 6/8 - Editing video (crop 9:16, transitions, captions)")
    name = f"{_slug(topic)}-{time.strftime('%Y%m%d-%H%M%S')}.mp4"
    out = config.OUTPUT_DIR / name
    video_service.render(job, clips, audio, dur, workdir, out, s["transition"], s["transition_duration"])
    final_dur = vu.probe_duration(out)
    job.log(f"Final video: {name} ({final_dur:.1f}s vs voiceover {dur:.1f}s, {vu.human_size(out.stat().st_size)})")

    meta = {"topic": topic, "title": content["title"], "description": content["description"],
            "tags": content["tags"], "script": content["script"], "duration": round(final_dur, 1),
            "clips": n, "youtube": None}
    (config.OUTPUT_DIR / (name[:-4] + ".json")).write_text(json.dumps(meta, indent=2), encoding="utf-8")

    job.step(90, "Step 7/8 - Cleaning temp files")
    shutil.rmtree(workdir, ignore_errors=True)

    result = {"filename": name, "url": f"/media/output/{name}", **{k: meta[k] for k in ("title", "description", "tags", "duration")}}
    if s["upload_youtube"]:
        job.step(92, "Step 8/8 - Uploading to YouTube")
        try:
            res = youtube_service.upload_video(job, out, meta, s["yt_privacy"], s["yt_schedule"] or None)
            meta["youtube"] = res
            (config.OUTPUT_DIR / (name[:-4] + ".json")).write_text(json.dumps(meta, indent=2), encoding="utf-8")
            result["youtube"] = res
            job.log(f"Uploaded: {res['url']}", "success")
        except PipelineError as e:
            job.log(f"Video is saved, but YouTube upload failed: {e}", "warn")
            result["youtube_error"] = str(e)
    else:
        job.step(95, "Step 8/8 - YouTube upload skipped (not enabled)")
    job.log("Short is ready!", "success")
    job.result = result


def run_upload(job, filename, privacy, publish_at):
    path = config.OUTPUT_DIR / filename
    meta_path = path.with_suffix(".json")
    if not path.exists() or not meta_path.exists():
        raise PipelineError("Short not found.")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    job.step(10, f"Uploading {filename} to YouTube")
    res = youtube_service.upload_video(job, path, meta, privacy, publish_at or None)
    meta["youtube"] = res
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    job.result = {"filename": filename, "youtube": res}
    job.log(f"Uploaded: {res['url']}", "success")
