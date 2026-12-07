# Brain — experimental cognitive memory

A small local research prototype for the hypothesis that memory is a persistent change in a system's future state, not a document store. An episode is preserved as a source; insights are separate, typed nodes; links and feedback are traceable over time.

## First run

```sh
python3 brain.py --db ./data/brain.sqlite seed
python3 brain.py --db ./data/brain.sqlite cycle
python3 brain.py --db ./data/brain.sqlite inspect
python3 brain.py --db ./data/brain.sqlite feedback --node in-ID --status confirmed --note "Björn bekräftade"
```

Python standard library only. SQLite is the local ledger. The first cycle compares simple H0/H1 graph-profile proxies and records candidate domain pairs; it cannot confirm its own hypotheses. These proxies are deliberately marked as such and are not the full Nous embedding-TDA pipeline. The prototype is not a trained model and does not yet invoke an LLM.

## Current experiment boundary

The seed stores a concise representation of the 2026-12-07 discussion as one episode, then creates one human seed insight and four assistant-derived candidates. Candidate status is not truth. The first cycle has too little material to produce a meaningful synthesis. Next: connect an isolated adapter to Nous's TDA/bisociation code and add explicit human/model feedback events before running a longer research cycle.
