# Architecture and engineering design

Proposed · [Product](design.md) · [Decisions](adr/README.md) · [Security](security.md) · [Plan](PLAN.md)

## Boundaries and ownership

Use a modular Python 3.13 application with a FastAPI entry point and a resumable worker entry point sharing use cases. Run a worker locally and on durable infrastructure. A sleeping demo host may advance one bounded step per authenticated request and show Resume. The same persisted work records drive either runner. Verify the deployment choice in P1 and P6.

```mermaid
flowchart LR
  UI["Next.js review workspace"] --> API["FastAPI auth and commands"]
  API --> DB[("MongoDB case records, events and jobs")]
  API --> Files[("Private objects")]
  Jobs["Runner"] --> DB
  Files --> Jobs
  Jobs --> Parse["Isolated parser"]
  Jobs --> Rules["Typed reconciliation rules"]
  Jobs --> Graph["LangGraph investigation"]
  Graph --> Check[("MongoDB checkpoints")]
  Graph --> Search["Case-scoped retrieval"]
  Search --> DB
  Search --> Q[("Qdrant")]
  Search --> E["Pinned encoder"]
  Graph --> LLM["Constrained model adapter"]
  API --> Export["Approved export renderer"]
```

The runner stages bytes for the parser through a read-only input. Give the parser neither storage credentials nor network access. Only the API checks user permissions, accepts decisions and releases exports. The graph reads scoped data through narrow functions. The model has no credentials or write tools.

| Proposed path | Responsibility |
|---|---|
| `backend/src/resolvedesk/cases/` | Scope, lifecycle, revisions, review policy, event history |
| `.../documents/` | Intake, classification, source spans, candidate values, corrections |
| `.../reconciliation/` | Pure money, line mapping, receipt and comparison rules |
| `.../investigation/` | Retrieval, claim validation, prompts, graph and typed action contracts |
| `.../reviews/` | Immutable review packets, decisions, export rendering |
| `.../adapters/` | PyMongo Async, Qdrant, object storage, model, identity and tracing |
| `.../api/`, `.../worker/` | HTTP, dependency wiring, work leases, bounded retries |
| `web/`, `tests/`, `evals/` | Next.js client, automated checks, versioned synthetic corpus and scoring |

These are proposed file locations. Introduce modules with their first tested behaviour. Keep business rules independent of HTTP, MongoDB, graph and provider types. Define narrow Python protocols at real I/O boundaries. Prefer small pure functions for invariant checks. [PyMongo Async](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/reference/migration/)

## Records and invariants

| Record | Minimum contents and key |
|---|---|
| Scope | Verified principal, workspace, capability and case. Bind to server-side membership or disposable demo session. |
| Case | Tenant, case ID, lifecycle, current evidence revision, monotonic state version, active run and review pointers. Unique tenant + case. |
| Document | Case, immutable ID, content digest, version, media type, storage key, processing state. Unique active content per case. Reprocessing adds a parse version. |
| Revision | Immutable manifest of active document versions, parse results, selected assertions and corrections. Include unreadable items. Unique tenant + case + revision. |
| Evidence | Document and parse version, page and span / message part and span / CSV row and column, quote hash and immutable snippet ID. Absence cites manifest and check coverage. |
| Fact | Raw value, normalised typed value or null, evidence IDs, review state, extractor version. Corrections link old and new values, actor, reason and time. |
| Rule result | Revision, rule ID/version, stable line IDs, operands, status, delta, references and reason. Unique per revision, rule and operand set. |
| Investigation | Run ID, revision, retrieval configuration, model and prompt versions, validated claims and action, attempt metadata. Persist referenced artefact IDs in checkpoints. |
| Review packet | Immutable rendered bytes, kind, audience, references, action, revision, packet ID and digest over metadata and bytes. Unique decision per packet. |
| Event, command and job | Unique event sequence per case, idempotency key per scope/actor/operation with request digest, work key, lease token, expiry, attempts and terminal outcome. |

Indexes begin with tenant and case where applicable. Index inbox by tenant, lifecycle and update time. Add a non-unique scoped supplier/period/invoice lookup. Maintain indexes with explicit migrations. Store originals privately. Use an isolated temporary local adapter for tests and a private bucket for hosted files. Never treat an embedding store or graph checkpoint as authority for approvals.

### Intake and calculation

