# 003 · Include Qdrant and embeddings in release one

Accepted · 30 December 2026 · Owner's retrieval choice · [P1, P3, P6](../PLAN.md)

A PO reference is best resolved by identity. A buyer may describe a missing GRN without using the acronym. A full-context prompt is simple for small bundles. Lexical search reduces operating cost. MongoDB vector search could consolidate stores. Qdrant adds an independent index and explicit retrieval experiments.

**Decision.** Ship Qdrant and embeddings in the public release. Retain MongoDB for authoritative records and exact lookups. Evaluate dense retrieval against text and full-case baselines. MiniLM and rank fusion are initial candidates subject to validation.

**Consequences.** Budget for an encoder, filtered queries, index recovery and deletion. Release requires a working live vector path and a demonstrated outage fallback. Share both gains and regressions. Revisit the configuration after [paired evaluation](../evaluation.md) if quality, latency or memory regress.
