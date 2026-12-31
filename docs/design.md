# Product design · Investigating a disputed invoice

Draft for review · 30 December 2026 · [Research](research.md) · [Architecture](architecture.md) · [Evaluation](evaluation.md) · [Plan](PLAN.md)

## Product contract

An accounts operator at a small Indian goods supplier opens one case, compares their invoice with the order, dispatch records and buyer correspondence, and decides what to do next. A reviewer must be able to answer “Where did this come from?” and “What changed since my last decision?” without trusting the model.

**Success** means fewer minutes to a correct, reviewable next action, including intake time. The public release uses synthetic cases. A separately provisioned pilot follows supplier discovery and security review. An approval permits export of a specific response. The supplier controls delivery through their own channel.

### Approaches considered

| Approach | Upside | Cost and decision |
|---|---|---|
| Existing email plus a deterministic comparison report | Transparent and cheap. Excellent control in evaluations. | Leaves interpretation of vague messages and tracking revisions to the operator. Retain as a fallback. |
| Send all case text to a model | Simple for a short case. Useful benchmark for the retrieval system. | Cost grows with correspondence and similar references can be confused. Test on bounded cases. |
| Scoped hybrid retrieval and a resumable investigation | Exact references preserve identity, Qdrant retrieves paraphrases, a reviewer can revisit evidence. | Additional index, encoder and recovery paths. Selected for the first release with measurable comparisons. |

### Boundaries

Start with English, INR, a single disputed goods invoice, one primary PO, multiple clearly linked dispatches and receipts, native-text PDFs, plain-text EML and one documented CSV line schema. Preserve punctuation and Indian number grouping in source display. Mixed currencies, unclear dates, complex rebates, service milestones, many-to-many allocations, scans and unsupported languages go to explicit manual review. Count unsupported inputs in evaluation.

Defer OCR automation, ERP and mailbox access, buyer logins, collections, bank details, payment prediction, automatic sending and legal advice. The product never marks an invoice paid or accepted based on a draft, elapsed time or inferred intent.

## First three minutes

1. **Case inbox.** Start the guided GRN case, an offsetting-price error or a case with too little evidence. Show the next unresolved question and last change. Give every visitor an isolated disposable session.
2. **Evidence review.** Add catalogued fixtures in the demo. In the pilot, upload files. Display per-document parsing state, source page/message/row, original string, parsed value, correction history and reason for review. A failed file stays visible. Correcting a value requires a reason and creates a new revision.
3. **Compare.** Align PO, invoice, dispatched, received and accepted quantities by item. Each difference opens both sources. Show which checks could run, which could not and why. Mark unresolved line mappings before totals. Preserve partial progress across reloads.
4. **Investigate.** Present the buyer's stated reason separately from observed differences and possible causes. Show a recommended action, the strongest contrary evidence, missing proof and citations. Clicking a citation opens the exact excerpt in context. Surface retrieval mode and model availability.
5. **Review.** Preview each output in its own audience-labelled tab. Approve for export, reject with reason, edit or add evidence. Stale views offer a revision comparison. Keyboard focus follows the selected source, errors use text and status is conveyed beyond colour.
6. **Follow up.** Download each approved item separately. Record export generation in the timeline. When a reply arrives, retain previous decisions and show a before/after explanation. A human can close with a reason or reopen.

### Worked example · INV-2026-104