1. Authorise and reserve an upload slot. Stream bounded bytes to quarantine while hashing. Attach a pending document and invalidate existing approval atomically on acceptance. Expire abandoned reservations and remove orphaned objects. A duplicate returns the existing ID without another revision.
2. Extract native PDF text with page boundaries, MIME body text with message headers, or UTF-8 CSV with required columns `invoice_number,po_number,line_id,sku,quantity,uom,unit_price,currency`. Support one invoice per file. Reject mixed identifiers and malformed rows visibly. Preserve coordinates in the immutable parse.
3. Use strict Pydantic types. Never fabricate a confidence score. Record deterministic parse, model proposal, human confirmation or unresolved ambiguity. Bind proposed values to source spans. Flag scans, inconsistent grouping and missing rows. User corrections, document replacements and accepted parse changes create new evidence revisions.
4. Parse decimal strings with validated grouping and explicit sign. Retain precision for quantities and unit prices. For the initial synthetic policy only, round INR extended amounts to paise with decimal half-up at the declared line or invoice boundary. Preserve raw totals and compare bases separately. If basis is unknown or discounts cannot be attributed, report uncertainty. No implicit tolerance, device locale, floats or stripping identifier punctuation.
5. Map by exact PO line, otherwise unique SKU plus compatible unit and order. Require human resolution on ties. Deduplicate receipts by business reference and line before summing. Distinguish incremental from cumulative evidence. Reconcile every affected line before the aggregate. Invalidate downstream artefacts when their input versions change.

### Retrieval and generation

- Extract immutable page, row and message spans. Keep adjacent labels with values. Split long inputs at sentence/row boundaries, initially 200 encoder tokens with up to 32 overlap. Include headers in the token budget. Preserve original offsets. Pin encoder, tokenizer and chunker versions.
- Build 384-dimensional MiniLM vectors for the English baseline. Use deterministic point IDs keyed by scope, document version, span and encoder version. Index tenant, case and generation as Qdrant keyword payloads before ingestion. An index generation is eligible only after all expected point IDs are verified and the manifest is still current. Retire superseded points asynchronously.
- Always include authoritative operands and buyer references. Search current authorised chunks by lexical rank and dense similarity independently. Start with ten per list, reciprocal rank fusion using one-based rank and weight `1 / (60 + rank)`, stable ties by span ID, deduplicate overlaps and return five optional spans. Recheck every hit against the active manifest. Pin conflicting sources outside the top-five budget. Record ranking provenance. If evidence exceeds context, mark incomplete.
- Provide only relevant spans and verified facts to the selected model. Request a typed list of claims with source IDs, category, contrary references, uncertainty and one allowed action. Validate references, actor, negation, quoted text, numbers and identifiers. For free-form meaning, require reviewer inspection. Render monetary claims from typed values. Enforce the same policy for edited text. Model failure returns rule results and a labelled, constrained template or internal review.
- Store run identity including corpus/revision, query, retrieval and prompt versions, provider, actual model, generation parameters and validation version. Only reuse results within the same authorised scope and matching inputs. Mark cached results. [Evaluation protocol](evaluation.md)

## Durable execution

Execution up to investigation is case-wide. From Review onward the diagram tracks one output. Store active pointers per output kind. The UI shows the number of current approvals and keeps remaining items in review. Closing the case applies to every output. Use independent child threads for each review so a rejected draft cannot hold up an approved internal report.

```mermaid
stateDiagram-v2
    [*] --> Collecting
    Collecting --> Checking: accepted input
    Checking --> NeedsEvidence: unresolved identity or unreadable input
    NeedsEvidence --> Checking: corrected evidence
    Checking --> Investigating: comparable facts
    Investigating --> Review: validated packet
    Investigating --> NeedsEvidence: cannot ground action
    Review --> Review: replace edited packet
    Review --> Approved: current packet approved
    Review --> Rejected: reject with reason
    Rejected --> Review: request new draft
    Rejected --> Checking: add evidence
    Approved --> Review: edit draft
    Approved --> Checking: new evidence
    Review --> Checking: new evidence
    Approved --> Closed: human closes
    Closed --> Collecting: reopen
```

An operator may also close an unresolved case with a recorded reason. Closing revokes active work and release permissions. Deletion tombstones any state and takes precedence over every transition. A new revision during investigation cancels the old publication right. Keep old history, rerun affected checks and generate the difference summary. A failed job is a recoverable execution state displayed alongside the last valid case state.

