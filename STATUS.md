# Brain — status

## 2026-12-07 — GitHub remote integration

The public repository `https://github.com/wikstrom-bjorn/Brian` was verified. It contained unrelated `main` history, so it was merged with the local Brain history using an explicit merge commit. The README conflict was resolved in favor of the complete Brain documentation. The 6-test suite passes, and merge commit `ce35e77` was pushed to `origin/main`.

## 2026-12-07 — Nous-inspired memory stores

Studied and adapted isolated concepts from Nous's `MemoryStore` and field provenance model. Brain now has SQLite-backed working memory, semantic-fact support counts, and procedural source/domain statistics. Episode ingestion updates bounded working memory and procedural counters. Consolidation derives repeated typed relations into semantic facts with support counts and evidence references, while term-derived candidates remain hypotheses.

Expanded the automated suite to 6 tests. Added checks for bounded working-memory eviction, procedural source tracking, and support-weighted semantic consolidation. Syntax compilation and all 6 tests pass. No Nous production graph or daemon state was accessed for writes or reads.

## 2026-12-07 — first memory behavior tests

Added general episode and insight ingestion, lexical recall, domain consolidation, and a small retrieval benchmark command. Consolidation requires at least two episodes in the same domain and repeated terms, and emits only candidate hypotheses derived from source links.

First automated suite: 4 tests pass, covering source-preserving episode ingestion, feedback history, two-source consolidation, and rejection exclusion from recall. An isolated temporary database also passed 3/3 retrieval probes for database, provenance, and bisociation questions.

**Limit:** recall is a lexical overlap baseline. Consolidation is term repetition, not model synthesis or independent evidence. The suite measures memory substrate behavior only; it does not establish improved AI task performance.

## 2026-12-07 — first isolated prototype

Created a stdlib-only SQLite event/insight graph. Seeded one episode from the Björn/assistant discussion, one human seed insight and four assistant-derived candidate insights. Added traceable `contains_insight`, `elaborated_as`, `requires`, `constrains`, and `applies_to` edges. First cycle found 10 domain-pair hypotheses, all with τ=1.0 because the five domains are singleton, isolated nodes and therefore structurally indistinguishable under the simple H0/H1 proxy. This is a useful degenerate result: the score has no discriminative value at this scale. No synthesis was written and no candidate was confirmed.

**Limit:** The first cycle is a structural probe, not the full Nous TDA algorithm, not an LLM research loop, and not model training. The next step is an isolated adapter to Nous's existing bisociation implementation, then a bounded source-backed research run with human feedback. Runtime state is `data/brain.sqlite` and is ignored by git; the seed is reproducible with `python3 brain.py --db ./data/brain.sqlite seed`.

Added an explicit `feedback` command: `confirmed`, `rejected`, or `candidate` updates the current insight status and appends a `human_feedback` event with the previous status and note. Feedback does not delete the original episode or links.

## 2026-12-07 — Research Note 001 documented

Added `docs/research-notes/2026-12-07-memory-as-dynamics.md`, consolidating the architectural hypothesis, research context, Nous reuse audit, prototype and cycle results, limitations, and next experiment sequence. The note records that the first two cycles each returned 10 τ=1.0 candidate pairs because all five seed domains had identical singleton H0/H1 proxy profiles; no synthesis or confirmation occurred. It distinguishes the runnable SQLite prototype from the not-yet-built LLM research loop and full Nous TDA adapter. Documentation commit follows.
