from flask import Blueprint, jsonify, redirect, request

from services import youtube_service
from services.pipeline import run_upload
from utils import jobs
from utils.jobs import PipelineError

bp = Blueprint("youtube", __name__)


@bp.get("/api/youtube/status")
def yt_status():
    return jsonify(youtube_service.status())


@bp.get("/api/youtube/auth")
def yt_auth():
    try:
        return redirect(youtube_service.auth_url())
    except PipelineError as e:
        return f"<h3 style='font-family:sans-serif;color:#c00'>{e}</h3>", 400


@bp.get("/api/youtube/callback")
def yt_callback():
    if request.args.get("error"):
        return f"<h3 style='font-family:sans-serif'>Google returned: {request.args['error']}</h3>", 400
    try:
        youtube_service.handle_callback(request.url, request.args.get("state"))
    except Exception as e:
        return f"<h3 style='font-family:sans-serif;color:#c00'>YouTube connection failed: {e}</h3>", 400
    return ("<body style='font-family:sans-serif;background:#07101f;color:#9fd'><h2>YouTube connected.</h2>"
            "<p>You can close this window.</p><script>if(window.opener){window.opener.postMessage('yt-connected','*');"
            "setTimeout(()=>window.close(),800)}</script></body>")


@bp.post("/api/youtube/logout")
def yt_logout():
    youtube_service.logout()
    return jsonify({"ok": True})


@bp.post("/api/youtube/upload")
def yt_upload():
    d = request.get_json(silent=True) or {}
    if not d.get("filename"):
        return jsonify({"error": "filename required"}), 400
    if jobs.any_running():
        return jsonify({"error": "A job is already running."}), 409
    job = jobs.create_job("upload")
    jobs.run_async(job, run_upload, d["filename"].replace("/", "").replace("\\", ""),
                   d.get("privacy", "private"), d.get("schedule") or None)
    return jsonify({"job_id": job.id})
