"""Clean rules: the firm's own rules, as readable code.

Each rule is named, and every fix it makes is logged with the rule name,
the source system, the field, and the before/after values. Nothing is
changed silently.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

RULES_DIR = Path(__file__).resolve().parents[2] / "rules"

STATUS_MAP = {
    "open": "Open",
    "in progress": "Open",
    "closed": "Closed",
    "hold": "On Hold",
    "on hold": "On Hold",
    "": "Unknown",
}


def load_aliases() -> dict[str, str]:
    return json.loads((RULES_DIR / "client_aliases.json").read_text(encoding="utf-8"))


def canonical_client(name: str, aliases: dict[str, str]) -> tuple[str, str | None]:
    """Rule: client_alias. Known spelling variants resolve to one client."""
    cleaned = aliases.get(name.strip(), name.strip())
    return cleaned, ("client_alias" if cleaned != name.strip() else None)


def canonical_matter_no(value: str) -> tuple[str, str | None]:
    """Rule: matter_number_format. 2026/1 and M-2026-0001 both mean 2026-001."""
    match = re.search(r"(\d{4})\D+0*(\d+)$", value.strip())
    if not match:
        return value.strip(), None
    cleaned = f"{match.group(1)}-{int(match.group(2)):03d}"
    return cleaned, ("matter_number_format" if cleaned != value.strip() else None)


def parse_date(value: str) -> tuple[str, str | None]:
    """Rule: date_format. Three source formats land as ISO dates."""
    text = value.strip()
    if not text:
        return "", None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%b %d, %Y"):
        try:
            cleaned = datetime.strptime(text, fmt).date().isoformat()
            return cleaned, ("date_format" if cleaned != text else None)
        except ValueError:
            continue
    return text, None


def parse_amount(value: str) -> tuple[str, str | None]:
    """Rule: amount_format. '$4,193.86' and 'USD 687' land as plain decimals."""
    text = value.strip()
    cleaned = text.replace("$", "").replace(",", "").replace("USD", "").strip()
    try:
        cleaned = f"{float(cleaned):.2f}"
    except ValueError:
        return text, None
    return cleaned, ("amount_format" if cleaned != text else None)


def canonical_status(value: str) -> tuple[str, str | None]:
    """Rule: status_vocabulary. One status language across systems."""
    cleaned = STATUS_MAP.get(value.strip().lower(), value.strip())
    return cleaned, ("status_vocabulary" if cleaned != value.strip() else None)
