"""Playwright browser runner for Trail.

Visits an allowlisted set of URLs (or the local test page) as a made-up
persona, records browser requests in memory, checks for canary leaks with
finder.py, and summarizes third-party domains contacted per site.

Never submits forms, never logs in, never creates accounts, and never writes
raw request headers/cookies to disk.
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import sys
import threading
import urllib.parse
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from finder import find_leaks
from persona import make_persona, persona_canaries

# Multi-label public suffixes relevant to Canadian/common domains.
_TWO_LABEL_SUFFIXES = {
    "gc.ca",
    "on.ca",
    "qc.ca",
    "bc.ca",
    "ab.ca",
    "co.uk",
    "org.uk",
    "gov.uk",
    "com.au",
}


def registrable_domain(hostname: str) -> str:
    """Return a best-effort eTLD+1 domain for first-party vs third-party checks."""
    host = (hostname or "").strip().lower().rstrip(".")
    if not host:
        return ""
    if host == "localhost" or host.endswith(".localhost"):
        # Keep distinct *.localhost subdomains (e.g. fake-tracker.localhost vs 127.0.0.1).
        return host
    parts = host.split(".")
    if len(parts) <= 2 or all(p.isdigit() for p in parts):
        return host
    last_two = ".".join(parts[-2:])
    if last_two in _TWO_LABEL_SUFFIXES and len(parts) >= 3:
        return ".".join(parts[-3:])
    return last_two


def is_third_party(site_host: str, req_host: str) -> bool:
    """Return True if req_host belongs to a different domain than site_host."""
    if not req_host:
        return False
    return registrable_domain(req_host) != registrable_domain(site_host)


def _detect_block(http_status: Optional[int], title: str, body_preview: str) -> Optional[str]:
    """Identify obvious bot blocks or HTTP denials without hiding failures."""
    if http_status in (401, 403, 429, 451):
        return f"HTTP {http_status}"
    combined = f"{title}\n{body_preview}".lower()
    markers = (
        "just a moment",
        "attention required! | cloudflare",
        "verify you are human",
        "access denied",
        "request blocked",
        "captcha",
        "bot detection",
    )
    for marker in markers:
        if marker in combined:
            return f"blocked ({marker})"
    return None


def _try_fill_in_scope(scope: Any, email: str) -> bool:
    """Try to locate and fill one non-login email input inside a page or frame."""
    candidates = scope.locator(
        'input[type="email"], '
        'input[name*="email" i], input[id*="email" i], '
        'input[placeholder*="email" i], input[aria-label*="email" i], '
        'input[name*="newsletter" i], input[placeholder*="newsletter" i]'
    )
    try:
        count = candidates.count()
    except Exception:
        return False

    for idx in range(min(count, 12)):
        loc = candidates.nth(idx)
        try:
            if not loc.is_visible() or not loc.is_enabled():
                continue
            attrs = loc.evaluate(
                """el => {
                    const form = el.closest('form');
                    const hasPassword = form ? !!form.querySelector('input[type="password"]') : false;
                    const formText = form ? (form.getAttribute('id') || '') + ' ' + (form.getAttribute('class') || '') + ' ' + (form.getAttribute('action') || '') : '';
                    return {
                        type: (el.getAttribute('type') || '').toLowerCase(),
                        meta: [
                            el.getAttribute('name') || '',
                            el.getAttribute('id') || '',
                            el.getAttribute('placeholder') || '',
                            el.getAttribute('aria-label') || '',
                            formText
                        ].join(' ').toLowerCase(),
                        hasPassword
                    };
                }"""
            )
            if attrs.get("hasPassword"):
                continue
            meta = attrs.get("meta", "")
            if any(skip in meta for skip in ("login", "sign-in", "signin", "password", "search")):
                continue
            loc.scroll_into_view_if_needed(timeout=3000)
            loc.click(timeout=3000)
            loc.fill(email, timeout=3000)
            loc.dispatch_event("input")
            loc.dispatch_event("change")
            try:
                loc.press("Tab", timeout=1500)
            except Exception:
                pass
            return True
        except Exception:
            continue
    return False


def _find_and_fill_email(page: Any, email: str) -> bool:
    """Find an obvious newsletter/contact email input and type email without submitting."""
    if _try_fill_in_scope(page, email):
        return True
    try:
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(800)
    except Exception:
        pass
    if _try_fill_in_scope(page, email):
        return True
    for frame in page.frames:
        if frame == page.main_frame:
            continue
        if _try_fill_in_scope(frame, email):
            return True
    return False


def run_sites(
    sites: List[Dict[str, str]],
    *,
    persona: Optional[Dict[str, str]] = None,
    headless: bool = True,
    nav_timeout_ms: int = 25000,
    settle_ms: int = 3000,
    post_fill_ms: int = 2000,
    progress_cb: Optional[Callable[[str, int, int], None]] = None,
    on_site_done: Optional[Callable[[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]], None]] = None,
) -> Dict[str, Any]:
    """Visit each site in Chrome via Playwright and inspect all captured requests."""
    from playwright.sync_api import sync_playwright

    active_persona = persona or make_persona()
    canaries = persona_canaries(active_persona)

    site_results: List[Dict[str, Any]] = []
    all_findings: List[Dict[str, Any]] = []
    third_party_summary: List[Dict[str, Any]] = []

    total = len(sites)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=headless)
        try:
            for idx, entry in enumerate(sites):
                url = entry["url"]
                label = entry.get("name") or urllib.parse.urlsplit(url).hostname or url
                site_host = (urllib.parse.urlsplit(url).hostname or label).lower()

                if progress_cb:
                    progress_cb(site_host, idx, total)

                recorded: List[Dict[str, Any]] = []
                third_party_counts: Dict[str, int] = {}

                context = browser.new_context(viewport={"width": 1280, "height": 800})
                page = context.new_page()

                def on_request(req: Any, _site: str = site_host) -> None:
                    req_url = req.url
                    req_host = (urllib.parse.urlsplit(req_url).hostname or "").lower()
                    body: Optional[str] = None
                    try:
                        body = req.post_data
                    except Exception:
                        body = None
                    recorded.append(
                        {
                            "site": _site,
                            "url": req_url,
                            "method": req.method,
                            "headers": dict(req.headers),
                            "body": body,
                        }
                    )
                    if is_third_party(_site, req_host):
                        third_party_counts[req_host] = third_party_counts.get(req_host, 0) + 1

                page.on("request", on_request)

                status = "ok"
                http_status: Optional[int] = None
                note = ""
                email_filled = False

                try:
                    resp = page.goto(url, wait_until="domcontentloaded", timeout=nav_timeout_ms)
                    http_status = resp.status if resp else None
                    page.wait_for_timeout(settle_ms)

                    try:
                        title = page.title() or ""
                    except Exception:
                        title = ""
                    try:
                        body_preview = page.inner_text("body")[:600]
                    except Exception:
                        body_preview = ""

                    block_reason = _detect_block(http_status, title, body_preview)
                    if block_reason:
                        status = "blocked"
                        note = block_reason
                    else:
                        # Pass 2: fill obvious newsletter/contact email box without submitting.
                        email_filled = _find_and_fill_email(page, active_persona["email"])
                        if email_filled:
                            page.wait_for_timeout(post_fill_ms)
                except Exception as exc:
                    msg = str(exc).splitlines()[0]
                    status = "blocked" if "ERR_BLOCKED" in msg or "403" in msg else "error"
                    note = msg[:160]
                finally:
                    context.close()

                site_hits = find_leaks(recorded, canaries)
                all_findings.extend(site_hits)

                tp_list = [
                    {"site": site_host, "domain": dom, "requests": cnt}
                    for dom, cnt in sorted(third_party_counts.items(), key=lambda kv: (-kv[1], kv[0]))
                ]
                third_party_summary.extend(tp_list)

                site_result = {
                        "name": label,
                        "site": site_host,
                        "url": url,
                        "status": status,
                        "http_status": http_status,
                        "note": note,
                        "email_filled": email_filled,
                        "total_requests": len(recorded),
                        "third_party_domain_count": len(tp_list),
                        "third_party_domains": tp_list,
                        "canary_hit_count": len(site_hits),
                }
                site_results.append(site_result)

                if on_site_done:
                    on_site_done(site_result, site_hits, tp_list)

                if progress_cb:
                    progress_cb(site_host, idx + 1, total)
        finally:
            browser.close()

    return {
        "persona": {
            "run_id": active_persona["run_id"],
            "name": active_persona["name"],
            "username": active_persona.get("username", ""),
            "email": active_persona["email"],
            "phone": active_persona.get("phone", ""),
            "postal": active_persona["postal"],
            "dob": active_persona.get("dob", ""),
            "street": active_persona.get("street", ""),
            "city": active_persona.get("city", "Toronto"),
            "province": active_persona.get("province", "ON"),
        },
        "sites": site_results,
        "findings": all_findings,
        "third_parties": third_party_summary,
    }


def _serve_testpage() -> tuple[http.server.ThreadingHTTPServer, threading.Thread, str]:
    """Start a temporary local server for checker/testpage/ so crypto.subtle works."""
    testpage_dir = Path(__file__).resolve().parent / "testpage"

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            if self.path.startswith("/track"):
                self.send_response(204)
                self.end_headers()
                return
            super().do_GET()

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            return

    handler = functools.partial(QuietHandler, directory=str(testpage_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{port}/index.html"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Trail Playwright check on testpage or approved sites.")
    parser.add_argument("--testpage", action="store_true", help="Run against local checker/testpage/")
    parser.add_argument("--sites", type=Path, help="JSON file containing list of {name, url}")
    parser.add_argument("--headed", action="store_true", help="Show Chrome window instead of headless")
    parser.add_argument("--out", type=Path, help="Write JSON output to file")
    args = parser.parse_args()

    if not args.testpage and not args.sites:
        parser.error("Pass --testpage or --sites <path>")

    server = None
    sites: List[Dict[str, str]] = []
    if args.testpage:
        server, _thread, test_url = _serve_testpage()
        sites.append({"name": "Local Test Page", "url": test_url})
    if args.sites:
        loaded = json.loads(args.sites.read_text(encoding="utf-8"))
        sites.extend(loaded)

    try:
        result = run_sites(sites, headless=not args.headed)
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
