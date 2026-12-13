"""Phase 2 pipeline: land, clean, resolve.

1. Land: raw CSVs copy into data/lake/<source>/ untouched, with a
   manifest (source, rows, SHA-256). Nothing overwritten in place.
2. Clean: named rules normalize clients, matter numbers, dates, amounts,
   and statuses. Every fix is logged.
3. Resolve: source of truth per job (rules/source_of_truth.json) decides
   conflicts. Conflicts are logged, never silent. A payment against a
   non-Paid invoice corrects the invoice status and logs the mismatch.

Outputs land in data/clean/: matters, deadlines, invoices, payments,
fix_log, conflict_log. DuckDB loads the cleaned tables as the query
layer and proves it with a reconciliation count.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
from pathlib import Path

from me_knot import rules

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ["practice_management", "deadline_tracker", "billing", "payments"]


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _write(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def land(raw_dir: Path, lake_dir: Path) -> dict:
    manifest = {}
    for source in SOURCES:
        src = raw_dir / f"{source}.csv"
        dest = lake_dir / source / "data.csv"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        manifest[source] = {
            "rows": len(_read(dest)),
            "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
            "path": f"data/lake/{source}/data.csv",
        }
    (lake_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


class FixLog:
    def __init__(self) -> None:
        self.rows: list[dict[str, str]] = []

    def apply(self, source: str, field: str, before: str, result: tuple[str, str | None]) -> str:
        after, rule = result
        if rule:
            self.rows.append(
                {"source": source, "field": field, "rule": rule, "before": before, "after": after}
            )
        return after


def clean_and_resolve(lake_dir: Path) -> dict[str, list[dict[str, str]]]:
    aliases = rules.load_aliases()
    fixes = FixLog()
    conflicts: list[dict[str, str]] = []

    pm = _read(lake_dir / "practice_management" / "data.csv")
    tracker = _read(lake_dir / "deadline_tracker" / "data.csv")
    billing = _read(lake_dir / "billing" / "data.csv")
    payments_raw = _read(lake_dir / "payments" / "data.csv")

    matters = []
    for row in pm:
        matters.append(
            {
                "matter_no": fixes.apply("practice_management", "matter_no", row["matter_no"],
                                         rules.canonical_matter_no(row["matter_no"])),
                "client": fixes.apply("practice_management", "client_name", row["client_name"],
                                      rules.canonical_client(row["client_name"], aliases)),
                "responsible_attorney": row["responsible_attorney"],
                "matter_type": row["matter_type"],
                "status": fixes.apply("practice_management", "status", row["status"],
                                      rules.canonical_status(row["status"])),
                "opened_date": fixes.apply("practice_management", "opened_date", row["opened_date"],
                                           rules.parse_date(row["opened_date"])),
                "source": "practice_management",
            }
        )
    status_by_matter = {m["matter_no"]: m["status"] for m in matters}

    deadlines = []
    for row in tracker:
        matter_no = fixes.apply("deadline_tracker", "matter", row["matter"],
                                rules.canonical_matter_no(row["matter"]))
        sheet_status = fixes.apply("deadline_tracker", "status", row["status"],
                                   rules.canonical_status(row["status"]))
        # Source of truth: matter status comes from practice management.
        if sheet_status != "Unknown" and status_by_matter.get(matter_no) not in (None, sheet_status):
            conflicts.append(
                {
                    "job": "matter_status",
                    "key": matter_no,
                    "winner": f"practice_management={status_by_matter[matter_no]}",
                    "loser": f"deadline_tracker={sheet_status}",
                    "rule": "source_of_truth",
                }
            )
        deadlines.append(
            {
                "matter_no": matter_no,
                "client": fixes.apply("deadline_tracker", "client", row["client"],
                                      rules.canonical_client(row["client"], aliases)),
                "next_deadline": fixes.apply("deadline_tracker", "next_deadline",
                                             row["next_deadline"], rules.parse_date(row["next_deadline"])),
                "deadline_missing": "yes" if not row["next_deadline"].strip() else "no",
                "notes": row["notes"],
                "source": "deadline_tracker",
            }
        )

    payments = []
    paid_invoices = set()
    for row in payments_raw:
        paid_invoices.add(row["invoice_ref"])
        payments.append(
            {
                "payment_id": row["payment_id"],
                "invoice_no": row["invoice_ref"],
                "client": fixes.apply("payments", "client_name", row["client_name"],
                                      rules.canonical_client(row["client_name"], aliases)),
                "amount": fixes.apply("payments", "amount", row["amount"],
                                      rules.parse_amount(row["amount"])),
                "method": row["method"],
                "received_date": fixes.apply("payments", "received_date", row["received_date"],
                                             rules.parse_date(row["received_date"])),
                "source": "payments",
            }
        )

    invoices = []
    for row in billing:
        status = row["status"]
        # Source of truth: payments correct invoice status.
        if row["invoice_no"] in paid_invoices and status != "Paid":
            conflicts.append(
                {
                    "job": "invoice_status",
                    "key": row["invoice_no"],
                    "winner": "payments=Paid",
                    "loser": f"billing={status}",
                    "rule": "source_of_truth",
                }
            )
            status = "Paid"
        invoices.append(
            {
                "invoice_no": row["invoice_no"],
                "matter_no": fixes.apply("billing", "matter_no", row["matter_no"],
                                         rules.canonical_matter_no(row["matter_no"])),
                "client": fixes.apply("billing", "client_name", row["client_name"],
                                      rules.canonical_client(row["client_name"], aliases)),
                "amount": fixes.apply("billing", "amount", row["amount"],
                                      rules.parse_amount(row["amount"])),
                "status": status,
                "issued_date": fixes.apply("billing", "issued_date", row["issued_date"],
                                           rules.parse_date(row["issued_date"])),
                "source": "billing",
            }
        )

    return {
        "matters": matters,
        "deadlines": deadlines,
        "invoices": invoices,
        "payments": payments,
        "fix_log": fixes.rows,
        "conflict_log": conflicts,
    }


def duckdb_check(clean_dir: Path) -> dict[str, int]:
    import duckdb

    con = duckdb.connect(":memory:")
    counts = {}
    for table in ["matters", "deadlines", "invoices", "payments"]:
        path = (clean_dir / f"{table}.csv").as_posix()
        counts[table] = con.execute(
            f"SELECT count(*) FROM read_csv_auto('{path}', header=true)"
        ).fetchone()[0]
    counts["paid_invoices"] = con.execute(
        f"SELECT count(*) FROM read_csv_auto('{(clean_dir / 'invoices.csv').as_posix()}', header=true) "
        "WHERE status = 'Paid'"
    ).fetchone()[0]
    return counts


def main() -> None:
    manifest = land(ROOT / "data" / "raw", ROOT / "data" / "lake")
    tables = clean_and_resolve(ROOT / "data" / "lake")
    clean_dir = ROOT / "data" / "clean"
    for name, rows in tables.items():
        _write(clean_dir / f"{name}.csv", rows)
    counts = duckdb_check(clean_dir)
    print(f"landed: { {k: v['rows'] for k, v in manifest.items()} }")
    print(f"cleaned: matters={len(tables['matters'])} deadlines={len(tables['deadlines'])} "
          f"invoices={len(tables['invoices'])} payments={len(tables['payments'])}")
    print(f"fixes logged: {len(tables['fix_log'])}  conflicts resolved: {len(tables['conflict_log'])}")
    print(f"duckdb check: {counts}")


if __name__ == "__main__":
    main()
