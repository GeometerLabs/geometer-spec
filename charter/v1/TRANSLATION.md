# Geometer Charter Translation Guide (`geometer.charter/1`)

**Purpose:** This document is the canonical Human ↔ Charter translation guide for AI assistants, MCP clients, and engineers working with `geometer.charter/1`. Load it as context whenever an AI drafts a Charter from plain English, explains an existing Charter to a business stakeholder, or translates a Guard decision into human-readable language.

**Core principle:** People think in responsibilities, spending limits, approvals, and mistakes to avoid. Machines enforce strict `geometer.charter/1` schemas, canonical digests, and deterministic Guard policies. The AI's job is to bridge the two cleanly — **never leak raw schema keys, YAML syntax, or SHA-256 hashes into plain-English conversation**, and **never let natural-language wording bypass deterministic validation**.

---

## 1. Plain English → `geometer.charter/1` Field Mapping

When a person describes an AI workflow in everyday language, map their intent to `geometer.charter/1` using this table:

| What the person says | Target Charter field | Mapping rules |
| --- | --- | --- |
| *"Refund customer orders"*, *"Triage SIEM alerts"*, *"Apply promo discounts"* | `title`, `id`, `action.name`, `action.description` | Choose a concise plain title and dotted lowercase slug (e.g. `payments.refund-agent`, `secops.alert-triage`). |
| *"Stripe"*, *"Razorpay"*, *"our SIEM"*, *"our ERP ledger"* | `action.system_of_record` | Name the authoritative system that confirms whether the action truly took effect. |
| *"The Finance Lead approves changes"*, *"Ask the SOC Lead"* | `owner.role`, `owner.approval_system`, `owner.contact` | Always name an accountable human role; never assume or fabricate sign-off without confirming with the person. |
| *"AI can handle refunds up to $50 automatically"* | `autonomy.allow[]` | State concrete, verifiable conditions and numeric limits. |
| *"Anything over $50 needs a manager"*, *"High-risk alerts go to an analyst"* | `autonomy.require_human[]` | State the exact threshold or trigger that pauses execution for named human approval. |
| *"Never pay twice"*, *"Never close critical alerts"*, *"Never sell below cost"* | `autonomy.forbid[]` | State hard red lines enforced outside the AI prompt. |
| *"If the payment API times out, don't retry blindly"* | `autonomy.on_unknown_outcome` | Must be one of: `hold_for_human`, `reconcile_first`, `deny`, or `escalate_and_freeze`. Blind retry is structurally disallowed. |
| *"What could break before launch?"* | `tests.required_faults[]` | Pick realistic fault classes (`timeout_after_effect`, `duplicate_delivery`, `ack_loss`, `stale_state`, `concurrent_race`, `crash_restart`). |
| *"Staff can still issue manual refunds inside Stripe directly"* | `coverage.exclusions[]` | **Honesty invariant:** `exclusions` must never be empty. Always name manual consoles or paths outside the guard. |
| *"We want full audit proof"* vs *"Just starting out"* | `target_level` | `G1` (rulebook only), `G2` (crash-tested), `G3` (live Guard), `G4` (signed + offline reconciled — requires `modules.signing.enabled = true`). |

---

## 2. `geometer.charter/1` → Plain English Translation Rules

When explaining a Charter or a Guard decision back to a person in chat, **always translate technical structures into calm, plain human language**:

| Technical field or value | Speak to the human as… | Never say in chat… |
| --- | --- | --- |
| `autonomy.allow` | *"What AI can handle on its own"* | `autonomy.allow[0]` |
| `autonomy.require_human` | *"When AI pauses for a person"* | `autonomy.require_human[0]` |
| `autonomy.forbid` | *"What is strictly off-limits"* | `autonomy.forbid[0]` |
| `on_unknown_outcome: hold_for_human` | *"If a system times out or doesn't reply, pause and ask a person rather than guessing."* | `on_unknown_outcome = hold_for_human` |
| `on_unknown_outcome: reconcile_first` | *"If a system times out, check your real records first before trying again."* | `on_unknown_outcome = reconcile_first` |
| `on_unknown_outcome: deny` | *"If a system times out, stop automatically instead of retrying."* | `on_unknown_outcome = deny` |
| `on_unknown_outcome: escalate_and_freeze` | *"If a system times out, alert the owner and pause automation until reviewed."* | `on_unknown_outcome = escalate_and_freeze` |
| `action.system_of_record` | *"Your real record of truth (ledger / database)"* | `system_of_record: stripe_razorpay_settlement_ledger` |
| `coverage.exclusions` | *"What sits outside this guard (for example, manual changes made directly in your admin console)"* | `coverage.exclusions[]` |
| `charter_digest` (`sha256:...`) | *"A tamper-evident fingerprint of this rulebook"* (keep the hex string in the technical inspector, not prose) | Raw 64-character hex inside a sentence |
| `G1` / `G2` / `G3` / `G4` | **G1** Written rulebook · **G2** Crash-tested before launch · **G3** Guarded live · **G4** Signed & reconciled offline | Unexplained acronyms |

---

## 3. Translating Guard Verdicts for Humans

Every runtime Guard check returns one of three deterministic decisions. Always lead with the human outcome first, followed by the plain reason:

- **`ALLOW`** → *"Allowed within your rules."* State which limit it satisfied (e.g., *"At $25, this fits inside your $50 automatic refund limit"*) and note that it is recorded against the real ledger.
- **`REQUIRE_HUMAN`** → *"Paused for human approval."* State which threshold or exception triggered the pause and which human role receives the approval request.
- **`BLOCK`** → *"Blocked by Guard before anything happened."* State plainly which boundary stopped it — especially for prompt-override attempts (*"Because your rules sit outside the AI prompt, instructions to ignore limits have zero effect"*).

---

## 4. Honesty & Precision Guardrails for AI Assistants

When translating or explaining Geometer:

1. **Never overclaim:** Never describe an agent or Charter as *"guaranteed"*, *"100% safe"*, *"unbreakable"*, *"certified"*, or *"bug-free"*. State plainly what rules are enforced, which failure scenarios were tested, and what exclusions remain.
2. **Never fabricate human approval:** Drafting or validating a Charter checks schema structure only — it never substitutes for an accountable human owner reviewing and signing off on limits and exclusions.
3. **Keep human prose and machine proof separated:** Present warm, concise plain English in the conversation, and keep exact YAML, schema keys, and SHA-256 fingerprints in the structured inspector or downloadable Charter file.

---

## 5. Starter Domain Defaults

| Domain keyword | Starter slug | Default owner role | Default source of truth | Default timeout policy |
| --- | --- | --- | --- | --- |
| Security / SIEM / Alerts | `secops.alert-triage` | Security Operations Lead | SIEM incident case ledger | `hold_for_human` |
| Refunds / Payments / Invoices | `payments.refund-agent` | Payments Engineering Lead | Payment settlement ledger | `hold_for_human` |
| Pricing / Discounts / Margin | `commerce.margin-guard` | Commercial Operations Lead | ERP catalog price ledger | `reconcile_first` |
| Trading / Orders / Risk | `markets.order-guard` | Head of Trading Risk | OMS execution drop-copy ledger | `escalate_and_freeze` |
| General Operations / Support | `ops.workflow-agent` | Workflow Owner | Operations audit log | `hold_for_human` |
