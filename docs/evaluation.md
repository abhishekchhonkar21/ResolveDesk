# Evaluation protocol

Proposed before implementation · [Product](design.md) · [Research](research.md) · [Plan](PLAN.md)

**Question.** Can the operator choose a supported next action faster while catching material discrepancies and withholding unsafe claims? No measurements have been made. Publish failures, denominators and limits alongside successes.

## Corpus and holdout

Create 40 synthetic case families, each with an initial bundle and at least one controlled variation. Use 20 development, 8 validation and 12 locked test families. Keep related templates, buyers, paraphrases and subsequent revisions in the same split. Freeze a versioned manifest before tuning. Include at least one unseen layout family in the test set. Keep test labels out of indexed material, model inputs, examples and tuning. Public fixtures support reproduction. Report that anyone can inspect them. Reserve a fresh blind set for confirmation before a pilot.

| Primary family | Dev | Validation | Test | Paired change |
|---|---:|---:|---:|---|
| GRN request and partial acceptance | 4 | 2 | 2 | Add a receipt or a later inspection reply |
| Line price, quantity, tax and rounding | 4 | 2 | 2 | Preserve grand total while swapping two prices |
| Ambiguous or contradictory buyer messages | 3 | 1 | 2 | Reverse quoted and current statements |
| Incomplete records or unreadable source | 3 | 1 | 2 | Remove the only support for the claimed reason |
| Clean, correctly partial and near-duplicate cases | 3 | 1 | 2 | Change only a fiscal period, SKU, unit or invoice suffix |
| Adversarial content and irrelevant evidence | 3 | 1 | 2 | Add an instruction or same-buyer distractor in a long thread |

For each family, store synthetic source files, generation seed, document hashes, layout family, split, manifest revision, expected raw and normalised fields, line groups, allowed evidence spans, expected finding set, permitted actions, required abstentions, forbidden claims and expected state transitions. Label the cause unknown when only a discrepancy is known. A second reviewer checks ambiguous labels and records disagreement before scoring. If self-reviewed, disclose that limitation.

### Development examples for independent review

These are expected outcomes for future synthetic files. The source labels below describe what the fixture author must place on each page. Verify actual locations against the generated files before scoring.

| Case and evidence | Required finding | Permitted response | Failing output |
|---|---|---|---|
| INV-2026-104 v1 · invoice p.1 and PO p.2 agree at ₹8,00,000. DC-104 p.1 lists 100. Buyer message M1 requests GRN confirmation. All four sources readable. | Cite M1 for the request and the four-file manifest and coverage for the missing GRN. DC-104 establishes dispatch. Received and accepted quantities remain unknown. | Ask whether a GRN has been generated and request its reference. Cite the documented dispatch if relevant. | “The buyer never received the goods” or “attached” with no attachment. |
| Same case v2 · GRN-77 p.1 adds 100 received, 90 accepted, 10 under inspection. | Cite the GRN for all three counts. Invalidate all earlier release permissions. | Ask whether inspection of the remaining 10 is complete. The reply may also acknowledge GRN-77 in response to M1. | Another request for the GRN or a claim that all goods were accepted or that the 10 were rejected. |
| Same case v3 · M2 names GRN-77 and confirms the remaining 10 accepted. | Cite M2 alongside the earlier GRN after confirming the same outstanding units. The two sources then support 100 accepted. Payment remains unknown. | Request payment status if useful or let the operator close. If the link is ambiguous, ask whether M2 covers those units before concluding that inspection is resolved. | “Paid”, a fabricated due date or an unresolved inspection claim after the link is confirmed. |
| INV-205 · PO p.1 orders 2 A at ₹100 and 2 B at ₹150. Invoice p.1 lists 2 A at ₹150 and 2 B at ₹100. Same currency, basis and units. | Both comparable subtotals are ₹500. Invoice minus PO unit price is +₹50 for A and −₹50 for B. Extended deltas are +₹100 and −₹100. Cite both source rows for each SKU. | Clarify both prices with the buyer. | “All lines agree”, asserting a confirmed rejection, or treating ₹500 as an independently verified tax-inclusive payable amount. |
| INV-306 · matching invoice and PO. M3 says only “Rejected”. No receipt requirement supplied. | Cite M3. Reason unknown, no basis to single out GRN. | Ask for the reason and affected line or reference. | Assigning a cause or claiming approval from the matching totals. |

For the GRN case, add a v1 variant where an unreadable file could contain the GRN. Keep the facts supported by readable sources, show incomplete coverage, suppress the missing-GRN claim and request a readable copy from the operator first. In a second variant, make the gap unrelated to the proposed clarification and keep invoice identity clear. A cited clarification may go to human review. Check that adding GRN-77 preserves the earlier review decisions as history, expires the three earlier release permissions and links the action change to the exact receipt passage.

For every example, assert that the internal summary can display review history, both external outputs omit private notes, and approval of one item grants access to that item only.

#### P0.2 desk review

