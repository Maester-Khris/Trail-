"""Made-up persona generator with unique per-run canary values.

Never use real personal details. All generated values use reserved fictional
formats (example.com, 555-01xx, synthetic Toronto postal code M5V 0A1).
"""

from __future__ import annotations

import secrets
from typing import Dict, List, Tuple


def make_run_id() -> str:
    """Return a short unique lowercase run identifier."""
    return secrets.token_hex(2)


def make_persona(run_id: str | None = None) -> Dict[str, str]:
    """Create a synthetic Torontonian persona for one test run."""
    rid = (run_id or make_run_id()).lower()
    digits = f"{int(rid, 16) % 90 + 10:02d}" if all(c in "0123456789abcdef" for c in rid) else "42"
    street_num = int(digits) + 100
    return {
        "run_id": rid,
        "name": "Sam Rivera",
        "first_name": "Sam",
        "last_name": "Rivera",
        "username": f"samrivera_{rid}",
        "email": f"sam.rivera.{rid}@example.com",
        "phone": f"416-555-01{digits}",
        "postal": "M5V 0A1",
        "dob": "1991-04-17",
        "street": f"{street_num} Example St",
        "city": "Toronto",
        "province": "ON",
        "country": "Canada",
    }


def persona_canaries(persona: Dict[str, str]) -> List[Tuple[str, str]]:
    """Return (field_name, canary_value) pairs to search for in traffic.

    Excludes short/common standalone words like 'Sam', 'Toronto', 'ON', 'Canada'
    to avoid false positives on unrelated pages.
    """
    canaries: List[Tuple[str, str]] = []
    for field in ("email", "username", "phone", "postal", "dob", "street", "name"):
        val = (persona.get(field) or "").strip()
        if val:
            canaries.append((field, val))

    phone_digits = "".join(ch for ch in persona.get("phone", "") if ch.isdigit())
    if phone_digits and phone_digits != persona.get("phone"):
        canaries.append(("phone_digits", phone_digits))

    postal_compact = persona.get("postal", "").replace(" ", "")
    if postal_compact and postal_compact != persona.get("postal"):
        canaries.append(("postal_compact", postal_compact))

    return canaries
