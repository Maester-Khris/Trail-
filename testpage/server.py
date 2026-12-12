"""Minimal local HTTP server for checker/testpage/ (bound to 127.0.0.1)."""

from __future__ import annotations

import functools
import http.server
import threading
from pathlib import Path
from typing import Tuple


TESTPAGE_DIR = Path(__file__).resolve().parent


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/fake-tracker/"):
            self.send_response(204)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        super().do_GET()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def start_testpage_server(port: int = 0) -> Tuple[http.server.ThreadingHTTPServer, int]:
    """Start serving testpage/ on 127.0.0.1:<port> in a daemon thread."""
    handler = functools.partial(_QuietHandler, directory=str(TESTPAGE_DIR))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, actual_port