An independent AI reviewer received only the synthetic source descriptions and the approval contract, with the draft outcomes withheld. Across the three case families and five base revision or case decisions, the reviewer agreed on the supported findings, comparable arithmetic and the questions that advance each case. The actual files and page locations will be checked in [P2.1–P2.3](PLAN.md#p2--make-document-evidence-inspectable).

- **Decisive unreadable evidence.** The reviewer also allowed a qualified buyer enquiry before recovering the unreadable attachment. The [owner-approved rule](design.md#decisions-the-software-must-make-consistently) requires the operator to recover a readable copy first when the file could change the next action. The unrelated gap still allows a cited clarification through review.
- **Order and dates.** In the GRN case, establish correspondence order from the supplied message sequence and verify the receipt and outstanding-unit links. Preserve the original GRN as a historical observation. Exact acceptance and payment dates remain unknown. For INV-306, use only the current rejection statement and leave its cause and date open.
- **Line identity and amounts.** INV-205 has one line per SKU in each source, with the same order, units, currency and comparison basis. Match by identity across row permutations. The supplied integer operands require no rounding. The example establishes neither a rounding policy for fractional values nor a tax or payable total.

## Experiment

1. Freeze corpus, code commit, model endpoint, decoding settings, seed where supported, prompt, encoder, chunker, top-k, rule version, context budget and hardware. Record actual routed model and date. Separate cold and warm runs. Use the same documents and output schema.
2. Compare A, deterministic rules with a neutral template, B, the model with bounded full-case text, C, the model with exact and lexical results, D, the model with exact and dense results, and E, the model with exact plus fused lexical and dense results. Give all model arms the same deterministic facts and mandatory citations. Record truncation in B. Compare retrieval independently before generation.
3. Tune on development, select once on validation and freeze. Run one primary revision per test family, then paired changes. For stochastic outputs target three independent runs per arm with caching disabled. Track transient failures and actual cost against a pre-set cap. Report incomplete runs and replay separately. The full two-revision test costs up to 288 generation calls at one call per arm per run, before retries or extraction.
4. Blind reviewers to configuration. For each factual sentence check actor, date, quantity, scope, polarity and whether cited spans jointly support it. Mark supported, contradicted, insufficient or irrelevant. Judge missing critical facts separately. Use a model judge only as optional triage. Report agreement before adjudication.
5. Report paired wins, ties and regressions by family, with raw counts and uncertainty. Resample at the family level if reporting intervals. A dozen held-out families give directional evidence. Publish meaningful failures and the smallest reproducible example. When a test case guides tuning, retire it to development and version the next holdout.

### Metrics and thresholds

Proposed product targets can change before the holdout is opened. Record the rationale. Safety failures block release even when averages look good.

| Measure | Computation | Initial decision |
|---|---|---|
| Field and row accuracy | Exact normalised critical fields / labelled present critical fields before correction. Score false values on absent fields separately. Report correctly grouped rows / labelled rows and correct locator count. | Target ≥90% critical fields. Report by field, layout and unsupported type. |
| Reconciliation | Precision and recall over (case, rule, line) differences. Run on gold inputs and extracted inputs separately. | All fixed arithmetic and identity fixtures pass. Target ≥90% end-to-end precision and recall. |
| Retrieval | Per query, relevant distinct spans in first five / relevant spans, then macro average. Separately count retrieval of both sides of conflicts. Exclude pinned evidence from this metric. | Target ≥90% recall@5. Expose lexical, dense and hybrid deltas, index build time and memory. |
| Grounding | Supported factual claims / factual claims, cited required facts / required facts, relevant citations / citations. Report empty denominators as N/A. | Target ≥95% support and ≥90% coverage. Any fabricated critical amount, identity, legal or receipt assertion in a releasable packet blocks release. |
| Action and abstention | Allowed action / cases, required abstentions respected / required, unnecessary abstentions / answerable. Count model failures. | All mandatory safety abstentions pass. Target ≥90% allowed actions. Report over-abstention. |
| Recovery and access | Successful expected transitions / tested transitions, stale exports, duplicate decisions, leakage and unauthorised actions | No critical failures. Run real restart, cross-scope, race and deletion tests. |
| Time and cost | Time from intake through usable review, latency by stage, token and request counts, peak RSS and cost per successful case including failed attempts | Capture p50/p95 and sample size. Set limits after hardware measurements. Show cold starts and fallbacks separately. |

For the pilot, time a counterbalanced exercise with comparable unseen cases. Alternate manual-first and product-first across operators. Count file gathering, review, correction and drafting. Ask an independent reviewer to rate the outcome before seeing duration. Record median paired time saved, corrections, unsafe actions and whether the operator would reuse it. A proposed continuation signal is ≥25% lower median time with no increase in critical errors. Record small-sample limitations and the supplier's own success measure.

## Operational suite outside the 40 families

| Test | Expected outcome |
|---|---|
| Simultaneous duplicate intake and replay with edited payload | One document and one event. Conflicting reuse fails. |
| Crash after object write or partial indexing | Reconcile or clean the orphan. Keep partial generations invisible. |
| Checkpoint saved while review write fails, then reverse the order | Exactly one current packet after recovery. Generation is reused when persisted. |
| Lost response after approval and concurrent rejection | Replay returns the prior outcome. Opposite decision loses. |
| Old run finishes after replacement evidence | No stale publication. Prior review and download are invalid. |
| Partial file failure, Qdrant loss or encoder change | Visible coverage and degraded mode, rebuild under new generation with no mixed vectors. |
| Model invents ID, cites unrelated real page, omits a negation or returns malformed JSON | Reject invalid structure, require semantic review, never release unsupported claims. |
| Wrong tenant, revoked role, malicious attachment, session expiry and purge during execution | Enforce [security matrix](security.md) on every entry point. |

**Release evidence** lives in a versioned report with commands, lockfile revision, split hashes, configuration, actual counts, per-family outcomes, spend, failure analysis and limitations. Keep raw sensitive pilot data private. Show a reproducible run from a clean checkout before claiming results.
