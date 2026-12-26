# Geometer Proof Envelope Specification (`geometer.envelope/1`)

> **Part of the [Geometer Open Standard (`geometer-spec`)](../README.md)** ·
> Machine-readable schema: [`envelope.v1.schema.json`](envelope.v1.schema.json) ·
> Protocol record definitions: [`../protocol/core.toml`](../protocol/core.toml) ·
> Assessment fixtures: [`fixtures/assessment/`](fixtures/assessment/)

---

## 1. Purpose

A **Geometer Proof Envelope** (`geometer.envelope/1`) is a portable, self-describing, offline-verifiable JSON record that binds together:

1. **What was governed** — exact `charter.id`, `charter.version`, and canonical `charter.digest`.
2. **What was assessed or guarded** — pinned `subject.revision_digest`, `subject.fidelity` (`simulated`, `staging`, or `production`), and explicit `subject.boundary` (`covered` and `outside`).
3. **What actually happened** — exact `counts` (never grades), per-rule `findings` pinned to `rule_digest`, content-addressed `evidence`, explicit `exclusions`, explicit `unknowns`, and (for `G4`) `reconciliation` against the declared `system_of_record`.
4. **Three separate standing axes** — `outcome`, `integrity`, and `applicability`, which MUST NEVER be collapsed into a single pass/fail badge.
5. **Cryptographic integrity** — detached signatures under classical (`ed25519`), post-quantum (`ml-dsa-65`), or hybrid (`ed25519+ml-dsa-65`) suites, plus optional hardware **TEE attestation** (`amd-sev-snp` or `intel-tdx`).

Proof Envelopes build directly on the canonical encoding and `SystemAssessment` / `SuiteSignature` contracts defined in [`../protocol/core.toml`](../protocol/core.toml) and [`../protocol/README.md`](../protocol/README.md).

---

## 2. Canonical Byte Form and Content ID

Every Proof Envelope has **one unique canonical byte form**:

- Keys of every JSON object are sorted strictly by UTF-8 byte order.
- No whitespace between tokens.
- Minimal string escaping (`\"`, `\\`, `\b`, `\f`, `\n`, `\r`, `\t`, and `\u00XX` for control chars `< U+0020`; raw UTF-8 otherwise).
- 64-bit unsigned integers (`issued_ms`, `from_ms`, `to_ms`, `reconciled_ms`, `size`) are encoded as **decimal strings** (`"1792195200000"`), never JSON numbers, preventing precision loss across JavaScript/JSON implementations.
- Optional absent fields are **omitted**, never encoded as `null`.

### Content-Derived `id`

To compute `id`:
1. Take the envelope object with `id` omitted and `signatures` set to `[]`.
2. Serialize to canonical JSON bytes `C`.
3. Compute:
   ```
   id = "envelope:" + hex_lower(sha256("geometer.envelope/1\n" || C))
   ```

A verifier MUST recompute `id` and reject any envelope whose declared `id` does not match.

---

## 3. Domain Profiles (`profile`)

`geometer.envelope/1` defines seven profiles so vertical industries share one core verifier while carrying domain-specific metadata inside `extensions`:

| Profile | Intended Domain | Typical `extensions` Contents |
| :--- | :--- | :--- |
| `core` | General workflows, payments, SecOps, IT automation | Standard `geo/2` `SystemAssessment` references |
| `commerce` | Pricing, discounting, catalog, margin & checkout guards | Floor-margin constraints, SKU/currency bounds, catalog snapshot digests |
| `markets` | Order routing, trading limits, pre-trade risk & position guards | Notional/lot limits, venue identifiers, kill-switch & sequence numbers |
| `memory` | Stateful agent memory writes, retention & provenance proofs | Memory namespace digests, retention TTLs, authority-isolation receipts |
| `privacy` | PII redaction, DLP, consent & secret-scrubbing proofs | Redaction rule digests, data-class counts, withheld-payload receipts |
| `quantum` | High-assurance post-quantum archival & long-horizon proofs | Mandatory `ed25519+ml-dsa-65` (or `ml-dsa-65`) + renewal chain references |
| `custom` | Organization- or industry-specific extensions | Namespaced custom metadata (covered by `id` and signatures) |

---

## 4. Signature Suites and Post-Quantum Hybrid Verification

Every envelope declares `signature_suite`:

| `signature_suite` | Required Entries in `signatures[]` | Verification Rule |
| :--- | :--- | :--- |
| `ed25519` | `suite: "geo-ed25519/1"`, `algorithm: "ed25519"` | At least one valid Ed25519 signature from a policy-trusted key. |
| `ml-dsa-65` | `suite: "geo-ml-dsa-65/1"`, `algorithm: "ml-dsa-65"` | At least one valid FIPS 204 ML-DSA-65 signature from a policy-trusted key. |
| `ed25519+ml-dsa-65` | **BOTH** `geo-ed25519/1` (`ed25519`) **AND** `geo-ml-dsa-65/1` (`ml-dsa-65`) | **Both** signatures MUST verify against policy-trusted keys. **A verifier MUST NEVER accept only one signature when a hybrid suite is declared.** |

### Domain-Separated Signature Input

Each entry in `signatures[]` signs:
```
"geo-envelope-signature/1\n" || canonical_json({
  "algorithm": "<ed25519|ml-dsa-65>",
  "envelope": "<envelope:sha256>",
  "key": "<key:sha256>",
  "profile": "<profile>",
  "suite": "<geo-ed25519/1|geo-ml-dsa-65/1>"
})
```

