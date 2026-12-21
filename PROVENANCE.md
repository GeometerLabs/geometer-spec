# Provenance

This document records the exact upstream source repositories and Git commits from which protocol schemas, test vectors, and reference templates were extracted into `geometer-spec` (Apache-2.0).

## Source Commits

| Upstream Repository | Exact Source Commit | Extracted Artifacts |
| :--- | :--- | :--- |
| `monorepo` | `f72dd9eca3a9` | `protocol/core.toml` (from `contracts/schemas/core.toml`)<br>`protocol/fixtures/` (from `contracts/fixtures/`, including `vectors.json`, `semantic/`, and `assessment/`) |
| `geometer-verify` | `a73b366ca30d` | `LICENSE` (from `LICENSE`)<br>`protocol/README.md` (adapted from `agents/docs/contracts.md` with `geometer-spec` header links)<br>`proof/fixtures/assessment/` (from `agents/contracts/fixtures/assessment/`) |
| `docs` | `ea06d87701` | `review/geometer-review.html` (adapted from `company/revamp/geometer-review.html` with an Assurance Level G1–G4 selector pill while preserving full offline, CSP-safe, printable behavior) |

## Newly Authored Open-Standard Artifacts

The following specifications, JSON Schemas, examples, and tooling were authored directly in `geometer-spec` to unify the open standard around `geometer.charter/1`, Assurance Levels `G1`–`G4`, and `geometer.envelope/1`:

- `README.md`, `NOTICE`, `PROVENANCE.md`
- `charter/SPEC.md` and `charter/geometer-charter.v1.schema.json`
- `levels/LEVELS.md`
- `proof/SPEC.md` and `proof/envelope.v1.schema.json`
- `examples/payments-refund.geometer.yaml`
- `examples/secops-alert-triage.geometer.yaml`
- `examples/commerce-margin-guard.geometer.yaml`
- `examples/markets-order-guard.geometer.yaml`
- `tools/validate.py`

## Fixture & Key Safety Notice

All fixtures under `protocol/fixtures/` and `proof/fixtures/assessment/` are synthetic or hand-written test vectors. Where a fixture includes a signing key, it is a published test key that MUST NEVER be used to sign production records. Example assessments are explicitly marked `artifact: "example"` and are not issued production assessments.
