"""Self-test for persona.py and finder.py (plus matcher/testpage checks if present)."""

from __future__ import annotations

import base64
import hashlib
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from finder import find_leaks
from matcher import build_report, load_directory, match_domain
from persona import make_persona, persona_canaries


def run_selftest() -> None:
    p = make_persona("ab12")
    assert p["email"] == "sam.rivera.ab12@example.com", p
    assert p["phone"].startswith("416-555-01"), p
    assert p["postal"] == "M5V 0A1", p
    assert p["run_id"] == "ab12", p

    canaries = persona_canaries(p)
    email = p["email"]
    email_sha256 = hashlib.sha256(email.lower().encode("utf-8")).hexdigest()
    email_md5 = hashlib.md5(email.lower().encode("utf-8")).hexdigest()
    email_sha1 = hashlib.sha1(email.lower().encode("utf-8")).hexdigest()
    email_b64 = base64.b64encode(email.encode("utf-8")).decode("ascii")
    email_pct = urllib.parse.quote(email, safe="")
    postal_b64 = base64.b64encode(p["postal"].encode("utf-8")).decode("ascii")

    requests = [
        {
            "site": "example.ca",
            "url": f"https://tracker.example.net/pixel?em={email_sha256}",
            "method": "GET",
            "headers": {"User-Agent": "Mozilla/5.0"},
            "body": None,
        },
        {
            "site": "example.ca",
            "url": f"https://ad.example.org/collect?email={email_pct}&h={email_md5.upper()}",
            "method": "GET",
            "headers": {},
            "body": None,
        },
        {
            "site": "example.ca",
            "url": "https://sync.example.com/ingest",
            "method": "POST",
            "headers": {"X-Identity": email_sha1, "Cookie": "sid=SECRET_SESSION_SHOULD_NOT_DUMP"},
            "body": f'{{"e":"{email}","b64":"{email_b64}","zip":"{postal_b64}"}}',
        },
        {
            "site": "example.ca",
            "url": "https://cdn.example.ca/static/logo.png",
            "method": "GET",
            "headers": {"Accept": "image/png"},
            "body": None,
        },
    ]

    hits = find_leaks(requests, canaries)
    found = {(h["domain"], h["field"], h["encoding"], h["location"]) for h in hits}

    assert ("tracker.example.net", "email", "sha256", "url") in found, hits
    assert ("ad.example.org", "email", "url_encoded", "url") in found, hits
    assert ("ad.example.org", "email", "md5", "url") in found, hits
    assert ("sync.example.com", "email", "sha1", "header:x-identity") in found, hits
    assert ("sync.example.com", "email", "plain", "body") in found, hits
    assert ("sync.example.com", "email", "base64", "body") in found, hits
    assert ("sync.example.com", "postal", "base64", "body") in found, hits

    for h in hits:
        assert "SECRET_SESSION_SHOULD_NOT_DUMP" not in h["evidence"], h
        assert h["domain"] != "cdn.example.ca", h

    # Ensure clean requests yield zero hits.
    clean_hits = find_leaks([requests[3]], canaries)
    assert clean_hits == [], clean_hits

    directory = load_directory()
    m_broker = match_domain("tracker.canada411.ca", directory)
    assert m_broker["listed_broker"] is True, m_broker
    assert m_broker["ask"]["route"] == "self-service", m_broker

    m_unknown = match_domain("unknown-tracker.example.org", directory)
    assert m_unknown["listed_broker"] is False, m_unknown
    assert m_unknown["company"] == "Third party, not a listed broker", m_unknown

    report = build_report(
        {
            "persona": {"run_id": p["run_id"], "name": p["name"], "email": p["email"], "postal": p["postal"]},
            "sites": [{"name": "Test", "site": "127.0.0.1", "url": "http://127.0.0.1/test", "status": "ok"}],
            "findings": hits[:1],
            "third_parties": [{"site": "127.0.0.1", "domain": "fake-tracker.localhost", "requests": 1}],
        },
        directory,
    )
    assert report["findings"][0]["chain"]["stored"]["status"] == "unverified", report

    print(f"selftest OK: {len(hits)} expected leak hits verified, matcher + report chain verified, 0 false positives.")


if __name__ == "__main__":
    run_selftest()