1. For a command, validate permission, request digest and expected case version. In one MongoDB transaction record the state change, event, idempotent result and required work. Same key and payload returns the existing outcome after re-authorisation. Changed payload or stale version returns conflict. Use a replica set and test retries. [MongoDB atomicity](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/)
2. A runner atomically claims a due job with an expiring lease. Start with three total attempts, jittered backoff and explicit timeouts. Check lease token and revision before publishing. Reclaim crashed work. External calls occur outside transactions. A provider timeout may have incurred cost. Record uncertainty and bound retries.
3. Run retrieval, investigation, validation, draft and materialise-review as separate steps. Use a server-owned thread per scoped run. The wait node only interrupts. A decision creates a durable resume job. Replay reloads authoritative state and validates the packet ID. A crash between checkpoint and business write must converge through idempotent materialisation and reconciliation of pending jobs.
4. Approve or reject via conditional update of the current pending packet. Two reviewers racing produce one decision and one conflict. Edits invalidate the selected output. A shared action or evidence change invalidates all outputs and child threads. Never regenerate content on resume. Authorise and recheck current packet type, audience, digest and revision before streaming the exact approved bytes. Discard stale renders. [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

## HTTP contract outline

Prefix `/v1`. Opaque IDs, UTC timestamps, decimal strings and cursor pagination. All commands carry `Idempotency-Key`. Existing-case mutations also carry `If-Match` with the latest state version. Return a stable error code and request ID. No raw provider responses. Track the implemented contract in generated OpenAPI.

| Route under /v1 | Result |
|---|---|
| POST /demo/sessions, GET /me | Issue isolated demo scope, inspect current capabilities |
| POST /cases, GET /cases, GET /cases/{id} | Create, list and read scoped case with version and next action |
| POST /cases/{id}/documents, GET /cases/{id}/evidence/{ref} | Catalogue ID in demo or authorised pilot file, scoped excerpt lookup |
| POST /cases/{id}/corrections, POST /cases/{id}/investigations | New manifest or accepted run with progress URL |
| GET /cases/{id}/runs/{run}, GET /cases/{id}/events | Durable status and ordered timeline, polling first |
| POST /cases/{id}/reviews/{packet}/edits, POST /cases/{id}/reviews/{packet}/decisions | Replacement preview or decision with packet digest and reason |
| POST /cases/{id}/exports, GET /cases/{id}/exports/{export} | Select one packet by ID, kind and digest. Release approved content through an authenticated endpoint. |
| POST /cases/{id}/close, POST /cases/{id}/reopen, DELETE /cases/{id} | Record lifecycle change or accept a purge request |

Use 201 for creation, 202 for queued work, 401 for absent identity, 403 for denied in-scope capability, 404 for out-of-scope objects, 409 for a stale business decision or reused key, 412 for failed version preconditions, 413/415/422 for invalid intake and 429 for exhausted budgets. Clients reload on conflicts and never silently resubmit a decision.

### Implemented API boundary (P1.2)

The API issues a fresh 24-hour session and workspace on each successful session creation. Both writes require `application/json`, an exact configured `Origin`, and at most 4 KiB of body. Case creation also requires the CSRF token for the active session in `X-CSRF-Token`.

| Route | Result |
| --- | --- |
| `POST /v1/demo/sessions` | Accept `{}`. Return expiry and a CSRF token with the session cookie. |
| `GET /v1/me` | Return expiry and the CSRF token for the active session. |
| `POST /v1/cases` | Accept exactly `scenario_id` from `grn`, `offsetting-prices`, or `unclear-rejection`. Require `Idempotency-Key`. Create a case with a server-generated ID, `collecting` lifecycle, state version 1 and evidence revision 0. |
| `GET /v1/cases/{case_id}` | Read the case under the active session's workspace. A valid ID for a foreign or missing case returns the same `404 case_not_found`. |
| `GET /health/live` | Return `200 {"status":"live"}` from the running API. |
| `GET /health/ready` | Return `200 {"status":"ready","storage":"ready"}` when MongoDB reports a writable primary and both app collections are readable. If these checks fail, return `503 {"status":"degraded","storage":"unavailable"}`. |

The API generates `X-Request-ID` and uses `Cache-Control: no-store`. Error responses use `code`, `message` and `request_id`. MongoDB's unique `_id` index keys sessions by cookie digest and cases by the pair `workspace_id`, `case_id`. P2 adds source intake.

### Durable case creation (P1.3)

Case creation requires one `Idempotency-Key` of 1 to 128 ASCII letters, digits, dashes or underscores. The anonymous demo session endpoint bootstraps a fresh session. Within an active workspace, a retry using the same creation key and scenario gets the original `201`, response body and location, including after the case advances. A changed scenario gets `409 idempotency_conflict`. Workspace and CSRF checks precede replay.

MongoDB commits the command receipt, case, creation event and pending initialisation job together with majority write concern. A receipt stores the command and body digests plus the original response data. Event and job keys include the workspace and case. Creation and initialisation events carry the original command's request ID. Existing P1.2 cases stay readable. The migration leaves their historical events and jobs absent.

The additive migration installs `jobs_due_v1` for the claim query and `demo_sessions_workspace_v1` for the worker's scope check. Apply it before running the worker. It can be rerun and does not rewrite existing cases.

A worker claims one due job with a new token and a 30-second lease. When an attempt crashes, the job is claimable at the lease deadline. Transient storage failures schedule bounded exponential backoff with up to 250 ms of jitter. The third failed or expired attempt ends the job. Publication checks the token and deadline under a transactional write, then rechecks the active workspace, case state version and evidence revision. A superseded job records its outcome without publishing an event. Successful publication advances the case version and appends one durable event. This initialisation job performs no external I/O outside MongoDB.
