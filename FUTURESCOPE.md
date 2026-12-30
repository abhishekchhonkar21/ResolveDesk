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