Binding `envelope`, `profile`, `suite`, `algorithm`, and `key` inside the signed payload prevents signature transplantation across envelopes, profiles, suites, or keys.

### Trust Policy Rule

Listing keys in `issuer.keys` NEVER confers trust. An offline verifier MUST accept signatures ONLY against keys configured in the **reader's own trust policy** (and checked against a reader-obtained key log for rotation and revocation, as specified in `AssessmentTrustPolicy` in [`../protocol/core.toml`](../protocol/core.toml)).

---

## 5. Optional TEE Attestation (`attestation`)

High-assurance deployments (especially `G3` Guards and `G4` Reconcilers running in confidential VMs) MAY attach hardware attestation metadata in `attestation`:

- **Supported `tee_type` values:**
  - `amd-sev-snp` — AMD SEV-SNP attestation report (`MEASUREMENT`, VCEK/ASK/ARK chain).
  - `intel-tdx` — Intel TDX quote (`MRTD` / `RTMR`, Intel PCK chain).
- **Binding to the envelope:** Implementations SHOULD bind the envelope's `id` (or `sha256(id || nonce)`) inside the hardware report's `report_data` field so a quote cannot be replayed across different envelopes.
- **Honesty rule for TEE attestation:** A verified TEE quote proves only that a measured binary produced or signed the envelope inside a hardware enclave. It does **not** prove the binary is bug-free, that all paths were covered, or that excluded external channels were observed.

---

## 5.1. Optional Three-Stage Decision Summary (`decision_stages`, ADR-0072)

An envelope MAY include an optional `decision_stages` object that cleanly separates the three stages of an enforced action so offline verifiers and auditors never conflate an allowed request with a confirmed real-world effect:

1. **`observed_inputs`** *(required when `decision_stages` is present)*:
   - `digest`: canonical `sha256:...` digest of the observed call inputs and referenced authoritative reads.
   - `freshness_verified` *(boolean)* and optional `max_age_ms` *(decimal uint64 string)* and `source_snapshot_digests` *(`sha256:...[]`)*.
2. **`authorized_decision`** *(required when `decision_stages` is present)*:
   - `outcome`: `allow` | `deny` | `hold` | `simplex_fallback` | `unknown`.
   - `charter_digest`: canonical `sha256:...` digest of the Charter or policy bundle under which the decision was made.
   - Optional `lease_id`, `fallback_target` (required semantically when `outcome == "simplex_fallback"`), and `hardware_approval_verified` *(boolean)*.
3. **`confirmed_effect`** *(optional)*:
   - `status`: `confirmed` | `unconfirmed` | `discrepancy` | `not_dispatched`.
   - Optional `system_of_record`, `receipt_digest` (`sha256:...`), and `confirmed_ms` *(decimal uint64 string)*.

### Consistency Rules for `decision_stages`

When `decision_stages` is present, an offline verifier MUST enforce:
- `confirmed_effect.status == "confirmed"` MUST be rejected if `authorized_decision.outcome != "allow"` (an out-of-band side effect on a non-allowed call MUST be reported as `"discrepancy"`).
- `confirmed_effect.status == "confirmed"` MUST carry a `receipt_digest` from the independent `system_of_record`.
- `authorized_decision.outcome == "simplex_fallback"` MUST specify a non-empty `fallback_target`.
- If `authorized_decision.outcome == "allow"` and `observed_inputs.freshness_verified == false`, the verifier flags an honesty/freshness inconsistency.

---

## 6. Offline Verification Algorithm (Normative Summary)

An independent verifier checking a `geometer.envelope/1` document MUST evaluate and report each check separately:

1. **Canonical & Schema Check:** Strict JSON parse (no duplicate keys, no unknown fields) matching `envelope.v1.schema.json`.
2. **Content ID Check:** Recompute `id` with `signatures: []` and confirm exact equality.
3. **Honesty Check:** Verify `exclusions` is non-empty, `counts.excluded_paths >= 1`, and `standing.outcome` is conservative (`violation_found` if any finding is a violation; `unknown_or_incomplete` if any required rule is unknown/unexercised or any required evidence item has `payload_state == "deleted"`).
4. **G4 Reconciliation Check:** If `assurance_level == "G4"`, require `reconciliation` to be present and `signatures` to be non-empty.
5. **Signature Suite Check:** Verify every suite mandated by `signature_suite` (both classical and PQ for `ed25519+ml-dsa-65`) against the reader's trust policy. Any unknown suite MUST yield `integrity: "unverifiable_suite"` (never valid).
6. **TEE Attestation Check (if present):** Verify hardware quote signature chain, measurement against expected policy measurement, and `report_data` binding.
7. **Three-Stage Decision Check (if `decision_stages` is present):** Verify consistency across `observed_inputs`, `authorized_decision`, and `confirmed_effect` (no `"confirmed"` status without `"allow"` and a `receipt_digest`).
8. **Status & Applicability Check:** Evaluate expiry, supersession, invalidation, or withdrawal using a trusted, sufficiently fresh status snapshot. Without fresh status, report `applicability: "stale_or_unverified_status"`.

---

## 7. Relationship to `proof/fixtures/assessment/`

The directory [`fixtures/assessment/`](fixtures/assessment/) contains canonical `geo/2` `SystemAssessment` fixtures and verification vectors (including `example-refund-agent.json`, `valid-incomplete.json`, `valid-redacted-derivative.json`, `valid-unsigned.json`, and `vectors.json`). A `geometer.envelope/1` envelope can cite any `SystemAssessment` as a content-addressed item in `evidence[]`, unifying operational Guard/Reconciler envelopes with full `geo/2` assessment certificates.
