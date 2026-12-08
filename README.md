# Brain — modular cognitive architecture harness for AI

Brain is a local, model-independent research harness for building and testing a modular cognitive architecture inspired by the FNC framework in *The Larynx Problem*. Its goal is to connect a persistent, structurally represented knowledge field, specialized processing nodes, and an integrative executive workspace, while allowing different LLMs to be plugged in as replaceable language interfaces.

The biological terms are functional design inspirations, not claims that Brain reproduces brain anatomy. The LLM is not assumed to be the whole cognitive system: Brain owns persistent state, evidence, evaluation and continuity across models and sessions. Model-generated ideas remain hypotheses until independently supported.

## Architectural goal and current boundary

The intended Field–Node–Cockpit architecture has three roles:

- **Field:** a persistent typed knowledge structure with episodic provenance and relations that can grow over time;
- **Nodes:** replaceable specialist processes for distinct functions or domains;
- **Cockpit:** an executive workspace that selects, integrates and routes information or actions.

LLMs connect through adapters and may provide language understanding or generation to one or more components. A model can be replaced without replacing Brain's knowledge graph. Cross-model reuse means transferring explicit, traceable and tested knowledge or procedures—not model weights or unverified generated prose.

The current implementation is an early substrate, not the complete architecture: it has a local SQLite event/insight graph, lexical recall, basic memory ledgers and local-model experiments. It does **not** yet implement FNC specialist competition, a Cockpit/global-workspace controller, or the full embedding-TDA/bisociation system. Recent synthetic tests show exact fact retrieval but not successful application of retrieved procedures; the next experiment is a direct-instruction control before expanding the architecture.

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

`memory_ablation.py` runs a separate, bounded retrieval positive control: six seeded synthetic facts, paired answers with/without retrieved memory, and configurable repetitions. It stores each trial and an aggregate source episode in the local Brain ledger. This checks direct recall use only; it is not a general memory or reasoning benchmark.

`memory_transfer.py` tests whether retrieved procedural rules can be applied to new synthetic inputs, comparing no memory, lexical recall, and exact keyed procedure lookup. The rules are stored in an isolated in-memory corpus; held-out inputs are not. One three-repeat run retrieved the rules in 27/27 trials but `gemma3:1b` achieved 0/27 exact task accuracy in every arm. Treat this as a bounded negative result about the tested prompt/model/task setup, not a general memory conclusion.

## Current experiment boundary

The seed stores a concise representation of the 2026-12-07 discussion as one episode, then creates one human seed insight and four assistant-derived candidates. Candidate status is not truth. The first cycle has too little material to produce a meaningful synthesis.

The code-generation pilot evaluates independently described implementations after AST and subprocess controls. In the first run, `gemma3:1b` produced loop implementations in both arms. Both passed correctness and both failed the 5% held-out speedup gate; the no-memory arm measured 0.190x and the with-memory arm 0.188x of built-in `sum`. Both candidates were discarded.

The separate paired retrieval positive control retrieved all six seeded facts. Across three repetitions, exact answers were correct in 18/18 with-memory trials and 0/18 without-memory trials. This verifies direct retrieval on synthetic facts only; it does not demonstrate transfer or improved reasoning. The task-cluster interval was degenerate with six items and must not be interpreted as generalization.

The follow-up procedure-transfer test retrieved rules successfully through both lexical and keyed lookup (27/27 each), but all three arms scored 0/27 on exact new-input transformations. The model was not reliably applying the rule it had been given. The next work should isolate instruction-following/application from retrieval, rather than adding memory layers.
