#!/usr/bin/env python3
"""Four-arm test of applying procedures to novel synthetic inputs."""
from __future__ import annotations

import argparse
import json
import random
import uuid

from brain import Brain, now
from memory_ablation import ask_memory_question, bootstrap_interval


RULES = {
    "KALMEX": (
        "Reverse the characters in every input word independently. "
        "Preserve the word order and join the results with '|'."
    ),
    "TRAVEN": (
        "For every input integer, subtract 3 and then multiply the result by 2. "
        "Preserve the number order and join the results with commas, without spaces."
    ),
    "SULPAX": (
        "Sort the input words in reverse alphabetical order and join them with '~'."
    ),
}

WORDS = (
    "alder", "birch", "cedar", "cobalt", "elm", "hazel", "maple",
    "oak", "pine", "spruce", "willow", "yew",
)


def build_tasks(seed: int) -> list[dict]:
    rng = random.Random(seed)
    tasks = []
    for rule_id in RULES:
        for case_index in range(1, 4):
            task_id = f"{rule_id.lower()}-{case_index:02d}"
            if rule_id == "KALMEX":
                values = rng.sample(WORDS, 2)
                expected = "|".join(word[::-1] for word in values)
                shown_input = "; ".join(values)
                input_description = f"input words: {shown_input}"
            elif rule_id == "TRAVEN":
                values = [rng.randint(4, 30) for _ in range(3)]
                expected = ",".join(str((value - 3) * 2) for value in values)
                shown_input = ", ".join(str(value) for value in values)
                input_description = f"input integers: {shown_input}"
            else:
                values = rng.sample(WORDS, 3)
                expected = "~".join(sorted(values, reverse=True))
                shown_input = ", ".join(values)
                input_description = f"input words: {shown_input}"
            tasks.append({
                "task_id": task_id,
                "rule_id": rule_id,
                "values": values,
                "expected": expected,
                "question": (
                    f"Apply stored procedure {rule_id} to {input_description}. "
                    "Return only the resulting string."
                ),
            })
    return tasks


def seed_procedure_memory(corpus: Brain) -> dict[str, dict]:
    records = {}
    for rule_id, body in RULES.items():
        episode = corpus.episode(
            f"Source specification for {rule_id}",
            f"Human-authored synthetic benchmark rule: {body}",
            "synthetic_transfer",
            "fixed_benchmark_fixture",
        )
        insight = corpus.insight(
            f"Procedure {rule_id}",
            body,
            "synthetic_transfer",
            "fixed_benchmark_fixture",
            "human_seed",
        )
        corpus.edge(
            episode, insight, "contains_procedure", "source", episode,
            "The procedural hypothesis is defined by this benchmark source.",
        )
        timestamp = now()
        corpus.db.execute("""
         INSERT INTO procedures(
          id,insight_id,name,body,status,success_count,failure_count,
          evidence_refs_json,created_at,updated_at
         ) VALUES(?,?,?,?,?,?,?,?,?,?)
        """,(
            f"proc-fixture-{rule_id}", insight, rule_id, body, "candidate",
            0, 0, json.dumps([episode]), timestamp, timestamp,
        ))
        records[rule_id] = {"episode_id": episode, "insight_id": insight, "body": body}
    corpus.db.commit()
    return records


def retrieve_lexically(corpus: Brain, rule_id: str, question: str) -> list[dict]:
    node_ids = corpus.recall(f"procedure {rule_id} {question}", 5)
    memories = []
    for node_id in node_ids:
        row = corpus.db.execute("""
         SELECT id,label,body,provenance FROM nodes
         WHERE id=? AND kind='insight' AND domain='synthetic_transfer'
        """,(node_id,)).fetchone()
        if row:
            memories.append({
                "id": row["id"],
                "label": row["label"],
                "body": row["body"],
                "provenance": row["provenance"],
                "retriever": "lexical",
            })
    return memories


def retrieve_by_key(corpus: Brain, rule_id: str) -> list[dict]:
    row = corpus.db.execute("""
     SELECT n.id,n.label,p.body,n.provenance
     FROM procedures p JOIN nodes n ON n.id=p.insight_id
     WHERE p.name=? AND p.status!='discarded' AND n.status!='rejected'
    """,(rule_id,)).fetchone()
    if not row:
        return []
    return [{
        "id": row["id"],
        "label": row["label"],
        "body": row["body"],
        "provenance": row["provenance"],
        "retriever": "exact_procedure_key",
    }]


