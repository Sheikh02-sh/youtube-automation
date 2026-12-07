import json
import os

import config
from utils.jobs import PipelineError

os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")  # localhost over http
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]
_flows = {}


def is_configured():
    return config.YOUTUBE_CLIENT_SECRETS.exists()


def _creds():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    if not config.YOUTUBE_TOKEN_FILE.exists():
        return None
    creds = Credentials.from_authorized_user_file(str(config.YOUTUBE_TOKEN_FILE), SCOPES)
    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            config.YOUTUBE_TOKEN_FILE.write_text(creds.to_json())
        except Exception:
            return None
    return creds if creds.valid else None


def auth_url():
    if not is_configured():
        raise PipelineError(f"YouTube client secrets file not found at {config.YOUTUBE_CLIENT_SECRETS}. "
                            "Download OAuth client JSON from Google Cloud Console (see README).")
    from google_auth_oauthlib.flow import Flow
    flow = Flow.from_client_secrets_file(str(config.YOUTUBE_CLIENT_SECRETS), scopes=SCOPES,
                                         redirect_uri=config.YOUTUBE_REDIRECT_URI)
    url, state = flow.authorization_url(access_type="offline", prompt="consent", include_granted_scopes="true")
    _flows[state] = flow  # keep flow (PKCE verifier) for the callback
    return url


def handle_callback(full_url, state):
    flow = _flows.pop(state, None)
    if not flow:
        raise PipelineError("OAuth session expired. Click 'Connect YouTube' again.")
    flow.fetch_token(authorization_response=full_url)
    config.YOUTUBE_TOKEN_FILE.write_text(flow.credentials.to_json())


def logout():
    config.YOUTUBE_TOKEN_FILE.unlink(missing_ok=True)


def status():
    out = {"configured": is_configured(), "connected": False, "channel": None}
    if not out["configured"]:
        return out
    try:
        creds = _creds()
        if creds:
            from googleapiclient.discovery import build
            yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
            items = yt.channels().list(part="snippet", mine=True).execute().get("items", [])
            out["connected"] = True
            out["channel"] = items[0]["snippet"]["title"] if items else "(no channel)"
    except Exception as e:
        out["error"] = str(e)[:200]
    return out


def upload_video(job, path, meta, privacy="private", publish_at=None):
    creds = _creds()
    if not creds:
        raise PipelineError("YouTube is not connected. Click 'Connect YouTube' in the YouTube panel first.")
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    desc = (meta.get("description") or "").strip()
    if "#shorts" not in desc.lower():
        desc += "\n\n#Shorts"
    status_body = {"privacyStatus": privacy if privacy in ("private", "public") else "private",
                   "selfDeclaredMadeForKids": False}
    if publish_at:
        status_body["privacyStatus"] = "private"  # YouTube requires private for scheduled publishing
        status_body["publishAt"] = publish_at
        job.log(f"Scheduling publish at {publish_at}")
    body = {"snippet": {"title": meta["title"][:100], "description": desc,
                        "tags": meta.get("tags", []), "categoryId": "22"}, "status": status_body}
    try:
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        req = yt.videos().insert(part="snippet,status", body=body,
                                 media_body=MediaFileUpload(str(path), mimetype="video/mp4",
                                                            resumable=True, chunksize=4 * 1024 * 1024))
        resp, last = None, -1
        while resp is None:
            st, resp = req.next_chunk()
            if st and int(st.progress() * 100) // 20 != last:
                last = int(st.progress() * 100) // 20
                job.log(f"Uploading to YouTube... {int(st.progress() * 100)}%")
    except HttpError as e:
        try:
            reason = json.loads(e.content.decode())["error"]["errors"][0]["reason"]
        except Exception:
            reason = str(e)
        hint = " (daily API quota exceeded)" if reason == "quotaExceeded" else ""
        raise PipelineError(f"YouTube upload failed: {reason}{hint}")
    vid = resp["id"]
    return {"video_id": vid, "url": f"https://youtube.com/shorts/{vid}"}
