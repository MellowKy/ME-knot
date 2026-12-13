"""Deterministic synthetic law-firm data generator.

Seeds messy records across four source systems so later phases can
untangle, trace, and gate them safely:

1. Practice management export  -> practice_management.csv
2. Deadline spreadsheet tracker -> deadline_tracker.csv
3. Billing system export       -> billing.csv
4. Payments export             -> payments.csv

Deliberate mess, each kind documented in data/README.md:
- duplicate client spellings ("J. Alvarez" / "Jose Alvarez" / "ALVAREZ, JOSE")
- matter numbers in inconsistent formats ("2026-014", "2026/14", "M-2026-0014")
- invoice/payment status mismatches
- missing deadline dates
- amounts as text with currency symbols and commas
- dates in three formats (ISO, US slash, written month)

All names, matters, and amounts are invented. Seeded: same seed, same
bytes, every run.
"""

from __future__ import annotations

import csv
import random
from dataclasses import dataclass
from pathlib import Path

DEFAULT_SEED = 20261212

# Invented clients: (canonical name, spelling variants seen across systems)
CLIENTS = [
    ("Jose Alvarez", ["J. Alvarez", "Jose Alvarez", "ALVAREZ, JOSE"]),
    ("Maria Chen", ["Maria Chen", "M. Chen", "CHEN, MARIA"]),
    ("Robert Okafor", ["Robert Okafor", "R. Okafor", "Bob Okafor"]),
    ("Sarah Lindqvist", ["Sarah Lindqvist", "S. Lindqvist", "LINDQVIST, SARAH"]),
    ("David Park", ["David Park", "D. Park", "PARK, DAVID"]),
    ("Amara Haddad", ["Amara Haddad", "A. Haddad", "HADDAD, AMARA"]),
    ("Greenfield Properties LLC", ["Greenfield Properties LLC", "Greenfield Props", "GREENFIELD PROPERTIES"]),
    ("Northwind Logistics Inc", ["Northwind Logistics Inc", "Northwind Logistics", "NORTHWIND LOGISTICS INC."]),
]

ATTORNEYS = ["K. Sullivan", "T. Nguyen", "P. Osei", "R. Delgado"]
MATTER_TYPES = ["Contract dispute", "Estate planning", "Employment", "Real estate", "Immigration", "Family"]
STATUSES_PM = ["Open", "Open", "Open", "Closed", "On Hold"]
STATUSES_SHEET = ["open", "OPEN", "in progress", "closed", "hold", ""]


@dataclass(frozen=True)
class Matter:
    number: int
    client_index: int
    attorney: str
    matter_type: str
    opened: tuple[int, int, int]  # year, month, day


def _matter_number(rng: random.Random, number: int, year: int = 2026) -> str:
    """Same matter, three formats across systems."""
    style = rng.randrange(3)
    if style == 0:
        return f"{year}-{number:03d}"
    if style == 1:
        return f"{year}/{number}"
    return f"M-{year}-{number:04d}"


def _date(rng: random.Random, year: int, month: int, day: int) -> str:
    """Same date, three formats across systems."""
    style = rng.randrange(3)
    if style == 0:
        return f"{year:04d}-{month:02d}-{day:02d}"
    if style == 1:
        return f"{month}/{day}/{year}"
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return f"{months[month - 1]} {day}, {year}"


def _amount(rng: random.Random, value: float) -> str:
    style = rng.randrange(3)
    if style == 0:
        return f"${value:,.2f}"
    if style == 1:
        return f"{value:.2f}"
    return f"USD {value:,.0f}"


def generate(seed: int = DEFAULT_SEED, matter_count: int = 24) -> dict[str, list[dict[str, str]]]:
    """Return the four source-system tables as lists of row dicts."""
    rng = random.Random(seed)
    matters = [
        Matter(
            number=i + 1,
            client_index=rng.randrange(len(CLIENTS)),
            attorney=rng.choice(ATTORNEYS),
            matter_type=rng.choice(MATTER_TYPES),
            opened=(2026, rng.randrange(1, 12), rng.randrange(1, 28)),
        )
        for i in range(matter_count)
    ]

    practice: list[dict[str, str]] = []
    tracker: list[dict[str, str]] = []
    billing: list[dict[str, str]] = []
    payments: list[dict[str, str]] = []
    invoice_seq = 1000

    for matter in matters:
        _canonical, variants = CLIENTS[matter.client_index]
        status_pm = rng.choice(STATUSES_PM)

        practice.append(
            {
                "matter_no": _matter_number(rng, matter.number),
                "client_name": rng.choice(variants),
                "responsible_attorney": matter.attorney,
                "matter_type": matter.matter_type,
                "status": status_pm,
                "opened_date": _date(rng, *matter.opened),
            }
        )

        # Spreadsheet tracker: status vocabulary differs, some deadlines missing.
        deadline_missing = rng.random() < 0.25
        tracker.append(
            {
                "matter": _matter_number(rng, matter.number),
                "client": rng.choice(variants),
                "next_deadline": ""
                if deadline_missing
                else _date(rng, 2027, rng.randrange(1, 6), rng.randrange(1, 28)),
                "status": rng.choice(STATUSES_SHEET),
                "notes": rng.choice(["", "awaiting docs", "client to confirm", "filed", ""]),
            }
        )

        # Billing: 0-3 invoices per matter; some work done but not invoiced.
        for _ in range(rng.randrange(0, 4)):
            invoice_seq += 1
            amount = round(rng.uniform(450, 12500), 2)
            invoice_status = rng.choice(["Sent", "Sent", "Paid", "Overdue", "Draft"])
            billing.append(
                {
                    "invoice_no": f"INV-{invoice_seq}",
                    "matter_no": _matter_number(rng, matter.number),
                    "client_name": rng.choice(variants),
                    "amount": _amount(rng, amount),
                    "status": invoice_status,
                    "issued_date": _date(rng, 2026, rng.randrange(1, 12), rng.randrange(1, 28)),
                }
            )
            # Payments: most Paid invoices have a payment; some Sent/Overdue
            # ones were actually paid but never recorded (status mismatch).
            paid_but_unrecorded = invoice_status in {"Sent", "Overdue"} and rng.random() < 0.3
            if invoice_status == "Paid" or paid_but_unrecorded:
                payments.append(
                    {
                        "payment_id": f"PAY-{len(payments) + 5001}",
                        "invoice_ref": f"INV-{invoice_seq}",
                        "client_name": rng.choice(variants),
                        "amount": _amount(rng, amount),
                        "method": rng.choice(["ACH", "Wire", "Check", "Card"]),
                        "received_date": _date(rng, 2026, rng.randrange(1, 12), rng.randrange(1, 28)),
                    }
                )

    return {
        "practice_management": practice,
        "deadline_tracker": tracker,
        "billing": billing,
        "payments": payments,
    }


def write_tables(tables: dict[str, list[dict[str, str]]], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name, rows in tables.items():
        path = out_dir / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        written.append(path)
    return written


def main() -> None:
    out_dir = Path(__file__).resolve().parents[2] / "data" / "raw"
    tables = generate()
    for path in write_tables(tables, out_dir):
        print(f"wrote {path.name}: {len(tables[path.stem])} rows (synthetic, seed {DEFAULT_SEED})")


if __name__ == "__main__":
    main()