def run_transfer(db_path: str = "./data/brain.sqlite", model: str = "gemma3:1b",
                 repetitions: int = 3, seed: int = 20261209) -> dict:
    if repetitions < 1:
        raise ValueError("repetitions must be at least 1")
    run_id = f"transfer-{uuid.uuid4().hex[:12]}"
    tasks = build_tasks(seed)
    ledger = Brain(db_path)
    corpus = Brain(":memory:")
    rules = seed_procedure_memory(corpus)
    arms = (
        "without_memory",
        "lexical_recall",
        "keyed_procedure",
        "direct_instruction",
    )
    ledger.event("memory_evaluation_started", run_id, {
        "evaluation": "procedure_transfer",
        "model": model,
        "dataset_seed": seed,
        "repetitions": repetitions,
        "task_count": len(tasks),
        "rule_count": len(RULES),
        "arms": arms,
        "memory_contains_rules_only": True,
        "held_out_inputs_are_not_in_memory": True,
        "direct_instruction_supplies_rule_in_question": True,
        "paired_seed_policy": "same generation seed across all arms per task/repetition",
    })
    ledger.db.commit()

    try:
        retrievals = {}
        for task in tasks:
            lexical = retrieve_lexically(corpus, task["rule_id"], task["question"])
            keyed = retrieve_by_key(corpus, task["rule_id"])
            retrievals[task["task_id"]] = {
                "lexical_recall": lexical,
                "keyed_procedure": keyed,
            }

        results = []
        total_trials = len(tasks) * repetitions * len(arms)
        completed_trials = 0
        for task_index, task in enumerate(tasks):
            candidates = retrievals[task["task_id"]]
            memory_by_arm = {
                "without_memory": [],
                "lexical_recall": candidates["lexical_recall"],
                "keyed_procedure": candidates["keyed_procedure"],
                "direct_instruction": [],
            }
            for repetition in range(repetitions):
                generation_seed = seed + task_index * 100 + repetition
                ordered_arms = list(arms)
                offset = (task_index + repetition) % len(ordered_arms)
                ordered_arms = ordered_arms[offset:] + ordered_arms[:offset]
                for arm in ordered_arms:
                    memories = memory_by_arm[arm]
                    context = "\n".join(
                        f"{item['label']}: {item['body']}" for item in memories
                    )
                    question = task["question"]
                    if arm == "direct_instruction":
                        question += (
                            "\nExplicit procedure: "
                            + RULES[task["rule_id"]]
                        )
                    try:
                        response, latency_ms = ask_memory_question(
                            model,
                            question,
                            context,
                            generation_seed,
                            direct_instruction=(arm == "direct_instruction"),
                        )
                    except RuntimeError as exc:
                        ledger.event("memory_trial_failed", run_id, {
                            "task_id": task["task_id"],
                            "repetition": repetition,
                            "arm": arm,
                            "error": str(exc),
                        })
                        ledger.db.commit()
                        raise
                    correct = response.casefold() == task["expected"].casefold()
                    trial_id = ledger.record_memory_trial(
                        run_id,
                        task["task_id"],
                        repetition,
                        arm,
                        model,
                        question,
                        task["expected"],
                        response,
                        correct,
                        context,
                        memories,
                        generation_seed,
                        latency_ms,
                    )
                    result = {
                        "trial_id": trial_id,
                        "task_id": task["task_id"],
                        "rule_id": task["rule_id"],
                        "repetition": repetition,
                        "arm": arm,
                        "instruction_supplied": arm == "direct_instruction",
                        "expected": task["expected"],
                        "response": response,
                        "correct": correct,
                        "retrieval_hit": bool(memories) and any(
                            item["body"] == RULES[task["rule_id"]] for item in memories
                        ),
                        "latency_ms": latency_ms,
                    }
                    results.append(result)
                    completed_trials += 1
                    print(
                        f"[{completed_trials}/{total_trials}] {task['task_id']} "
                        f"rep={repetition + 1} {arm}: "
                        f"{'PASS' if correct else 'FAIL'} ({latency_ms} ms)"
                    )

        arm_deltas = {}
        paired_task_outcomes = {}
        for arm in arms[1:]:
            deltas = []
            outcomes = {"win": 0, "tie": 0, "loss": 0}
            for task in tasks:
                rows = [item for item in results if item["task_id"] == task["task_id"]]
                arm_rows = [item["correct"] for item in rows if item["arm"] == arm]
                control_rows = [
                    item["correct"] for item in rows if item["arm"] == "without_memory"
                ]
                delta = sum(arm_rows) / len(arm_rows) - sum(control_rows) / len(control_rows)
                deltas.append(delta)
                if delta > 0:
                    outcomes["win"] += 1
                elif delta < 0:
                    outcomes["loss"] += 1
                else:
                    outcomes["tie"] += 1
            interval = bootstrap_interval(deltas, seed)
            arm_deltas[arm] = {
                "accuracy_delta_vs_no_memory": round(sum(deltas) / len(deltas), 4),
                "task_cluster_bootstrap_95pct_ci": [
                    round(interval[0], 4), round(interval[1], 4)
                ],
            }
            paired_task_outcomes[arm] = outcomes

        accuracies = {
            arm: round(
                sum(item["correct"] for item in results if item["arm"] == arm)
                / (len(tasks) * repetitions),
                4,
            )
            for arm in arms
        }
        retrieval_rates = {
            arm: round(
                sum(
                    item["retrieval_hit"] for item in results if item["arm"] == arm
                ) / (len(tasks) * repetitions),
                4,
            )
            for arm in arms
        }
        per_rule = {}
        for rule_id in RULES:
            per_rule[rule_id] = {
                arm: round(
                    sum(
                        item["correct"] for item in results
                        if item["arm"] == arm and item["rule_id"] == rule_id
                    ) / (3 * repetitions),
                    4,
                )
                for arm in arms
            }
        summary = {
            "run_id": run_id,
            "evaluation": "procedure_transfer",
            "model": model,
            "dataset_seed": seed,
            "repetitions": repetitions,
            "task_count": len(tasks),
            "trials_per_arm": len(tasks) * repetitions,
            "accuracy": accuracies,
            "accuracy_delta_vs_no_memory": arm_deltas,
            "paired_task_outcomes": paired_task_outcomes,
            "retrieval_hit_rate": retrieval_rates,
            "accuracy_by_rule": per_rule,
            "interpretation_limit": (
                "Synthetic procedure-following control; limited tasks do not establish "
                "general transfer or real-world memory benefit."
            ),
        }
        ledger.event("memory_evaluation_completed", run_id, summary)
        report_episode = ledger.episode(
            f"Procedure transfer evaluation {run_id}",
            json.dumps({
                "summary": summary,
                "rules": RULES,
                "tasks": tasks,
                "trials": results,
            }, ensure_ascii=False, sort_keys=True),
            "memory_evaluation",
            f"local Ollama {model}; synthetic procedure application",
        )
        accuracy_text = ", ".join(
            f"{arm} {accuracies[arm]:.0%}" for arm in arms
        )
        insight = ledger.insight(
            "Procedure transfer pilot outcome",
            (
                f"Run {run_id} measured accuracy by arm: {accuracy_text}. "
                "This is a small synthetic benchmark result, not a general transfer "
                "claim. Full metrics: "
                + json.dumps(summary, ensure_ascii=False, sort_keys=True)
            ),
            "memory_evaluation",
            f"{run_id}; synthetic positive control; status=candidate",
            "candidate",
        )
        ledger.edge(
            report_episode, insight, "contains_insight", "source", report_episode,
            "The measured synthetic transfer result is preserved as a candidate insight.",
        )
        ledger.db.commit()
        print("Summary:", json.dumps(summary, ensure_ascii=False, sort_keys=True))
        return summary
    except Exception as exc:
        ledger.event("memory_evaluation_interrupted", run_id, {"error": str(exc)})
        ledger.db.commit()
        raise
    finally:
        corpus.close()
        ledger.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="./data/brain.sqlite")
    parser.add_argument("--model", default="gemma3:1b")
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261209)
    args = parser.parse_args()
    print(json.dumps(
        run_transfer(args.db, args.model, args.repetitions, args.seed),
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
