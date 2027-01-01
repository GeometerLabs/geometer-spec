## Summary & Linked Issue

- **Linked issue or design note:** Closes # / Relates to #
- **What changed:** <!-- Concise summary of schema, protocol, level, vector, or validator changes -->

## Offline Verification Run

Paste the exact offline validation command and output counts:

```sh
python3 tools/validate.py
```

## Governance & Integrity Checklist

- [ ] Linked issue or design note is referenced above.
- [ ] `python3 tools/validate.py` ran offline and passed with zero errors.
- [ ] No schemas, required Charter invariants (e.g., non-empty `coverage.exclusions`, `G4` signing), or negative conformance vectors (`charter/vectors.json`, `protocol/fixtures/vectors.json`) were weakened or removed.
- [ ] Compatibility & purity rules hold (additive-only within `geo/2` and `geometer.charter/1`; `tools/validate.py` stays Python 3 stdlib-only; `review/geometer-review.html` stays offline with strict CSP `default-src 'none'`).
- [ ] Licence & claim discipline checked (Apache-2.0 only; Honesty Invariants upheld; no `safe`, `guaranteed`, or `certified` claims).
- [ ] All fixtures use synthetic data and published test keys only (no real secrets or private keys).

## AI-Assisted Edits Disclosure

- **AI tools used:** <!-- None / Tool or model name -->
- **Human review scope:** <!-- Which schema constraints, digests, and vectors were independently reviewed -->

## What Remains Untested / Out of Scope

<!-- Note downstream cross-language codec updates or verification still pending in `geometer-sdk` / `geometer` -->
-
