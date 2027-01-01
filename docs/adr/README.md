# Architecture decision records

Use one numbered record per consequential choice. Link the affected task, alternatives, decision, consequences and evidence that could change it. **Accepted** records capture the owner's direction. **Proposed** records are working assumptions for review. Acceptance records intent. Delivery evidence belongs in the [plan](../PLAN.md).

| Record | Status | Affects |
|---|---|---|
| [001 · Release boundary](001-release-boundary.md) | Accepted | P0, P6, P7 |
| [002 · Financial facts and language](002-financial-facts.md) | Proposed | P2–P5 |
| [003 · Qdrant in release one](003-retrieval.md) | Accepted | P1, P3, P6 |
| [004 · Decisions and recovery](004-recovery.md) | Proposed | P1, P4, P5 |
| [005 · Synthetic demo scope](005-synthetic-demo-scope.md) | Accepted for P0 planning | P0–P6 |
| [006 · Synthetic staging and resource budget](006-synthetic-staging-budget.md) | Proposed | P1.4, P3.4, P6.3 |

When a choice changes, create the next numbered record and mark the old one superseded with a link and date. Preserve the original reasoning. Update the relevant tests, threat scenarios, design and plan in the same change.
