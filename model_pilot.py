#!/usr/bin/env python3
"""Small local-model pilot: candidate -> held-out test -> Brain verdict."""
from __future__ import annotations

import json
import os
import time
import urllib.request

from brain import Brain


OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")


def ask_candidates(model: str = "gemma3:1b") -> list[dict]:
    prompt = (
        "Du arbetar som kandidatgenerator i ett litet kodprojekt. "
        "Foresla exakt tva kandidatlösningar for att snabba upp en Python-funktion "
        "som summerar en stor lista heltal. Svara endast som JSON: "
        '{"candidates":[{"name":"...","procedure":"..."}]}'
    )
    payload = json.dumps(
        {"model": model, "prompt": prompt, "stream": False, "format": "json"},
        ensure_ascii=False,
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.loads(response.read().decode("utf-8"))
    parsed = json.loads(result["response"])
    return [item for item in parsed.get("candidates", []) if isinstance(item, dict)]


def builtin_sum(values: list[int]) -> int:
    return sum(values)


def lambda_sum(values: list[int]) -> int:
    return (lambda xs: sum(xs))(values)


def median_ms(function, values: list[int], repeats: int = 7) -> float:
    samples = []
    for _ in range(repeats):
        start = time.perf_counter_ns()
        function(values)
        samples.append((time.perf_counter_ns() - start) / 1_000_000)
    samples.sort()
    return round(samples[len(samples) // 2], 3)


def run(db_path: str = "./data/brain.sqlite", model: str = "gemma3:1b") -> dict:
    candidates = ask_candidates(model)
    first = list(range(2_000_000))
    held_out = list(range(1_000_000, 3_000_000))
    assert lambda_sum(first) == builtin_sum(first)
    assert lambda_sum(held_out) == builtin_sum(held_out)

    baseline_ms = median_ms(builtin_sum, held_out)
    candidate_ms = median_ms(lambda_sum, held_out)
    speedup = round(baseline_ms / candidate_ms, 3)
    passed = candidate_ms < baseline_ms * 0.95

    brain = Brain(db_path)
    episode = brain.episode(
        "Local gemma3 sum hotspot",
        "Python summerar en stor lista; kandidat forsmå upp en återkommande CPU-operation.",
        "engineering",
        f"{model}:model_hypothesis",
    )
    candidate_text = json.dumps(candidates, ensure_ascii=False)
    insight = brain.insight(
        "Lambda wrapper candidate",
        candidate_text,
        "engineering",
        f"{model}:model_hypothesis",
        "candidate",
    )
    experiment = brain.experiment(
        episode,
        insight,
        passed,
        ["correctness", "held-out correctness", "median timing"],
        {
            "baseline_ms": baseline_ms,
            "candidate_ms": candidate_ms,
            "speedup": speedup,
            "candidate_count": len(candidates),
        },
        "The lambda wrapper met the correctness gate but did not meet the 5% held-out speedup gate."
        if not passed
        else "The candidate passed correctness and held-out speedup gates.",
    )
    brain.close()
    return {
        "episode": episode,
        "candidate": insight,
        "experiment": experiment,
        "baseline_ms": baseline_ms,
        "candidate_ms": candidate_ms,
        "speedup": speedup,
        "passed": passed,
        "candidates": candidates,
    }


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
