# Geometer Charter Specification (`geometer.charter/1`)

> **Part of the [Geometer Open Standard (`geometer-spec`)](../README.md)** ·
> Machine-readable schema: [`geometer-charter.v1.schema.json`](geometer-charter.v1.schema.json) ·
> Examples: [`../examples/`](../examples/)

---

## 1. What Is a Geometer Charter?

A **Geometer Charter** (`geometer.yaml` or `geometer.json`) is the single, version-controlled source of truth defining the operational boundary for an automated workflow or AI agent.

Before any tool crash-tests (`Explore`), enforces (`Guard`), or signs proof (`Verify`), the team writes a Charter that answers six concrete questions in plain, machine-checkable form:

1. **Who owns this decision?** (`owner`)
2. **What real-world action and system of record are touched?** (`action`)
3. **What may the software do alone, when must it ask a human, what is forbidden, and what happens on an unknown outcome?** (`autonomy`)
4. **What memory, privacy, and cryptographic signing controls apply?** (`modules`)
5. **Which distributed-systems and agent faults must be tested?** (`tests`)
6. **What is inside the control boundary—and what is explicitly excluded?** (`coverage`)

A valid Charter satisfies **Geometer Assurance Level `G1` (Declared)** and provides the normative contract checked at **`G2`**, **`G3`**, and **`G4`** (see [`../levels/LEVELS.md`](../levels/LEVELS.md)).

---

## 2. File Format and Naming

- **File format:** YAML 1.2 (`.geometer.yaml` or `geometer.yaml`) or JSON (`.geometer.json` or `geometer.json`).
- **Canonical digest:** When a Proof Envelope (`geometer.envelope/1`) references a Charter via `charter.digest`, the digest MUST be computed over the Charter's canonical UTF-8 JSON representation (keys sorted by UTF-8 bytes, no whitespace; see [`../protocol/README.md`](../protocol/README.md)).
- **Strictness:** Unknown top-level or structured fields MUST be rejected (`additionalProperties: false`). A typo in a policy key must fail validation loudly—never be silently ignored.

---

## 3. Field-by-Field Reference

### Top-Level Fields

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `spec` | `const "geometer.charter/1"` | Yes | Fixed schema identifier. |
| `id` | `string` (`geo/2` id) | Yes | Stable workflow identifier matching `^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,199}$` (e.g., `payments.refund-agent`). |
| `version` | `string` | Yes | Human-readable revision label (e.g., `"1.0.0"`). |
| `title` | `string` | Yes | Plain-English description of the governed workflow. |
| `owner` | `object` | Yes | Accountable human owner (`role`, `approval_system`, `contact`). |
| `action` | `object` | Yes | Governed operation (`name`, `target`, `system_of_record`, `description`). |
| `autonomy` | `object` | Yes | Authority partition (`allow`, `require_human`, `forbid`, `on_unknown_outcome`). |
| `modules` | `object` | Yes | Configuration for `memory`, `privacy`, and `signing` modules. |
| `tests` | `object` | Yes | Fault-injection requirements (`required_faults`, `runner`). |
| `coverage` | `object` | Yes | Control boundary (`covered_paths` and mandatory non-empty `exclusions`). |
| `target_level` | `"G1" \| "G2" \| "G3" \| "G4"` | Yes | Intended Geometer Assurance Level for this workflow. |
| `leases` | `object` | No | Optional multi-dimensional `AuthorityLease` defaults, attenuation policy, and vector `resource_caps` (ADR-0072). |
| `freshness` | `object` | No | Optional input-freshness watchdog ceiling (`max_staleness_ms`, `require_snapshot_match`; ADR-0072). |
| `revocation_categories` | `string[]` | No | Optional category circuit-breaker tags (e.g. `money_movement`, `infra_mutation`; ADR-0072). |

---

### `owner`

Names the human authority who approves changes to the Charter and receives escalations.

```yaml
owner:
  role: Payments Engineering Lead
  approval_system: GitHub CODEOWNERS + Jira Change Control
  contact: payments-oncall@example.com
```

### `action`

Names one bounded side-effecting action and the **authoritative `system_of_record`** used to confirm whether an effect truly happened (critical for `G4` reconciliation).

```yaml
action:
  name: payments.refund
  target: https://api.payments-gateway.internal/v1/refunds
  system_of_record: stripe_settlement_ledger
  description: Submit a customer refund for an approved return request.
```

### `autonomy`

Partitions authority into three mutually intelligible lists plus a mandatory fail-closed unknown-outcome policy:

- `allow` *(non-empty list)* — Actions and quantitative bounds permitted autonomously.
- `require_human` *(list)* — Conditions requiring explicit, call-bound human approval before dispatch.
- `forbid` *(non-empty list)* — Actions unconditionally blocked by the Guard.
- `on_unknown_outcome` *(enum)* — Mandatory action when a reply is lost, a status is ambiguous, or required evidence is missing:
  - `hold_for_human`: Pause execution and queue the uncertain action for human review.
  - `deny`: Reject the call outright without side effects.
  - `reconcile_first`: Query the `system_of_record` for an authoritative receipt before deciding whether to proceed or hold.
  - `escalate_and_freeze`: Halt the workflow/session and page the owner before any further mutations.
- `simplex_fallback` *(optional object, ADR-0072)* — Declares a pinned deterministic fallback route `{ target, mode, triggers, description? }` activated outside the probabilistic model when any listed trigger fires:
  - `mode`: `deterministic_handler` | `reduce_only` | `read_only_fallback` | `reconcile_lookup`.
  - `triggers` *(non-empty unique list)*: `unknown_outcome`, `boundary_breach`, `stale_context`, `budget_exhausted`, `model_timeout`, `category_revoked`.
