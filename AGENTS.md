# ResolveDesk working agreement

ResolveDesk helps a supplier investigate one stuck invoice, inspect the evidence and prepare a response for human review. Protect the accuracy of financial facts and the supplier's control over what gets shared.

## Always use Superpowers

Start every ResolveDesk conversation and task with `using-superpowers`, including research, documentation, questions and small changes. Read the current skill instructions and apply relevant skills before acting. Briefly explain which workflow is being used. If a required skill is unavailable, identify the gap explicitly. Never claim to have run a missing skill.

| Work | Superpowers workflow |
|---|---|
| New behaviour, requirements or design | Use `brainstorming` to explore the problem and alternatives. Confirm the design before implementation. Use `writing-plans` to turn agreed scope into testable tasks. |
| Implementation | Follow `using-git-worktrees` when isolation is needed. Use `executing-plans` for direct work or `subagent-driven-development` when delegation is authorised. Use `dispatching-parallel-agents` only for independent work. |
| Feature or fix | Use `test-driven-development`. For unexpected behaviour, start with `systematic-debugging`, establish a reproducible cause, then test the fix. |
| Review and completion | Use `requesting-code-review` for significant changes and `receiving-code-review` to evaluate feedback. Use `verification-before-completion` before reporting success. Use `finishing-a-development-branch` for integration. |

Respect the user's current scope, explicit decisions and higher-priority instructions. A skill never grants permission to publish, deploy, send messages, change accounts or expose data.

## Starting a task

1. Read [the live plan](docs/PLAN.md) for the active phase, next task, scope and exit criteria. Check `git status --short --branch` and inspect relevant changes. Preserve other contributors' work.
2. Read [product behaviour](docs/design.md) and the relevant [ADRs](docs/adr/README.md). Consult [architecture](docs/architecture.md), [security](docs/security.md), [evaluation](docs/evaluation.md) and [research](docs/research.md) as needed. The [blueprint](ResolveDesk_Project_Blueprint.md) is historical context. Resolve contradictions against current user direction and record material decisions.
3. Stay within the requested phase and task. Research and design requests produce documentation. Begin product implementation when requested. State any assumptions that change user-visible behaviour, cost, privacy or scope.
4. Define a small observable outcome and how to verify it. For a complex change, identify affected paths, interfaces, failure cases, dependencies and rollback before editing. Ask about consequential ambiguity that the repository cannot resolve.

## Git workflow

Use `abhishekchhonkar21/ResolveDesk` on GitHub and authenticate as `abhishekchhonkar21`. Verify the remote, identity, working tree and branch before publishing. Fetch current refs before branching or merging. If a shared branch has diverged, reconcile the history and rerun checks. Never force-push shared branches.

| Branch | Start from | Purpose and merge target |
|---|---|---|
| `main` | Production | Accept tested releases from `Release_x.y.z` only. |
| `develop` | Initially `main` | Integrate completed work. Use this branch whenever the team says “dev”. |
| `feature/<task>-<short-name>` | Latest `develop` | One branch per feature. Merge into `develop` after verification. |
| `fix/<short-name>` or `docs/<short-name>` | Latest `develop` | Isolate fixes, small upgrades and documentation. Merge into `develop`. |
| `Release_x.y.z` | Tested `develop` commit | Stabilise the selected scope, verify and merge into `main`. Preserve the capital R and underscore. |

1. Start each task on its own branch, for example `feature/p2-5-match-receipts`. Keep commits focused. Review the complete diff and run the relevant checks before merging. Use a merge commit for integrating work into `develop` and releases into `main` so GitHub retains the branch history.
2. After integrating a new feature, cut a release branch from the verified `develop` revision. Use a patch release for fixes or minor upgrades. Check the full change set since the last production version. A release includes everything reachable from the selected commit. Keep unrelated work out of the release.
3. Limit release-branch changes to stabilisation fixes and release notes. Retest the exact candidate after each change. Merge the latest verified candidate for the intended version into `main`. Record the production merge with an annotated `vX.Y.Z` tag. A deployment follows the authorisation and checks in the [delivery plan](docs/PLAN.md).
4. Sync `main` back into `develop` after release so release fixes reach future work. Fast-forward when possible. If development advanced, merge and verify both sets of changes. Confirm the intended remote refs after pushing.

### Version numbers

Use the last production version as the baseline. Increment the highest component affected and reset lower components to zero. Confirm the first version with the owner when cutting the first release. Documentation alone does not require a release.

| Change | Component | Example from 1.4.2 |
|---|---|---|
| Major product version | x | `Release_2.0.0` |
| New feature | y | `Release_1.5.0` |
| Fix or minor upgrade | z | `Release_1.4.3` |

