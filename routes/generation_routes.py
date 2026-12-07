import shutil
import requests
from flask import Blueprint, jsonify, request

import config
from services import ollama_service, youtube_service, video_service
from services.pipeline import run_pipeline
from utils import jobs
from utils.caption_utils import THEMES, ANIMATIONS

bp = Blueprint("generation", __name__)


@bp.get("/api/config")
def get_config():
    return jsonify({
        "themes": THEMES, "animations": ANIMATIONS, "transitions": video_service.TRANSITIONS,
        "defaults": config.DEFAULT_SETTINGS,
    })


@bp.get("/api/health")
def health():
    base = request.args.get("ollama_url") or config.OLLAMA_URL
    out = {
        "ffmpeg": bool(shutil.which(config.FFMPEG_BIN) and shutil.which(config.FFPROBE_BIN)),
        "pixabay_key": bool(config.PIXABAY_API_KEY),
        "piper": bool(shutil.which(config.PIPER_EXE.split()[0])) or config.PIPER_EXE.startswith("python"),
        "elevenlabs_key": bool(config.ELEVENLABS_API_KEY),
        "ollama": False, "ollama_models": [],
        "youtube_configured": youtube_service.is_configured(),
    }
    try:
        out["ollama_models"] = ollama_service.list_models(base)
        out["ollama"] = True
    except requests.exceptions.RequestException:
        pass
    return jsonify(out)


@bp.post("/api/generate")
def generate():
    data = request.get_json(silent=True) or {}
    topic = (data.get("topic") or "").strip()
    if len(topic) < 3:
        return jsonify({"error": "Enter a topic (at least 3 characters)."}), 400
    if jobs.any_running():
        return jsonify({"error": "A job is already running. Wait for it to finish."}), 409
    job = jobs.create_job("generate")
    jobs.run_async(job, run_pipeline, topic[:200], data.get("settings") or {})
    return jsonify({"job_id": job.id})


@bp.get("/api/last-job")
def last_job():
    return jsonify({"job": jobs.latest_job()})


@bp.get("/api/job/<job_id>")
def job_status(job_id):
    job = jobs.get_job(job_id)
    if not job:
        return jsonify({"error": "Unknown job"}), 404
    return jsonify(job.to_dict(int(request.args.get("since", 0))))
