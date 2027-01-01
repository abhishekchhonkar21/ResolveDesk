# 005 · Freeze the synthetic demo scope

Accepted for P0 planning · 31 December 2026 · [P0.3](../PLAN.md#p0--validate-the-problem-and-define-truth)

**Decision.** The first demo investigates one disputed goods invoice per case. Use the approved [synthetic release boundary](001-release-boundary.md), three guided scenarios, exact-source citations, an internal timeline and separately reviewed exports. Use [deterministic comparisons](002-financial-facts.md) and [durable decision records](004-recovery.md) as the design baseline. Keep those ADRs proposed pending the labelled comparison and restart tests. Use [Qdrant](003-retrieval.md) for the scoped hybrid retrieval path. The deterministic report remains usable when model or retrieval services are unavailable.

The public API accepts only server catalogue IDs, controlled corrections, prepared edits and listed rejection reasons. Arbitrary files, text, URLs and extra fields are rejected before storage or inference. An isolated demo session expires after 24 hours. Use the [data boundary](../security.md#data-boundary) for expiry and pilot separation.

When an operator selects the catalogued starting bundle for INV-2026-104, the server records its four synthetic source versions in the operator’s session. Submit the same allowed fixture ID with an unexpected free-text field and verify that the request is rejected with no stored source, manifest change, investigation job or provider call.

| Output and viewer | First-release acceptance example |
|---|---|
| Supplier case summary for the authorised operator | Include the timeline, comparison, provenance and uncertainties. An internal marker is visible here and absent from both buyer outputs. |
| Buyer evidence summary for a buyer selected by the supplier | Include necessary identifiers, supported facts, redacted references and the open question. Exclude raw sources and private links. |
| Buyer email for a buyer selected by the supplier | Include the approved subject, body and minimum supported identifiers. Keep the demo recipient blank. The operator controls delivery. |

Before approval the relevant in-scope operator can preview all three. Approving one exact packet permits export of that packet alone. Adding GRN-77 expires prior approvals and export permissions. The internal timeline lets the operator open the exact receipt passage that changed the action. Use the [export allowlists](../design.md#three-separate-exports) and the [owner-reviewed example](../design.md#worked-example--inv-2026-104) as the detailed contract.

### Initial resource limits

These are test settings. [P1.4's CPU-only baseline](006-synthetic-staging-budget.md) retains this envelope. P3.4 verifies provider admission, retry, cost and fallback before enabling live traffic.

| Resource | Initial limit and observable result |
|---|---|
| Source processing | Apply the documented [parser test ceilings](../security.md#threats-and-required-evidence) to synthetic fixtures. Oversize or over-budget fixture variants produce incomplete coverage and preserve readable evidence. |
| Model admission | Zero live calls by default and zero authorised paid inference. An explicitly enabled synthetic test route can admit up to two attempts per case revision, six per demo session lifetime and 24 per deployment per UTC day. Reserve attempts before dispatch. Count timeouts and retries across concurrent jobs and worker restart. |
| Model work | One provider request in flight per test deployment. At most 4,000 input tokens including instructions and evidence, and 600 output tokens per attempt. A 20-second wall-clock deadline covers the call and any single transient retry. |
| Degradation | On absent policy, exhausted quota or unavailable evidence, keep the deterministic findings, show coverage and label the fallback or replay mode. Replay after restart and identical cached runs consume no new provider attempt. |

### Development templates and holdout

Start with INV-2026-104 and its two updates, INV-205 with offsetting line prices, and INV-306 with an unexplained rejection. Keep variants of each case together in the development split. Use the [reviewed label sheet](../evaluation.md#development-examples-for-independent-review) as the fixture brief. Preserve the 20 development, 8 validation and 12 locked test family split and hold out at least one layout family. This selection used development labels only.

**Alternatives and consequences.** Arbitrary public intake could expose more formats sooner. It also exposes an untrusted upload surface before the separate pilot controls exist. A deterministic-only demo is cheaper to operate and remains the fallback and evaluation baseline. The selected scope can test whether cited hybrid investigation improves the operator’s next action while keeping synthetic input, user review and bounded inference. Revisit test limits using P1.4 measurements and revisit real intake using [P7.1](../PLAN.md#p7--validate-a-private-supplier-pilot) fieldwork.
