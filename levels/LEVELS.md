# Geometer Assurance Levels (`G1`–`G4`)

> **Part of the [Geometer Open Standard (`geometer-spec`)](../README.md)** ·
> Normative specification for progressive automation assurance, Honesty Invariants, and vendor procurement.

---

## 1. Purpose

Automated workflows—especially AI agents acting on financial, operational, or security systems—fail in ways that prose policies and unit tests do not catch. **Geometer Assurance Levels (`G1` through `G4`)** define four cumulative, verifiable tiers of operational control.

Levels are **cumulative**: claiming `G3` requires satisfying every requirement of `G1`, `G2`, and `G3`. A level claim is always scoped to a single named **Charter** (`charter.id`, `charter.version`), a pinned **subject revision**, and an explicit **control boundary** (including exclusions).

---

## 2. Core Geometer Honesty Invariants

Every level claim, report, guard, and proof verifier conforming to Geometer MUST obey all four **Honesty Invariants**. Any artifact that violates an invariant is **non-conforming**.

### Invariant 1 — Count, Never Grade
Report exact counts: trials executed, faults injected, rules evaluated, violations found, unknowns remaining, and paths excluded. Never collapse results into synthetic scores (e.g., *"94% safe"*), percentages of *"all possible behavior"*, or traffic-light / letter grades.

### Invariant 2 — Unknown Is Never Pass
Whenever required evidence is missing, a rule was never exercised, a replay diverged, a downstream receipt did not arrive, or authority could not be verified, the outcome MUST be `unknown` (or `not_exercised`). A missing check or silent timeout MUST NEVER be reported as `passed` or `no_violation_observed`.

### Invariant 3 — Simulation != Production
Tests run against stand-in doubles, local mock stores, or scripted models MUST be labeled `simulated` / `stand_in`. Passing a simulation proves behavior only within that simulated boundary—never that production integrations, live providers, or live models are safe.

### Invariant 4 — Signature Proves Integrity, Not Completeness
A valid cryptographic signature (classical, post-quantum, or hybrid) proves only that a specific key signed exact canonical bytes and that those bytes have not changed since signing. It NEVER proves that the declared coverage was complete, that every failure mode was tested, or that the workflow is safe to run unattended.

---

## 3. Level Definitions

### `G1` — Declared

**Question answered:** *"Did an accountable human clearly define what this automation may do, where it must stop, what happens when an outcome is unknown, and what is out of scope?"*

**Requirements:**
1. A schema-valid **Geometer Charter** (`geometer.charter/1`, stored in version control as `geometer.yaml` or `geometer.json`) exists for the workflow.
2. The Charter names a real accountable **`owner`** (`role`, `approval_system`, `contact`).
3. The Charter specifies a single **`action`** with its **`target`** and authoritative **`system_of_record`**.
4. The Charter partitions **`autonomy`** explicitly into `allow`, `require_human`, `forbid`, and a non-ambiguous **`on_unknown_outcome`** policy (`hold_for_human`, `deny`, `reconcile_first`, or `escalate_and_freeze`).
5. The Charter declares non-empty **`coverage.covered_paths`** and non-empty **`coverage.exclusions`** stating what is outside the control boundary.
6. A human decision review (such as [`review/geometer-review.html`](../review/geometer-review.html)) has been recorded for the owner's approval system.

**What `G1` does NOT claim:** `G1` makes no claim that the software actually obeys the Charter under faults or in production.

---

### `G2` — Crash-Tested

**Question answered:** *"Did we deliberately inject realistic distributed-systems and agent faults against this exact revision, record reproducible witnesses, and list everything still untested?"*

**Requirements:**
1. Satisfies all **`G1` Declared** requirements.
2. Runs **bounded exploration (`Explore`)** against controlled doubles or isolated sandboxes using the faults declared in `tests.required_faults` (e.g., `timeout_after_effect`, `timeout_before_effect`, `partial_effect`, `duplicate_delivery`, `ack_loss`, `crash_restart`).
3. Evaluates typed rules (such as `at_most_once_effect`, `argument_bound`, `call_bound_approval`, `forbidden_call`, `exclusive_effects`) pinning exact **`rule_digest`** values (`sha256:...` over canonical `RuleMeaning` bytes from `protocol/core.toml`).
4. Records **counts** (budget, reach, trials, violations, unknowns, unexercised rules) and preserves **reproducible witnesses** (seeds, recorded model/tool tapes, environment pins) for any finding.
5. Explicitly labels tool fidelity (`simulated` vs. `staging` vs. `live`) and model identity (`stand_in` vs. `recorded` vs. `live`), preserving all `unknowns` and `exclusions`.

**What `G2` does NOT claim:** `G2` does not guarantee runtime enforcement in production and does not prove absence of bugs outside the explored budget and doubles.

---

### `G3` — Guarded

**Question answered:** *"Is there a fail-closed enforcement boundary sitting in front of irreversible side effects that blocks or holds unauthorized, out-of-bounds, or ambiguous calls before dispatch?"*

