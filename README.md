# Brain — experimental cognitive memory

A small local research prototype for the hypothesis that memory is a persistent change in a system's future state, not a document store. An episode is preserved as a source; insights are separate, typed nodes; links and feedback are traceable over time.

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
```

Python standard library only. SQLite is the local ledger. The first cycle compares simple H0/H1 graph-profile proxies and records candidate domain pairs; it cannot confirm its own hypotheses. These proxies are deliberately marked as such and are not the full Nous embedding-TDA pipeline. Brain is not a trained model. The optional `model_pilot.py` calls a local Ollama model to generate candidate text; generated code is not executed.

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

The local model pilot requires Ollama running at `http://127.0.0.1:11434` with `gemma3:1b` installed. It records model-generated candidate text, tests a fixed lambda-wrapper example against built-in `sum`, and records the result. It does **not** execute code returned by the model, so this pilot tests candidate generation and Brain's evidence ledger—not autonomous code generation or a general memory benefit.

## Current experiment boundary

The seed stores a concise representation of the 2026-12-07 discussion as one episode, then creates one human seed insight and four assistant-derived candidates. Candidate status is not truth. The first cycle has too little material to produce a meaningful synthesis. The initial local model pilot discarded a lambda-wrapper candidate after it failed the 5% speedup gate, despite passing correctness. Next: safely evaluate independently generated implementations in a sandbox, then test whether retrieved Brain memories improve held-out task performance.