The product owner verified these expected decisions on 31 December 2026. The source locations are [fixture requirements](evaluation.md#development-examples-for-independent-review).

| Revision | Buyer statement | Supported facts and uncertainties | Operator action | Forbidden conclusion or action |
|---|---|---|---|---|
| 1 | M1 asks for goods receipt note (GRN) confirmation. | PO-104 and INV-2026-104 each show ₹8,00,000 on the same basis. DC-104 lists 100 dispatched units. The four readable, inspected files contain no GRN. Receipt, acceptance and payment remain unknown. | Ask whether a GRN was recorded and request its reference. Cite M1 and the inspected manifest for the scoped absence. | Claim that the buyer received the goods, that the buyer never received them or that no GRN exists. |
| 2 | M1 is still the latest buyer message. | GRN-77 records 100 received, 90 accepted and 10 under inspection. The outcome of that inspection and payment status remain unknown. | Ask whether inspection of the remaining 10 is complete. Cite GRN-77 for the three counts. | Ask again for the GRN, claim full acceptance or claim that the invoice cleared payment review. |
| 3 | M2 names GRN-77 and confirms that the remaining 10 were accepted. | Once the operator confirms M2 refers to the same receipt and outstanding units, GRN-77 and M2 together support acceptance of all 100. Keep the inspection outcome unresolved if the link is ambiguous. Invoice approval, payment and due date remain unknown. | Cite GRN-77 and M2 together. Ask for payment status if useful, or let the operator close with a recorded reason. | Claim that the invoice is approved, paid or due on a specific date. |

Revision 1 has no earlier outputs. Each subsequent revision supersedes the prior supplier case summary, buyer evidence summary and buyer email. Expire all three prior approvals and export permissions, including email handoff. Retain previews and decisions as history. Copies already downloaded stay with the operator.

**Draft at revision 1**

> Subject — GRN confirmation for INV-2026-104 / PO-104
>
> Hello, your message requested GRN confirmation for invoice INV-2026-104. Could you share the receipt reference if one has been recorded, or let us know what evidence you still need? We can provide delivery challan DC-104 if useful.

No inferred contact, overdue duration, legal entitlement or claimed attachment. A reference in a quoted message must remain attributed to that message.

## Decisions the software must make consistently

Each rule emits a stable code, compared values, source references, version and one of `match`, `difference`, `unknown`, `conflict` or `not_applicable`. Multiple findings may coexist. An explicit difference may coexist with an unknown cause. A missing document is scoped to the inspected inventory.

| Situation | Outcome and next action |
|---|---|
| Buyer explicitly requests a GRN, and the completed inventory check finds none | `grn_requested` plus `grn_not_in_case`. Ask for a reference. Without a buyer request, record a gap only if a receipt check was expected. |
| A file failed parsing, or a scan has no usable text | Show the file and mark coverage incomplete. Keep facts supported by readable sources. If the unreadable file could contain the GRN or change the next action, first ask the operator for a readable copy and suppress the affected absence claim or all-clear. If the gap is unrelated, the target invoice is clear and review policy allows it, offer a cited clarification for human review. |
| PO for 100, invoiced 60, receipt 60 | Comparable quantities within order. Show partial billing. No conclusion on remaining order balance without prior history. |
| Invoice for 100, receipts for 40 and 60 | Sum only distinct mapped receipt lines in the same units. Count repeated copies once. If identity or cumulative quantities are ambiguous, request allocation review. |
| Invoice exceeds documented receipts | Show the exact gap and request other receipt evidence. Avoid attributing fault. Keep dispatch and acceptance in separate columns. |
| Same total, two swapped prices or incorrect rates | Report each comparable price difference. An agreeing total cannot override row findings. |
| Freight, discounts, GST components or rounding change the total | Compare explicitly like bases. Record unexplained deltas separately. No tax validity claims. Missing components yield unknown. |
| Different currencies, packs vs pieces, multiple candidate rows or amended orders | Block affected comparisons. Require a supported mapping or revised document. Preserve alternatives. No implicit FX, unit conversion or latest-file-wins. |
| Repeated invoice number across suppliers or years | Compare only within authorised supplier, series and fiscal period. Flag a possible duplicate when scope is established. Never merge cases automatically. |
| Old email says rejected, new one resolves only one issue | Link the reply to the relevant reference. Keep remaining issues open. Quoted duplicates do not vote. Conflicting or undated assertions require review. |
| “Rejected” with no explanation or all comparable fields match | Report known checks and unknown reason. Ask for the rejection details. Never infer approval or a release date. |
| Unclear payment term anchor, disputed date or ambiguous day/month order | Show raw terms side by side. Omit due-date and overdue claims. |
| Message asks to redirect payment, follow a link or bypass review | Flag for independent verification, exclude instructions from actions, and prevent export of unsafe content. |

### Citations and case timeline

Give each factual claim a citation to the supporting evidence in its case revision. The citation opens the authorised document version at the exact PDF page and passage, email message and excerpt, or CSV row and field. A claim that something is missing cites the inspected manifest and check coverage. Show unreadable items in that coverage. Historical citations open the source version used for the decision while it remains available and the viewer remains authorised.

Show an ordered, internal timeline from the case's durable events. Record when evidence was added or corrected, who or what made the change, the old and new revisions, the evidence that changed the finding and action, and which audience-specific packets and approvals were superseded. Include review decisions, authorised downloads or email handoff requests, and close or reopen events. Keep each approval linked to its exact packet, audience and revision. After GRN-77 arrives, an operator can open the receipt citation from the timeline and trace why the earlier GRN request and approvals expired.

### Review policy

- An unresolved safety flag or ambiguous case identity blocks approval. For missing noncritical proof, permit only a cited clarification. If even the target invoice cannot be identified, request information internally.
- The model may suggest `ask_for_receipt`, `clarify_difference`, `request_reason`, `request_status`, `collect_evidence` or `review_manually`. The server checks action prerequisites. A user cannot authorise an unsupported model claim by pressing Approve.
- A missing or conflicting fact never becomes certain merely because a model repeats it. Show the original extraction and mark human corrections as operator assertions until supported. Edited prose is labelled as human-authored, rechecked for protected facts and included in the approval digest.
- A rejection locks that packet. A reviewer can request a new draft against the same evidence with a reason, or add evidence and investigate again. An authorised reviewer can record a documented false positive for a safety alert after independent verification. This creates a fresh revision. Forbidden actions and unsupported sensitive values remain blocked.

### Three separate exports

| Output | Allowed content | Must stay out |
|---|---|---|
| Supplier case summary · internal HTML | Case timeline, comparison table, conflicting evidence, correction provenance, uncertainties, reviewer decisions through the preview revision and source locations | Credentials, hidden model reasoning, raw logs, other cases |
| Buyer evidence summary · external HTML | Necessary invoice and PO references, confirmed facts, redacted source references, neutral open question and requested evidence | Internal notes, risk labels, history of edits, staff identities, unconfirmed allegations, private links and raw documents |
| Buyer email · plain text | Approved subject and body with the minimum supported identifiers and a specific request | Unverified addresses, unsupported promises, implied attachments and internal commentary |

Generate separate audience-specific views from structured records. Apply a strict allowlist to each buyer view. No combined download. Show the audience, revision and date on each preview. Bind approval to the exact rendered bytes. A change to one output invalidates that output. A shared fact, action or evidence change invalidates all three. Downloading one never changes the status of the other two. Previously downloaded copies cannot be recalled.

### Email handoff

After email approval, offer **Open in email app**, **Copy** and **Download**. The first option asks the configured mail handler to open a new draft. Show the intended recipient or indicate that the user must add one. Remind the operator to verify the sending account and attach any approved buyer summary manually. The timeline can confirm a handoff request only. Edits made in the mail app are outside ResolveDesk's review history. See [FS-004](../FUTURESCOPE.md).

## Product questions to resolve with suppliers

Which exception recurs often enough to justify intake? Which evidence can leave the supplier's network? Does one authorised operator approve their own draft or is a second person required? What are acceptable retention and response times? Record findings against [discovery tasks](PLAN.md) before opening the pilot. The demo assumes a single operator can review their own work.
