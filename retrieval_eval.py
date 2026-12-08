#!/usr/bin/env python3
"""Evaluate lexical Field recall on a small labeled, in-memory fixture."""
from __future__ import annotations

import argparse
import io
import json
from contextlib import redirect_stdout
from dataclasses import dataclass

from brain import Brain


@dataclass(frozen=True)
class Document:
    key: str
    label: str
    body: str


@dataclass(frozen=True)
class QueryCase:
    key: str
    split: str
    text: str
    relevant: frozenset[str]
    hard_negative: bool = False


DOCUMENTS = (
    Document(
        "field_history",
        "Source episodes and feedback history",
        "Source episodes stay immutable. Human feedback changes an insight's "
        "current status and appends an event containing the old and new status. "
        "Provenance remains linked to the original source.",
    ),
    Document(
        "model_adapter",
        "Replaceable model adapters",
        "A ModelAdapter isolates provider-specific requests and responses. The "
        "current Ollama implementation is loopback-only; changing the active "
        "model must not erase persistent SQLite Field knowledge.",
    ),
    Document(
        "lexical_recall",
        "Lexical retrieval and score threshold",
        "Brain.recall ranks records by lexical token overlap and applies an "
        "optional minimum score. The Cockpit currently uses a heuristic "
        "threshold of 0.3; this is not semantic retrieval.",
    ),
    Document(
        "procedure_eval",
        "Procedure transfer experiment",
        "The paired procedure experiment compares no memory, lexical recall, "
        "keyed procedure lookup, and direct instruction on held-out synthetic "
        "inputs. Retrieval hits and exact transformation accuracy are measured "
        "separately.",
    ),
    Document(
        "code_safety",
        "Model-generated code experiment",
        "Generated Python candidates pass an AST allowlist and run in a "
        "timeout- and resource-limited subprocess. Held-out correctness and "
        "timing gates determine verified or discarded status.",
    ),
    Document(
        "hermes_actions",
        "Hermes tool-call persistence",
        "Hermes source review found tool rounds validated and tool calls "
        "persisted before side effects. The full agent turn was not verified.",
    ),
    Document(
        "tda_proxy",
        "FNC graph-profile proxy",
        "Brain's H0 and H1 values are simple graph-profile proxies, not "
        "persistent-homology computations or the full Nous TDA implementation. "
        "Singleton domain data made the first result degenerate.",
    ),
)


QUERIES = (
    QueryCase(
        "dev_feedback",
        "development",
        "After rejection, how are the old and new insight status and source "
        "history preserved?",
        frozenset({"field_history"}),
    ),
    QueryCase(
        "dev_adapter",
        "development",
        "Which component isolates provider requests so a model can be replaced "
        "without losing SQLite Field data?",
        frozenset({"model_adapter"}),
    ),
    QueryCase(
        "dev_recall",
        "development",
        "What lexical ranking method and minimum score threshold does the "
        "Cockpit use?",
        frozenset({"lexical_recall"}),
    ),
    QueryCase(
        "dev_transfer",
        "development",
        "Which paired procedure arms separately measure retrieval hits and "
        "exact transformation accuracy?",
        frozenset({"procedure_eval"}),
    ),
    QueryCase(
        "dev_tool_hard_negative",
        "development",
        "Can the current Brain harness execute Hermes tool calls before "
        "side effects?",
        frozenset(),
        hard_negative=True,
    ),
    QueryCase(
        "dev_wallpaper",
        "development",
        "What wallpaper color is active on this desktop?",
        frozenset(),
    ),
    QueryCase(
        "dev_feedback_rejection",
        "development",
        "Does rejecting an insight delete its original episode and provenance?",
        frozenset({"field_history"}),
    ),
    QueryCase(
        "dev_adapter_replacement",
        "development",
        "How can another provider use the stored Field without replacing its data?",
        frozenset({"model_adapter"}),
    ),
    QueryCase(
        "dev_recall_filtering",
        "development",
        "How does the Cockpit filter weak token-overlap matches before sending "
        "memory?",
        frozenset({"lexical_recall"}),
    ),
    QueryCase(
        "dev_transfer_measure",
        "development",
        "What does the four-arm synthetic procedure test measure on novel inputs?",
        frozenset({"procedure_eval"}),
    ),
    QueryCase(
        "dev_image_hard_negative",
        "development",
        "Can lexical retrieval rank image embeddings for a simulated world model?",
        frozenset(),
        hard_negative=True,
    ),
    QueryCase(
        "dev_planet",
        "development",
        "Calculate the orbital period of a newly discovered planet.",
        frozenset(),
    ),
    QueryCase(
        "heldout_feedback_event",
        "held_out",
        "Which feedback record preserves the source after an insight is rejected?",
        frozenset({"field_history"}),
    ),
    QueryCase(
        "heldout_adapter_switch",
        "held_out",
        "Can I change providers and keep the existing local memory intact?",
        frozenset({"model_adapter"}),
    ),
    QueryCase(
        "heldout_minimum_score",
        "held_out",
        "What does the Cockpit's 0.3 cutoff do to weak lexical matches?",
        frozenset({"lexical_recall"}),
    ),
    QueryCase(
        "heldout_procedure_arms",
        "held_out",
        "Did the synthetic test compare memory lookup with giving the rule directly?",
        frozenset({"procedure_eval"}),
    ),
    QueryCase(
        "heldout_world_model_hard_negative",
        "held_out",
        "Can this memory simulate a world and retrieve image embeddings semantically?",
        frozenset(),
        hard_negative=True,
    ),
    QueryCase(
        "heldout_desktop",
        "held_out",
        "Which wallpaper should a local desktop tool activate?",
        frozenset(),
    ),
)

