# Brain — status

## Project goal clarified — 2026-12-08

Brian's north star is now documented as a model-independent, FNC-inspired cognitive
harness: a persistent Field, specialized Nodes and an integrative Cockpit, with
interchangeable LLM adapters serving language functions. Brain should retain
source-backed knowledge across models and sessions; models contribute candidate
knowledge but do not become the persistent source of truth.

This is an architectural research goal, not a claim that the current prototype is a
brain or that the FNC mapping is established fact. The current build is a SQLite
episodic/insight substrate with lexical recall, small local experiments and an initial
one-turn harness. A provider-neutral adapter contract currently has one loopback-only
Ollama implementation; specialist competition, executive arbitration, additional
providers and full TDA/bisociation remain unimplemented.

The canonical long-term sequence and cross-model handoff protocol are in
`ROADMAP.md`. Retrieval/procedure measurement is complete for the current small
fixture; the next milestone is the durable Field/session contract, not adding more
model or brain-region components.

## 2026-12-08 — M1 retrieval and procedure measurement

Added `retrieval_eval.py`, a deterministic labeled fixture with seven in-memory
source records and 18 queries: 12 development and six fresh held-out queries.
It reports top-3 precision/recall, negative and hard-negative false-positive rates,
and selects a threshold using development F1 only. It makes no model calls and does
not touch the ordinary SQLite ledger. The first six-query held-out set was inspected
before the tie-break rule was finalized, so those queries were moved into development
and were not used as the final held-out result.

On development, threshold 0.3 had the best F1 (0.80), with precision 0.857 and recall
0.75; one of two hard-negative queries still retrieved an irrelevant record. On the
fresh held-out queries, the current 0.3 threshold yielded precision 1.00, recall 0.50,
and F1 0.6667; it missed the provider-adapter and lexical-recall paraphrases. With no
threshold, held-out precision was 0.2143 and recall 0.75, with 11 false-positive
documents. The threshold therefore trades coverage for cleaner results in this
fixture; 0.3 remains a heuristic, not a generally validated setting. Run
`python3 retrieval_eval.py` to reproduce.

Repeated the four-arm procedure test with `gemma3:1b`, seed `20261209`, three
repetitions, and nine tasks per arm (run `transfer-cb9dd7b6399f`; 108 model calls).
Lexical and keyed retrieval found the procedure in 27/27 trials each. All four arms,
including direct instruction, scored 0/27 exact task accuracy; paired outcomes were
ties on all nine tasks. This is a bounded negative result for this model and synthetic
task set, not evidence that memory generally cannot help. Trial details and provenance
remain in the local append-only `data/brain.sqlite` ledger.

M1 exit gate is met: retrieval relevance and procedure application have separate
reproducible measurements, and no positive performance claim is supported. The next
roadmap milestone is M2, the durable Field/session contract.

## 2026-12-08 — Hermes Agent harness source review

Reviewed the public Hermes Agent source at commit
`224b75dce43c71dbe05ff3bb3ed8d6860d891b8e`. The source shows a mature agent harness:
provider-specific model client setup, a stateful turn loop, validated tool rounds,
durable session transcripts, and a lifecycle interface for memory providers. Tool-call
records are persisted before tools with side effects run. Memory recall and turn-sync
are provider hooks, with bounded asynchronous work and egress redaction.

Design inference for Brain: borrow these seams and durability rules, not Hermes's
product-scale surface. Keep Brain's Field as the source-backed SQLite ledger; define
small ModelAdapter, Node, Tool and Cockpit boundaries; normalize model responses
without giving models ownership of persistent knowledge. Recalled claims must retain
provenance and uncertainty instead of being treated as authoritative by default.

