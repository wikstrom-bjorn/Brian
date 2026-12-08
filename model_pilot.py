#!/usr/bin/env python3
"""Small local-model pilot: candidate -> held-out test -> Brain verdict."""
from __future__ import annotations

import json
import os
import time
import urllib.request
import urllib.error
import ast
import subprocess
import sys
import tempfile
from pathlib import Path

from brain import Brain


OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")


def ask_candidates(model: str = "gemma3:1b", memory_context: str = "") -> list[dict]:
    prompt = (
        "Du arbetar som kandidatgenerator i ett litet kodprojekt. "
        "Foresla exakt tva kandidatlösningar for att snabba upp en Python-funktion "
        "som summerar en stor lista heltal. Svara endast som JSON: "
        '{"candidates":[{"name":"...","procedure":"...","code":"def candidate(values): ..."}]}'
    )
    if memory_context:
        prompt += (
            "\nBrain har tidigare återkallat följande hypoteser; använd dem bara som "
            "avgränsade ledtrådar och behåll osäkerhet:\n"
            + memory_context
        )
    payload = json.dumps(
        {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {
                "temperature": 0.2,
                "num_predict": 500,
                "repeat_penalty": 1.15,
            },
        },
        ensure_ascii=False,
    ).encode("utf-8")
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    last_error: Exception | None = None
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                result = json.loads(response.read().decode("utf-8"))
            parsed = json.loads(result["response"])
            return [item for item in parsed.get("candidates", []) if isinstance(item, dict)]
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace").strip()
            last_error = RuntimeError(
                f"Ollama HTTP {exc.code} for model {model}: "
                f"{detail or exc.reason}"
            )
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = RuntimeError(f"Ollama/model response failed: {exc}")
        if attempt == 0:
            time.sleep(2)
    raise RuntimeError(str(last_error or "Ollama request failed"))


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


ALLOWED_BUILTINS = {
    "abs", "all", "any", "enumerate", "len", "max", "min", "range", "sum", "zip",
}


def validate_candidate_code(code: str) -> None:
    if not isinstance(code, str) or not code.strip():
        raise ValueError("Candidate code is missing")
    tree = ast.parse(code, mode="exec")
    allowed = (
        ast.Module, ast.FunctionDef, ast.arguments, ast.arg,
        ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Name,
        ast.Store, ast.Load, ast.Return, ast.If, ast.For, ast.While,
        ast.Break, ast.Continue, ast.Pass,
        ast.BinOp, ast.UnaryOp, ast.Compare, ast.BoolOp,
        ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv,
        ast.Mod, ast.Pow, ast.LShift, ast.RShift, ast.BitOr,
        ast.BitAnd, ast.BitXor, ast.MatMult,
        ast.And, ast.Or, ast.Not, ast.Invert, ast.In, ast.NotIn,
        ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
        ast.Constant, ast.Tuple, ast.List, ast.Dict, ast.Set,
        ast.Subscript, ast.Slice, ast.ListComp, ast.SetComp,
        ast.DictComp, ast.comprehension,
        ast.Call, ast.Attribute, ast.Lambda,
        ast.Expr, ast.IfExp, ast.keyword,
    )
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    if len(functions) != 1 or functions[0].name != "candidate":
        raise ValueError("Candidate must contain exactly one function named candidate")
    for node in ast.walk(tree):
        if not isinstance(node, allowed):
            raise ValueError(f"Disallowed Python syntax: {type(node).__name__}")
        if isinstance(node, ast.Import) or isinstance(node, ast.ImportFrom):
            raise ValueError("Imports are not allowed")
        if isinstance(node, (ast.Attribute, ast.AsyncFunctionDef)):
            raise ValueError("Attributes and async functions are not allowed")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id not in ALLOWED_BUILTINS:
                raise ValueError(f"Disallowed function call: {node.func.id}")
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id in {"__import__", "open", "exec", "eval", "compile", "__builtins__"}:
                raise ValueError(f"Disallowed name: {node.id}")


def extract_candidate_code(candidate: dict) -> str:
    code = candidate.get("code")
    if isinstance(code, str) and code.strip():
        return code
    procedure = candidate.get("procedure")
    if not isinstance(procedure, str) or not procedure.strip():
        return ""
    try:
        tree = ast.parse(procedure)
    except SyntaxError:
        return ""
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            node.name = "candidate"
            node.decorator_list = []
            node.args.args = node.args.args[:1]
            return ast.unparse(ast.Module(body=[node], type_ignores=[]))
    return ""


