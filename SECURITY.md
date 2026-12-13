# Security and compliance

Owner: Kyree Sullivan. This repo is public and must stay safe to publish
at every commit.

## Data classification

- **Synthetic data only.** Every client, matter, invoice, and payment in
  this repo is invented by a seeded generator. This is a concept build,
  not a client system.
- **No PII.** No real person, firm, or matter appears anywhere. Names are
  fictional; amounts and dates are generated.
- **FERPA / HIPAA:** no education records and no protected health
  information are collected, stored, or derived here. Regulated data
  never belongs in this repo; it requires a separate private compliant
  environment and written approval (and a BAA for health data) first.
- **Client data:** none. A real engagement runs in the client's own
  environment under their controls, never in a public repo.

## Secrets

No secrets in git, ever. Runtime secrets come from `.env` (gitignored);
`.env.example` carries placeholders only. A committed secret is rotated
first, then removed, then purged from history.

## Handling rules

- Generated data is reproducible from the seed and labeled synthetic.
- Held actions never execute; a human approves before anything acts.
- Every change lands by pull request with tests and lint green.
