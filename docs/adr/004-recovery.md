# 004 · Version decisions independently of graph checkpoints

Proposed · 30 December 2026 · [P1, P4, P5](../PLAN.md)

A checkpoint can resume execution while a newer receipt or edit invalidates the intended action. An in-memory task would lose state on restart. Relying on a checkpoint alone makes authorisation, replay and concurrent decisions difficult to audit.

**Decision.** Persist the business state, decision event and pending work transactionally in MongoDB. Use durable LangGraph checkpoints for execution. Bind approval to a specific immutable packet and evidence revision. Keep the wait node free of side effects.

**Consequences.** The runner must reconcile interrupted work, respect lease expiry and refuse stale publication. Operate a transaction-capable deployment. Test crashes on both sides of the checkpoint boundary. Revisit the runner if measured backlog or unattended pilot work requires a dedicated queue. [Execution design](../architecture.md)
