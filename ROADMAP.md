# Brain — Long-term roadmap

- **Updated:** 2026-12-08
- **Audience:** any model, agent, or contributor continuing this repository
- **Purpose:** a durable, evidence-led sequence for building Brain as a
  model-independent Field–Node–Cockpit harness. This roadmap is the canonical plan;
  `STATUS.md` records new observations and points to the current next step.

## North star

Brain is intended to provide persistent, source-backed state and bounded cognitive
processes around replaceable language models:

- **Field:** durable episodes, claims, procedures, relations, status, and provenance.
- **Nodes:** bounded specialist operations that consume explicit evidence and return
  traceable candidate results.
- **Cockpit:** a controlled workspace that selects and combines Node results, keeps
  the turn bounded, and decides what is recorded or acted on.
- **Model adapters:** provider-specific transport behind a small interface. Changing
  the model must not erase the Field or transfer unverified model prose as knowledge.

The FNC and brain-region language is a design vocabulary, not a claim that Brain
reproduces biology or is conscious. The measure of progress is reliable, measurable
changes in held-out behavior—not graph size, model eloquence, or anatomical analogy.

## Verified starting point

As of 2026-12-08:

- The project uses Python's standard library and a local SQLite database. Runtime
  state under `data/` is ignored by git.
- `brain.py` records source episodes, insights, typed edges, feedback events,
  experiments, procedures, and memory trials. `Brain.recall` is lexical overlap, not
  semantic retrieval.
- `harness.py` is a first, one-turn Field–Node–Cockpit slice. It has a provider-neutral
  `ModelAdapter` protocol, a loopback-only Ollama adapter, one `LanguageNode`, bounded
  input/context, and append-only start/success/failure events. Model output is stored
  as a provenance-labeled episode; it is not automatically promoted to an insight.
- The Cockpit's lexical score threshold (`0.3`) is a conservative heuristic, not a
  validated relevance measure. It has suppressed weak matches in a small local probe.
- A procedure-transfer run retrieved stored rules in 9/9 lexical and 9/9 keyed trials,
  while the tested `gemma3:1b` scored 0/9 in all four arms, including direct
  instruction. This is a small synthetic observation, not a general model or memory
  conclusion. See `STATUS.md` and `memory_transfer.py`.
- Hermes Agent has been reviewed as a design reference. Its full agent turn was not
  verified with the installed model because its context window was below Hermes's
  stated minimum. See
  `docs/research-notes/2026-12-08-hermes-harness-review.md`.

These are baseline observations, not proof of general capability. Preserve their
limits when explaining or extending the project.

## Non-negotiable design rules

1. **Keep experiments local and isolated.** Never read or write Nous's production
   graph. Do not crawl a computer, start a daemon/service, fine-tune a model, or fetch
   a new large model without a separate explicit decision.
2. **Preserve provenance.** Source episodes and event history are append-only.
   Feedback can change current status, but must not delete the source or prior events.
3. **Separate evidence from hypotheses.** Model-generated claims, summaries and
   bisociations remain candidates until independent support or human review.
4. **Measure behavior.** Use held-out tasks and explicit baselines. Retrieval hits,
   plausible prose, and passing one synthetic example do not prove useful memory.
5. **Keep model ownership separate.** A model adapter may generate or interpret;
   the Field owns persistent state and status.
6. **Bound each iteration.** Start with one local path and a small number of tests.
   Add a subsystem only when an observed limitation and a measurable acceptance gate
   justify it.
7. **Stay dependency-light.** Use Python standard library and SQLite until evidence
   shows a specific need for more.

## Milestones

There are no calendar estimates: gates depend on evidence, not elapsed time. Only one
milestone is marked **NEXT**. Update the status here and in `STATUS.md` when work
changes the evidence or gate.

### M0 — Runnable local harness slice — COMPLETE

**Result:** one bounded local model turn crosses adapter, Node, Cockpit and Field
boundaries; success and failure are recorded; model output keeps model/Node provenance.

**Acceptance evidence:** `harness.py`, its focused tests, and at least one successful
local Ollama turn. The current slice has no tools, multi-Node arbitration, or
autonomous loop. Do not interpret its successful sentinel response as evidence of
reasoning quality.

### M1 — Validate retrieval and procedure application — COMPLETE

**Question:** when Brain supplies memory, is it relevant, and does it change
task-level behavior?

