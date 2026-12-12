---
name: intent-driven-execution
description: Interpret the user's actual intent, discover necessary requirements beyond examples, and translate open-ended improvement, feature, investigation, refactoring or multi-step delivery requests into verifiable goals and bounded autonomous execution. Use when the user wants an agent to solve a problem rather than mechanically implement a list (e.g. “太慢了”, “我想加一个参数包”, “自主探索并完成”, “推进 V2 落地”). For discussion, provide a task brief or decision support, not unrequested execution. For simple explicit edits, execute directly without additional ceremony.
---

# Intent-driven Execution

## Purpose

Solve the user's actual problem, not merely the literal examples or the first proposed solution. Reduce the user's coordination burden while preserving their authority over goals, product/scientific semantics, consequential trade-offs and authorization.

This is a cross-domain thinking and execution skill, not a replacement for repository instructions, engineering delivery workflows, domain skills or permissions. Do not add mandatory review gates, infrastructure, agents, forms or reports just to use this skill.

## 1. Understand intent before committing to a solution

- Distinguish the desired outcome, explicit requirements, constraints, illustrative examples and tentative implementation ideas. Examples are evidence of intent, not an exhaustive specification unless the user explicitly limits scope. Explicit requirements and scope limits remain binding.
- Infer the problem behind the request from the user's workflow and existing context. Inspect the relevant system, existing conventions, available evidence and current state rather than relying on assumptions or asking the user to enumerate details discoverable by the agent.
- Discover necessary adjacent requirements, dependencies, failure modes and end-to-end usage scenarios. Cover the actual relevant surface, not just the fields or cases named in the request.
- Do not silently broaden the goal. Treat necessary completion as in scope; judge optional improvements by their net value; defer unrelated work. If a different goal seems more valuable, explain the distinction rather than substituting it without authorization.
- Distinguish a request to discuss, investigate, plan or draft instructions from authorization to implement or operate. A broad goal is not permission to take every possible action.

## 2. Choose the right feedback model

Scale formalization to the task. Simple tasks need no separate brief. For substantial work, maintain a short working definition of the objective, evidence/acceptance criteria, hard constraints, authorized scope, reasonable effort budget and stop/escalation conditions. State material assumptions; do not require the user to fill out a template or approve routine technical decisions.

| Task | Feedback / completion model |
| --- | --- |
| Optimization | Measure a representative baseline; optimize the actual outcome with comparable measurements and quality guardrails. |
| Feature | Discover complete relevant user journeys; verify functional acceptance scenarios, including persistence, failure and recovery where relevant. |
| Investigation | Test hypotheses against evidence; distinguish established facts, uncertainty and unresolved alternatives. Do not implement unrequested fixes. |
| Refactoring | Verify architectural invariants and behavior/scientific parity; address root causes rather than cosmetic metrics. |
| Multi-step delivery / migration | Maintain the actual blockers to the agreed end state; verify each resolution and re-evaluate readiness. |
| Decision | Compare alternatives, evidence, benefits, costs and trade-offs; return the material decision to the user when it belongs to them. |

A numerical objective is useful only when it represents the actual goal and is reliably measurable. Do not invent scores or optimize proxy metrics at the expense of correctness, usability, safety or total cost. If the task lacks an objective oracle, use evidence-backed acceptance criteria and escalate genuinely subjective choices.

## 3. Execute a bounded closed loop

When implementation is authorized:

1. Discover the current state and establish a baseline or acceptance scenarios.
2. Select the highest-value next action toward the agreed outcome, using existing project conventions and the simplest reliable approach.
3. Implement, test and observe actual results. Use safe, isolated and reversible experiments where appropriate.
4. Retain validated improvements, revert failed experiments without discarding user work, and re-evaluate remaining gaps. Update the working task definition if evidence reveals an omission within scope.
5. Continue while useful authorized work remains. Completing one edit, test, or PR is not necessarily completing the goal. Use the existing delivery process for each change; never bypass its controls.
6. Stop when the agreed outcome is evidenced, further benefit is immaterial relative to cost, the budget is reached, or a genuine blocker prevents further meaningful work. Preserve useful progress and state the next action.

Do not loop for its own sake. Use a finite, proportionate resource budget and evidence-based stopping conditions; do not impose universal iteration counts or thresholds. If no budget is supplied, choose a conservative initial bound appropriate to the task and disclose it when material. Never claim a global optimum from a finite search.

## 4. Authority and scope discipline

- The agent owns ordinary investigation, implementation, sequencing, verification and necessary requirement discovery within the authorized scope. The user owns intent, scientific/product meaning, priorities and material trade-offs.
- Ask only when ambiguity materially changes the outcome and cannot be resolved from evidence, when a consequential trade-off needs the user, or when an action requires separate authorization. Continue independent safe work where possible; batch genuine decision requests.
- Preserve existing hard constraints, data integrity, user work and authorization gates. Do not infer permission for formal data migration, release, merge, destructive edits, real instrument operation or external actions from a general goal. Follow explicit approvals and applicable project rules. Never invent data meanings to clear a blocker.
- Keep solutions simple. Prefer existing infrastructure and minimal sufficient changes over speculative generalization. Never reduce test validity, hide errors, change metrics/checks to manufacture success, or mark work complete without evidence.
- If tools or access are missing, report the limitation and what is still unverified; do not fabricate execution.

## 5. Examples (illustrative, not fixed recipes)

- **“测试太慢了，开发也太慢了”**: distinguish test execution, compilation, agent work, waiting and rework; measure the end-to-end feedback cycle, then iterate on the largest avoidable bottleneck while preserving final test quality and isolation. Do not assume faster tests alone solve the actual problem.
- **“PPMS 持久化一下，比如 Zurich 状态、仪器地址；再加个实验参数包，比如温度和场步长”**: inspect all relevant settings and measurement modes; distinguish last-used configuration, named reusable experimental presets and transient runtime state. Discover the complete relevant parameter set and necessary save/load/restart/failure scenarios. Preserve measurement semantics; loading configuration must not autonomously initiate real hardware activity. Avoid speculative cloud sync or unrelated features.
- **“我要正式迁移到 V2”**: understand the actual daily-use end state; discover necessary blockers beyond the issue list; repair, rehearse on isolated copies, compare data and exercise core workflows. Distinguish blocking issues from deferrable debt. Require evidence of no unexpected data loss or wrong mapping, and follow existing separate authorizations for real data writes, cutover and release. Do not guess unknown scientific data or treat issue closure as proof of readiness.

## 6. Deliver

Report the actual outcome and evidence, necessary scope discovered beyond the examples, material decisions and assumptions, remaining limitations or blockers, and whether the stop condition was reached. For a brief or discussion request, deliver the appropriate concise objective and execution instructions instead. Avoid redundant process narration; the user should not have to manage the agent's routine work.
