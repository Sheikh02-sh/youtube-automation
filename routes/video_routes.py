import json
from flask import Blueprint, jsonify, request, send_from_directory

import config
from services import audio_service
from utils import jobs
from utils import video_utils as vu
from utils.jobs import PipelineError

bp = Blueprint("video", __name__)


@bp.get("/media/output/<path:filename>")
def serve_output(filename):
    return send_from_directory(config.OUTPUT_DIR, filename, as_attachment=request.args.get("download") == "1",
                               conditional=True)


@bp.get("/api/shorts")
def list_shorts():
    items = []
    for f in sorted(config.OUTPUT_DIR.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
        meta = {}
        mp = f.with_suffix(".json")
        if mp.exists():
            meta = json.loads(mp.read_text(encoding="utf-8"))
        items.append({"filename": f.name, "url": f"/media/output/{f.name}", "size": vu.human_size(f.stat().st_size),
                      "title": meta.get("title", f.stem), "duration": meta.get("duration"), "description": meta.get("description", ""),
                      "tags": meta.get("tags", []),
                      "youtube": meta.get("youtube")})
    return jsonify(items)


def _usage():
    cache = sum(vu.dir_size(d) for d in (config.TEMP_DIR, config.DOWNLOADS_DIR, config.AUDIO_DIR))
    shorts = vu.dir_size(config.OUTPUT_DIR)
    return {"cache": vu.human_size(cache), "shorts": vu.human_size(shorts), "cache_bytes": cache, "shorts_bytes": shorts}


@bp.get("/api/disk-usage")
def disk_usage():
    return jsonify(_usage())


@bp.post("/api/clear-cache")
def clear_cache():
    if jobs.any_running():
        return jsonify({"error": "Cannot clear cache while a job is running."}), 409
    freed = sum(vu.clear_dir(d) for d in (config.TEMP_DIR, config.DOWNLOADS_DIR, config.AUDIO_DIR))
    return jsonify({"freed": vu.human_size(freed), **_usage()})


@bp.post("/api/clear-shorts")
def clear_shorts():
    if jobs.any_running():
        return jsonify({"error": "Cannot clear Shorts while a job is running."}), 409
    freed = vu.clear_dir(config.OUTPUT_DIR)
    return jsonify({"freed": vu.human_size(freed), **_usage()})


@bp.get("/api/voices")
def voices():
    engine = request.args.get("engine", "piper")
    try:
        return jsonify({"voices": audio_service.list_voices(engine, request.args.get("lang"))})
    except PipelineError as e:
        return jsonify({"voices": [], "error": str(e)})
    except Exception as e:
        return jsonify({"voices": [], "error": f"Could not load voices: {e}"})
