"""Phase 3: ontology views an agent can read, and the human-check gate.

The agent answers three reconciliation questions from the cleaned tables,
every answer row carrying its source references:

1. Work done but not invoiced  -> open matters with no invoice
2. Paid but not recorded       -> payments that corrected invoice status
3. Where systems disagree      -> the conflict log, explained

Anything that would send, charge, or change a record becomes a held
action: written to held_actions.csv with reason and evidence, status
HELD, awaiting a person. Nothing executes here.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _write(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def load_ontology() -> dict:
    return json.loads((ROOT / "ontology" / "ontology.json").read_text(encoding="utf-8"))


def build_views(clean_dir: Path) -> dict[str, list[dict[str, str]]]:
    matters = _read(clean_dir / "matters.csv")
    deadlines = _read(clean_dir / "deadlines.csv")
    invoices = _read(clean_dir / "invoices.csv")
    payments = _read(clean_dir / "payments.csv")
    conflicts = _read(clean_dir / "conflict_log.csv")

    invoiced_matters = {i["matter_no"] for i in invoices}
    uninvoiced = [
        {
            "matter_no": m["matter_no"],
            "client": m["client"],
            "matter_type": m["matter_type"],
            "status": m["status"],
            "evidence": f"practice_management:{m['matter_no']} has no billing invoice",
        }
        for m in matters
        if m["status"] == "Open" and m["matter_no"] not in invoiced_matters
    ]

    corrected = {c["key"] for c in conflicts if c["job"] == "invoice_status"}
    paid_unrecorded = [
        {
            "invoice_no": p["invoice_no"],
            "client": p["client"],
            "amount": p["amount"],
            "evidence": f"payments:{p['payment_id']} settled billing:{p['invoice_no']} "
            "before billing recorded it",
        }
        for p in payments
        if p["invoice_no"] in corrected
    ]

    disagreements = [
        {
            "job": c["job"],
            "key": c["key"],
            "resolution": f"{c['winner']} won over {c['loser']}",
            "evidence": "conflict_log:source_of_truth",
        }
        for c in conflicts
    ]

    held = []
    for row in uninvoiced:
        held.append(
            {
                "action": f"Draft invoice for matter {row['matter_no']} ({row['client']})",
                "reason": "Open matter with work and no invoice",
                "evidence": row["evidence"],
                "status": "HELD - awaiting human approval",
            }
        )
    for inv in invoices:
        if inv["status"] in {"Sent", "Overdue"}:
            held.append(
                {
                    "action": f"Send payment reminder for {inv['invoice_no']} ({inv['client']})",
                    "reason": f"Invoice status {inv['status']}, amount {inv['amount']}",
                    "evidence": f"billing:{inv['invoice_no']}",
                    "status": "HELD - awaiting human approval",
                }
            )
    for d in deadlines:
        if d["deadline_missing"] == "yes":
            held.append(
                {
                    "action": f"Confirm missing deadline for matter {d['matter_no']} ({d['client']})",
                    "reason": "Deadline tracker has no date; unknown is never assumed",
                    "evidence": f"deadline_tracker:{d['matter_no']}",
                    "status": "HELD - awaiting human approval",
                }
            )

    return {
        "work_not_invoiced": uninvoiced,
        "paid_not_recorded": paid_unrecorded,
        "disagreements": disagreements,
        "held_actions": held,
    }


def main() -> None:
    ontology = load_ontology()
    views = build_views(ROOT / "data" / "clean")
    out = ROOT / "data" / "agent"
    for name, rows in views.items():
        _write(out / f"{name}.csv", rows)
    print(f"ontology: {len(ontology['entities'])} entities, "
          f"{len(ontology['relationships'])} relationships")
    for name, rows in views.items():
        print(f"{name}: {len(rows)} rows")
    print("gate: every proposed action HELD, nothing executed")


if __name__ == "__main__":
    main()
