"""Local HTTP server for Trail (127.0.0.1 only).

Serves:
- /             -> checker/ui/ (5-menu Trail web app)
- /mockup/*     -> room/mockup/ (Maedeh's pages, read-only)
- /design/*     -> room/design/ (Maedeh's design mocks if present, read-only)
- /testpage/*   -> checker/testpage/ (local simulated tracker page)
- /track        -> 204 No Content (for local testpage beacon)
- /api/health, /api/sites, /api/directory, /api/persona, /api/run, /api/status
- /report.json, /replay
"""

from __future__ import annotations

import argparse
import http.server
import json
import mimetypes
import subprocess
import sys
import threading
import time
import urllib.parse
from pathlib import Path
from typing import Any, Dict, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from persona import make_persona, make_run_id
from run_job import resolve_target_sites


CHECKER_DIR = Path(__file__).resolve().parent
HACKATHON_DIR = CHECKER_DIR.parent
UI_DIR = CHECKER_DIR / "ui"
TESTPAGE_DIR = CHECKER_DIR / "testpage"
ROOM_MOCKUP_DIR = HACKATHON_DIR / "room" / "mockup"
ROOM_DESIGN_DIR = HACKATHON_DIR / "room" / "design"
SITES_PATH = CHECKER_DIR / "sites.json"
DIRECTORY_PATH = CHECKER_DIR / "data" / "directory.json"
TUTORIALS_PATH = CHECKER_DIR / "data" / "tutorials.json"
RUNTIME_DIR = CHECKER_DIR / ".runtime"
STATUS_PATH = RUNTIME_DIR / "status.json"
LATEST_REPORT_PATH = RUNTIME_DIR / "report.json"
REPLAY_REPORT_PATH = CHECKER_DIR / "last-run" / "report.json"

MAX_RUN_SECONDS = 180


class RunManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen[str]] = None
        self._started_at: float = 0.0
        self._run_id: str = ""

    def is_running(self) -> bool:
        with self._lock:
            return self._is_running_locked()

    def _is_running_locked(self) -> bool:
        if self._proc is None:
            return False
        if self._proc.poll() is not None:
            self._proc = None
            return False
        if time.monotonic() - self._started_at > MAX_RUN_SECONDS:
            self._proc.kill()
            self._proc.wait(timeout=5)
            self._proc = None
            STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
            STATUS_PATH.write_text(
                json.dumps(
                    {
                        "id": self._run_id,
                        "state": "error",
                        "site": "",
                        "done": 0,
                        "total": 0,
                        "error": "Run timed out after 180 seconds.",
                        "completed_sites": [],
                        "live_findings": [],
                        "live_third_parties": [],
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            return False
        return True

    def start(self, target: str, headed: bool) -> Dict[str, Any]:
        sites_cfg = json.loads(SITES_PATH.read_text(encoding="utf-8"))
        if target == "testpage":
            total = 1
        else:
            selected = resolve_target_sites(sites_cfg, target)
            if not selected:
                return {
                    "error": f"Target '{target}' is not approved or not found in sites.json.",
                    "status_code": 400,
                }
            total = len(selected)

        with self._lock:
            if self._is_running_locked():
                return {"error": "A browsing run is already in progress.", "status_code": 409}

            run_id = make_run_id()
            RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
            STATUS_PATH.write_text(
                json.dumps(
                    {
                        "id": run_id,
                        "state": "running",
                        "target": target,
                        "site": "Launching browser...",
                        "done": 0,
                        "total": total,
                        "completed_sites": [],
                        "live_findings": [],
                        "live_third_parties": [],
                        "error": None,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

            cmd = [
                sys.executable,
                str(CHECKER_DIR / "run_job.py"),
                "--run-id",
                run_id,
                "--target",
                target,
                "--sites-file",
                str(SITES_PATH),
                "--status-file",
                str(STATUS_PATH),
                "--report-file",
                str(LATEST_REPORT_PATH),
                "--replay-file",
                str(REPLAY_REPORT_PATH),
            ]
            if headed:
                cmd.append("--headed")

            self._proc = subprocess.Popen(cmd, cwd=str(CHECKER_DIR), text=True)
            self._started_at = time.monotonic()
            self._run_id = run_id
            return {"id": run_id, "total": total, "status_code": 202}

    def status(self) -> Dict[str, Any]:
        running = self.is_running()
        if STATUS_PATH.exists():
            try:
                data = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
                data["active"] = running
                return data
            except Exception:
                pass
        return {
            "id": None,
            "state": "idle",
            "site": "",
            "done": 0,
            "total": 0,
            "active": running,
            "completed_sites": [],
            "live_findings": [],
            "live_third_parties": [],
            "error": None,
        }


RUN_MANAGER = RunManager()


def _safe_child(base: Path, rel_path: str) -> Optional[Path]:
    clean = rel_path.lstrip("/") or "index.html"
    try:
        candidate = (base / clean).resolve()
        base_resolved = base.resolve()
        if candidate == base_resolved or base_resolved in candidate.parents:
            if candidate.is_dir():
                candidate = candidate / "index.html"
            if candidate.is_file():
                return candidate
    except Exception:
        return None
    return None


class TrailHandler(http.server.BaseHTTPRequestHandler):
    server_version = "TrailLocal/1.0"

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return

    def _send_json(self, code: int, payload: Any) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path) -> None:
        ctype, _ = mimetypes.guess_type(str(path))
        if not ctype:
            ctype = "application/octet-stream"
        data = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8" if ctype.startswith("text/") or ctype == "application/javascript" else ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path

        if path == "/track" or path.startswith("/fake-tracker/"):
            self.send_response(204)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return

        if path == "/api/health":
            self._send_json(200, {"ok": True, "local_only": True})
            return

        if path == "/api/status":
            self._send_json(200, RUN_MANAGER.status())
            return

        if path == "/api/sites":
            self._send_json(200, json.loads(SITES_PATH.read_text(encoding="utf-8")))
            return

        if path == "/api/directory":
            self._send_json(200, json.loads(DIRECTORY_PATH.read_text(encoding="utf-8")))
            return

        if path == "/api/tutorials":
            self._send_json(200, json.loads(TUTORIALS_PATH.read_text(encoding="utf-8")))
            return

        if path == "/api/persona":
            self._send_json(200, make_persona())
            return

        if path == "/report.json":
            target = LATEST_REPORT_PATH if LATEST_REPORT_PATH.exists() else REPLAY_REPORT_PATH
            if not target.exists():
                self._send_json(404, {"error": "No report recorded yet."})
                return
            self._send_file(target)
            return

        if path == "/replay":
            if not REPLAY_REPORT_PATH.exists():
                self._send_json(404, {"error": "No replay recording found."})
                return
            self._send_file(REPLAY_REPORT_PATH)
            return

        if path.startswith("/mockup/"):
            f = _safe_child(ROOM_MOCKUP_DIR, path[len("/mockup/"):])
            if f:
                self._send_file(f)
                return
        elif path.startswith("/design/") and ROOM_DESIGN_DIR.exists():
            f = _safe_child(ROOM_DESIGN_DIR, path[len("/design/"):])
            if f:
                self._send_file(f)
                return
        elif path.startswith("/testpage/"):
            f = _safe_child(TESTPAGE_DIR, path[len("/testpage/"):])
            if f:
                self._send_file(f)
                return
        elif path.startswith("/ui/"):
            f = _safe_child(UI_DIR, path[len("/ui/"):])
            if f:
                self._send_file(f)
                return
        else:
            rel = "index.html" if path == "/" else path.lstrip("/")
            f = _safe_child(UI_DIR, rel)
            if f:
                self._send_file(f)
                return

        self.send_response(404)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"Not found")

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path != "/api/run":
            self._send_json(404, {"error": "Not found"})
            return

        length = int(self.headers.get("Content-Length") or 0)
        raw_body = self.rfile.read(min(length, 16384)).decode("utf-8", errors="replace") if length > 0 else "{}"
        try:
            payload = json.loads(raw_body or "{}")
        except json.JSONDecodeError:
            self._send_json(400, {"error": "Invalid JSON"})
            return

        if not payload.get("sniffer_armed"):
            self._send_json(400, {"error": "Turn on the request sniffer first before launching a check."})
            return

        target = payload.get("target") or payload.get("mode") or "testpage"
        headed = bool(payload.get("headed", False))
        res = RUN_MANAGER.start(target=str(target), headed=headed)
        code = int(res.pop("status_code", 202))
        self._send_json(code, res)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Trail local web server (127.0.0.1 only).")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), TrailHandler)
    print(f"Trail local app running at http://127.0.0.1:{args.port}/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
