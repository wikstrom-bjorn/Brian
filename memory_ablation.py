#!/usr/bin/env python3
"""Paired local-model test of lexical memory retrieval on held-out facts."""
from __future__ import annotations

import argparse
import json
import random
import time
import urllib.error
import urllib.request
import uuid

from brain import Brain
from model_pilot import OLLAMA_URL


ATTRIBUTES = (
    "routing token",
    "archive key",
    "cache label",
    "transfer code",
    "recovery phrase",
    "index marker",
)


def build_tasks(seed: int) -> list[dict]:
    rng = random.Random(seed)
    tasks = []
    for index, attribute in enumerate(ATTRIBUTES, start=1):
        entity = f"UNIT-{rng.randrange(100000, 999999)}"
        answer = f"CODE-{rng.randrange(100000, 999999)}"
        tasks.append({
            "task_id": f"fact-{index:02d}",
            "entity": entity,
            "attribute": attribute,
            "answer": answer,
            "label": f"Synthetic fact {entity}",
            "body": f"Entity {entity} has {attribute}={answer}.",
            "question": (
                f"What is the {attribute} of entity {entity}? "
                "Return only the exact code."
            ),
        })
    return tasks


def parse_answer(response: str) -> str:
    try:
        parsed = json.loads(response)
        if isinstance(parsed, dict) and isinstance(parsed.get("answer"), str):
            response = parsed["answer"]
    except json.JSONDecodeError:
        pass
    return response.strip().strip("\"'").strip()


def ask_memory_question(model: str, question: str, memory_context: str,
                        generation_seed: int,
                        direct_instruction: bool = False) -> tuple[str, float]:
    memory = memory_context if memory_context else "none"
    instruction = (
        "Follow the explicit procedure stated in the question."
        if direct_instruction else
        "Answer the question using the memory evidence only. "
        "If the evidence does not contain the answer, use UNKNOWN."
    )
    prompt = (
        f"{instruction} "
        'Return JSON only in this form: {"answer":"exact value or UNKNOWN"}\n'
        f"Memory evidence:\n{memory}\n"
        f"Question: {question}"
    )
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0,
            "seed": generation_seed,
            "num_predict": 80,
        },
    }).encode("utf-8")
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    last_error: Exception | None = None
    for attempt in range(2):
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                result = json.loads(response.read().decode("utf-8"))
            answer = parse_answer(result["response"])
            return answer, round((time.perf_counter() - started) * 1000, 3)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace").strip()
            last_error = RuntimeError(
                f"Ollama HTTP {exc.code} for model {model}: {detail or exc.reason}"
            )
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError) as exc:
            last_error = RuntimeError(f"Ollama/model response failed: {exc}")
        if attempt == 0:
            time.sleep(2)
    raise RuntimeError(str(last_error or "Ollama request failed"))


def bootstrap_interval(task_deltas: list[float], seed: int,
                       samples: int = 10000) -> tuple[float, float]:
    rng = random.Random(seed)
    estimates = sorted(
        sum(rng.choice(task_deltas) for _ in task_deltas) / len(task_deltas)
        for _ in range(samples)
    )
    return estimates[int(0.025 * samples)], estimates[int(0.975 * samples)]


