# Brain Research Note 003 — Hermes Agent as a Harness Reference

**Date:** 2026-12-08
**Status:** Static source review plus constrained runtime spot-checks; full agent turn not observed
**Project:** Brain
**Target:** Nous Research Hermes Agent
**Reviewed source revision:** [`224b75dce43c71dbe05ff3bb3ed8d6860d891b8e`](https://github.com/NousResearch/hermes-agent/commit/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e)

## Question

Which concrete harness mechanisms in Hermes are useful references for Brain's
model-independent Field–Node–Cockpit goal, and which should Brain avoid copying?

## Evidence boundary

This review used the public README and source files at the revision above. The README
describes Hermes as a multi-provider agent with a CLI, messaging gateway, tools,
memory, skills, scheduling and subagents. The source review followed the model-client
initialization, conversation loop, tool round, tool executor, memory-provider
interface and transcript-persistence modules.

Hermes was not installed before this review: neither `hermes` nor `hermes-agent` was
on `PATH`, and the REA check found no Hermes client registration. With approval, the
pinned checkout and its Python dependencies were installed under `/tmp` in an isolated
virtual environment and temporary `HERMES_HOME`; no system-wide installation was
made.

One invocation through the modern `hermes` CLI unexpectedly auto-started a gateway
inside that temporary home and installed its default plugins there. The run did not
reach inference because the test toolset name was invalid. The specific gateway
process was stopped, its supervisor exited, and shutdown was confirmed in its log.
No gateway remains running. This side effect is recorded because it affects how a
future runtime test must be launched.

A separate direct `hermes-agent` run initialized with the valid, empty `bot_room`
toolset (zero tools) but was rejected before making a model request: Hermes requires a
64K context window and the installed local Ollama model advertises 32K. We did not
override this limit or fetch another model. A narrower call through Hermes's Ollama
provider adapter to `127.0.0.1` did succeed and returned the requested text. This
proves that this adapter path can route and normalize a local response; it does not
verify the full conversation loop, memory lifecycle or tool execution.

No Hermes source was modified, no user Hermes profile was used, and no Nous production
graph or daemon was read or written.

## Runtime spot-checks

- **Modern CLI side effect:** `hermes --safe-mode ... -z ...` initialized the
  temporary profile, started a gateway with a 600-second idle-exit policy, and
  attempted session creation. The unsupported toolset caused `invalid_params`.
  The gateway process was terminated with SIGTERM and its shutdown log confirmed
  teardown. Use the direct runner for any future one-shot test that must not start a
  gateway; verify the process table afterward.
- **Full agent limit:** the direct runner accepted the local Ollama provider and
  reported no tools for `bot_room`, then failed initialization because the server
  reports a 32,768-token window while Hermes enforces a 64,000-token minimum. No
  model request was made by this run.
- **Provider adapter:** `agent.auxiliary_client.resolve_provider_client` created an
  Ollama-compatible OpenAI client pointed at `http://127.0.0.1:11434/v1`. A text-only
  request returned exactly `BRAIN_RUNTIME_OK` (19 prompt tokens, 8 completion
  tokens). This was a real local inference request, not a mock, but it bypassed the
  main Hermes turn controller.

The only runtime behavior observed directly is therefore adapter-level routing and
response handling, plus startup/initialization behavior. Memory provider hooks,
conversation-loop retries and actual tool side effects remain unobserved.

## Source observations

1. **Model/provider routing is explicit, but not one uniform transport.** The README
   advertises model switching without code changes. Agent initialization selects
   different client paths for Anthropic Messages, Bedrock Converse, a mixture-of-agents
   route, or the default OpenAI-compatible client. Request construction then normalizes
   messages, tools, headers, middleware, retries and provider-specific details.
   Sources: [README](https://github.com/NousResearch/hermes-agent/blob/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e/README.md),
   [agent initialization](https://github.com/NousResearch/hermes-agent/blob/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e/agent/agent_init.py),
   [request assembly](https://github.com/NousResearch/hermes-agent/blob/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e/agent/turn_api_request.py).

2. **The turn controller is a stateful orchestration layer.** The conversation loop
   coordinates API calls, retries, fallbacks, compression and tool rounds. Tool
   validation rejects or repairs malformed calls before dispatch. A valid tool round
   is durably appended before tools execute; persistence failure prevents side effects.
   Sources: [conversation loop](https://github.com/NousResearch/hermes-agent/blob/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e/agent/conversation_loop.py),
   [tool validation](https://github.com/NousResearch/hermes-agent/blob/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e/agent/turn_tool_validation.py),
   [tool round](https://github.com/NousResearch/hermes-agent/blob/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e/agent/turn_tool_round.py).

3. **Memory is a lifecycle interface, not just prompt text.** A provider can initialize
   per session/profile, supply prompt context, prefetch recall, sync completed turns,
   expose tools, react to session switches/compression/delegation, and shut down.
   Hermes keeps the built-in provider and permits at most one external memory provider
   at a time. The manager scopes provider calls, bounds asynchronous work, redacts
   content before egress, and wraps recalled context so it can be removed from visible
   model output.
   Sources: [memory-provider contract](https://github.com/NousResearch/hermes-agent/blob/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e/agent/memory_provider.py),
   [memory manager](https://github.com/NousResearch/hermes-agent/blob/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e/agent/memory_manager.py),
   [memory context handling](https://github.com/NousResearch/hermes-agent/blob/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e/agent/memory_context.py).

4. **Transcript durability is a separate concern from memory extraction.** Hermes
   persists conversation rows and replay metadata to a session store. That transcript
   is not the same thing as its optional semantic/personal memory provider.
   Source: [session persistence](https://github.com/NousResearch/hermes-agent/blob/224b75dce43c71dbe05ff3bb3ed8d6860d891b8e/agent/session_persistence.py).

## Design inferences for Brain

Hermes demonstrates that a useful harness needs explicit boundaries around model
transport, turn control, tools, durable conversation state and memory lifecycle. It
does not establish that its product architecture is a cognitive architecture, nor
that a large provider ecosystem or a growing tool loop makes an agent more capable.

Brain should borrow the **seams and invariants**, not Hermes's overall scale:

- **Field:** keep Brain's local SQLite event/insight ledger as the source of truth.
  Model output may propose records, but persistence must retain source, status,
  uncertainty and feedback history.
- **ModelAdapter:** isolate provider-specific request/response details behind the
  smallest interface needed by the first experiment. The model is replaceable and
  owns no Brain state.
- **Node:** make a specialist a bounded operation over explicit inputs and evidence;
  return a candidate result with provenance rather than mutating the Field directly.
- **Cockpit:** own one visible, bounded turn state machine: intake, retrieve, route,
  validate, decide whether to persist, and report. Start with one Node rather than
  agent swarms or autonomous loops.
- **Tools:** validate names and argument shapes, make effects explicit, and persist
  the authorized action record before executing a side effect. Keep approvals and
  execution limits independent from model confidence.
- **Memory context:** retrieved claims remain sourced and revisable. Do not label all
  recalled text “authoritative”; preserve the distinction between evidence, derived
  hypotheses and confirmed facts.

## Decision and next step

Do not adopt Hermes as a dependency or copy its gateway/plugin architecture. The
planned direct-instruction control and first local vertical slice have since been
completed; the follow-up evidence is recorded below. Continue with bounded,
source-backed experiments rather than adding Hermes's product-scale surface.

Actual Hermes runtime observation remains open. Installing or launching Hermes in an
isolated environment is a separate step; this note intentionally makes no claim that
the source paths above were exercised.

## Follow-up — direct control and first Brain harness slice

The direct-instruction control was run after this review. In
`transfer-555f3f4df7ce`, `gemma3:1b` scored 0/9 in each of four arms: no memory,
lexical recall, exact keyed lookup, and the rule supplied directly in the question.
Lexical and keyed retrieval each found the rule in 9/9 trials. Sample direct-arm
responses returned the original inputs. This does not isolate a retrieval defect:
the tested model also failed with the procedure stated explicitly. The result is a
small synthetic observation, not a general capability claim.

Brain now has a first local slice in `harness.py`: a provider-neutral adapter
interface, one loopback-only Ollama adapter, one LanguageNode and one single-turn
Cockpit. Start events are committed before inference; failures are recorded; a
successful model response becomes a provenance-labeled source episode, not an
automatically trusted insight. One local call returned the requested sentinel and
persisted its turn. That initial call supplied five weak matches for an unrelated
prompt. Brain then added a 0.3 minimum lexical-score threshold and bounded memory
excerpts; a follow-up unrelated sentinel call supplied no memory and returned the
requested response. This confirms the adapter and turn path for these probes, not
general retrieval quality; the threshold is heuristic. The Brain implementation does
not prove Hermes's complete agent loop, tool validation or memory lifecycle.