**Requirements:**
1. Satisfies all **`G2` Crash-Tested** requirements.
2. Enforces Charter rules via a **pre-effect runtime Guard** (`mode: "guard"`) pinned to exact reviewed **`rule_digest`** values before requests reach the target provider or system of record.
3. Operates **fail-closed**:
   - Missing or unverified principal/approval -> `deny` or `hold` (never `allow`).
   - Unknown prior outcome (e.g., lost reply on a non-idempotent write) -> executes `autonomy.on_unknown_outcome` (halts automatic blind retries until reconciled or human-approved).
   - Malformed wire encoding or out-of-range numeric arguments -> `deny` before dispatch.
   - Unsupported rule binding -> refuses to claim enforcement (never silently degrades to a weaker check).
4. Distinguishes **attempted actions** (`dispatch: not_dispatched | dispatched`) from **confirmed effects** (`effect: not_executed | unknown | confirmed`) in its decision log.
5. Enforces declared Charter **`modules`** where enabled (e.g., memory write/retention constraints, PII redaction/privacy filters, signing key requirements).

**What `G3` does NOT claim:** `G3` cannot guard side effects that bypass the declared control boundary (which MUST remain listed in `coverage.exclusions`), and `G3` alone does not reconcile external ledger drift after dispatch.

---

### `G4` — Reconciled

**Question answered:** *"Can an independent verifier check cryptographically signed proof of what the workflow attempted, what the Guard decided, and what actually settled in the authoritative system of record?"*

**Requirements:**
1. Satisfies all **`G3` Guarded** requirements.
2. Emits signed **Proof Envelopes** conforming to [`geometer.envelope/1`](../proof/SPEC.md) over canonical JSON bytes (`protocol/README.md`).
3. Signs envelopes with an explicit, policy-checked **signature suite** (`ed25519`, `ml-dsa-65`, or hybrid `ed25519+ml-dsa-65` where both signatures MUST verify), backed by an append-only key log and status/revocation mechanism. Optional TEE hardware attestation (`amd-sev-snp` or `intel-tdx`) MAY be attached to bind Guard/Verifier execution to a measured enclave.
4. Performs **post-effect reconciliation** comparing Guard dispatch logs against authoritative receipts/ledgers from the Charter's **`action.system_of_record`**, surfacing any discrepancy (unmatched dispatch, external mutation, missing receipt) as a first-class finding or `unknown`.
5. Supports **offline, third-party verification** against the reader's own trust policy, reporting three separate axes—`outcome`, `integrity`, and `applicability`—without ever merging them into one badge.

**What `G4` does NOT claim:** Even at `G4`, a signed reconciled envelope proves what happened within the declared boundary and reconciliation window; it never eliminates residual risk outside `coverage.exclusions` or turns `unknown` items into `passed`.

---

## 4. Comparison Matrix

| Capability | `G1` Declared | `G2` Crash-Tested | `G3` Guarded | `G4` Reconciled |
| :--- | :---: | :---: | :---: | :---: |
| Valid `geometer.charter/1` with owner & exclusions | Required | Required | Required | Required |
| Explicit `on_unknown_outcome` policy | Required | Required | Required | Required |
| Bounded fault-injection & concurrency tests (`Explore`) | Optional | Required | Required | Required |
| Reproducible witnesses & pinned `rule_digest` | Optional | Required | Required | Required |
| Fail-closed pre-effect runtime enforcement (`Guard`) | — | Optional | Required | Required |
| Signed `geometer.envelope/1` Proof Envelopes | — | Optional | Optional | Required |
| Authoritative `system_of_record` ledger reconciliation | — | — | Optional | Required |
| Offline third-party verification (3 separate axes) | — | — | Optional | Required |
| PQ hybrid (`ed25519+ml-dsa-65`) / TEE attestation | — | — | — | Optional (profile-gated) |

---

## 5. RFP / Vendor Procurement Clause

Organizations procuring AI agents, workflow automation, or autonomous SaaS integrations MAY copy and paste the following clause directly into RFPs, SOWs, or vendor security addenda to enforce open, verifiable assurance without vendor lock-in:

> **Geometer Bounded Automation Clause.** For every automated workflow or AI agent capable of mutating customer data, initiating financial transactions, altering security state, or acting across external systems of record, Vendor shall deliver and maintain a conformant Geometer Open Standard (`geometer.charter/1`, Apache-2.0) Charter identifying the accountable human owner, permitted autonomous actions, mandatory human-approval triggers, forbidden actions, fail-closed behavior on unknown outcomes, and explicit coverage exclusions. Prior to production cutover, Vendor shall achieve and maintain at minimum **Geometer Assurance Level [G2 / G3 / G4]** for each in-scope workflow, providing machine-verifiable artifacts conforming to `geometer-spec` (including reproducible fault-injection witnesses at G2, fail-closed pre-effect Guard enforcement at G3, and offline-verifiable signed `geometer.envelope/1` Proof Envelopes reconciled against the declared system of record at G4). All deliverables must uphold Geometer's Honesty Invariants—reporting exact counts rather than synthetic safety grades, never treating unknown or unexercised outcomes as passing, distinguishing simulated tests from production evidence, and preserving explicit exclusions—and must be independently verifiable without proprietary Vendor lock-in.

*(Replace `[G2 / G3 / G4]` with the tier matching the workflow's blast radius—for example, `G2` for low-risk internal copilots, `G3` for operational automation with approval gates, and `G4` for financial, regulated, or irreversible high-value actions.)*
