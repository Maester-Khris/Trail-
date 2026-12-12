"""Search recorded browser requests for canary personal details.

Checks plain, URL-encoded, base64, and lowercase MD5/SHA-1/SHA-256 forms across
request URLs, headers, and bodies. Produces trimmed evidence lines so raw
headers/cookies/session IDs are never dumped.
"""

from __future__ import annotations

import base64
import hashlib
import urllib.parse
from typing import Any, Dict, Iterable, List, Tuple


def build_variants(value: str) -> List[Tuple[str, str]]:
    """Return (encoding_name, encoded_value) pairs for a canary value.

    Only emits URL-encoded variants when they actually differ from plain text.
    Hashes are computed from the lowercase trimmed value (standard adtech normalization).
    """
    variants: List[Tuple[str, str]] = []
    seen_values: set[str] = set()

    def add(encoding: str, encoded: str) -> None:
        if not encoded:
            return
        key = encoded.lower()
        if key in seen_values:
            return
        seen_values.add(key)
        variants.append((encoding, encoded))

    add("plain", value)

    pct = urllib.parse.quote(value, safe="")
    add("url_encoded", pct)

    plus = urllib.parse.quote_plus(value)
    add("url_encoded", plus)

    raw_bytes = value.encode("utf-8")
    add("base64", base64.b64encode(raw_bytes).decode("ascii"))
    add("base64", base64.urlsafe_b64encode(raw_bytes).decode("ascii"))

    lower = value.strip().lower()
    if lower != value:
        lower_bytes = lower.encode("utf-8")
        add("base64", base64.b64encode(lower_bytes).decode("ascii"))
    else:
        lower_bytes = lower.encode("utf-8")

    add("md5", hashlib.md5(lower_bytes).hexdigest())
    add("sha1", hashlib.sha1(lower_bytes).hexdigest())
    add("sha256", hashlib.sha256(lower_bytes).hexdigest())

    return variants


def _snippet(text: str, needle: str, max_len: int = 110) -> str:
    """Extract a short window around needle without leaking full payloads."""
    idx = text.lower().find(needle.lower())
    if idx < 0:
        return text[:max_len] + ("..." if len(text) > max_len else "")
    pad = max(16, (max_len - len(needle)) // 2)
    start = max(0, idx - pad)
    end = min(len(text), idx + len(needle) + pad)
    chunk = text[start:end].replace("\n", " ").replace("\r", " ")
    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(text) else ""
    return f"{prefix}{chunk}{suffix}"


def _short_url(url: str, max_len: int = 80) -> str:
    parsed = urllib.parse.urlsplit(url)
    base = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    if len(base) > max_len:
        return base[: max_len - 3] + "..."
    return base


def _trim_evidence(method: str, url: str, location: str, text: str, needle: str) -> str:
    method_up = (method or "GET").upper()
    if location == "url":
        snip = _snippet(url, needle, max_len=120)
        return f"{method_up} {snip} (trimmed)"
    base = _short_url(url)
    snip = _snippet(text, needle, max_len=90)
    return f"{method_up} {base} [{location}: {snip}] (trimmed)"


def find_leaks(
    requests: Iterable[Dict[str, Any]],
    canaries: Iterable[Tuple[str, str]],
) -> List[Dict[str, Any]]:
    """Scan requests for canary variants and return finding records.

    Each request dict may contain:
      url, method, headers (dict), body (str|None), site (optional),
      third_party_domain (optional)
    """
    canary_list = [(field, val) for field, val in canaries if val]
    compiled: List[Tuple[str, str, List[Tuple[str, str]]]] = [
        (field, val, build_variants(val)) for field, val in canary_list
    ]

    hits: List[Dict[str, Any]] = []
    seen_hits: set[Tuple[str, str, str, str, str]] = set()

    for req in requests:
        url = str(req.get("url") or "")
        method = str(req.get("method") or "GET").upper()
        headers = req.get("headers") or {}
        body = req.get("body")
        body_str = "" if body is None else str(body)
        site = str(req.get("site") or "")
        domain = str(req.get("third_party_domain") or urllib.parse.urlsplit(url).hostname or "")

        surfaces: List[Tuple[str, str]] = []
        if url:
            surfaces.append(("url", url))
        if isinstance(headers, dict):
            for hk, hv in headers.items():
                if hv is not None:
                    surfaces.append((f"header:{str(hk).lower()}", str(hv)))
        if body_str:
            surfaces.append(("body", body_str))

        for surface_name, text in surfaces:
            text_lower = text.lower()
            for field, _raw_val, variants in compiled:
                for encoding, needle in variants:
                    if needle.lower() in text_lower:
                        dedupe_key = (site, domain, field, encoding, surface_name)
                        if dedupe_key in seen_hits:
                            continue
                        seen_hits.add(dedupe_key)
                        hits.append(
                            {
                                "site": site,
                                "domain": domain,
                                "method": method,
                                "url": url,
                                "field": field,
                                "encoding": encoding,
                                "location": surface_name,
                                "evidence": _trim_evidence(method, url, surface_name, text, needle),
                            }
                        )

    return hits
