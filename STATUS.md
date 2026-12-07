# Brain — status

## 2026-12-07 — first isolated prototype

Created a stdlib-only SQLite event/insight graph. Seeded one episode from the Björn/assistant discussion, one human seed insight and four assistant-derived candidate insights. Added traceable `contains_insight`, `elaborated_as`, `requires`, `constrains`, and `applies_to` edges. First cycle found 10 domain-pair hypotheses, all with τ=1.0 because the five domains are singleton, isolated nodes and therefore structurally indistinguishable under the simple H0/H1 proxy. This is a useful degenerate result: the score has no discriminative value at this scale. No synthesis was written and no candidate was confirmed.

**Limit:** The first cycle is a structural probe, not the full Nous TDA algorithm, not an LLM research loop, and not model training. The next step is an isolated adapter to Nous's existing bisociation implementation, then a bounded source-backed research run with human feedback. Runtime state is `data/brain.sqlite` and is ignored by git; the seed is reproducible with `python3 brain.py --db ./data/brain.sqlite seed`.

Added an explicit `feedback` command: `confirmed`, `rejected`, or `candidate` updates the current insight status and appends a `human_feedback` event with the previous status and note. Feedback does not delete the original episode or links.
