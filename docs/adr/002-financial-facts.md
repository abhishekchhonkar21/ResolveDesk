# 002 · Keep comparisons deterministic

Proposed · 30 December 2026 · [P2–P5](../PLAN.md)

Supplier messages may express an exception indirectly. Exact line mappings, identifiers and money require reproducible checks. A rules-only approach misses paraphrases. Model-only reasoning makes amounts and approval conditions harder to reproduce.

**Decision.** Python compares verified typed operands with provenance. A constrained model interprets language and proposes an action. The server validates references, renders protected values and applies review policy. Insufficient evidence is a first-class result.

**Consequences.** We must encode supported units, grouping and rounding explicitly. Unsupported cases require review. Test extracted and gold inputs separately to locate failures. Revisit model-assisted matching only if labelled cases show enough unresolved mappings and a reviewer can verify each proposal.