### Commit and merge messages

- Write an imperative `type(scope): summary` subject describing the outcome. In the body explain the problem, the change and the checks actually run. Reference the relevant plan task, ADR or GitHub issue when available. Include migration or compatibility impact when relevant.
- Name the source, target and outcome in every merge subject. In the body summarise included work, verification results and any conflict resolutions. For a release include the version, changes since production, deployment considerations and rollback steps. Carry this context into the GitHub PR description and final merge message when using a PR.
- Keep messages searchable and safe for the public repository. Avoid generic messages such as “updates” or “merge branch”. Never include customer data, credentials or invented test results.

Example subjects

```text
feat(reconciliation): match partial receipts by PO line (P2.5)
merge(develop): integrate feature/p2-5-match-receipts into develop for partial deliveries
release(main): merge Release_1.5.0 into main with partial receipt matching
```

## Engineering standards

- Use Python 3.13 in the project `.venv`. Use the pinned dependency workflow when it exists. Keep runtime, CI and local checks aligned. Verify library capabilities and licences before committing to a dependency. Avoid adding infrastructure for hypothetical scale.
- Apply SOLID pragmatically. Separate parsing, comparison, retrieval, policy, persistence and presentation. Extend rules through focused functions with a shared result type. Keep implementations substitutable through contract tests. Define narrow interfaces for external systems and wire them at the boundary. Prefer composition and typed values over deep inheritance and generic repositories.
- Use explicit input and output types. Validate untrusted input at boundaries. Give public modules, classes and functions concise docstrings describing the contract, units, important errors and side effects. Document non-obvious invariants, especially rounding, replay and scope. Comments should explain why a choice matters.
- Use decimal arithmetic for money, explicit currency and units, timezone-aware UTC event timestamps and stable source identifiers. Preserve raw inputs and transformation history. Never silently coerce uncertain values, infer acceptance from dispatch or invent a missing fact.
- Keep async handlers responsive. Isolate expensive parsing and embedding work. Set timeouts, bounded retries, concurrency and cost limits. Make state transitions conditional and retriable. Protect against duplicate events, stale jobs and partially completed external writes.
- Implement the smallest change that passes a meaningful failing check. For a bug, reproduce the failure first. Exercise real adapters where isolation, transactions, restart, indexing or provider contracts matter. Use fakes for deterministic failure paths. Avoid live inference in ordinary CI.
- Keep UI states accessible and explicit. Include loading, empty, partial, denied, stale and recoverable error states. Evidence links must open the exact source. Label live, cached, degraded and replayed output accurately.

### Python and module design

- Use descriptive domain names and one vocabulary across schemas, storage and UI. Keep functions cohesive and side effects explicit. Prefer early returns, immutable domain values and local state. Avoid mutable defaults, hidden globals, circular imports, import-time I/O and speculative extension points.
- Keep the dependency direction inward. Routers translate HTTP, application services coordinate use cases, domain code owns invariants and adapters perform I/O. Share rules through a single implementation. Keep provider SDK types out of domain contracts.
- Use precise type hints, enums for closed states and typed schemas for persisted records and model outputs. Narrow unknown values at the boundary. Justify any type suppression at the line. Reject silent coercion, invalid ranges, non-finite numbers and ambiguous input.
- Use context managers for resources and application lifespan for pooled clients. Close streams, propagate cancellation and release leases safely. Catch specific exceptions, preserve causes, translate failures once at boundaries and return actionable safe errors. Avoid broad exception swallowing, debugging prints and duplicate error logs.
- Keep secrets outside source. Validate configuration at startup. Pin dependencies and commit lockfiles with dependency changes. Record compatibility, licence, resource cost and a reason for each material dependency.

### API, persistence and recovery

- Version contracts. Validate request and response schemas, reject unexpected write fields, document nullability and return stable error codes with a correlation ID. Apply request limits, scoped authorisation, bounded cursor pagination and deterministic ordering. Preserve existing clients or supply a migration.
- Use idempotency keys for commands and optimistic versions for changes. Check authorisation before replay. Atomically commit related state, audit events and pending jobs. Keep network calls outside DB transactions. Recheck lease ownership and revision before publishing. Design retries and cleanup for partial success.
- Bound retries with deadlines, exponential backoff and jitter. Retry transient failures only. Respect rate limits and cancellation. Make degraded behaviour visible. Avoid unbounded queues, request fan-out, full collection scans and per-row database calls. Document index and migration plans for new query patterns.
- Plan additive, backwards-compatible schema evolution. Validate migrations on representative older records, test restart and rollback, and backfill in resumable batches. Require an explicit decision before destructive migrations.