def run_ablation(db_path: str = "./data/brain.sqlite", model: str = "gemma3:1b",
                 repetitions: int = 3, seed: int = 20261208) -> dict:
    if repetitions < 1:
        raise ValueError("repetitions must be at least 1")
    run_id = f"memrun-{uuid.uuid4().hex[:12]}"
    tasks = build_tasks(seed)
    ledger = Brain(db_path)
    corpus = Brain(":memory:")
    ledger.event("memory_evaluation_started", run_id, {
        "model": model,
        "dataset_seed": seed,
        "repetitions": repetitions,
        "task_count": len(tasks),
        "retriever": "Brain lexical overlap; isolated in-memory corpus",
        "paired_seed_policy": "same generation seed for both arms in each task/repetition",
    })
    ledger.db.commit()

    try:
        source_by_task = {}
        for task in tasks:
            episode_id = corpus.episode(
                task["label"], task["body"], "synthetic_ablation", "seeded_test_fact"
            )
            source_by_task[task["task_id"]] = episode_id

        recalled_by_task = {}
        for task in tasks:
            recalled_ids = corpus.recall(task["question"], 1)
            memories = []
            for episode_id in recalled_ids:
                row = corpus.db.execute(
                    "SELECT id,label,body FROM nodes WHERE id=?", (episode_id,)
                ).fetchone()
                if row:
                    memories.append({
                        "id": row["id"],
                        "label": row["label"],
                        "body": row["body"],
                    })
            recalled_by_task[task["task_id"]] = memories

        results = []
        total_trials = len(tasks) * repetitions * 2
        completed_trials = 0
        for task_index, task in enumerate(tasks):
            memories = recalled_by_task[task["task_id"]]
            memory_context = "\n".join(
                f"{item['label']}: {item['body']}" for item in memories
            )
            for repetition in range(repetitions):
                generation_seed = seed + task_index * 100 + repetition
                arms = ["without_memory", "with_memory"]
                if (task_index + repetition) % 2:
                    arms.reverse()
                for arm in arms:
                    context = memory_context if arm == "with_memory" else ""
                    try:
                        response, latency_ms = ask_memory_question(
                            model, task["question"], context, generation_seed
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
                    correct = response.casefold() == task["answer"].casefold()
                    trial_id = ledger.record_memory_trial(
                        run_id,
                        task["task_id"],
                        repetition,
                        arm,
                        model,
                        task["question"],
                        task["answer"],
                        response,
                        correct,
                        context,
                        memories if arm == "with_memory" else [],
                        generation_seed,
                        latency_ms,
                    )
                    result = {
                        "trial_id": trial_id,
                        "task_id": task["task_id"],
                        "repetition": repetition,
                        "arm": arm,
                        "expected": task["answer"],
                        "response": response,
                        "correct": correct,
                        "latency_ms": latency_ms,
                        "retrieval_hit": any(
                            item["body"].endswith(f"={task['answer']}.")
                            for item in memories
                        ),
                    }
                    results.append(result)
                    completed_trials += 1
                    print(
                        f"[{completed_trials}/{total_trials}] {task['task_id']} "
                        f"rep={repetition + 1} {arm}: "
                        f"{'PASS' if correct else 'FAIL'} ({latency_ms} ms)"
                    )

        task_deltas = []
        paired_wins = {"memory": 0, "tie": 0, "no_memory": 0}
        for task in tasks:
            task_rows = [item for item in results if item["task_id"] == task["task_id"]]
            with_memory = [
                item["correct"] for item in task_rows if item["arm"] == "with_memory"
            ]
            without_memory = [
                item["correct"] for item in task_rows if item["arm"] == "without_memory"
            ]
            delta = (
                sum(with_memory) / len(with_memory)
                - sum(without_memory) / len(without_memory)
            )
            task_deltas.append(delta)
            if delta > 0:
                paired_wins["memory"] += 1
            elif delta < 0:
                paired_wins["no_memory"] += 1
            else:
                paired_wins["tie"] += 1

        with_rows = [item for item in results if item["arm"] == "with_memory"]
        without_rows = [item for item in results if item["arm"] == "without_memory"]
        interval = bootstrap_interval(task_deltas, seed)
        summary = {
            "run_id": run_id,
            "model": model,
            "dataset_seed": seed,
            "repetitions": repetitions,
            "task_count": len(tasks),
            "trials_per_arm": len(tasks) * repetitions,
            "memory_accuracy": round(
                sum(item["correct"] for item in with_rows) / len(with_rows), 4
            ),
            "no_memory_accuracy": round(
                sum(item["correct"] for item in without_rows) / len(without_rows), 4
            ),
            "paired_accuracy_delta": round(sum(task_deltas) / len(task_deltas), 4),
            "task_cluster_bootstrap_95pct_ci": [
                round(interval[0], 4), round(interval[1], 4)
            ],
            "paired_task_outcomes": paired_wins,
            "retrieval_hit_rate": round(
                sum(item["retrieval_hit"] for item in with_rows) / len(with_rows), 4
            ),
            "mean_latency_ms": {
                "with_memory": round(
                    sum(item["latency_ms"] for item in with_rows) / len(with_rows), 3
                ),
                "without_memory": round(
                    sum(item["latency_ms"] for item in without_rows) / len(without_rows), 3
                ),
            },
            "interpretation_limit": (
                "Small synthetic retrieval pilot; not evidence of general reasoning "
                "or cross-task memory benefit."
            ),
        }
        ledger.event("memory_evaluation_completed", run_id, summary)
        ledger.episode(
            f"Paired memory ablation {run_id}",
            json.dumps({
                "summary": summary,
                "tasks": [
                    {
                        "task_id": task["task_id"],
                        "question": task["question"],
                        "expected_answer": task["answer"],
                        "source_fact": task["body"],
                        "retrieved_memory": recalled_by_task[task["task_id"]],
                    }
                    for task in tasks
                ],
                "trials": results,
            }, ensure_ascii=False, sort_keys=True),
            "memory_evaluation",
            f"local Ollama {model}; paired controlled synthetic-fact ablation",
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
    parser.add_argument("--seed", type=int, default=20261208)
    args = parser.parse_args()
    print(json.dumps(
        run_ablation(args.db, args.model, args.repetitions, args.seed),
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
