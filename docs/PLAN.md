# ResolveDesk delivery plan

Version 0.5 · 1 January 2027 · **P1 local exit verified.** The local stack, workspace boundary and job recovery are ready for evidence fixtures.

**Next task — P2.1.** Produce the first synthetic source files and receipt updates with independent labels. The first engineering milestone is one reproducible investigation with a changed receipt, an invalidated approval and a successful restart.

[Product design](design.md) · [Research](research.md) · [Architecture](architecture.md) · [Security](security.md) · [Evaluation](evaluation.md) · [ADRs](adr/README.md) · [Working agreement](../AGENTS.md) · [Original context](../ResolveDesk_Project_Blueprint.md)

## How to use this plan

This is the task and status register. The design defines observable behaviour. ADRs record durable choices. The blueprint captures the original rationale. If they disagree, apply the latest owner decision and reconcile the affected documents before work continues.

- Start with the first unblocked task in the active phase. For a substantial task, specify files, contracts, examples and a focused verification command before coding. Implement one observable behaviour at a time. Keep the branch usable after each change.
- Follow the [Git workflow](../AGENTS.md#git-workflow). Branch from `develop`, reference the task ID in commits and merge completed work back into `develop`. Promote tested releases to production `main` through `Release_x.y.z`.
- Check a task only after its stated outcome has evidence. Append a test, report or commit reference. Mark blocks inline with a reason and next action. At handoff update phase, next task and unresolved decisions. Never infer completion from elapsed time.
- Record changes below with impact on downstream work. New durable decisions receive an ADR. When an incident or evaluation exposes a gap, add the smallest reproducing case before changing behaviour. Keep previous benchmark results with their original configuration.
- Review [future scope](../FUTURESCOPE.md) at phase boundaries. When an idea or deferred fix is scheduled, link its ID to the new task and add a verification criterion.
- Each phase assumes the preceding exit check unless explicitly independent. Discovery can run alongside engineering. Direct supplier fieldwork and data-handling approval in P7.1 gate the real pilot. P3 retrieval and P4 execution can evolve independently after P2 contracts stabilise. P5 integrates them. Estimate remaining time after P4 using measured throughput and open risks.

| Phase | Demonstration | Depends on |
|---|---|---|
| P0 | Labelled examples and a falsifiable product hypothesis | Research |
| P1 | Two isolated sessions and a job that survives restart | P0.1–P0.3 |
| P2 | Inspectable, corrected and reconciled invoice lines | P1 |
| P3 | Cited investigation backed by live Qdrant | P2 |
| P4 | Durable approval and safe recovery after new evidence | P2, P3 for end-to-end check |
| P5 | Complete browser workflow with three separate exports | P3 and P4 |
| P6 | Reproducible benchmark and public synthetic deployment | P5 |
| P7 | Private supplier trial with measurable outcome | P0.4, P6 and direct supplier fieldwork |

## P0 · Validate the problem and define truth

**Owner work.** The product owner validates assumptions with suppliers before the private pilot. Engineering maintains synthetic scenarios, evidence rules and measurement criteria. No customer records enter the repository.

- [x] **P0.1 — Walk the three revisions.** The product owner approved the [INV-2026-104 walkthrough](design.md#worked-example--inv-2026-104) and [unreadable-file rule](design.md#decisions-the-software-must-make-consistently) on 31 December 2026. The walkthrough records each buyer statement, supported fact, uncertainty, permissible question, forbidden conclusion and superseded output.
- [x] **P0.2 — Validate the evidence rubric.** A [source-only independent desk review](evaluation.md#p02-desk-review) checked the GRN case, offsetting prices and unclear rejection. The rubric records allowed alternatives, the unreadable-file decision and assumptions about order, line identity, dates and rounding. Verify actual source bytes and locators in P2.
- [x] **P0.3 — Freeze the first scope.** [ADR 005](adr/005-synthetic-demo-scope.md) records the proposed ADRs’ disposition, catalogue-only input, the three export allowlists and acceptance examples, initial resource limits, and three development templates selected with the holdout untouched. P1.4 measures the envelope and P3.4 verifies the live route before it is enabled.
- [x] **P0.4 — Assess the problem through public desk research.** The owner directed public research because suppliers were unavailable. The [desk review](research.md#p04--public-evidence-review) records five public accounts, counterexamples, access and effort signals and a decision to proceed with the narrow synthetic demo. Direct interviews, preparation-time evidence and willingness to try the workflow remain P7.1 criteria.

**Exit for engineering.** The [reviewed rubric](evaluation.md#p02-desk-review) and [scope record](adr/005-synthetic-demo-scope.md) define the three cases, the evidence that changes their outcomes and who may see each export. Engineering starts when the owner requests implementation.

## P1 · Prove the operating assumptions

**Proposed work areas** — `pyproject.toml`, `uv.lock`, `backend/src/resolvedesk/{api,cases,adapters,worker}/`, `tests/integration/`, `compose.yaml`, `.github/workflows/`.

- [x] **P1.1 — Reproducible environment.** Locked Python 3.13.15 and the dependency set, pinned MongoDB, Qdrant and the CPU MiniLM artefact, and documented licences and setup in the [local guide](../README.md#local-development). A fresh locked environment on Apple Silicon passed all three [integration probes](../tests/integration/test_local_environment.py) in 19.18 seconds. The aborted transaction left neither write, a new graph restored and resumed its MongoDB-backed interrupt, and Qdrant returned only the in-scope hit after restart. Service sizing and timings remain P1.4 work.
- [x] **P1.2 — First API boundary.** Implemented validated configuration, 24-hour demo sessions, scoped case creation/read, health checks, request IDs and redacted errors and logs. The [API suite](../tests/integration/test_api_boundary.py) verified an owner's 200 and a second workspace's 404 for the same case ID, expiry, CSRF, rejected client scope, request limits and unavailable storage. Readiness returned 200 with MongoDB available and 503 during outage and access denial, while liveness stayed 200 during the outage. The full P1 suite passed 19 tests on Apple Silicon. [Local API setup](../README.md#run-the-local-api) · [HTTP contract](architecture.md#implemented-api-boundary-p12)
- [x] **P1.3 — Durable commands.** Added the [transactional case command and versioned queue indexes](architecture.md#durable-case-creation-p13). The [API and recovery suite](../tests/integration/test_api_boundary.py) returned one case for six concurrent requests, rejected a changed body, proved real rollback on an event-write failure, and recovered a killed claimant after the Compose services restarted. The former claimant could not publish. Tested expiry, revision fencing, bounded retries and terminal storage rejection. The full suite passed 28 tests on Apple Silicon.
- [x] **P1.4 — Quality checks and resource budget.** Added the [read-only workflow](../.github/workflows/quality.yml) with pinned actions, formatting, lint, types, 8 unit and 28 integration tests. Verified the commands locally and validated the workflow with actionlint. A hosted run remains pending publication. Measured Apple M1 startup, process RSS, query embeddings and checkpoint restore. The [staging option and resource report](adr/006-synthetic-staging-budget.md) retains zero live provider calls per session and per deployment day pending P3.4 and staging verification.

**Exit.** Rebuild from a clean checkout. Create two isolated cases, restart the stack, recover one interrupted command, inspect its event and trace and demonstrate an access denial. Record versions and observed limits in the setup guide.

**Evidence.** The [two-workspace recovery test](../tests/integration/test_api_boundary.py) creates separate cases, kills the first claimant, restarts Compose, rejects the stale lease and verifies both foreign workspace denials. The recovered event and HTTP log share the original request ID. A loopback Uvicorn smoke test verified the local worker command. [Setup and measured limits](../README.md#quality-checks-and-resource-measurements)

## P2 · Make document evidence inspectable

**Work areas** — `documents/`, `reconciliation/`, private object adapter, `evals/cases/dev/`, `tests/{documents,reconciliation}/`.

- [ ] **P2.1 — Produce the first fixtures.** Create the four files and two subsequent updates in the GRN case. Add offsetting-price, partial billing, unclear rejection, ambiguous unit, duplicate receipt and quoted-reply examples. Cover both a potentially decisive unreadable PDF and a gap unrelated to the proposed clarification. Verify labels separately from source bytes. Changing only the manifest ordering must preserve findings.
- [ ] **P2.2 — Complete intake.** Implement a server catalogue that passes genuine synthetic bytes to the ingestion pipeline. Verify private storage, digest deduplication, case ownership, input limits and interrupted-upload cleanup. Reject arbitrary demo payloads before storage.
- [ ] **P2.3 — Parse with provenance.** Implement native-text PDF pages, EML body selection with quoted history, and documented CSV columns. Return stable offsets and source hashes. Reject ambiguous rows and identify incomplete evidence. Open each expected citation and verify the exact source version, location and text against the label. Exercise oversized and malformed inputs in isolation.
- [ ] **P2.4 — Resolve field candidates.** Preserve raw strings, normalise validated decimal/date/identifier values and surface unresolved fields. Permit corrections with provenance. A correction creates one revision and keeps prior extraction readable. Reapplying the same request cannot duplicate events.
- [ ] **P2.5 — Match lines and receipts.** Apply [comparison policy](design.md) to both labelled facts and parser output. Test repeated SKUs, cumulative GRNs, half-paise boundaries, duplicated refs, freight, missing taxes, unsupported currencies, credit notes, ambiguous fiscal year and mixed units. Validate input row permutation and duplicate-file invariance.
- [ ] **P2.6 — Publish the rule report.** Provide case revision, evidence links, comparable operands, deltas and explicit unknowns. Validate a partial invoice against its own lines. Flag swapped prices even if totals agree. Demonstrate a complete case without a model provider.

**Exit.** Starting with synthetic files, follow a discrepancy back to two exact sources, correct a mistaken extraction and inspect the resulting change. All deterministic reference tests pass. Unsupported documents cannot produce a false all-clear.

## P3 · Investigate with measurable retrieval

**Work areas** — `investigation/{indexing,retrieval,claims,prompts}/`, Qdrant and model adapters, `evals/retrieval/`.

- [ ] **P3.1 — Build and recover indexes.** Implement the versioned chunk and point contract. Verify tokenizer limits at long-page boundaries, duplicate ingestion, partial upsert, changed encoder and deletion. Rebuild from the manifest with the old generation isolated.
- [ ] **P3.2 — Retrieve within the case.** Implement exact operands, lexical and dense search and rank fusion. Use scoped prefilters and authoritative rechecks. Capture ranked IDs, scores and stage latency. Place a stronger distractor in another tenant and another case. Neither may reach the model. Measure recall@5 and contradictions on development data.
- [ ] **P3.3 — Define the model boundary.** Validate a structured investigation against the action vocabulary, evidence ownership and typed operands. Add prompt-injection, fabricated ID, true page with unrelated quote, inverted meaning, fabricated amount and missing counterevidence tests. Route ambiguous meaning for review. Deny unsupported critical claims.
- [ ] **P3.4 — Control latency and failures.** Pin provider route, timeouts, budgets, prompt versions and usage accounting. Verify the [initial admission and retry limits](adr/005-synthetic-demo-scope.md#initial-resource-limits) across concurrent runs, quota exhaustion, replay and worker restart after a timed-out request. Exercise 429, invalid response, timeout and inaccessible Qdrant. Preserve rule results. Make live, cached, degraded and replay modes distinguishable in responses and traces.
- [ ] **P3.5 — Compare approaches early.** Run development arms A–E and inspect changed actions. Attribute failures to parsing, retrieval, reasoning, validation or presentation. Freeze the validation experiment and document why the selected model and retrieval settings fit.

**Exit.** Show a buyer paraphrase retrieved by Qdrant, an exact PO match, and a case requiring abstention. Reproduce a retrieval miss from a trace. Demonstrate recovery with the index unavailable and rebuilt.

## P4 · Protect decisions across revisions

**Work areas** — `investigation/graph/`, `reviews/`, `cases/`, `worker/`, `tests/workflow/`.

- [ ] **P4.1 — Materialise review packets.** Generate three audience-specific previews with immutable bytes, provenance and separate digests. Seed internal notes with a sentinel. Confirm neither buyer output contains it. Verify a changed recipient reference or amount cannot reuse approval.
- [ ] **P4.2 — Pause and resume.** Persist the run and child review threads. Restart before and after interruption. Resume one output while the other two wait. Check no repeat generation after materialisation, one business event per decision and correct recovery after a missed resume job.
- [ ] **P4.3 — Enforce decision policy.** Approve, reject, revise and regenerate. Cover stale browser tabs, simultaneous reviewers, revoked access, replay and false-positive review. A rejected packet stays locked. An edit invalidates only its own packet. A new shared fact invalidates all.
- [ ] **P4.4 — Apply new evidence.** Add GRN-77 while a prior run is active and after approval. Compare the manifests, reuse unchanged extracts and recompute dependent checks. Late work cannot restore an obsolete answer. Record the revision change, evidence and superseded packets and approvals in the case history. Restart and verify that the ordered history survives and earlier export permissions stay expired.
- [ ] **P4.5 — Release and close.** Stream approved bytes with an audience-appropriate filename. Deny the wrong packet kind, changed bytes, stale revision and expired session. Exercise close, reopen and purge mid-run. Ensure a reopened case requires fresh review.

**Exit.** Restart a paused case, approve the email, inject a receipt, demonstrate stale download denial and obtain a new review addressing partial acceptance. Prove zero duplicate decisions under concurrent retries.

## P5 · Deliver the review workspace

**Work areas** — `web/`, typed API client, `tests/e2e/`, accessibility checks and usage guide.

- [ ] **P5.1 — Inbox and intake.** Start an isolated session, select a scenario and add evidence. Display parser progress, failures, duplicates, next action and session expiry. Reload mid-run without resubmitting intake.
- [ ] **P5.2 — Source inspection.** Build side-by-side comparison and source panel with page/message/row navigation. Display uncertain values and allow controlled demo corrections. Verify keyboard navigation, focus restoration, mobile stacking and readable currency alignment.
- [ ] **P5.3 — Investigation and review.** Display cited facts, possible reasons, conflicting evidence, provider mode and last revision. Preview each audience independently. Test edits, rejection, re-review, interrupted connectivity and version conflicts. Explicitly label internal files in the download UI.
- [ ] **P5.4 — Timeline and completion.** Implement the [case timeline](design.md#citations-and-case-timeline), before/after comparison, download, close and reopen. After GRN-77 arrives, verify that the operator can open its exact citation from the timeline and trace why the action and approvals changed. Run all three guided examples in a clean browser session with assistive labels and reduced motion. Confirm a user can finish without a terminal.
- [ ] **P5.5 — Open approved email in the mail app** ([FS-004](../FUTURESCOPE.md)). Recheck current approval and access on click. Build a local `mailto:` link for the approved subject and plain-text body. Keep the demo recipient blank. In the pilot use only a user-confirmed recipient bound to approval. Encode Unicode, line breaks and reserved characters, reject header injection and exclude content from telemetry. Test Gmail as handler, other handlers, stale approval, and copy/download fallback for long drafts or missing handlers. Record only the handoff request. The user sends manually.

**Exit.** An unfamiliar tester identifies the next action, explains its evidence, spots a changed receipt and downloads the right output. Record time, errors and design revisions.

## P6 · Evaluate and release the public demo

- [ ] **P6.1 — Lock and score.** Complete the [40-family corpus](evaluation.md), freeze splits and run baselines A–E. Check for leakage, record actual calls and failures, publish denominators, per-family results and failure examples. Validate the scripts from a clean checkout.
- [ ] **P6.2 — Rehearse failure.** Run the full [security matrix](security.md), session cleanup, parser exhaustion, restart, Qdrant rebuild, redaction and quota tests. Set measured service budgets. Block release for any unresolved critical failure.
- [ ] **P6.3 — Deploy a synthetic staging environment.** Verify HTTPS, private objects, synthetic-only server routes, idle wake, secret isolation and rollback. Re-run the walkthrough against the deployed revision. Record cold and warm timings and rollback steps.
- [ ] **P6.4 — Publish engineering evidence.** Write the README when implementation exists. Include setup, architecture, linked ADRs, benchmark reproduction, limitations and screenshots. Record a short demo showing one success, a refusal to guess and a changed approval. Confirm all materials are synthetic.
- [ ] **P6.5 — Public release.** Review evidence and obtain release authorisation. Deploy the tested revision, verify the three scenarios from outside the development environment, check live vector retrieval and labelled fallback, and record the release tag and smoke-test results.

**Exit.** A reviewer can reproduce the comparison and inspect an actual failure. An operator can roll back the release and rebuild the index. The public URL accepts synthetic catalogue choices only.

## P7 · Validate a private supplier pilot

- [ ] **P7.1 — Decide whether to proceed.** Review P0.4 and conduct five [consented interviews across at least three suppliers](research.md#direct-fieldwork-before-the-private-pilot). Record preparation effort, evidence access, counterexamples and willingness to try the workflow. Secure a willing supplier, confirm the measurable task and agree data-handling terms, roles and escalation owner. Stop real-data onboarding if there is no viable use case or permissible data path.
- [ ] **P7.2 — Rehearse in isolation.** Provision a separate environment, managed identity, audited roles, retention, private uploads, actual reviewer edits, revocation and approved processor routing. Test with synthetic data first. Complete the [entry checklist](security.md) and a backup restore with deletions reapplied.
- [ ] **P7.3 — Observe supervised use.** Begin with authorised, minimised records. Run the [timed comparison](evaluation.md). Record corrections, missing formats, trust failures, total operator effort, cost and route to resolution. Pause on any critical security or factual failure.
- [ ] **P7.4 — Decide the next investment.** Compare results with the agreed baseline. Document continue, narrow or stop, with supporting evidence. Record purge confirmation or approved retention. Add OCR, buyer policies, inbox intake or other integrations only when the recorded failure warrants them.

**Exit.** The supplier and owner have a recorded outcome, a data disposition and a justified next decision. Publish only approved aggregate findings.

## Revision history

| Date | Change | Consequence |
|---|---|---|
| 30 Dec 2026 | Initial plan from blueprint, external research and owner choices | Public synthetic demo followed by private pilot. Qdrant and embeddings in release one. Separate internal summary, buyer evidence and email approvals. |
| 31 Dec 2026 | Owner approved P0.1 | Start the independent rubric review in P0.2. Carry the unreadable-file cases, exact-source citations and approval history into fixture, recovery and browser verification. |
| 31 Dec 2026 | Completed P0.2–P0.4 | Reviewed the evidence rubric, froze the synthetic scope and completed the owner-directed desk research. Direct validation moves to P7.1. P1.1 is next when the owner authorises engineering. |
| 1 Jan 2027 | Completed P1.1 | Verified the local environment, rollback, checkpoint recovery and scoped vector query. P1.2 is next. |
| 1 Jan 2027 | Completed P1.2 | Verified session isolation and normal and degraded health responses. P1.3 is next. |
| 1 Jan 2027 | Completed P1.3 | Verified atomic case commands, repeat requests and worker recovery. P1.4 is next. |
| 1 Jan 2027 | Completed P1.4 and the local P1 exit | Verified the quality checks, resource baseline and restart walkthrough. P2.1 is next. |
