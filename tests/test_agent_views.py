from pathlib import Path

from me_knot.agent_views import build_views, load_ontology
from me_knot.generate_data import generate, write_tables
from me_knot.pipeline import clean_and_resolve, land


def _views(tmp_path: Path):
    write_tables(generate(), tmp_path / "raw")
    land(tmp_path / "raw", tmp_path / "lake")
    tables = clean_and_resolve(tmp_path / "lake")
    clean = tmp_path / "clean"
    clean.mkdir()
    import csv

    for name, rows in tables.items():
        with (clean / f"{name}.csv").open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    return build_views(clean)


def test_ontology_entities_and_relationships():
    ontology = load_ontology()
    assert set(ontology["entities"]) == {"Client", "Matter", "Deadline", "Invoice", "Payment"}
    assert all(e["definition"] for e in ontology["entities"].values())
    assert len(ontology["relationships"]) == 4


def test_views_carry_evidence(tmp_path):
    views = _views(tmp_path)
    for name in ["work_not_invoiced", "paid_not_recorded", "disagreements"]:
        assert all(row["evidence"] for row in views[name]), name
    assert views["disagreements"]  # seeded conflicts must surface


def test_gate_holds_everything(tmp_path):
    views = _views(tmp_path)
    held = views["held_actions"]
    assert held
    assert all(h["status"].startswith("HELD") for h in held)
    assert all(h["reason"] and h["evidence"] for h in held)
