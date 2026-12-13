# ME-knot

Concept build on synthetic data. Not a client engagement.

ME-knot untangles messy law-firm records into data an agent can trust.
Most small firms do not have a data problem they can point to: clients in
one system, deadlines in a spreadsheet, invoices somewhere else, payments
in a fourth place. The numbers disagree, and nobody can say which one is
right. Putting an AI agent on top of that does not fix it. It just guesses
faster. This build shows the other order: fix the data first, then let
the agent work.

By Kyree Sullivan. Part of the Mellowego pattern: clean data paths, a
source of truth per job, meaning an agent can use, and human-checked
gates where anything that sends, charges, or changes a record stops for a
person first.

## Architecture

```mermaid
flowchart LR
    A[Practice management] --> E[Local data lake]
    B[Deadline spreadsheet] --> E
    C[Billing] --> E
    D[Payments] --> E
    E --> F[Clean rules]
    F --> G[Source of truth per job]
    G --> H[Ontology layer]
    H --> I[Agent-readable views]
    I --> J[Human-check gate]
```

Phase 1: repository layout and the deterministic synthetic generator
seeding messy records across the four source systems.

Phase 2: the lake, clean rules, and source-of-truth resolution. Raw
records land untouched in `data/lake/` with a manifest (rows, SHA-256).
Named rules in `src/me_knot/rules.py` normalize client spellings, matter
numbers, dates, amounts, and statuses — every fix logged in
`data/clean/fix_log.csv` with the rule that made it. Conflicts resolve by
the source-of-truth table in `rules/source_of_truth.json` (clients and
matters from practice management, invoices from billing, payments from
the payments export, deadlines from the tracker until verified) and are
logged in `data/clean/conflict_log.csv` with winner and loser. A payment
against a non-Paid invoice corrects the invoice status. DuckDB loads the
cleaned tables as the query layer.

Phase 3: the ontology, agent-readable views, and the human-check gate.
`ontology/ontology.json` defines Client, Matter, Deadline, Invoice, and
Payment in plain language with their relationships and sources of truth.
The agent views in `data/agent/` answer three reconciliation questions —
work done but not invoiced, paid but not recorded, and where systems
disagree — every row carrying its source evidence. Anything that would
send, charge, or change a record lands in `held_actions.csv` as HELD,
awaiting a person. Nothing executes.

Phase 4: one command runs the whole flow and generates
`docs/before-after.md` from the fix and conflict logs — messy value,
cleaned value, rule that fixed it. The table is output of a real run,
never hand-typed. Fresh-clone verification is captured in
`docs/verify-log.md`.

## Run it

```bash
uv sync
uv run python -m me_knot.run_pipeline
uv run pytest
```

## Data note

Synthetic only, generated in-repo with a fixed seed. All names, matters,
and amounts are invented. See `data/README.md` for the deliberate mess.

## License

MIT. See `LICENSE`.
