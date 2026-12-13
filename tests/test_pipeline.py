from pathlib import Path

from me_knot import rules
from me_knot.generate_data import generate, write_tables
from me_knot.pipeline import clean_and_resolve, land


def test_rules_normalize_each_mess_kind():
    assert rules.canonical_matter_no("M-2026-0001") == ("2026-001", "matter_number_format")
    assert rules.canonical_matter_no("2026/14") == ("2026-014", "matter_number_format")
    assert rules.parse_date("Jul 3, 2026") == ("2026-07-03", "date_format")
    assert rules.parse_date("4/11/2026") == ("2026-04-11", "date_format")
    assert rules.parse_amount("$4,193.86") == ("4193.86", "amount_format")
    assert rules.parse_amount("USD 687") == ("687.00", "amount_format")
    assert rules.canonical_status("in progress") == ("Open", "status_vocabulary")


def _run(tmp_path: Path):
    write_tables(generate(), tmp_path / "raw")
    manifest = land(tmp_path / "raw", tmp_path / "lake")
    return manifest, clean_and_resolve(tmp_path / "lake")


def test_land_manifest_and_untouched_raw(tmp_path):
    manifest, _ = _run(tmp_path)
    assert set(manifest) == {"practice_management", "deadline_tracker", "billing", "payments"}
    for source, entry in manifest.items():
        landed = (tmp_path / "lake" / source / "data.csv").read_bytes()
        assert landed == (tmp_path / "raw" / f"{source}.csv").read_bytes()
        assert entry["rows"] > 0 and len(entry["sha256"]) == 64


def test_clean_resolve_logs_fixes_and_conflicts(tmp_path):
    _, tables = _run(tmp_path)
    # One canonical spelling per client after cleaning.
    clients = {m["client"] for m in tables["matters"]}
    assert len(clients) <= 8
    assert all(m["matter_no"].startswith("2026-") for m in tables["matters"])
    # Every fix names its rule; conflicts name winner and loser.
    assert tables["fix_log"] and all(f["rule"] for f in tables["fix_log"])
    assert tables["conflict_log"]
    assert all(c["winner"] and c["loser"] for c in tables["conflict_log"])
    # Payments corrected invoice status: no paid invoice left un-Paid.
    paid = {p["invoice_no"] for p in tables["payments"]}
    assert all(i["status"] == "Paid" for i in tables["invoices"] if i["invoice_no"] in paid)
