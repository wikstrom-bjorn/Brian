# Brain Research Note 001 — Memory as Dynamics, Not a Store

**Date:** 2026-12-07  
**Status:** Exploratory prototype; no learning or performance claim established  
**Project:** Brain  
**Origin:** Discussion of *The Larynx Problem*, Nous, and human-inspired AI memory

## Research question

Can an AI system develop useful, traceable memory when it preserves experiences as episodes, forms reusable insight nodes from them, links those insights, and revises their standing through feedback over time?

The motivating idea is that an episode, a database row, or a file can carry a memory trace, but is not by itself memory in the functional sense. Here, memory is provisionally operationalized as a persistent change caused by prior experience that can later be reactivated, revised, and shown to alter future system behavior. This is a research hypothesis, not a result.

## Architectural proposal from the discussion

1. **Episode:** preserve the source experience as a stable reference with an ID, timestamp, origin, and content. Do not replace it with its extracted insights.
2. **Insight:** represent a reusable claim, question, hypothesis, decision, or rule as its own node. Give it a status and provenance; do not silently treat every extraction as fact.
3. **Typed links:** state how insights relate: `supports`, `contradicts`, `derived_from`, `elaborates`, `requires`, `supersedes`, or `bisociates`. A link must point back to its source episode or evidence.
4. **Feedback and revision:** confirmation, rejection, and correction change the current standing of an insight while preserving the original episode and an append-only event history.
5. **Behavioral test:** the network counts as useful memory only if it changes performance on later, held-out tasks in a measurable way.

The user proposed beginning with a single seed insight (“I am Björn; you are the beginning of an AI brain”), then giving the system a tightly scoped research task and observing how its knowledge and associations develop. A local computer could eventually provide an environment of observations, but the first experiment should use a bounded, selected corpus rather than crawl a whole home directory.

## Relation to *The Larynx Problem*

The project treats the language model as a language-producing resource and asks whether a separate, persistent cognitive substrate can supply continuity, epistemic state, and experience-dependent change. This preserves the paper's architectural motivation while leaving the empirical question open: a graph, event log, or biological analogy does not demonstrate cognition by itself.

The working distinction is:

- **Representation:** what traces and relations persist.
- **Dynamics:** how experience activates, strengthens, revises, or suppresses those traces.
- **Behavior:** whether those changes affect later decisions or problem solving.

All three need to be observable in an experiment. A growing graph alone only demonstrates accumulation.

## Research context reviewed on 2026-12-07

Additional 2025–2026 preprint evidence reviewed on arXiv:

- Pink et al.'s 2025 position paper identifies instance-specific context, temporal structure, contextual retrieval, single-shot learning, and interleaved experience as properties of episodic memory for long-term LLM agents. It is an abstract-level and full-abstract review, not an independently reproduced task result. [arXiv:2502.06975](https://arxiv.org/abs/2502.06975)
- AriGraph proposes graph world models with episodic memory for agent learning. This supports separate event traces and structured reuse, but does not establish a universal memory architecture. [arXiv:2407.04363](https://arxiv.org/abs/2407.04363)
- 2026 work on memory consolidation, forgetting, trustworthy updates and sleep-inspired replay suggests that lifecycle operations are as important as storage. Results are preprint and task-specific; they motivate explicit update, stale-data and conflict mechanisms in Brain. [Mela](https://arxiv.org/abs/2605.10537), [Learning to Forget](https://arxiv.org/abs/2603.14517), [TRUSTMEM](https://arxiv.org/abs/2606.25161), [FadeMem](https://arxiv.org/abs/2601.18642)
- A 2026 agent-memory survey calls for persistent storage, retrieval, update, consolidation and dynamic lifecycle governance, consistent with treating the Brain project as a complete system lifecycle rather than a vector store. [arXiv:2606.24775](https://arxiv.org/abs/2606.24775)

Recent work supports investigating individual mechanisms, but does not establish a complete artificial brain:

- Pan et al.'s CLS implementation separates fast episode-specific storage from slower consolidation into shared model weights. The eLife reviewed-preprint assessment describes the technical evidence as convincing while saying support for the biological parallels remains incomplete. [Reviewed preprint and assessment](https://elifesciences.org/reviewed-preprints/112891v1)
- *Human-Inspired Memory Architecture for LLM Agents* proposes consolidation, forgetting, maturation, reconsolidation, entity graphs, and multi-cue retrieval. Its reported 97.2% retention precision and 58% store reduction apply to a repeated VS Code issue stream; on the reported LongMemEval M-tier at 200K tokens, accuracy was 70.1% versus 71.2% for raw retrieval, with overlapping confidence intervals. It is an arXiv preprint, and the results are task-bounded. [arXiv:2605.08538](https://arxiv.org/abs/2605.08538)
- The 2025 episodic-memory review argues that episodic memory should be studied together with semantic memory and working memory, rather than as an isolated store. [Dong et al., *Trends in Cognitive Sciences*](https://doi.org/10.1016/j.tics.2025.06.016)
- The November 2026 survey groups LLM memory work into nonparametric memory, parametric memory, and memory for agent evolution. It treats cognitive-science categories as conceptual vocabulary and evaluation as a separate cross-cutting layer. [Han et al., *Learning to Remember*](https://doi.org/10.1007/s44336-026-00044-1)

These papers motivate mechanisms and evaluation questions; they do not show that combining those mechanisms yields human-like cognition.

## What was implemented and run

### Update: local model and experiment loop, 2026-12-08

Brain now includes an Ollama adapter in `model_pilot.py` and an experiment ledger that records test results, metrics, and a `verified`/`discarded` verdict. The local `gemma3:1b` model was called successfully. It returned one candidate despite being asked for two.

The candidate was a lambda wrapper around Python's built-in `sum`. The pilot stores the model's candidate text but does **not** execute model-generated code. It compares a fixed lambda-wrapper implementation against `sum` on held-out integer lists. One recorded run measured median 6.966 ms for `sum` and 7.017 ms for the wrapper (0.993x); correctness passed, but the 5% speedup threshold failed. Brain marked the candidate `discarded`, not as a reusable procedure. Subsequent runs produced similar non-improvements.

The pilot proves that local inference, experiment recording, and a fail-closed verdict can be wired together. It does not show that Brain improves model behavior, that the model can safely write code, or that a performance difference generalizes. Timing at this scale is preliminary and requires more controlled benchmarking before drawing language-performance conclusions.

### Update: sandboxed code and memory-arm pilot, 2026-12-08

`model_pilot.py` now asks Ollama for candidate descriptions and Python implementations,
then applies a candidate AST policy before subprocess execution. Imports, attributes,
async functions and calls outside the built-in allowlist are rejected. The child process
has CPU, file-size and address-space limits and a timeout. This is fail-closed
candidate experimentation, not a claim of OS-grade isolation.

The pilot has two arms: one candidate request without recalled Brain context and one
with lexical recall context. The arms use the same training and held-out ranges and
the same 5% speedup gate. On 2026-12-08, `gemma3:1b` returned loop implementations in
both arms. The no-memory implementation measured 35.802 ms against a 6.814 ms `sum`
baseline (0.190x); the memory-context implementation measured 36.378 ms against
6.829 ms (0.188x). Both passed training and held-out correctness and both failed the
speedup gate, so both were recorded as discarded.

The result confirms that retrieved lexical context did not make this candidate better
and does not establish a memory benefit. It also shows that candidate generation can
produce plausible but slow code and that external evidence dominates the model text.

## Pilot insights before continuation

The following insights document what is known and what remains speculative after the
first two-arm pilot:

1. **Plausibility is not evidence.** The loop candidates were valid implementations
   and passed held-out correctness, but failed the task-level 5% speedup gate.
2. **Memory benefit requires behavioral change.** The no-memory and recall-context
   arms both discarded their candidates. Lexical recall did not improve held-out
   performance in this run.
3. **Failures are data.** Discarded experiments remain linked to their source episodes
   and candidate text; the ledger does not erase or rewrite failed provenance.
4. **One timing run is not a benchmark.** The observed 0.190x and 0.188x ratios need
   repeated warm/cold trials and confidence bounds before use as model or memory
   conclusions.
5. **Safety must precede broader synthesis.** AST policy and subprocess limits enable
   bounded execution, while true platform isolation remains a separate concern.
6. **The first infrastructure objective has been reached.** Candidate generation,
   isolated execution, held-out evidence, memory-arm comparison and discard promotion
   now work together. The next objective is stronger experimental design, not feature
   expansion.

These insights are candidates stored in Brain when the pilot was documented. They must
not be interpreted as confirmed facts until repeated external-held-out evidence passes
a preregistered gate.

### Update: paired retrieval positive control, 2026-12-08

`memory_ablation.py` now tests direct use of recalled evidence rather than asking
whether lexical memory makes an already-optimal Python primitive faster. It creates
six deterministic synthetic facts in an isolated in-memory Brain corpus, asks the
same local model paired questions with and without the recalled fact, holds the Ollama
generation seed constant within each pair, alternates arm order, and saves each trial
to the append-only `memory_trials` ledger. The full fact/task/trial record is retained
in a local source episode; this synthetic corpus is not mixed into normal project
memory.

Run `python3 memory_ablation.py --repetitions 3`. For run `memrun-d6091de2836d`,
`gemma3:1b` answered 18/18 correctly with memory and 0/18 without; lexical retrieval
selected the correct source in all 18 with-memory trials. This is the expected
positive-control result: the harness and model can use exact retrieved facts.

It is **not** evidence of improved reasoning, coding, transfer, or performance on
natural tasks. There were only six synthetic task items, repeated three times. The
task-cluster bootstrap interval was [1.00, 1.00] because every item had the same
outcome; that degenerate interval does not establish population uncertainty. The
finding is recorded as a candidate insight, not verified knowledge. Next, build a
larger, varied held-out task set where stored procedures or facts must be applied,
not copied verbatim, and compare retrieval methods under the same paired protocol.

A first local prototype was created in `/home/bjorn/Work/Projects/Brain` using Python's standard library and SQLite. Runtime state is isolated at `data/brain.sqlite` and ignored by git.

The seed stores one concise episode representing the discussion, one human seed insight, and four assistant-derived candidate insights:

- episodic source and reusable insight are distinct;
- feedback changes an insight's current standing while preserving history;
- bisociation produces hypotheses, not evidence;
- a bounded local environment could provide observations.

Nine typed links make the seed and candidate structure traceable. The database uses an append-only `events` table for node creation, links, cycles, and feedback. The `feedback` CLI supports `confirmed`, `rejected`, and `candidate`; it updates current status and appends the previous and new status to the event history.

**Actual run:** seed episode `ep-84573528fc`; first cycle `cycle-1ea96b1b4f`; follow-up cycle after adding feedback support `cycle-d7f5c1c118`. Each cycle found 10 possible cross-domain pairs, all at τ=1.0. Each of the five insight domains had one isolated node, so every domain profile was identical: H0 proxy 1, H1 proxy 0. This is a degenerate result: the score has no discriminative value for this seed. The cycle recorded hypotheses only; it generated no semantic bridge, wrote no synthesis as knowledge, and confirmed nothing.

The prototype's H0/H1 values are simple graph-profile proxies using the same weighted similarity idea as Nous's TDA bridge score. They are **not** persistent-homology values computed from embeddings and are **not** the full Nous bisociation pipeline. A feedback transition from candidate to rejected was exercised in a throwaway scratch database; no candidate was marked rejected in the project database.

## Reuse audit of Nous

Useful components to study or adapt in isolation:

- `src/nouse/field/surface.py`: SQLite/NetworkX graph, temporal validity, provenance classes, derived relation links, scopes, dormant concepts, and fast/slow relation-strength fields.
- `src/nouse/memory/store.py`: episode capture, working memory, and consolidation. Its current episode store is separate JSONL and saves a text excerpt, so it is not yet a unified source-to-insight event model.
- `src/nouse/field/bridge_finder.py`, `src/nouse/field/surface.py::bisociation_candidates`, and `src/nouse/tda/bridge.py`: candidate generation and TDA similarity; adapt only behind an isolated database boundary.
- `src/nouse/kernel/brain.py`: residual `w/r/u` state as a possible later dynamics experiment; it is a separate implementation and is not integrated into the main field pipeline.

Do not import the whole daemon, global workspace, limbic stack, visualization, or production graph into the first experiment. The Nous results ledger currently reports no complete, independently scored run establishing a general improvement over a bare model. The new project must test behavioral change rather than infer success from graph growth.

### Update: procedure-application transfer test, 2026-12-08

`memory_transfer.py` compares three arms on held-out inputs governed by three
synthetic rules: no memory, current lexical recall, and exact procedure-key lookup.
The isolated corpus stores rule descriptions only, not the nine input cases or
answers. Each case was asked three times per arm with the same model seed across each
task/repetition triplet (81 calls total).

In run `transfer-e17710d3abd9`, both retrieval methods found the relevant procedure
in 27/27 trials, but exact task accuracy was 0/27 in all three arms. Inspection showed
the model often copied inputs unchanged; for the reverse-sort rule, it returned
alphabetical rather than reverse-alphabetical order. Thus the procedure text was
retrieved but was not reliably applied by this model in this prompt setup. Paired
task differences were all zero, so the bootstrap interval was degenerate and gives
no useful generalization estimate.

This is a negative result for the tested `gemma3:1b` setup and small synthetic set,
not a broad claim about memory. A script bug initially created an overconfident
positive insight label regardless of the actual score. That candidate was rejected
through append-only feedback, a neutral result candidate was recorded, and future
runs use outcome-neutral wording.

The planned direct-instruction control was subsequently run in
`transfer-555f3f4df7ce`: `gemma3:1b` scored 0/9 in all four arms, including the arm
with the rule stated directly. Lexical and keyed retrieval each found the rule in
9/9 trials. This result does not isolate a retrieval defect or establish a general
model limitation; it is bounded to this model and synthetic task set. The follow-up
was the retrieval/procedure measurement milestone in `ROADMAP.md`, now completed
below; it was prioritized over architecture expansion.

### Update: retrieval relevance and repeated procedure control, 2026-12-08

`retrieval_eval.py` defines seven hand-authored source records and 18 labeled queries
in a dedicated `:memory:` SQLite database: 12 development queries and six fresh
held-out queries, including irrelevant and hard-negative cases. An initial six-query
held-out split was inspected before the threshold tie-break was finalized; those
queries were consequently reclassified as development, and a new held-out split was
added. The final threshold is selected on development F1 only; ties prefer recall,
precision, then the lower threshold. Reproduce with `python3 retrieval_eval.py`. The
fixture makes no model calls and does not add records to the normal Brain ledger.

The existing 0.3 threshold had the best development F1 (0.80), with precision 0.857
and recall 0.75. One of two development hard negatives still retrieved an irrelevant
record. On the fresh held-out queries, 0.3 produced precision 1.00, recall 0.50, and
F1 0.6667: it returned no irrelevant documents but missed two relevant paraphrases
(the adapter and lexical-recall records). With no threshold, held-out
precision/recall were 0.2143/0.75 and there were 11 false-positive documents. This
is a small, manually labeled, project-specific tradeoff; it neither validates 0.3
generally nor demonstrates semantic retrieval.

The four-arm procedure test was repeated for `gemma3:1b`, seed `20261209`, three
times across nine tasks (run `transfer-cb9dd7b6399f`, 108 inference calls). Lexical
and keyed retrieval each found the intended rule in 27/27 trials. Exact task accuracy
was 0/27 for no memory, lexical recall, keyed procedure, and direct instruction; all
nine paired task comparisons tied with no memory. The result remains limited to this
model, these synthetic transformations, and this prompt. It does not show that memory
cannot help generally. The run, individual responses, and provenance are preserved
in the local append-only `data/brain.sqlite` ledger.

M1 is complete because retrieval quality and procedure application now have separate
reproducible measurements, including a negative outcome. The next milestone is M2:
the durable Field/session contract.

## Limits and non-claims

- This is a one-shot CLI prototype, not a continuously running agent.
- An optional local Ollama pilot calls an LLM for candidate descriptions; the core CLI does not require an LLM.
- It does not search the web, train model weights, or run a background computer crawl.
- It accepts arbitrary episodes and insights through CLI commands; the seed remains a reproducible bootstrap.
- Model-generated code is executed only after AST allowlisting and only inside a
  timeout/resource-limited subprocess. It is not OS-grade sandbox isolation.
- It does not yet use Nous's full embedding-TDA bisociation implementation.
- It now uses an isolated SQLite adaptation of Nous's working/episodic/semantic/procedural memory split and support-reference aggregation.
- No general improvement in memory-enabled task performance has been measured; the
  positive synthetic fact-retrieval control is not evidence of reasoning or transfer.
- No MoE checkpoint was downloaded. MoE active-parameter count does not by itself determine the memory required for model weights; model choice should follow an isolated hardware and baseline evaluation.

## Current next milestone

Follow `ROADMAP.md` as the canonical prioritized sequence. Its current next
milestone is M2, the durable Field/session contract: define resumable ordered turn
history, immutable source references, retrieved evidence, adapter identity and
failure state before expanding the architecture. Later work on platform isolation,
Nous TDA/bisociation, broader corpora, or other models remains gated by the roadmap's
entry criteria and explicit project constraints.

## Artifacts

- First prototype commit: `b239d18` — create SQLite episode/insight graph.
- First-cycle record commit: `cb87148` — document first run.
- Feedback implementation commit: `820b73a` — append-only insight feedback.
- Current prototype entry point: `brain.py`; project state: `STATUS.md`.
