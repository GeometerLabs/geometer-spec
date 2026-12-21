# Geometer Open Standard (`geometer-spec`)

**An open, vendor-neutral specification for bounded automation: declare what software may do, crash-test it before it ships, guard it before irreversible effects, and verify what actually happened.**

---

## Geometer in 30 Seconds

Autonomous software and AI agents act across real systems—issuing refunds, triaging security alerts, adjusting prices, or submitting market orders. When something fails mid-flight (a lost reply, a duplicate delivery, a stale approval, or a prompt injection), logs alone cannot prove what happened or stop a duplicate irreversible action.

Geometer breaks safe automation into **four open, composable stages**:

```
  1. Charter  ──▶  2. Explore  ──▶  3. Guard  ──▶  4. Verify
  (Declare)       (Crash-Test)     (Enforce)     (Reconcile)
```

1. **Charter (`geometer.charter/1`)** — A version-controlled plain-text file (`geometer.yaml` or `geometer.json`) naming the human owner, the action, the system of record, what the software may do alone, when it must stop for a human, what is forbidden, what happens on an unknown outcome, and what is explicitly outside coverage.
2. **Explore (`geo/2` protocol)** — Bounded, deterministic fault-injection and concurrency testing against controlled doubles and sandboxes (lost replies, partial effects, duplicate deliveries, ack losses, crashes) that yields reproducible witnesses and explicit unknowns.
3. **Guard (`geo/2` runtime boundary)** — Fail-closed pre-effect enforcement pinning exact rule semantic digests. If authority is missing, bounds are exceeded, or a prior outcome is unknown, the guard holds or denies before dispatch.
4. **Verify (`geometer.envelope/1`)** — Cryptographically signed, offline-verifiable Proof Envelopes (supporting Ed25519, post-quantum ML-DSA-65, hybrid `ed25519+ml-dsa-65`, and optional TEE attestation) reconciled against the declared system of record.

---

## The Four Assurance Levels (G1–G4)

Geometer does not assign opaque safety scores or letter grades. Instead, every automated workflow progresses through four concrete, auditable **Assurance Levels** (specified in [levels/LEVELS.md](levels/LEVELS.md)):

| Level | Name | What It Means | Primary Artifact |
| :--- | :--- | :--- | :--- |
| **G1** | **Declared** | Boundary, human owner, approval system, system of record, unknown-outcome policy, and explicit exclusions are declared in a valid Charter. | `geometer.yaml` / `geometer.json` + one-page [Review Worksheet](review/geometer-review.html) |
| **G2** | **Crash-Tested** | Meets G1, plus bounded fault-injection and schedule exploration ran against controlled doubles/sandboxes with reproducible failure witnesses and explicit unknowns. | Exploration report + regression fixtures (`geo/2`) |
| **G3** | **Guarded** | Meets G2, plus a fail-closed runtime Guard enforces pinned rule digests before irreversible side effects (never guessing on missing evidence or unknown outcomes). | Runtime Guard binding + pre-effect decision log |
| **G4** | **Reconciled** | Meets G3, plus every period or action chain emits signed Proof Envelopes (`geometer.envelope/1`) verified offline and reconciled against the declared `system_of_record`. | Signed Proof Envelope + ledger reconciliation receipt |

### Core Honesty Invariants

Every conforming Geometer implementation MUST uphold four invariants:

1. **Count, never grade** — Report exact counts of trials, faults, findings, and exclusions; never synthetic safety scores or percentages of "all possible behavior."
2. **Unknown is never pass** — Missing evidence, unexercised rules, or ambiguous outcomes resolve to `unknown` or `not_exercised`, never `passed`.
3. **Simulation != production** — Tests against doubles or scripted stand-in models are labeled `simulated` / `stand_in` and never claim production safety.
4. **Signature proves integrity, not completeness** — A valid signature proves who signed exact bytes and that those bytes did not change; it never proves every code path was tested or that a system is safe.

---

## Adopting Without Vendor Lock-In

This entire specification is licensed under **Apache-2.0**. Any engineering team, enterprise buyer, auditor, or competing vendor can adopt Geometer independently:

- **Start in 10 minutes (G1):** Copy an example from [`examples/`](examples/) into your repo as `geometer.yaml`, fill in your owner, limits, and exclusions, and validate it with `python3 tools/validate.py` or any JSON Schema Draft 2020-12 validator.
- **Run a human decision review:** Open [`review/geometer-review.html`](review/geometer-review.html) directly in any browser—100% offline, zero telemetry, printable to PDF—to align product, security, and engineering owners on a single page.
- **Require it in procurement:** Drop the one-paragraph RFP clause from [`levels/LEVELS.md`](levels/LEVELS.md#rfp--vendor-procurement-clause) into vendor contracts to require G1–G4 evidence in an open format any independent verifier can check.
- **Build compatible tools or verifiers:** Implement the canonical JSON encoding, `geo/2` wire records ([`protocol/core.toml`](protocol/core.toml)), and `geometer.envelope/1` verifier ([`proof/SPEC.md`](proof/SPEC.md)), and test against the shared cross-language vectors in [`protocol/fixtures/vectors.json`](protocol/fixtures/vectors.json).

---

## Repository Map

| Path | Description |
| :--- | :--- |
| [`charter/SPEC.md`](charter/SPEC.md) | Specification for `geometer.charter/1` (`geometer.yaml` / `geometer.json`) |
| [`charter/geometer-charter.v1.schema.json`](charter/geometer-charter.v1.schema.json) | JSON Schema (Draft 2020-12) for Charters |
| [`levels/LEVELS.md`](levels/LEVELS.md) | Normative specification of G1–G4 Assurance Levels, Honesty Invariants, and RFP clause |
| [`proof/SPEC.md`](proof/SPEC.md) | Specification for `geometer.envelope/1` Proof Envelopes, PQ hybrid suites, and TEE attestation |
| [`proof/envelope.v1.schema.json`](proof/envelope.v1.schema.json) | JSON Schema (Draft 2020-12) for Proof Envelopes |
| [`proof/fixtures/assessment/`](proof/fixtures/assessment/) | Synthetic assessment certificate fixtures and verification test vectors |
| [`protocol/core.toml`](protocol/core.toml) | Authoritative `geo/2` wire/artifact record definitions (single source for Rust/TS/Python codecs) |
| [`protocol/README.md`](protocol/README.md) | Canonical JSON encoding, compatibility rules, and codec generation contract |
| [`protocol/fixtures/`](protocol/fixtures/) | Shared cross-language codec test vectors (`vectors.json`, semantic, and assessment fixtures) |
| [`review/geometer-review.html`](review/geometer-review.html) | Standalone, offline, printable one-page decision review worksheet (with G1–G4 selector) |
| [`examples/`](examples/) | Four complete, annotated example Charters (Payments, SecOps, Commerce, Markets) |
| [`tools/validate.py`](tools/validate.py) | Python 3 standard-library-only validator for schemas, examples, protocol, and fixtures |
| [`PROVENANCE.md`](PROVENANCE.md) | Exact upstream source commits for extracted schemas and test vectors |
| [`LICENSE`](LICENSE) / [`NOTICE`](NOTICE) | Apache License 2.0 and copyright attribution |

---

## Quick Validation

Requires only Python 3 (standard library—no pip installs required):

```bash
python3 tools/validate.py
```

---

## License

Licensed under the [Apache License, Version 2.0](LICENSE). See [NOTICE](NOTICE) for attribution details.