def evaluate_candidate(code: str, training_values: list[int], held_out_values: list[int],
                       repeats: int = 7, timeout_seconds: int = 20) -> dict:
    validate_candidate_code(code)
    runner = r'''
import json
import resource
import sys
import time
import builtins

resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
safe_builtins = {name: getattr(builtins, name) for name in
                 ("abs","all","any","enumerate","len","max","min","range","sum","zip")}
namespace = {"__builtins__": safe_builtins}
payload = json.load(sys.stdin)
exec(payload["code"], namespace, namespace)
candidate = namespace["candidate"]

def median(function, values):
    samples = []
    for _ in range(payload["repeats"]):
        start = time.perf_counter_ns()
        function(values)
        samples.append((time.perf_counter_ns() - start) / 1000000)
    samples.sort()
    return round(samples[len(samples) // 2], 3)

training = payload["training"]
held_out = payload["held_out"]
baseline_ms = median(sum, held_out)
candidate_ms = median(candidate, held_out)
print(json.dumps({
    "training_correct": candidate(training) == sum(training),
    "held_out_correct": candidate(held_out) == sum(held_out),
    "baseline_ms": baseline_ms,
    "candidate_ms": candidate_ms,
    "speedup": round(baseline_ms / candidate_ms, 3) if candidate_ms else 0,
}))
'''
    payload = {
        "code": code,
        "training": training_values,
        "held_out": held_out_values,
        "repeats": repeats,
    }
    with tempfile.TemporaryDirectory(prefix="brain-candidate-") as temp_dir:
        script = Path(temp_dir) / "run_candidate.py"
        script.write_text(runner, encoding="utf-8")
        try:
            completed = subprocess.run(
                [sys.executable, "-I", "-S", str(script)],
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                timeout=timeout_seconds,
                cwd=temp_dir,
                env={"PATH": os.environ.get("PATH", ""), "PYTHONNOUSERSITE": "1"},
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("Candidate execution timed out") from exc
    if completed.returncode != 0:
        detail = completed.stderr.strip() or "no stderr"
        raise RuntimeError(f"Candidate execution failed: {detail[:500]}")
    try:
        return json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Candidate execution returned invalid JSON") from exc

def run(db_path: str = "./data/brain.sqlite", model: str = "gemma3:1b") -> dict:
    first = list(range(2_000_000))
    held_out = list(range(1_000_000, 3_000_000))

    brain = Brain(db_path)
    recalled_ids = brain.recall("Python sum hotspot held-out benchmark memory", 5)
    memory_parts = []
    for node_id in recalled_ids:
        row = brain.db.execute(
            "SELECT label,body,status,domain FROM nodes WHERE id=?", (node_id,)
        ).fetchone()
        if row:
            memory_parts.append(
                f"[{row['status']}; {row['domain']}] {row['label']}: {row['body']}"
            )
    memory_context = "\n".join(memory_parts)

    baseline_candidates = ask_candidates(model)
    memory_candidates = ask_candidates(model, memory_context)
    arms = [
        ("without_brain_memory", baseline_candidates),
        ("with_brain_memory", memory_candidates),
    ]
    results = []

    for arm_name, candidates in arms:
        episode = brain.episode(
            f"Local {model} sum hotspot ({arm_name})",
            "En lokal modell genererar kandidatkoder for Python-summering. "
            "Koden kor bara i avgransad subprocess efter AST-policyn.",
            "engineering",
            f"{model}:model_hypothesis:{arm_name}",
        )
        for index, candidate in enumerate(candidates[:2], start=1):
            name = str(candidate.get("name", f"candidate-{index}"))
            procedure = str(candidate.get("procedure", ""))
            code = extract_candidate_code(candidate)
            insight = brain.insight(
                name,
                json.dumps(candidate, ensure_ascii=False),
                "engineering",
                f"{model}:model_hypothesis:{arm_name}",
                "candidate",
            )
            try:
                measured = evaluate_candidate(code or "", first, held_out)
                passed = (
                    measured["training_correct"]
                    and measured["held_out_correct"]
                    and measured["candidate_ms"] < measured["baseline_ms"] * 0.95
                )
                rationale = (
                    "Correctness and held-out 5% speedup gates passed."
                    if passed
                    else "The candidate failed correctness or the held-out 5% speedup gate."
                )
            except (RuntimeError, ValueError) as exc:
                measured = {
                    "training_correct": False,
                    "held_out_correct": False,
                    "baseline_ms": 0,
                    "candidate_ms": 0,
                    "speedup": 0,
                    "error": str(exc),
                }
                passed = False
                rationale = f"The candidate was rejected by the sandbox/policy or timed out: {exc}"

            experiment = brain.experiment(
                episode,
                insight,
                passed,
                ["isolated AST validation", "training correctness", "held-out correctness", "median timing"],
                {
                    **measured,
                    "arm": arm_name,
                    "candidate_count": len(candidates),
                    "memory_context_chars": len(memory_context) if arm_name == "with_brain_memory" else 0,
                },
                rationale,
            )
            results.append({
                "arm": arm_name,
                "name": name,
                "procedure": procedure,
                "episode": episode,
                "candidate": insight,
                "experiment": experiment,
                "passed": passed,
                **measured,
            })

    brain.close()
    return {
        "model": model,
        "memory_context_chars": len(memory_context),
        "baseline_candidates": baseline_candidates,
        "memory_candidates": memory_candidates,
        "results": results,
    }


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
