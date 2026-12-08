# Brain Research Note 003 — Hermes Agent as a Harness Reference

**Date:** 2026-12-08
**Status:** Static source review; runtime behavior not observed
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

Hermes is **not installed** in the local environment: neither `hermes` nor
`hermes-agent` is on `PATH`, and the REA check found no Hermes client registration.
No Hermes process was launched, no model request was made, and no runtime behavior
was captured. The observations below are source-code facts, not claims about observed
execution. No Hermes files were changed, and no Nous production graph or daemon was
read or written.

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

Do not adopt Hermes as a dependency or copy its gateway/plugin architecture. First
run the planned direct-instruction control for the procedure-transfer test. If the
model can apply a directly supplied rule, but not a retrieved one, the next experiment
can isolate the retrieval-to-context seam. Then build one local vertical slice using
the existing Ollama integration: one ModelAdapter, one Node, one bounded Cockpit
turn and append-only Field events.

Actual Hermes runtime observation remains open. Installing or launching Hermes in an
isolated environment is a separate step; this note intentionally makes no claim that
the source paths above were exercised.