**Evidence boundary:** a temporary pinned checkout and virtual environment were used
for limited runtime checks. Hermes's local Ollama adapter completed a real localhost
request, but the full agent turn was rejected before inference because the available
model advertises 32K context and Hermes requires at least 64K. The modern CLI also
auto-started a gateway in the temporary profile; that exact process was stopped and
shutdown verified. No process remains running, no user Hermes profile was used, and
no Nous production graph or daemon was accessed. See
`docs/research-notes/2026-12-08-hermes-harness-review.md`.

**Follow-up:** the direct-instruction control and first vertical slice are now
implemented; see the dated entries below. Keep the next iteration on evidence quality:
the local model failed to apply even directly supplied procedures, and baseline
lexical recall can return weak matches. Do not add providers, tools, multi-Node
arbitration, gateways, plugins or background services until these limitations are
measured and the next step is explicit.

## 2026-12-08 — direct-instruction control

Extended `memory_transfer.py` with a fourth arm that places the human-authored rule
directly in the question, independently of memory retrieval. In run
`transfer-555f3f4df7ce` (seed `20261209`, one repetition, nine tasks per arm),
`gemma3:1b` scored 0/9 in all four arms. Lexical and exact-key retrieval each found
the rule in 9/9 trials; the direct-instruction arm had no retrieved memory. Sample
direct-instruction responses repeated the input values without applying the requested
transformation.

This weakens the hypothesis that retrieval alone explains the earlier transfer
failure. The observation is limited to one small local model and a synthetic task set;
it does not establish a general model or memory limitation. The run, questions,
responses, and neutral candidate summary are preserved in the local append-only
`data/brain.sqlite` ledger.

## 2026-12-08 — first Field–Node–Cockpit slice

Added `harness.py`: a provider-neutral `ModelAdapter` protocol, a loopback-only
Ollama implementation, one `LanguageNode`, and a Cockpit that runs exactly one turn.
The Cockpit commits the start event before inference, records failures explicitly,
and stores successful model output as a source episode with model/Node provenance.
It does not create an insight, execute tools or loop autonomously. Retrieved records
retain their IDs, status and provenance; the prompt treats them as context rather
than verified truth. Questions are limited to 12,000 characters; at most five memory
records are passed, each capped to a 2,000-character excerpt. Cockpit retrieval uses
a minimum lexical score of 0.3, a conservative heuristic rather than a semantic
relevance guarantee.

A real local call (`gemma3:1b`) returned `BRAIN_HARNESS_OK` and persisted
`turn-60ce2d746842` / `ep-ef62b85b7b`. The lexical retriever supplied five weakly
matched records for that unrelated sentinel prompt, prompting the threshold. A later
unrelated sentinel turn returned `NEBULA_BADGER` with zero recalled records and
persisted `turn-cea4e798a181` / `ep-d36dded592`. This confirms the adapter, bounded
turn and persistence path for these cases, not general reasoning or retrieval
quality; the threshold needs broader evaluation.

Validation: `python3 -m unittest -v test_brain.py` passes 22/22 tests. Pylance
reported no syntax errors in the changed Python files and verified all eight
`Brain.recall` call sites against the added optional score threshold.

## 2026-12-08 — procedure application transfer test

Added `memory_transfer.py` to compare three initial arms on new inputs governed by stored,
synthetic procedures: no memory, current lexical recall, and exact keyed lookup from
the procedural table. The isolated corpus contains three rules only; none of the nine
held-out input cases or their answers are stored. Each question was run three times
per arm with identical generation seeds within each task/repetition pair (81 model
calls total).

Run `python3 memory_transfer.py --repetitions 3`. For run `transfer-e17710d3abd9`:

- Retrieval succeeded in 27/27 lexical and 27/27 keyed-procedure trials.
- Exact task accuracy was 0/27 without memory, 0/27 with lexical recall, and 0/27
  with keyed procedure retrieval.
- Both memory arms tied the no-memory arm on all nine held-out cases. The task-cluster
  bootstrap intervals were degenerate at zero and provide no useful uncertainty
  estimate here.
