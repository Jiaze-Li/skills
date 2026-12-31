---
name: tdd
description: Implement a scoped change test first, or verify an existing fix with independent regression evidence.
---

# Test-driven development

Respect the requested scope and repository rules. Tests only means no production edits.
Resolve any missing decision that changes the expected outcome before coding.

## Agree on the boundary

Use the public interface a caller relies on. Before writing tests, identify each
boundary, what it can detect and what it misses. Reuse the user's existing
agreement. Ask them to confirm any new boundary before adding its tests.
Check the project glossary and relevant architecture decisions when present.

Work through one behavior at a time. Finish its failing example and minimal fix
before starting another. Review refactoring separately. See [examples](tests.md)
and [external dependencies](mocking.md) for choosing observations.

## Choose the evidence

- State the user-visible promise and the source of the expected answer before editing.
  Use a requirement, independent calculation, approved fixture or existing contract.
  Never copy the implementation's answer into the expectation.
- Trace the real entry point to the observable result. Reuse the nearest useful test.
- Before adding cases, state exactly what must agree, change or stay unchanged.
  Start from a valid example. Change one deciding fact at a time so a different
  check cannot hide the missing protection. Include the nearest valid control.
- For each failing expectation, name the requirement it violates. If the promise
  still holds, leave the case out of the regression suite. A plausible extra
  restriction needs a separate decision. Prefer the smallest distinguishing set.

## Red, green, refactor

1. Run the focused check before changing production code. Confirm the intended failure.
   If already green, check the trigger, input and assertion. A setup error is inconclusive.
2. Make the smallest authorized fix. Rerun the same inputs and assertions.
   Change an expectation only with independent contrary evidence. Explain and repeat Red.
3. Check callers and compatibility before retiring obsolete behavior and its tests.
   Rerun the reproduction and controls. Follow project review and delivery requirements.

## Challenge a green test

For consequential changes, reuse the original failure if it isolates the risk.
Otherwise, in a disposable copy, remove one protection or restore one old effect.
Run the unchanged test. Require failure for that reason and a pass on the clean version.
If it stays green, separate equivalent behavior from a coverage gap. Strengthen the
closest check for a real gap and rerun. Stop after the material risks are distinguished.
Never mutate live systems, data or the user's working copy.

For refactoring compare the same inputs before and after. For speed measure the same load.
Use a safe substitute for unavailable hardware or UI and state what remains unverified.
Report evidence, remaining gaps and any skipped checks. Never claim an unrun check passed.
