---
name: tdd
description: "Explicit requests only. Implement a scoped change using a failing check followed by verification."
disable-model-invocation: true
---

# Test-driven implementation

Follow the user's scope, approved plan and project rules. Never chain skills.
If scope or the expected outcome is genuinely undecided, resolve it before editing.
A request for tests alone authorizes only tests. Use current evidence where still valid.

## Red

- Choose one observable behavior. Derive the expected result from requirements,
  an independent calculation, a trusted fixture or an existing contract.
  Never generate the expected value with the implementation under test.
- Reuse the closest focused test or write the smallest meaningful regression check.
  Include relevant units, tolerances or boundary cases when they affect correctness.
- Run it before changing production code. Confirm the intended failure.
  If it passes unexpectedly, check the trigger and whether a change is needed.
  An unrelated crash, missing fixture or broken setup does not count.

## Green and refactor

- Make the smallest change that satisfies the agreed behavior and nearby contracts.
- Rerun the same check with the same input. Keep assertions intact.
  If the expectation is wrong, justify the correction independently and repeat Red.
- Simplify the changed path and retire superseded code only after checking callers
  and compatibility. Rerun focused tests and the original reproduction.
- Repeat for remaining behaviors. Follow the project's required review and delivery gates.

## When a failing test is unsuitable

For behavior-preserving work, compare before and after on the same inputs.
For performance, use comparable baseline and post-change measurements.
For expensive UI or hardware tests, use the closest meaningful executable check
and disclose what the substitute cannot prove. Avoid building a new test system for one fix.

## Stop and report

Show the check, observed failure and passing result, or the alternative evidence and reason.
Report missing verification and blockers. Never claim a pass from skipped or unrelated checks.