### Evidence and AI

- Store the source version, location, raw value, parse method and review state for each fact. Preserve manual corrections as events. Distinguish absence in the inspected files from a claim that something never occurred. Show contradictions and request clarification when evidence is insufficient.
- Keep exact identifiers, arithmetic, authorisation and state transitions deterministic. Validate claim references against the current manifest. A real citation still needs to support the claim. Reject unsupported critical values. Use controlled actions and limit model steps, context, retries and spend.
- Version model, provider, prompts, schemas, rules, embeddings, chunking and retrieval configuration. Filter before search and revalidate after retrieval. Isolate cache keys by scope, revision and configuration. Never mix incompatible vector generations.
- Keep graph state small, serialisable and reference-based. Isolate interrupts from side effects. Test replay, duplicate decisions, new evidence while paused and stale output after a restart. Preserve a usable deterministic fallback when a service fails.

### Frontend and test discipline

- Use strict TypeScript for the planned UI. Keep API types aligned with OpenAPI. Server decisions are authoritative. Preserve unsaved edits through recoverable errors, prevent accidental repeat submissions and show stale data clearly. Never optimistically mark an approval complete.
- Use semantic HTML, keyboard access, visible focus, labelled controls and text equivalents for status. Escape untrusted content. Keep secrets and raw evidence out of URLs, client analytics and persistent browser storage.
- Follow red, green, refactor for behaviour changes. Assert observable outcomes. Cover ordinary, boundary, missing, invalid, duplicate, concurrent, unauthorised and recovery paths as applicable. Control clocks, IDs and randomness in tests. Avoid timing sleeps and shared mutable fixtures. Never weaken assertions to obtain a passing build.
- Run property or parameterised checks for money, grouping, rounding, row order and duplicates. Verify real MongoDB transactions, filtered Qdrant retrieval, restart and tenant isolation through integration tests. Verify critical user journeys through the browser. Keep evaluation labels outside model inputs.

## Trust and operations

- Keep public inputs synthetic and controlled. Never commit credentials, real invoices, résumés, private discovery notes or unredacted traces. Supplier files require the private pilot controls. Treat every uploaded string, retrieved passage and model response as untrusted data.
- Verify authority on the server. Scope database, vector, object, cache and checkpoint access to the authorised workspace and case. Recheck immediately before publishing a result or releasing an export. Never expose a general execution, payment or message-sending tool to the model.
- Require separate approvals for supplier summary, buyer evidence summary and buyer email. Bind approval to audience, exact output and current revision. Shared evidence or action changes invalidate all dependent approvals. The MVP only prepares files for a person to deliver.
- Follow the [logging contract](docs/security.md). Correlate structured logs with request, trace, run and stage IDs. Record safe error codes, attempt counts, timing and model usage. Keep operational logs separate from product events. Never log source text, prompt bodies, private reasoning, personal data or credentials.
- Emit structured events at business transitions and I/O boundaries. Use UTC timestamps, service version, severity, outcome and duration. Use INFO for expected outcomes, WARN for recoverable degradation and ERROR for failed operations. Redact exception chains. Keep high-cardinality identifiers out of metric labels. Test redaction with synthetic sentinel values.

## Finishing a task

- Run the narrow checks first, then the impacted regression suites. When configured, check Ruff format and lint, types, pytest, frontend checks, browser walkthrough and relevant evaluation slices. Use the actual scripts in the project. Record commands, failures, skips and remaining risks. Planning-only changes need a link, consistency and diff review.
- Review the diff for unrelated work, secrets and accidental generated files. For changed behaviour update the owning design, tests and relevant API or setup instructions. For a durable trade-off write or supersede an ADR. For model, prompt, rule or index changes record comparative results and failure examples.
- Update [the plan](docs/PLAN.md) with completed task IDs, evidence, blockers and next action. Check off only verified outcomes. Use evidence for claims of quality, performance and readiness. Keep durable policies here, task progress in the plan and implementation facts in the relevant reference documents.
- After each completed task, add a short interview note to `user understanding.md` in the owner's main checkout. Use simple language to explain what we did, the challenge, the idea and the approach. Include an example or a short practice answer when helpful. Keep the file Git-ignored and use synthetic or public examples.
- Record ideas and deferred fixes in [future scope](FUTURESCOPE.md). Reuse existing IDs for related findings. Keep release blockers in the active plan and link scheduled items to their task IDs.
- Follow the [Git workflow](#git-workflow) for branch selection, commit messages, integration and releases.