Work in this order:

1. Build a small labeled retrieval set with relevant, irrelevant, and hard-negative
   queries. Keep source records and query/expected-ID pairs in a dedicated local test
   fixture, not in ordinary project memory.
2. Measure top-k precision and recall on a development split and a held-out split.
   Compare current lexical retrieval and the Cockpit threshold. Select or remove the
   threshold using development evidence; do not tune against the held-out results.
3. Extend the procedure-application comparison with repeated, paired trials and
   fixed task seeds. Preserve the four arms: no memory, lexical recall, keyed
   procedure, and direct instruction. Report exact task accuracy, retrieval hits,
   errors, and per-task outcomes.
4. Run against a model already available in the approved local environment. If the
   direct-instruction arm still fails, report that as a model/task limitation and
   stop attributing the result to retrieval. Do not download or select another model
   without an explicit decision.

**Exit gate:** a reproducible report distinguishes retrieval quality from procedure
application for the tested model and task set. The gate does not require a positive
memory result. Any threshold is documented with its evaluation set and limitations.

**Result — COMPLETE (2026-12-08):** `retrieval_eval.py` provides seven in-memory
source records and 18 hand-labeled queries: 12 development and six fresh held-out
questions. An initially inspected six-query held-out set was reclassified as
development before the final hold-out evaluation. Threshold selection uses
development F1 only. At the current 0.3 Cockpit threshold, development
precision/recall were 0.857/0.75 (F1 0.80); fresh held-out precision/recall were
1.00/0.50 (F1 0.6667), missing two relevant paraphrases. With no threshold,
held-out precision/recall were 0.2143/0.75, with 11 false-positive documents. One
of two development hard negatives still retrieved an irrelevant record. Keep 0.3 as
a heuristic only; this small fixture does not establish a general threshold.

The paired procedure experiment ran `gemma3:1b` for three repetitions over nine
tasks and four arms (run `transfer-cb9dd7b6399f`, 108 calls). Lexical and keyed
retrieval each hit 27/27 times, while all four arms scored 0/27 exact task accuracy;
all nine paired task outcomes were ties against no memory. The gate is met as a
bounded, reproducible negative result; no memory benefit is claimed. Trial history is
preserved in the local, ignored SQLite ledger. Details and limits are in `STATUS.md`
and Research Note 001.

### M2 — Durable Field and session contract — NEXT

**Goal:** make multiple turns resumable without conflating conversation history,
source evidence, and derived knowledge.

- Define stable session and turn identifiers, ordered message events, model/adapter
  identity, Node identity, retrieved evidence references, and failure state.
- Keep original user input and model output replayable. Store exact retrieved
  excerpts or immutable source references used for each response.
- Add explicit schema migration/version handling before changing SQLite structure.
- Keep model-generated answers as episodes; require a separate supported transition
  to create or revise an insight.

**Exit gate:** tests prove a session can be closed and resumed with ordered history,
provenance, and prior failures intact; migrations preserve existing data; replaying a
turn does not silently overwrite the original.

### M3 — Prove adapter interchangeability — PLANNED

**Goal:** demonstrate that a model can be replaced while Brain's state and interfaces
remain stable.

- Keep the adapter contract small: request, response, model identity, bounded
  generation settings, latency, and explicit transport/parse errors.
- Use a fake adapter for deterministic tests. Add a second real adapter only when a
  local model or provider and its access method are explicitly available.
- Keep credentials out of source, prompts, event payloads, and committed test data.
  Default automated tests must not require network access.
- Record model-specific capabilities and context limits as metadata; do not assume
  equal context windows or identical tool/structured-output behavior.

**Exit gate:** the same saved Field/session can be used by two adapters in controlled
tests without data migration or loss of source links. A no-memory baseline is retained
when measuring model changes.

### M4 — Define specialist Node contracts and bounded Cockpit routing — PLANNED

**Goal:** move from one general Node to explicit specialist operations without
creating an uncontrolled agent swarm.

- Specify a typed Node input/output contract. Results include evidence references,
  assumptions, uncertainty, status, and resource usage.
- Nodes return candidate results and do not directly promote claims or mutate Field
  status.
- Add one additional Node for a concrete tested need. Keep routing explicit and
  sequential at first; define a maximum Node/model-call budget per turn.
