---
name: architect
description: "Explicit requests only. Recommend a minimal design and identify what can be retired. Read-only."
disable-model-invocation: true
---

# Architect

Stay within the requested design decision. Do not edit, implement, publish or invoke other skills.
Reuse current findings. Verify any assumption that would change the recommendation.

## Choose a design

1. Identify the required behavior, invariants and observable acceptance criteria.
   Trace affected callers, interfaces, state owners and compatibility obligations.
2. Try the existing entry point first, then a local extension.
   For each new service, abstraction, setting or store, state what fails without it.
   Drop additions justified only by hypothetical future needs.
3. When there is a real choice, sketch at least two viable designs at the caller
   and ownership boundaries. Compare both against the same requirements,
   failure modes, migration risk and ongoing maintenance. Skip artificial alternatives.
4. Prefer one authority per fact, a shared path for equivalent behavior and
   callers that know little about internals. Resolve repeated workarounds at their source.
5. Identify every replaced path and its consumers, tests, rules and documentation.
   Plan migration before removal. Keep required compatibility and name the condition
   for retiring temporary paths. Preserve existing data and supported clients.

## Stop and report

Recommend the simplest sufficient option. Explain the decisive tradeoff,
what to reuse, change, add or retire and how to check the result.
Identify unresolved decisions and their consequences. If evidence is insufficient,
name the missing fact and how it would affect the choice. Stop before implementation.
