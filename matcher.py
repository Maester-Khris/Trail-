"""Match observed third-party domains to sourced directory entries and build report.json."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


DEFAULT_DIRECTORY_PATH = Path(__file__).resolve().parent / "data" / "directory.json"


def load_directory(path: Optional[Path] = None) -> Dict[str, Any]:
    target = path or DEFAULT_DIRECTORY_PATH
    return json.loads(target.read_text(encoding="utf-8"))


def match_domain(domain: str, directory: Dict[str, Any]) -> Dict[str, Any]:
    """Match a hostname against listed brokers and adtech references."""
    host = (domain or "").strip().lower().rstrip(".")
    for bucket, listed in (("brokers", True), ("adtech_references", False)):
        for entry in directory.get(bucket, []):
            for candidate in entry.get("domains", []):
                cand = candidate.strip().lower()
                if host == cand or host.endswith("." + cand):
                    ask = entry.get("ask") or {}
                    return {
                        "company": entry["company"],
                        "type": entry.get("type", "third party"),
                        "listed_broker": bool(entry.get("listed_broker", listed)),
                        "status": "sourced",
                        "source": entry.get("source") or entry.get("privacy_page") or "Trail directory",
                        "ask": {
                            "route": ask.get("route", "none-found"),
                            "value": ask.get("value", "No confirmed route found"),
                            "url": ask.get("url"),
                            "status": "sourced",
                            "source": entry.get("source") or "Trail directory",
                            "checked": ask.get("checked", "2026-12-12"),
                        },
                    }
    return {
        "company": "Third party, not a listed broker",
        "type": "unlisted third party",
        "listed_broker": False,
        "status": "unverified",
        "source": "Not in sourced Canadian broker directory",
        "ask": {
            "route": "none-found",
            "value": "Look up domain WHOIS / site privacy notice before sending a PIPEDA request",
            "url": None,
            "status": "unverified",
            "source": "Directory lookup",
            "checked": "2026-12-12",
        },
    }


def build_finding_chain(finding: Dict[str, Any], directory: Dict[str, Any]) -> Dict[str, Any]:
    """Turn one raw leak hit from finder.py into the shared report.json chain item."""
    match = match_domain(finding.get("domain", ""), directory)
    return {
        "chain": {
            "site": {"value": finding.get("site", ""), "status": "observed"},
            "domain": {"value": finding.get("domain", ""), "status": "observed"},
            "company": {
                "value": match["company"],
                "type": match["type"],
                "listed_broker": match["listed_broker"],
                "status": match["status"],
                "source": match["source"],
            },
            "ask": match["ask"],
            "stored": {
                "status": "unverified",
                "note": "sent is proven; stored or sold cannot be known from outside",
            },
        },
        "sent": {
            "field": finding.get("field", ""),
            "as": finding.get("encoding", ""),
            "location": finding.get("location", ""),
        },
        "evidence": finding.get("evidence", ""),
    }


def build_report(
    run_output: Dict[str, Any],
    directory: Optional[Dict[str, Any]] = None,
    *,
    consent: str = "none",
) -> Dict[str, Any]:
    """Convert runner.py output into the shared report.json contract."""
    active_dir = directory or load_directory()
    findings = [build_finding_chain(hit, active_dir) for hit in run_output.get("findings", [])]

    enriched_tp: List[Dict[str, Any]] = []
    for tp in run_output.get("third_parties", []):
        match = match_domain(tp.get("domain", ""), active_dir)
        enriched_tp.append(
            {
                "site": tp.get("site", ""),
                "domain": tp.get("domain", ""),
                "company": match["company"],
                "listed_broker": match["listed_broker"],
                "requests": tp.get("requests", 0),
            }
        )

    return {
        "persona": run_output.get("persona", {}),
        "run": {
            "date": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
            "consent": consent,
            "sites": [s.get("url") for s in run_output.get("sites", [])],
        },
        "sites": run_output.get("sites", []),
        "findings": findings,
        "third_parties": enriched_tp,
    }
