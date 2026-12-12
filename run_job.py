"""Subprocess job runner invoked by app.py to stream live status and write report.json."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))

from matcher import build_finding_chain, build_report, load_directory, match_domain
from persona import make_persona
from runner import _serve_testpage, run_sites


def _atomic_write(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=str(path.parent), delete=False, encoding="utf-8") as tmp:
        json.dump(data, tmp, indent=2)
        tmp_path = Path(tmp.name)
    tmp_path.replace(path)


def resolve_target_sites(sites_cfg: Dict[str, Any], target: str) -> List[Dict[str, str]]:
    """Resolve an allowlisted target id or batch key into site entries."""
    approved = [s for s in sites_cfg.get("public_sites", []) if s.get("approved")]
    if target in ("allowlist", "batch:all"):
        return approved
    if target == "batch:toronto":
        return [s for s in approved if s.get("category") == "Toronto public"]
    if target == "batch:marketplaces":
        return [s for s in approved if s.get("category") == "Marketplaces & retail"]
    if target == "batch:streaming":
        return [s for s in approved if s.get("category") == "Streaming & media"]
    return [s for s in approved if s.get("id") == target]


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute one Trail run and stream status.")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--target", default="testpage", help="testpage, site id, or batch:*")
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--sites-file", type=Path, required=True)
    parser.add_argument("--status-file", type=Path, required=True)
    parser.add_argument("--report-file", type=Path, required=True)
    parser.add_argument("--replay-file", type=Path)
    args = parser.parse_args()

    sites_cfg = json.loads(args.sites_file.read_text(encoding="utf-8"))
    directory = load_directory()
    persona = make_persona(args.run_id)

    server = None
    sites: List[Dict[str, str]] = []
    if args.target == "testpage":
        server, _thread, test_url = _serve_testpage()
        sites.append({"name": sites_cfg["testpage"]["name"], "url": test_url})
    else:
        sites = resolve_target_sites(sites_cfg, args.target)
        if not sites:
            _atomic_write(
                args.status_file,
                {
                    "id": args.run_id,
                    "state": "error",
                    "site": "",
                    "done": 0,
                    "total": 0,
                    "error": f"Target '{args.target}' is not approved or not found in sites.json.",
                    "completed_sites": [],
                    "live_findings": [],
                    "live_third_parties": [],
                },
            )
            return 2

    completed_sites: List[Dict[str, Any]] = []
    live_findings: List[Dict[str, Any]] = []
    live_third_parties: List[Dict[str, Any]] = []

    state_doc: Dict[str, Any] = {
        "id": args.run_id,
        "state": "running",
        "target": args.target,
        "persona": {
            "run_id": persona["run_id"],
            "name": persona["name"],
            "username": persona["username"],
            "email": persona["email"],
            "phone": persona["phone"],
            "postal": persona["postal"],
            "dob": persona["dob"],
            "street": persona["street"],
            "city": persona["city"],
            "province": persona["province"],
        },
        "site": sites[0]["name"],
        "done": 0,
        "total": len(sites),
        "completed_sites": completed_sites,
        "live_findings": live_findings,
        "live_third_parties": live_third_parties,
        "error": None,
    }
    _atomic_write(args.status_file, state_doc)

    def on_progress(site_host: str, done_count: int, total_count: int) -> None:
        state_doc["site"] = site_host
        state_doc["done"] = done_count
        state_doc["total"] = total_count
        _atomic_write(args.status_file, state_doc)

    def on_site_done(
        site_res: Dict[str, Any],
        site_hits: List[Dict[str, Any]],
        site_tps: List[Dict[str, Any]],
    ) -> None:
        completed_sites.append(site_res)
        for hit in site_hits:
            live_findings.append(build_finding_chain(hit, directory))
        for tp in site_tps:
            m = match_domain(tp.get("domain", ""), directory)
            live_third_parties.append(
                {
                    "site": tp.get("site", ""),
                    "domain": tp.get("domain", ""),
                    "company": m["company"],
                    "listed_broker": m["listed_broker"],
                    "requests": tp.get("requests", 0),
                }
            )
        _atomic_write(args.status_file, state_doc)

    try:
        raw = run_sites(
            sites,
            persona=persona,
            headless=not args.headed,
            progress_cb=on_progress,
            on_site_done=on_site_done,
        )
        report = build_report(raw, directory)
        _atomic_write(args.report_file, report)
        # Keep replay seeded with a run that has canary findings (or testpage).
        if args.replay_file and (args.target == "testpage" or len(report.get("findings", [])) > 0):
            _atomic_write(args.replay_file, report)
        state_doc["state"] = "done"
        state_doc["site"] = ""
        state_doc["done"] = len(sites)
        _atomic_write(args.status_file, state_doc)
        return 0
    except Exception as exc:
        state_doc["state"] = "error"
        state_doc["error"] = f"{type(exc).__name__}: {str(exc)[:180]}"
        _atomic_write(args.status_file, state_doc)
        return 1
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    raise SystemExit(main())
