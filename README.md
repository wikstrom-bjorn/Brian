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

## Current experiment boundary

The seed stores a concise representation of the 2026-12-07 discussion as one episode, then creates one human seed insight and four assistant-derived candidates. Candidate status is not truth. The first cycle has too little material to produce a meaningful synthesis.

The two-arm model pilot now evaluates independently described implementations after AST and subprocess controls. In the first run, `gemma3:1b` produced loop implementations in both arms. Both passed correctness and both failed the 5% held-out speedup gate; the no-memory arm measured 0.190x and the with-memory arm 0.188x of built-in `sum`. Both candidates were discarded. Next: iterate candidate prompts and add repeated benchmark trials and confidence bounds before making any memory-benefit claim.