- Sampled outputs show the model often copied inputs rather than applying the
  procedure; for reverse sorting it returned alphabetical rather than reverse
  alphabetical order.

Interpretation: retrieval quality was not the failure point in this run; the model
did not reliably execute the retrieved procedure. This is a bounded negative result
for one small model and synthetic task set, not evidence that memory never helps.
The benchmark script initially generated an overconfidently positive insight label
regardless of outcome. That node was rejected with an append-only feedback event, a
neutral candidate result was recorded, and the script now uses outcome-neutral
wording. Validation after the harness was added: 17/17 unit tests pass.

## 2026-12-08 — paired retrieval positive control

Added `memory_ablation.py`, a bounded paired test using six seeded synthetic facts.
It stores the fact corpus in a separate in-memory Brain instance, compares the same
`gemma3:1b` questions with and without retrieved evidence, holds the generation seed
constant within each pair, alternates arm order and records each response, retrieval
context, correctness and latency in the local append-only `memory_trials` ledger.
The evaluation summary and full task/trial payload are also preserved as a source
episode; the source corpus is not mixed into the project's ordinary memory.

Run `python3 memory_ablation.py --repetitions 3` to reproduce the experiment.
Observed run `memrun-d6091de2836d`, seed `20261208`:

- Brain retrieval hit: 18/18 with-memory trials.
- Exact answer accuracy: 18/18 with memory; 0/18 without memory.
- Paired accuracy difference: +1.00 across all six task items.
- Task-cluster bootstrap interval: [1.00, 1.00], degenerate because every one of
  only six synthetic tasks had the same outcome; this is not meaningful population
  uncertainty or proof of generalization.

This is a positive control for direct retrieval: when the exact answer is present in
Brain memory, the model can use it in this test. It is not evidence that memory
improves reasoning, coding, transfer, or real-world tasks. The finding is recorded as
a `candidate` insight, not promoted to verified. Unit tests: 16/16 pass.

## 2026-12-08 — insights before continuing

The completed two-arm pilot produced no performance claim and no reusable memory
procedure. The following insights are hypotheses, not verified facts:

- A plausible candidate can pass correctness and still fail the task, so model text
  is never promoted by plausibility alone.
- Memory is only useful if it changes held-out behavior. Lexical recall context
  produced essentially the same negative result as the no-memory arm.
- External evidence dominates candidate prose: correctness and timing determine
  `verified` or `discarded`, while source episodes and failed attempts remain.
- The small lexically retrieved context is insufficient evidence for a memory
  benefit. A future evaluation needs repeated trials, controlled prompts and
  held-out task outcomes.
- Independent code must remain fail-closed: AST filtering and subprocess limits
  are required even though they do not provide OS-grade isolation.
- In the first arm comparison, `gemma3:1b` produced loop implementations that passed
  correctness but ran at 0.190x and 0.188x of built-in `sum`; these timings are one
  noisy pilot run, not general model-performance measurements.

Decision: do not proceed to larger models, Nous adapters or broader retrieval claims
yet. Improve the experimental design and collect repeated, comparable evidence before
adding system complexity.

## 2026-12-08 — sandboxed model-code pilot

Extended `model_pilot.py` from fixed lambda-wrapper benchmarking to a local Ollama
candidate path with held-out controls:

1. Ollama candidates are JSON hypotheses with separate provenance.
2. Candidate code is accepted only as a single `candidate(values)` function.
3. The AST policy rejects imports, attributes, async functions and calls outside a
   small built-in allowlist.
4. Accepted code runs in a separate subprocess with timeout and CPU, file-size and
   address-space limits.
5. The same training and held-out integer ranges are compared against built-in `sum`.
6. Candidate generation is run once without recalled Brain context and once with
   lexical recall context; neither arm changes the test evidence.

