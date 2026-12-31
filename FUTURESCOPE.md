# ResolveDesk future scope

Keep ideas and deferred fixes here until we decide to schedule them. Review relevant entries when planning a phase or reviewing pilot feedback. When an item moves into the [delivery plan](docs/PLAN.md), add its task ID here and track progress there.

## Ideas

These candidates come from the [product design](docs/design.md) and pilot task P7.4.

| ID | Idea | When to revisit |
|---|---|---|
| FS-001 | Extract text from scanned invoices with OCR and highlight uncertain fields for review. | Unreadable scans repeatedly force operators to retype invoice details. |
| FS-002 | Let suppliers save a buyer's evidence requirements with the source and effective date. | The same buyer-specific rule changes the recommended action across several cases. |
| FS-003 | Import a selected email thread and preserve message order, quoted replies and attachment references. | Pilot timings show that collecting correspondence takes most of the investigation time. |

### FS-004 · Open an approved email in the user's mail app

Scheduled for [P5.5](docs/PLAN.md). After approval, offer **Open in email app** with the subject and body already filled in. Use a [mailto link](https://www.rfc-editor.org/info/rfc6068/). Gmail opens when configured as the handler. The operator checks the sending account, adds any attachments and presses Send.

Keep direct Gmail draft creation open for later if customers need a saved draft in a specific mailbox, attachments or replies in an existing thread. Evaluate [Gmail permissions](https://developers.google.com/workspace/gmail/api/auth/scopes) and consent before adding account access. Track mailbox import separately under FS-003.

### FS-005 · Ask a case advisor

**Open · Optional, unscheduled.** Let someone select a case and open a separate conversation to understand what happened, why a decision changed, what a term means or what to do next. A person taking over a case should be able to catch up without reading every attachment.

**Example question** — “We found the other five chairs. Why are we still chasing payment?”

**Example answer** — “The first receipt covered 95 chairs. The second covered the remaining five, so all 100 are accounted for. We still have no confirmation that accounts payable approved the invoice. Ask whether it has cleared review and when payment is expected.” Link both receipts and show when the case was last checked.

- Give the advisor a dedicated skill for explaining procurement terms, reconstructing events, distinguishing earlier beliefs from current facts, surfacing contradictions and suggesting a next step in plain language.
- Let it choose read-only tools to inspect the selected case's full authorised history on demand, search messages and documents, compare revisions, inspect calculations and trace approvals. Cite the supporting records and say when the evidence runs out.
- Refresh the evidence revision on each question. Isolate conversations by workspace and case. Keep edits, approvals and sending in the existing human-controlled workflow.
- Revisit if operators struggle to explain a case after reading the timeline. Compare a tool-using deep agent with a simpler cited Q&A assistant on the same handover questions. Measure answer accuracy, time to a correct next action, unsupported claims, latency and cost. Test new evidence mid-conversation and switching cases.

## Deferred fixes

No deferred fixes recorded yet. For each issue, include a minimal synthetic example, expected and observed behaviour, impact, and a regression check. Keep release blockers visible in the active plan.

## Entry template

Copy this block for a detailed idea or fix. Use the next unused ID and keep it stable.

### FS-NNN · Short title

- **Type** — Idea or fix
- **Status** — Open, scheduled or closed
- **Problem and impact** — Who is affected and what happens?
- **Evidence** — Link a synthetic example, test or sanitised observation.
- **Revisit when** — What would make this worth doing?
- **Success check** — How will we verify the improvement?
- **Decision** — Link the plan task or record why the item was closed.
