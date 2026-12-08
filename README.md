# Brain — modular cognitive architecture harness for AI

Brain is a local, model-independent research harness for building and testing a modular cognitive architecture inspired by the FNC framework in *The Larynx Problem*. Its goal is to connect a persistent, structurally represented knowledge field, specialized processing nodes, and an integrative executive workspace, while allowing different LLMs to be plugged in as replaceable language interfaces.

The biological terms are functional design inspirations, not claims that Brain reproduces brain anatomy. The LLM is not assumed to be the whole cognitive system: Brain owns persistent state, evidence, evaluation and continuity across models and sessions. Model-generated ideas remain hypotheses until independently supported.

The long-term phases, evidence gates and model-to-model handoff protocol are in the
[project roadmap](./ROADMAP.md).

## Architectural goal and current boundary

The intended Field–Node–Cockpit architecture has three roles:

- **Field:** a persistent typed knowledge structure with episodic provenance and relations that can grow over time;
- **Nodes:** replaceable specialist processes for distinct functions or domains;
- **Cockpit:** an executive workspace that selects, integrates and routes information or actions.

LLMs connect through adapters and may provide language understanding or generation to one or more components. A model can be replaced without replacing Brain's knowledge graph. Cross-model reuse means transferring explicit, traceable and tested knowledge or procedures—not model weights or unverified generated prose.

The current implementation is an early substrate, not the complete architecture: it has a local SQLite event/insight graph, lexical recall, basic memory ledgers and local-model experiments. The first harness slice now connects one local model adapter, one general-purpose Node and one bounded Cockpit turn to the Field. It does **not** yet implement FNC specialist competition, multi-Node arbitration, tools, or the full embedding-TDA/bisociation system. The local model retrieved stored procedures but failed to apply them even when the procedure was stated directly, so the cause is not established as a retrieval-only failure.

Hermes Agent is being used as a design reference for harness boundaries, not as a
template to reproduce wholesale. A source-only review identified useful patterns in
provider seams, tool-call validation, persist-before-side-effect ordering and memory
lifecycles. A local Ollama adapter request succeeded, but the full agent turn remains
unverified because the installed model's 32K context is below Hermes's 64K minimum.
The review and its evidence limits are documented in
[Research Note 003](./docs/research-notes/2026-12-08-hermes-harness-review.md).

## First run

```sh
python3 brain.py --db ./data/brain.sqlite seed
python3 brain.py --db ./data/brain.sqlite cycle
python3 brain.py --db ./data/brain.sqlite inspect
python3 brain.py --db ./data/brain.sqlite feedback --node in-ID --status confirmed --note "Björn bekräftade"
python3 brain.py --db ./data/brain.sqlite episode --label "Projektkälla" --body "Beskriv observationen" --domain project --provenance "lokal fil"
python3 brain.py --db ./data/brain.sqlite recall --query "projekt minne" --limit 5
python3 brain.py --db ./data/brain.sqlite consolidate
python3 brain.py --db ./data/brain.sqlite benchmark
python3 brain.py --db ./data/brain.sqlite experiment --episode ep-ID --candidate in-ID --passed true --tests '["unit","benchmark"]' --metrics '{"speedup":2.4}' --rationale "Tests passed"
python3 brain.py --db ./data/brain.sqlite procedures
python3 model_pilot.py
python3 memory_ablation.py --repetitions 3
python3 memory_transfer.py --repetitions 3
python3 retrieval_eval.py
python3 harness.py --model gemma3:1b "Your question here"
```

Python standard library only. SQLite is the local ledger. The first cycle compares simple H0/H1 graph-profile proxies and records candidate domain pairs; it cannot confirm its own hypotheses. These proxies are deliberately marked as such and are not the full Nous embedding-TDA pipeline. Brain is not a trained model. The optional `model_pilot.py` calls a local Ollama model to generate candidate text and bounded Python implementations. Generated code is AST-filtered and executed only in a timeout/resource-limited subprocess.

General episode and candidate insight ingestion is now available. `recall` uses bounded lexical overlap and is a baseline retriever, not a semantic memory system. `consolidate` creates hypotheses only when at least two episodes share a domain and recurring terms; it never rewrites source episodes. `benchmark` records a small retrieval probe count for the current database.

Inspired by Nous, the prototype now separates episodic, working, semantic and procedural memory inside the same local SQLite database:

- episodes remain immutable source objects;
- the bounded working-memory table tracks the currently active episodes;
- repeated typed links are consolidated into weighted semantic facts;
- procedural tables count sources and domains without turning them into evidence;
- consolidation retains support counts and evidence references.

`python3 brain.py --db ./data/brain.sqlite memory` prints an aggregate memory audit.

Run the first regression suite with:

```sh
python3 -m unittest -v test_brain.py
```

The local model pilot requires Ollama running at `http://127.0.0.1:11434` with `gemma3:1b` installed. It asks for two candidates, optionally supplies recalled Brain context, AST-validates candidate code, and executes it in an isolated subprocess against training and held-out lists. It records pass/fail evidence and compares the arm with Brain recall against the arm without recall. The subprocess is fail-closed and limited, but it is not a hardware-level OS sandbox; policy and resource controls complement, rather than replace, platform isolation.

`harness.py` is the first runnable Field–Node–Cockpit slice. It exposes a provider-neutral `ModelAdapter` interface with a loopback-only Ollama implementation, a single `LanguageNode`, and a Cockpit that runs one bounded turn. The Cockpit commits a start event before inference, records failures explicitly, and stores successful model output as a provenance-labeled source episode rather than promoting it to an insight. It supplies at most five recalled records, requires a lexical score of at least 0.3, caps each memory excerpt at 2,000 characters, and rejects questions over 12,000 characters. A first local turn exposed five weak matches; after adding the threshold, an unrelated local sentinel turn supplied no memories and returned the requested sentinel. The threshold is a heuristic, not a validated semantic-relevance measure. The harness starts no tools, services, or autonomous loops.

`memory_ablation.py` runs a separate, bounded retrieval positive control: six seeded synthetic facts, paired answers with/without retrieved memory, and configurable repetitions. It stores each trial and an aggregate source episode in the local Brain ledger. This checks direct recall use only; it is not a general memory or reasoning benchmark.

`memory_transfer.py` tests whether procedural rules can be applied to new synthetic inputs, comparing no memory, lexical recall, exact keyed lookup, and a direct-instruction control. The rules are stored in an isolated in-memory corpus; held-out inputs are not. An initial three-repeat run retrieved the rules in 27/27 lexical and keyed trials but `gemma3:1b` achieved 0/27 accuracy in all three arms. A follow-up one-repeat run also scored 0/9 in all four arms, including the direct-instruction arm, while lexical and keyed retrieval each succeeded 9/9. Treat these as bounded results about this model and synthetic task setup, not a general memory conclusion.

`retrieval_eval.py` evaluates lexical recall on a small hand-labeled fixture in an
in-memory SQLite database. It reports top-3 metrics for separate development and
fresh held-out query sets, including hard negatives; threshold selection uses
development data only. On the six held-out queries, the existing 0.3 threshold had
precision 1.00 and recall 0.50, while no threshold had precision 0.2143 and recall
0.75. This is a fixture-specific coverage/precision tradeoff, not a validated general
setting. An initially inspected set was reclassified as development before the fresh
held-out evaluation.

## Current experiment boundary

The seed stores a concise representation of the 2026-12-07 discussion as one episode, then creates one human seed insight and four assistant-derived candidates. Candidate status is not truth. The first cycle has too little material to produce a meaningful synthesis.

The code-generation pilot evaluates independently described implementations after AST and subprocess controls. In the first run, `gemma3:1b` produced loop implementations in both arms. Both passed correctness and both failed the 5% held-out speedup gate; the no-memory arm measured 0.190x and the with-memory arm 0.188x of built-in `sum`. Both candidates were discarded.

The separate paired retrieval positive control retrieved all six seeded facts. Across three repetitions, exact answers were correct in 18/18 with-memory trials and 0/18 without-memory trials. This verifies direct retrieval on synthetic facts only; it does not demonstrate transfer or improved reasoning. The task-cluster interval was degenerate with six items and must not be interpreted as generalization.

The follow-up procedure-transfer test retrieved rules successfully through both lexical and keyed lookup (27/27 each), but all three initial arms scored 0/27 on exact new-input transformations. A direct-instruction control also scored 0/9, so the tested model/task setup has not isolated a retrieval-specific failure. The first harness slice now exercises one real local turn; improve retrieval relevance and evaluate evidence quality before adding more architecture.
