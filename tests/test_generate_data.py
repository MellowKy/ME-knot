from me_knot.generate_data import generate


def test_deterministic_same_seed_same_tables():
    assert generate() == generate()


def test_different_seed_different_tables():
    assert generate(seed=1) != generate(seed=2)


def test_four_source_systems_present():
    tables = generate()
    assert set(tables) == {"practice_management", "deadline_tracker", "billing", "payments"}
    assert all(rows for rows in tables.values())


def test_mess_is_present():
    tables = generate()
    # Duplicate client spellings across systems.
    names = {row["client_name"] for row in tables["practice_management"]}
    names |= {row["client"] for row in tables["deadline_tracker"]}
    assert len(names) > 8  # more spellings than canonical clients
    # Missing deadlines exist.
    assert any(row["next_deadline"] == "" for row in tables["deadline_tracker"])
    # Amounts arrive as formatted text, not clean numbers.
    assert any("$" in row["amount"] or "USD" in row["amount"] for row in tables["billing"])
    # Paid-but-unrecorded mismatches exist: payments against non-Paid invoices.
    status_by_invoice = {row["invoice_no"]: row["status"] for row in tables["billing"]}
    assert any(status_by_invoice[p["invoice_ref"]] != "Paid" for p in tables["payments"])
