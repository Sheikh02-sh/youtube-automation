"""In-memory job manager: each pipeline run is a background thread with a live log."""
import json
import threading
import time
import traceback
import uuid


import config

LAST_FILE = config.MEDIA_DIR / "last_job.json"


class PipelineError(Exception):
    """A user-facing, clearly worded pipeline failure."""


class Job:
    def __init__(self, kind):
        self.id = uuid.uuid4().hex[:10]
        self.kind = kind
        self.status = "queued"
        self.progress = 0
        self.logs = []
        self.result = None
        self.error = None
        self._lock = threading.Lock()

    def log(self, msg, level="info"):
        with self._lock:
            self.logs.append({"t": time.strftime("%H:%M:%S"), "level": level, "msg": str(msg)})

    def step(self, pct, msg):
        self.progress = pct
        self.log(msg, "step")

    def to_dict(self, since=0):
        with self._lock:
            return {
                "id": self.id, "kind": self.kind, "status": self.status,
                "progress": self.progress, "logs": self.logs[since:],
                "next": len(self.logs), "result": self.result, "error": self.error,
            }


_jobs = {}
_lock = threading.Lock()


def create_job(kind):
    job = Job(kind)
    with _lock:
        _jobs[job.id] = job
    return job


def get_job(job_id):
    return _jobs.get(job_id)


def any_running():
    return any(j.status in ("queued", "running") for j in _jobs.values())


def _persist(job):
    try:
        LAST_FILE.write_text(json.dumps(job.to_dict(0)), encoding="utf-8")
    except Exception:
        pass


def latest_job():
    """Newest job in memory, else the one saved on disk (survives a server restart)."""
    with _lock:
        last = list(_jobs.values())[-1] if _jobs else None
    if last:
        return last.to_dict(0)
    try:
        return json.loads(LAST_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None


def run_async(job, fn, *args):
    def runner():
        job.status = "running"
        try:
            fn(job, *args)
            job.progress = 100
            job.status = "success"
        except PipelineError as e:
            job.error = str(e)
            job.log(str(e), "error")
            job.status = "error"
        except Exception as e:  # unexpected
            job.error = f"Unexpected error: {e}"
            job.log(traceback.format_exc(), "error")
            job.status = "error"
        _persist(job)
    threading.Thread(target=runner, daemon=True).start()
