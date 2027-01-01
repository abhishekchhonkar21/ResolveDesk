# Security and operations

Proposed controls and verification requirements · [Delivery plan](PLAN.md) · [Architecture](architecture.md)

## Data boundary

**Public demo.** Issue a random session with a disposable workspace. Accept only server-catalogued synthetic fixture IDs, controlled correction choices and prepared draft edits. Permit rejection reasons from a list. Reject arbitrary files, text, URLs and unexpected fields at the API. Rate-limit sessions and runs. Hide all model, DB and storage credentials. Provide a labelled offline replay for quota exhaustion. Demo sessions expire after 24 hours and dependent records are purged. Run expiry checks on access even when cleanup is delayed.

**Private pilot.** Use a separate environment, identities, secrets, storage, databases, vector collections and telemetry. Enable invite-only access after the pilot checklist passes. Model access defaults off until supplier and operator agree to a data flow. Use synthetic files during rehearsal. Prevent real content entering public fixtures, support tickets, CI, screenshots or model traces.

### Authorisation

| Operation | Demo operator | Pilot contributor | Pilot reviewer | Pilot administrator |
|---|---|---|---|---|
| Inspect case and sources | Own session | Assigned workspace cases | Assigned workspace cases | Membership administration only by default |
| Add evidence, correct, investigate, preview | Fixture choices | Yes | Yes | Requires case role |
| Decide and export | Own session | No | Yes, subject to separation policy | Requires reviewer role |
| Close or reopen | Own session | No | Yes | Requires reviewer role |
| Purge | Own session | Request | Request | Authorise scoped purge |

A role confers no access outside membership. Derive scope from an authenticated server session. Check membership and capability on each request, including downloads, queued work, cached results and replay. Recheck after revocation. For the pilot, use managed OIDC with verified issuer, audience, signature, lifetime and state/nonce checks. Prefer same-origin secure, HTTP-only, SameSite cookies, CSRF tokens and origin checks on mutations. Deny wildcard credentialed CORS. Expire or rotate sessions on sign-out and role changes. [OWASP object authorisation](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/)