THRESHOLDS = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5)
TOP_K = 3


def calculate_metrics(
    queries: tuple[QueryCase, ...],
    retrieved: dict[str, list[str]],
    top_k: int,
) -> dict[str, int | float]:
    if top_k < 1:
        raise ValueError("top_k must be at least 1")
    true_positives = 0
    false_positives = 0
    false_negatives = 0
    negative_queries = 0
    negative_queries_with_results = 0
    hard_negative_queries = 0
    hard_negative_queries_with_results = 0
    for query in queries:
        found = set(retrieved.get(query.key, [])[:top_k])
        relevant = set(query.relevant)
        true_positives += len(found & relevant)
        false_positives += len(found - relevant)
        false_negatives += len(relevant - found)
        if not relevant:
            negative_queries += 1
            negative_queries_with_results += bool(found)
        if query.hard_negative:
            hard_negative_queries += 1
            hard_negative_queries_with_results += bool(found)

    precision = (
        true_positives / (true_positives + false_positives)
        if true_positives + false_positives else 0.0
    )
    recall = (
        true_positives / (true_positives + false_negatives)
        if true_positives + false_negatives else 0.0
    )
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )
    return {
        "query_count": len(queries),
        "relevant_document_count": true_positives + false_negatives,
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "precision_at_k": round(true_positives / (len(queries) * top_k), 4),
        "recall_at_k": round(recall, 4),
        "negative_query_false_positive_rate": round(
            negative_queries_with_results / negative_queries
            if negative_queries else 0.0,
            4,
        ),
        "hard_negative_false_positive_rate": round(
            hard_negative_queries_with_results / hard_negative_queries
            if hard_negative_queries else 0.0,
            4,
        ),
    }


def _evaluate_split(
    corpus: Brain,
    key_by_id: dict[str, str],
    queries: tuple[QueryCase, ...],
    threshold: float,
) -> dict:
    retrieved_by_query = {}
    query_results = []
    for query in queries:
        with redirect_stdout(io.StringIO()):
            node_ids = corpus.recall(query.text, TOP_K, minimum_score=threshold)
        keys = [key_by_id[node_id] for node_id in node_ids if node_id in key_by_id]
        retrieved_by_query[query.key] = keys
        query_results.append({
            "query_id": query.key,
            "query": query.text,
            "hard_negative": query.hard_negative,
            "expected_documents": sorted(query.relevant),
            "retrieved_documents": keys,
            "relevant_hits": sorted(set(keys) & query.relevant),
        })
    return {
        "threshold": threshold,
        "metrics": calculate_metrics(queries, retrieved_by_query, TOP_K),
        "queries": query_results,
    }


def run_evaluation() -> dict:
    corpus = Brain(":memory:")
    try:
        key_by_id = {}
        with redirect_stdout(io.StringIO()):
            for document in DOCUMENTS:
                node_id = corpus.episode(
                    document.label,
                    document.body,
                    "retrieval_eval_fixture",
                    "human_authored_labeled_fixture",
                )
                key_by_id[node_id] = document.key

        development_queries = tuple(
            query for query in QUERIES if query.split == "development"
        )
        held_out_queries = tuple(
            query for query in QUERIES if query.split == "held_out"
        )
        sweep = [
            _evaluate_split(
                corpus, key_by_id, development_queries, threshold
            )["metrics"]
            | {"threshold": threshold}
            for threshold in THRESHOLDS
        ]
        selected_threshold = max(
            sweep,
            key=lambda result: (
                result["f1"],
                result["recall"],
                result["precision"],
                -result["threshold"],
            ),
        )["threshold"]
        development = _evaluate_split(
            corpus, key_by_id, development_queries, selected_threshold
        )
        held_out_baseline = _evaluate_split(
            corpus, key_by_id, held_out_queries, 0.0
        )
        held_out_current_cockpit = _evaluate_split(
            corpus, key_by_id, held_out_queries, 0.3
        )
        held_out_selected = _evaluate_split(
            corpus, key_by_id, held_out_queries, selected_threshold
        )
        return {
            "evaluation": "lexical_retrieval_quality",
            "fixture_version": "2026-12-08-v2",
            "threshold_selection_note": (
                "The initially inspected six-query held-out split was reclassified "
                "as development before adding this fresh held-out split."
            ),
            "storage": "isolated SQLite :memory: database; no model calls",
            "document_count": len(DOCUMENTS),
            "query_count": len(QUERIES),
            "development_query_count": len(development_queries),
            "held_out_query_count": len(held_out_queries),
            "top_k": TOP_K,
            "threshold_selection": {
                "metric": "development F1; tie-break by recall, precision, then lower threshold",
                "threshold_sweep": sweep,
                "selected_threshold": selected_threshold,
            },
            "development_selected": development,
            "held_out_no_threshold_baseline": held_out_baseline,
            "held_out_current_cockpit": held_out_current_cockpit,
            "held_out_selected": held_out_selected,
            "interpretation_limit": (
                "Small hand-labeled project-specific lexical fixture; metrics do "
                "not establish semantic retrieval quality or generalize to other corpora."
            ),
        }
    finally:
        corpus.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(run_evaluation(), ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
