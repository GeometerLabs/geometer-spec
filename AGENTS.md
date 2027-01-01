# AGENTS.md — Coding-Assistant Contributor Guide (`geometer-spec`)

Rules and verification commands for AI coding assistants and human contributors working on **`geometer-spec`** (Apache License 2.0), the normative open standard for Geometer. Read [`README.md`](README.md), [`levels/LEVELS.md`](levels/LEVELS.md), [`charter/SPEC.md`](charter/SPEC.md), and [`protocol/README.md`](protocol/README.md) before making edits.

## 1. Repository Scope

`geometer-spec` owns the vendor-neutral schemas, assurance definitions, wire contracts, review worksheet, and shared conformance vectors:

- `charter/` — `geometer.charter/1` specification, Draft 2020-12 JSON Schema (`geometer-charter.v1.schema.json`), and cross-language conformance vectors (`vectors.json`).
- `levels/` — Normative `G1`–`G4` Assurance Levels, Honesty Invariants, and RFP clause (`LEVELS.md`).
- `proof/` — `geometer.envelope/1` Proof Envelope specification, JSON Schema (`envelope.v1.schema.json`), and synthetic assessment fixtures (`fixtures/assessment/`).
- `protocol/` — Authoritative `geo/2` schema (`core.toml`), canonical JSON encoding rules (`README.md`), and shared cross-language test vectors (`fixtures/vectors.json`).
- `examples/` — Complete annotated `geometer.charter/1` examples (`*.geometer.yaml` / `*.geometer.json`).
- `review/` — Standalone offline human decision review worksheet (`geometer-review.html`).
- `tools/validate.py` — Offline validator for schemas, examples, vectors, protocol, proof fixtures, and review worksheet.

## 2. Purity, Compatibility & Zero-Dependency Rules

- **Python 3 stdlib-only validator:** `tools/validate.py` MUST use only the Python 3 standard library (zero `pip` packages, zero network calls).
- **Offline CSP-strict worksheet:** `review/geometer-review.html` MUST stay 100% offline with strict CSP `default-src 'none'`, zero external `http(s)://` resources, and intact `G1`–`G4` Assurance Level controls.
- **Additive-only evolution within a version:** Inside `geo/2` and `geometer.charter/1`, new records, enum values, and optional fields may be added, with absent optionals omitted so existing canonical bytes and digests remain unchanged. Never rename, remove, or retype existing fields without introducing a new version or name.
- **Strict decoding stays strict:** Preserve `additionalProperties: false`, duplicate-key rejection, and unknown-value rejection. Never loosen decoders to hide version drift.
- **Synthetic fixtures only:** Published test keys and synthetic records only in `proof/fixtures/` and `protocol/fixtures/`; never commit real credentials, production data, or private keys.

## 3. Offline Verification Commands

Run the full offline specification validator before finishing any change:

```sh
python3 tools/validate.py
```

If you modify `protocol/core.toml`, `charter/geometer-charter.v1.schema.json`, `charter/vectors.json`, or `protocol/fixtures/vectors.json`, note downstream codec parity requirements in `geometer-sdk` (Go, TypeScript, Python) and `geometer` (Rust) in your PR description.

## 4. Geometer Claim Rules & Honesty Invariants

Every specification, example, schema comment, and fixture MUST uphold all four Honesty Invariants:

1. **Count, never grade** — Specify and report exact counts of trials, faults, findings, unknowns, and exclusions; never synthetic scores or letter grades.
2. **Unknown is never pass** — Missing evidence, unexercised rules, or ambiguous outcomes MUST resolve to `unknown` or `not_exercised`, never `passed`.
3. **Simulation != production** — Keep `simulated` / `stand_in` labels distinct from production evidence.
4. **Signature proves integrity, not completeness** — Signatures prove byte integrity and signer identity, never exhaustive testing or absence of risk.

Additional hard rules:

- **Forbidden wording:** Never claim that conformance makes a system `safe`, `guaranteed`, `certified`, or that `we take the risk`.
- **Never weaken schemas, charters, or vectors:** Do not remove negative rejection vectors from `charter/vectors.json` or `protocol/fixtures/vectors.json`, relax required fields (such as non-empty `coverage.exclusions` or `G4` signing requirements), or drop digest checks in `tools/validate.py`.
- **Private security reporting:** Do not file public issues for security vulnerabilities in the specification, cryptographic suites, or verification logic. Report them in private to `hello@geometer.dev`, with “Security” in the subject.
- **Licence discipline:** All contributions are Apache-2.0 (`LICENSE`, `NOTICE`).