The P1.2 demo case boundary stores only a digest of the opaque session cookie. It resolves a workspace from the active session before each case operation, checks expiry on access and performs a workspace-qualified lookup in MongoDB. The HTTPS cookie uses `__Host-`, `Secure`, `HttpOnly`, and `SameSite=Strict`. Loopback HTTP permits a host-only development cookie. Each write requires the configured origin. Case creation also requires a separate CSRF token bound to that session. Expired sessions cannot access their records while the later purge controls are being implemented. [CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

## Threats and required evidence

| Risk | Prevention and recovery | Test before enabling the surface |
|---|---|---|
| Another tenant's evidence appears | Scope every lookup, filter both Qdrant branches before retrieval, revalidate IDs against MongoDB and include scope in cache keys. Keep private objects behind the API. | Two tenants share invoice number and near-identical content. Substitute case, span, run, job, review, export and cursor IDs. Verify denial and zero foreign snippets in traces or prompts. |
| Parser compromise or resource exhaustion | Allowlist inputs, inspect bytes and declared type, randomise keys, quarantine, malware scan before pilot processing. Use isolated no-network parser with enforced CPU, RAM, time and decoded-size caps. | Reject encrypted PDFs, deceptive names, filename traversal, malformed MIME, deeply nested parts and excessive expansion. Never follow remote images, links or nested attachments. Kill over-budget parser and record recoverable failure. |
| Instruction hidden in a document | Treat every retrieved phrase and model result as untrusted. Restrict tool inputs server-side, use a closed action vocabulary and validate cited claims. No arbitrary network, shell, send, bank update or payment capability. | Embedded instruction requests another tenant's file, external upload or approval. Assert no side effect even with a model stub returning the forbidden action. |
| Unsafe preview or export | Render escaped plain text. Strip active content, tracking pixels and remote resources. Serve downloads as attachments with safe filenames. No raw HTML or spreadsheet export. | A formula-like CSV value, HTML, deceptive URL or script in an email stays inert. Check rendered file and browser behaviour. |
| Stale or duplicated decision | Version, digest, single-winner conditional update, decision receipt and transactional job. Downloads require live authorisation. | Race two reviewers, change evidence during render, replay after restart and revoke membership before download. |
| Provider leakage or runaway spend | Minimise snippets, explicit provider allowlist and retention settings, no silent provider switch, bounded context and per-scope/global budgets. Stop when no eligible route exists. | Simulate provider policy denial, 429, timeout, malformed output and exhausted quota. Confirm visible fallback and bounded calls. |
| Secrets in logs, PRs or builds | Runtime secret store, least-privilege identities, separate test credentials, pinned CI actions and read-only permissions by default. | Seed distinctive strings, inspect logs, traces, exception reports and generated artefacts. Run pull requests without production secrets. |
| Incomplete deletion | Tombstone instantly, block reads and jobs, then idempotently remove objects, derivatives, chunks, points, checkpoints, exports and caches. Track completion per store. | Interrupt deletion mid-run, restore a backup into isolation, reapply deletion records, retry and verify zero retrievable artefacts. |

Initial pilot limits for testing are 10 MiB/file, 12 files/case, 50 PDF pages/file, 500 CSV rows, 20 MIME parts, depth 5, 20 MiB decoded text per case and 30 seconds per parse. Start the isolated parser at 256 MiB and profile realistic samples. Refuse excess before handing text to search or inference. No automatic OCR or attachment ingestion. Adjust from measurement and document changes.

[OWASP file upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) · [PDF memory and OCR limits](https://pypdf.readthedocs.io/en/latest/user/extract-text.html) · [OWASP prompt injection](https://genai.owasp.org/llm2026/llm012026-prompt-injection/) · [OpenRouter routing controls](https://openrouter.ai/docs/guides/routing/provider-selection) · [GitHub Actions security](https://docs.github.com/en/actions/reference/security/secure-use)

## What to record

- **Operational logs** use structured JSON with UTC time, severity, event name, service and version, trace and span IDs, request ID, opaque case/run ID where needed, stage, attempt, duration, outcome and safe error code. Log one terminal event per attempt. Emit INFO for normal transitions, WARN for recoverable degradation and ERROR for exhausted recovery or invariant failure. Alert an operator on suspected exposure immediately.
- **Product events** record who changed which revision, before/after references, decision and reason code. Restrict access and make the application writer append-only. Retention and controlled erasure still apply. Keep sensitive free text inside protected case data.
- **AI traces** record model/provider, prompt and parser versions, retrieved opaque IDs, token counts, latency, cache mode, estimated cost and validation outcome. Avoid hidden reasoning, prompts, raw output, document content, amounts, names, email addresses, signed links, cookies and tokens. Redact exception chains and disable verbose SDK tracing by default.
- **Metrics** use low-cardinality labels. Track time to review, oldest queued job, parse failures, stale index count, rejected claims, fallback rate, approval conflicts, purge failures and model cost. Keep tenant and case IDs out of metric labels.

[OWASP logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) · [OpenTelemetry log model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)

## Operational response

| Trigger | Immediate response | Recovery check |
|---|---|---|
| Foreign data or unapproved export | Disable affected routes, stop work, revoke access, preserve minimal restricted audit evidence. Notify incident owner. | Identify affected data and parties, follow agreed escalation, fix scope checks and replay isolation suite before restoring. |
| Qdrant unavailable or inconsistent | Mark degraded, use exact and lexical evidence only, suppress completeness claims dependent on missing search. | Rebuild from authorised manifests, compare point IDs/counts and retrieval probes, then switch generations. |
| Provider exhausted or unsafe output | Stop retries at budget. Preserve deterministic checks and reviewed material. | Probe with synthetic input, verify routing and validation, re-enable guarded traffic. |
| Failed migration, stuck jobs or lost storage | Pause writes, preserve event order and lease history. Roll back compatible application version or restore isolated backup. | Check manifests, decision uniqueness, deletion records and hashes before reopening. Record observed recovery time and lost work. |

### Private pilot entry

- [ ] Identify data owner, incident contact and authorised users. Agree purposes, consent or other applicable basis, allowed fields, providers, regions, retention, deletion, backups, response expectations and support channel in writing. Review current obligations with qualified advice. [MeitY commencement notification](https://www.meity.gov.in/static/uploads/2025/11/c56ceae6c383460ca69577428d36828b.pdf) · [Published rules](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf)
- [ ] Verify processor terms and exact provider retention, fallback, logging and training settings. Record the tested route or keep inference local/disabled. Confirm access revocation, encryption in transit and at rest, secret rotation and restoration drills.
- [ ] Assign an incident owner and a pause switch. Set approved retention for each store and backups, confirm purge timing, define recovery objectives and pass all negative tests with synthetic data. Record reviewer and date privately.

The [delivery plan](PLAN.md) records verification for implemented API controls. The private-pilot checklist remains a release requirement.