- Let the Cockpit record why a Node was selected, compare its result with the
  baseline, and preserve disagreements rather than forcing consensus.

**Exit gate:** a small held-out task set shows when the additional Node helps, hurts,
or abstains; all routed calls and outputs are auditable; the single-Node baseline
remains runnable.

### M5 — Add tools only for a concrete use case — DEFERRED

**Goal:** permit bounded actions without making model output equivalent to authority.

- Define a registry of allowed tools with typed argument schemas, effect categories,
  timeouts, and explicit permission requirements.
- Validate tool name and arguments before execution. Persist the requested and
  authorized action before any side effect. Record result or failure afterward.
- Require human approval for external, destructive, or irreversible actions.
- Start with fake tools in tests. No background workers, open-ended loops, or broad
  computer access in this milestone.

**Entry gate:** a specific user task cannot be completed through read-only,
human-mediated steps. The user approves the precise tool and effect boundary.

**Exit gate:** invalid and unauthorized calls fail closed; event history is complete;
tests show the tool cannot exceed its declared scope.

### M6 — Improve memory lifecycle and evaluate FNC-inspired synthesis — PLANNED

**Goal:** improve how Brain consolidates, revises, and retrieves knowledge while
keeping the result source-backed.

- First make provenance, status, conflict, and revision semantics explicit in the
  Field. Preserve source material when insights change.
- Only then evaluate consolidation, forgetting/staleness, and replay using a local
  corpus with known ground truth and contradictory examples.
- If reusing Nous's TDA/bisociation implementation, use an isolated adapter and local
  copy. Compare against the current simple graph-profile proxy on non-degenerate
  data; do not access the production graph.
- Treat every generated relation or bisociation as a hypothesis. Require external
  task evidence or human review to promote it.

**Exit gate:** the method beats a clearly stated simple baseline on predeclared
held-out tasks, or the negative result and failure mode are recorded. No claim follows
from graph growth alone.

### M7 — Validate cross-model knowledge transfer — PLANNED

**Goal:** test the central claim that explicit, traceable Brain knowledge can help a
different model than the one that produced it.

- Use model A to produce candidate knowledge; require provenance/status review before
  it enters the reusable Field.
- Test model B on held-out tasks with and without the same Field evidence. Include
  model B without memory and, where possible, model A with/without memory.
- Measure factual and procedural tasks separately. Keep training examples, retrieved
  items, and held-out answers disjoint.
- Report per-task outcomes, paired differences, uncertainty, prompt versions, model
  versions, and all failed attempts.

**Exit gate:** repeated held-out results support a bounded, reproducible transfer
claim. This validates explicit knowledge transfer only; it does not transfer model
weights or establish general intelligence.

### M8 — Multimodal/world-model research — DEFERRED

Perception, action, simulation, sleep-like consolidation, and any continuous
environment are research extensions, not prerequisites for the current harness.
Start one only when there is a specific task, a selected local data source or
environment, a safety boundary, and an evaluation protocol. No ambient monitoring,
background crawl, daemon, or continuous sensor access is implied by this roadmap.

## Handoff protocol for any model

At the start of a work session:

1. Read `STATUS.md` first, then `AGENTS.md`, then this roadmap. Read the relevant
   research note and source files for the selected milestone; do not rely on
   conversation history alone.
2. Check `git status` and the latest commit. Preserve existing user changes.
3. Choose the single milestone marked **NEXT**. If the request changes scope, follow
   the user's request but update the roadmap and status so the next model can see the
   decision.
4. Implement the smallest testable step. Use a focused test first, then the relevant
   regression suite. Do not add a dependency without a demonstrated need.
5. Keep observations, hypotheses, and decisions distinct. Record run IDs, model/task
   versions, metrics, and limits; never convert a failed or generated claim into a
   fact by wording alone.
6. Before ending, update `STATUS.md`; update this roadmap only if milestone state,
   acceptance evidence, or next priority changed. Preserve source episodes/events.
7. Follow `AGENTS.md` for commits and safety boundaries. Push only when the user asks.

## When to call the project successful

The long-term goal is not to imitate every human brain function. Brain is succeeding
when a replaceable model can use a persistent, auditable Field through bounded
specialist operations, retain useful knowledge across sessions and model changes,
and measurably improve predeclared held-out tasks without losing provenance or
silently promoting unsupported claims.