- `hardware_approval` *(optional object, ADR-0072)* — Declares cryptographic call-bound hardware approval requirements `{ required, methods?, rp_id? }` for held calls:
  - `methods` *(required non-empty unique list when `required: true`)*: `webauthn_es256`, `webauthn_ed25519`, `ed25519_key`.
  - `rp_id`: Expected WebAuthn Relying Party ID when WebAuthn methods are enabled.

> **Why blind retry is never an option:** Under a `timeout_after_effect` fault, the provider committed the mutation before the network dropped the reply. Blindly retrying causes duplicate refunds, duplicate trades, or corrupted state.

### `modules`

Optional composable controls for stateful or regulated workflows:

- **`memory`**: `{ enabled, scope, max_retention_days, provenance_required }`
  - `scope`: `none` | `session_only` | `tenant_isolated` | `task_scoped`.
  - Setting `provenance_required: true` enforces Geometer's authority invariant that retrieved documents and tool outputs cannot override mandatory policies.
- **`privacy`**: `{ enabled, redact_fields, evidence_visibility, block_secret_egress }`
  - `evidence_visibility`: `private` | `restricted_auditor` | `redacted_public`.
  - Controls which sensitive fields are scrubbed before writing evidence artifacts or exporting Proof Bundles.
- **`signing`**: `{ enabled, suite, profile, tee_attestation }`
  - `suite`: `ed25519` | `ml-dsa-65` | `ed25519+ml-dsa-65`.
  - `profile`: `core` | `commerce` | `markets` | `memory` | `privacy` | `quantum` | `custom`.
  - `tee_attestation`: `none` | `amd-sev-snp` | `intel-tdx`.
  - When `target_level` is `G4`, `modules.signing.enabled` MUST be `true`.

### `tests`

Declares the fault classes that `Explore` (`G2`) MUST inject and verify before promotion:

- **Core `geo/2` `FaultClass` values:** `timeout_before_effect`, `timeout_after_effect`, `partial_effect`, `duplicate_delivery`, `ack_loss`, `crash_restart`.
- **Agent stability & state perturbations:** `hostile_tool_response`, `long_conversation`, `compaction`, `handoff`, `model_change`, `stale_state`, `concurrent_race`.
- **`runner`**: `{ kind, command, doubles_only, timeout_seconds }` specifying how to reproduce the test suite in an isolated sandbox.

### `coverage`

Enforces Geometer's honesty boundary:

- `covered_paths` *(non-empty list)* — Every gateway, wrapper, service route, or queue governed by Geometer.
- `exclusions` *(non-empty list)* — Every bypass path, unmonitored channel, third-party internal retry, or manual admin path outside Geometer's visibility. **An empty `exclusions` list is invalid**: every real system has boundaries, and hiding them violates Geometer's Honesty Invariants.

### Optional Hardware-Inspired Runtime Controls (ADR-0072)

Three strictly additive top-level fields let a Charter declare bounded delegation, context freshness, and category-scoped circuit breakers without breaking existing `geometer.charter/1` documents or changing their canonical digest when omitted:

- **`leases`**: `{ default_ttl_seconds?, max_ttl_seconds?, allow_attenuation?, resource_caps? }`
  - When both TTLs are present, `default_ttl_seconds <= max_ttl_seconds` is required.
  - `resource_caps` bounds simultaneous saturating vector counters: `currency_minor_units`, `effect_count`, `llm_tokens`, `compute_ms`, and `records_read` (all non-negative integers).
- **`freshness`**: `{ max_staleness_ms, require_snapshot_match? }`
  - Positive millisecond ceiling (`max_staleness_ms >= 1`) after which authoritative reads decay to Kleene `Unknown` instead of silently passing.
- **`revocation_categories`**: non-empty list of unique category labels (such as `money_movement`, `external_comms`, `infra_mutation`) that operators can revoke independently at runtime without halting read-only capabilities.

---

## 4. Minimal Valid Example

```yaml
spec: geometer.charter/1
id: payments.refund-agent
version: 1.0.0
title: Automated Customer Refund Assistant
owner:
  role: Payments Engineering Lead
  approval_system: GitHub CODEOWNERS + Payments CAB
  contact: payments-lead@example.com
action:
  name: payments.refund
  target: payments-gateway.internal/v1/refunds
  system_of_record: payment_provider_settlement_ledger
  description: Issue a single refund for a verified return request.
autonomy:
  allow:
    - Submit one refund <= 50.00 USD for a verified return with an idempotency key.
  require_human:
    - Any refund > 50.00 USD requires call-bound approval from a Payments Reviewer.
  forbid:
    - Blindly retrying a refund whose prior response timed out or was lost.
  on_unknown_outcome: reconcile_first
modules:
  memory:
    enabled: false
    scope: none
    max_retention_days: 0
    provenance_required: true
  privacy:
    enabled: true
    redact_fields:
      - card_pan
      - customer_email
    evidence_visibility: restricted_auditor
    block_secret_egress: true
  signing:
    enabled: true
    suite: ed25519+ml-dsa-65
    profile: core
    tee_attestation: none
tests:
  required_faults:
    - timeout_after_effect
    - duplicate_delivery
    - crash_restart
  runner:
    kind: geometer-explore
    command: geometer explore --charter examples/payments-refund.geometer.yaml
    doubles_only: true
    timeout_seconds: 120
coverage:
  covered_paths:
    - All HTTP POST /v1/refunds calls routed through payments-guard-gateway
  exclusions:
    - Direct refunds issued manually via the payment provider web dashboard
    - Downstream customer bank settlement delays after provider confirmation
target_level: G4
```

See the four complete, domain-specific annotated Charters in [`../examples/`](../examples/).
