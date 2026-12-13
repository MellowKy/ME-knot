# Data inventory

| Dataset | Source | Classification | Stored |
|---|---|---|---|
| Practice management, deadline tracker, billing, payments | Seeded synthetic generator | Synthetic, fictional | data/raw CSVs in repo |
| Lake landing + manifest | Built from raw | Synthetic | data/lake, gitignored outputs |
| Clean tables, fix/conflict logs | Built by pipeline | Synthetic | data/clean |
| Agent views, held actions | Built from clean | Synthetic | data/agent |

Not present, by design: real client/matter data, PII, education records
(FERPA), health data (HIPAA/PHI), credentials. See `SECURITY.md`.
