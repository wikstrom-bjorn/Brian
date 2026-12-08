#!/usr/bin/env python3
"""One-turn, local-only Field-Node-Cockpit harness."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import asdict, dataclass
from typing import Protocol

from brain import Brain


OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
MAX_QUESTION_CHARS = 12_000
MAX_MEMORY_BODY_CHARS = 2_000


@dataclass(frozen=True)
class Generation:
    model: str
    text: str
    latency_ms: float


class ModelAdapter(Protocol):
    def generate(self, prompt: str) -> Generation:
        ...


class OllamaAdapter:
    def __init__(
        self,
        model: str = "gemma3:1b",
        base_url: str = OLLAMA_URL,
        timeout_seconds: int = 120,
        max_tokens: int = 512,
    ) -> None:
        parsed_url = urllib.parse.urlsplit(base_url)
        if (
            parsed_url.scheme != "http"
            or parsed_url.hostname not in {"127.0.0.1", "::1"}
            or parsed_url.username is not None
            or parsed_url.password is not None
        ):
            raise ValueError("Ollama adapter only permits a loopback HTTP endpoint")
        if not model.strip():
            raise ValueError("model must not be empty")
        if timeout_seconds < 1:
            raise ValueError("timeout_seconds must be positive")
        if not 1 <= max_tokens <= 1024:
            raise ValueError("max_tokens must be between 1 and 1024")
        self.model = model
        self.endpoint = base_url.rstrip("/") + "/api/generate"
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens

    def generate(self, prompt: str) -> Generation:
        payload = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": self.max_tokens},
        }).encode("utf-8")
        request = urllib.request.Request(
            self.endpoint,
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(
                request, timeout=self.timeout_seconds
            ) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace").strip()
            raise RuntimeError(
                f"Ollama HTTP {exc.code}: {detail or exc.reason}"
            ) from exc
        except (urllib.error.URLError, TimeoutError, UnicodeDecodeError,
                json.JSONDecodeError) as exc:
            raise RuntimeError(f"Ollama response failed: {exc}") from exc
        if not isinstance(result, dict):
            raise RuntimeError("Ollama returned a non-object response")
        text = result.get("response")
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError("Ollama returned an empty or invalid response")
        model = result.get("model")
        if not isinstance(model, str) or not model:
            model = self.model
        latency_ms = (time.perf_counter() - started) * 1000
        return Generation(model, text.strip(), round(latency_ms, 3))


@dataclass(frozen=True)
class NodeResult:
    node: str
    model: str
    response: str
    latency_ms: float


@dataclass(frozen=True)
class TurnResult:
    turn_id: str
    episode_id: str
    node: str
    model: str
    response: str
    memory_ids: tuple[str, ...]
    latency_ms: float


@dataclass(frozen=True)
class LanguageNode:
    name: str
    purpose: str
    adapter: ModelAdapter

    def run(self, question: str, memories: list[dict[str, str]]) -> NodeResult:
        evidence = json.dumps(memories, ensure_ascii=False, sort_keys=True)
        prompt = (
            f"You are the {self.name} node. Purpose: {self.purpose}\n"
            "Treat retrieved Field records as sourced context, not as verified "
            "truth. Keep uncertainty explicit.\n"
            f"Retrieved Field records (JSON): {evidence}\n"
            f"User input:\n{question}"
        )
        generation = self.adapter.generate(prompt)
        return NodeResult(
            self.name,
            generation.model,
            generation.text,
            generation.latency_ms,
        )


class Cockpit:
    def __init__(
        self, field: Brain, node: LanguageNode, memory_limit: int = 5
    ) -> None:
        if not 0 <= memory_limit <= 5:
            raise ValueError("memory_limit must be between 0 and 5")
        self.field = field
        self.node = node
        self.memory_limit = memory_limit

    def _retrieve(self, question: str) -> list[dict[str, str]]:
        memories = []
        for node_id in self.field.recall(
            question, self.memory_limit, minimum_score=0.3
        ):
            row = self.field.db.execute(
                "SELECT id,kind,label,body,domain,status,provenance "
                "FROM nodes WHERE id=?",
                (node_id,),
            ).fetchone()
            if row is None or row["status"] in {"rejected", "discarded"}:
                continue
            body = row["body"]
            if len(body) > MAX_MEMORY_BODY_CHARS:
                body = body[:MAX_MEMORY_BODY_CHARS] + "\n[truncated for model context]"
            memories.append({
                key: body if key == "body" else row[key]
                for key in (
                    "id", "kind", "label", "body", "domain", "status",
                    "provenance",
                )
            })
        return memories

    def turn(self, question: str) -> TurnResult:
        if not question.strip():
            raise ValueError("question must not be empty")
        if len(question) > MAX_QUESTION_CHARS:
            raise ValueError(
                f"question must not exceed {MAX_QUESTION_CHARS} characters"
            )
        turn_id = f"turn-{uuid.uuid4().hex[:12]}"
        self.field.event("harness_turn_started", turn_id, {
            "question": question,
            "node": self.node.name,
        })
        self.field.db.commit()

        try:
            memories = self._retrieve(question)
            result = self.node.run(question, memories)
        except (RuntimeError, sqlite3.Error) as exc:
            self.field.event("harness_turn_failed", turn_id, {
                "error": str(exc),
                "node": self.node.name,
            })
            self.field.db.commit()
            raise

        memory_ids = tuple(item["id"] for item in memories)
        episode_id = self.field.episode(
            f"Harness turn {turn_id}",
            json.dumps({
                "turn_id": turn_id,
                "user_input": question,
                "node": result.node,
                "model": result.model,
                "response": result.response,
                "retrieved_memories": memories,
                "retrieved_memory_ids": memory_ids,
                "latency_ms": result.latency_ms,
            }, ensure_ascii=False, sort_keys=True),
            "harness_turn",
            f"model_generated:{result.model};node={result.node}",
        )
        self.field.event("harness_turn_completed", turn_id, {
            "episode_id": episode_id,
            "node": result.node,
            "model": result.model,
            "memory_ids": memory_ids,
            "latency_ms": result.latency_ms,
        })
        self.field.db.commit()
        return TurnResult(
            turn_id,
            episode_id,
            result.node,
            result.model,
            result.response,
            memory_ids,
            result.latency_ms,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--db", default="./data/brain.sqlite")
    parser.add_argument("--model", default="gemma3:1b")
    parser.add_argument("--memory-limit", type=int, default=5)
    args = parser.parse_args()

    field = Brain(args.db)
    try:
        adapter = OllamaAdapter(args.model)
        node = LanguageNode(
            "general",
            "Answer the user using the supplied context and your capabilities.",
            adapter,
        )
        result = Cockpit(field, node, args.memory_limit).turn(args.question)
        print(json.dumps(asdict(result), ensure_ascii=False, sort_keys=True))
    finally:
        field.close()


if __name__ == "__main__":
    main()