The first two-arm run used `gemma3:1b`. Both arms produced loop-based implementations:
without Brain memory, median candidate time was 35.802 ms versus 6.814 ms baseline
(0.190x); with recall context, it was 36.378 ms versus 6.829 ms (0.188x). Both
implementations passed training and held-out correctness, but both failed the 5%
speedup gate and were recorded as `discarded`.

This is an iteration of the model/candidate integration, not evidence that retrieval
improves performance. Ollama also returned repeated/500 responses during iteration;
generation now retries once and has bounded generation options. Candidate procedure
text can be normalized to the isolated `candidate(values)` function when the model
returns code there instead of the requested `code` field.

Validation: 14/14 unit tests pass. The isolated pilot records source episodes,
candidate hypotheses, experiments and discarded evidence in the local SQLite database.

## 2026-12-07 — Autonomous overnight direction

Björn transferred the project for autonomous implementation and review. No Nous production graph or daemon will be accessed. The first built loop will be local and test-first:

1. Record a source episode for a concrete task.
2. Generate model hypotheses as candidates, with provenance and uncertainty.
3. Implement or propose at least one bounded candidate.
4. Run existing or focused tests plus measurable benchmarks.
5. Record outcomes and contradictions without deleting prior evidence.
6. Promote a candidate only to `verified` when tests and held-out checks pass.
7. Preserve failed attempts and promote recurring verified procedures as reusable insights.

The first pilot is not model fine-tuning or a background crawl. The next implementation target is the smallest executable cycle: candidate, experiment, evidence, verdict, and recall. A future bisociation cycle will combine two distant domains, but only external task outcomes may promote the synthesis.

## 2026-12-07 — executable verification loop

Added experiment and procedure ledgers to Brain. An experiment records episode, candidate, pass/fail verdict, tests, metrics, rationale, and an immutable event. A passing experiment promotes the candidate to `verified` and creates or updates a reusable procedure; a failing experiment changes the candidate to `discarded` and increments procedure failure evidence.

The CLI now supports `experiment` and `procedures`, and memory audits include experiment/procedure counts. Added two focused tests: verified candidates become procedures, discarded candidates retain failure evidence.

Validation: Python compilation passes; 8/8 unit tests pass. An isolated CLI pilot produced one verified Rust/CPU-hotspot procedure from one passing held-out test record. This proves the ledger loop, not cross-project generalization.

## 2026-12-08 — first local-model pilot

The local Ollama server and `gemma3:1b` are available. A first candidate request returned one valid JSON candidate: a lambda wrapper around `sum`, rather than the requested two candidates.

Isolated benchmark against 2 million training values and a 2 million held-out range:

- built-in `sum`: median 6.966 ms
- lambda wrapper: median 7.017 ms
- speedup: 0.993x
- held-out correctness: passed
- 5% performance gate: failed

Brain consequently recorded the candidate as `discarded`, not as a reusable procedure. This is the intended first negative local-model result: candidate generation can be wrong and test evidence must dominate prose.

Added `model_pilot.py` as a standard-library Ollama integration. It asks for JSON candidate descriptions and records them as hypotheses. Important boundary: generated code is not executed; the tested implementation is a fixed lambda wrapper around built-in `sum`. Validation after the error-handling test was added: 10/10 tests pass.

## 2026-12-08 — Ollama HTTP 500 stabilization

A prior pilot run reported `HTTPError: HTTP Error 500: Internal Server Error`. The server was subsequently available and `model_pilot.py` completed successfully with a correctly discarded candidate.

The integration now retries once and raises a descriptive runtime error containing the model name and Ollama HTTP status/body instead of only exposing urllib traceback text. The 500 case has a focused unit test. Validation: 10/10 tests pass.

## 2026-12-08 — documentation audit

Updated README and Research Note 001 to reflect the local Ollama integration, current 10-test suite, and the key pilot limitation: model-produced code is stored as candidate text but is not executed. The benchmark only tests a fixed lambda wrapper against `sum`; it does not demonstrate autonomous code synthesis or that memory improves a downstream task.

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
