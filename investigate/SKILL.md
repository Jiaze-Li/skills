---
name: investigate
description: "Explicit requests only. Explain observed behavior, causes or past decisions with evidence. Read-only."
disable-model-invocation: true
---

# Investigate

Work only on the question the user named. Never start another skill.
Leave project files, live data, settings and remote state unchanged.
Use read-only observations or isolated, disposable experiments.

## Establish the facts

- Define the symptom or claim and what should happen. Check the premise.
- Reuse evidence that still matches the revision, input and environment.
- Follow the relevant entry point through actual callers to the observable result.
- Choose evidence that answers this question. Skip unrelated checks.
  - Defect: reproduce on the affected path and isolate the smallest trigger.
  - Performance: measure the baseline and isolate the expensive step under comparable load.
  - Existing capability: trace callers, data ownership, behavior and reuse boundaries.
  - History: consult the introducing change, later revisions and recorded decisions.
    Label inferred motives and gaps in the record.

## Test the explanation

For a causal question, identify credible alternatives and their different predictions.
Choose the cheapest observation or controlled experiment that best separates them.
Vary one factor where practical. Discard contradicted hypotheses.
Trace the surviving mechanism from trigger to outcome. Check a contrasting case.
A suspicious line, correlation or disappearance of symptoms alone proves little.

## Stop and report

Stop when evidence answers the question at the requested scope.
For a root cause, show how the mechanism accounts for the observed failure
and which observation distinguishes it from the strongest remaining alternative.
If available evidence cannot distinguish causes, report the unresolved alternatives,
the concrete blocker and the next discriminating check. Leave the cause unconfirmed.
Give the finding, reproducible evidence or source locations and material uncertainty.
Do not implement a fix or open a PR.
