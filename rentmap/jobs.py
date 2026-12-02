"""Background jobs (login, scraping). Only one runs at a time — the browser profile cannot be shared."""
import threading
import time
import uuid
from typing import Callable


class Busy(RuntimeError):
    pass


class Job:
    def __init__(self, kind: str):
        self.id = uuid.uuid4().hex[:8]
        self.kind = kind
        self.status = "running"          # running | done | error | stopped
        self.events: list = []
        self.stats: dict = {}
        self.stop_event = threading.Event()
        self.started = time.time()
        self._lock = threading.Lock()

    def log(self, msg: str, level: str = "info"):
        with self._lock:
            self.events.append({"i": len(self.events), "t": time.strftime("%H:%M:%S"), "level": level, "msg": msg})

    @property
    def should_stop(self) -> bool:
        return self.stop_event.is_set()

    def snapshot(self, since: int = 0) -> dict:
        with self._lock:
            return {"id": self.id, "kind": self.kind, "status": self.status, "stats": dict(self.stats),
                    "events": self.events[since:], "next": len(self.events), "age": round(time.time() - self.started, 1)}


class JobManager:
    def __init__(self):
        self._lock = threading.Lock()
        self.current: Job = None

    def running(self) -> bool:
        return bool(self.current and self.current.status == "running")

    def start(self, kind: str, target: Callable[[Job], None]) -> Job:
        with self._lock:
            if self.running():
                raise Busy(f"A \"{self.current.kind}\" job is already running")
            job = Job(kind)
            self.current = job

        def run():
            try:
                target(job)
                job.status = "stopped" if job.should_stop else "done"
            except Exception as e:  # any error must reach the UI
                job.log(str(e) or e.__class__.__name__, "error")
                job.status = "error"
            finally:
                job.stats["finished"] = True

        threading.Thread(target=run, daemon=True, name=f"job-{kind}").start()
        return job

    def stop(self) -> bool:
        if self.running():
            self.current.stop_event.set()
            self.current.log("Stopping…", "warn")
            return True
        return False

    def snapshot(self, since: int = 0) -> dict:
        return self.current.snapshot(since) if self.current else {"status": "idle", "events": [], "next": 0, "stats": {}}


manager = JobManager()
