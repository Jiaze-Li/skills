---
name: intent-driven-execution
description: Turn an open-ended goal said in plain language (migration, speed-up, investigation, feature exploration, “自主推进”, “自主探索”, “太慢了”, “推进 V2 落地”) into five lines — Goal, Metric, Constraints, Feedback, Termination — get the user's OK, then execute on its own until the stop condition. Not for changes that fit in one sentence or for questions; do those directly.
---

# Intent-driven Execution

Use when the user names an outcome but not a full checklist. For a change you could describe in one sentence, or a question, skip this skill and just do it.

## Step 1: write five lines, then wait

Look at the current state first (repo, issues, data), only enough to make the lines concrete. Then reply in the user's language with only these five lines:

- **Goal:** what is true when done, in the user's terms. The outcome, not the first fix.
- **Metric:** something measurable that shows the goal is met: a count, a time, a pass/fail list. No invented scores.
- **Constraints:** 默认红线 (below) plus limits specific to this task.
- **Feedback:** how you check the Metric yourself, without the user: tests, measurements, comparison with old results. Name anything only the user can check.
- **Termination:** stop when Feedback proves the Metric, an agreed limit is reached, or no authorized work can make progress. Report unmet criteria as incomplete.

Wait for “行” or a correction. Apply a correction without asking again. A `/goal` explicitly confirming these five lines also counts as approval. It grants no extra permissions.

If the user only asked to discuss or plan, the five lines are the result: do not execute.

## 默认红线 (always part of Constraints; the user never has to write them)

- Never meet the Metric by weakening tests, checks or data, and never hide errors.
- Old data is never deleted or rewritten. Formal data migration or cutover waits for the user's explicit word (e.g. “开始迁移”).
- Loading a config or parameter pack never starts real instrument activity.
- Never guess what scientific data means to get past a blocker; ask.
- Merging: the user's own repos (Jiaze-Li/*) merge when all checks pass, then tell the user. Other people's repos (e.g. nbb2026/Transport-all): tell the user before merging. Changes to instrument control wait for the user's lab test. Releases only on the user's word. Stricter repository or project rules, and the `deliver` merge gate, win.
- No screen control of the user's computer when a terminal or the cloud can do it.

## Step 2: execute

Repeat: find the biggest gap to the Metric, make the smallest change that follows existing conventions, check it with Feedback, keep it or revert it. Cover what the goal needs beyond the named examples (all modes, save/restart/failure paths), and defer unrelated improvements. After each PR, recheck the original Metric and continue until Termination.

After two failures with the same approach, stop retrying it. Try a materially different authorized approach if the evidence supports it. If a step needs a user decision, test or permission, pause only that step. Finish independent work and batch unresolved questions.

**For code changes, explicitly invoke `deliver`** when installed (agent-delivery). Pass the approved five lines to its controller. They cover necessary technical dependencies and PR splits within Constraints, without a new sign-off per PR. Derive each Draft PR’s acceptance from Metric and Feedback. Keep all reserved decisions with the user. Without `deliver`, follow the repository’s normal PR process.

## Step 3: report

No progress updates. When you stop, send:

- one line: the result against the Metric;
- what the user must do next, if anything (a command to run, a decision).

Add evidence, assumptions or remaining limits only when they change the user's decision. If blocked, briefly state what failed, what you tried and what would unblock it.

## Example

User: “使用 intent-driven-execution。我现在的目标是完成 V2 迁移，并能正式投入日常科研使用。你自主推进。”

First reply:

- **Goal:** SpinLab V2 能替代旧版，日常分析都在 V2 里做
- **Metric:** 常用的几种测量（如 3ω、AHE、IV、RT）都能导入、算出结果、出图
- **Constraints:** 默认红线；旧版保留可用
- **Feedback:** 每种测量用真实数据跑一遍，和旧版结果对比一致
- **Termination:** 各项验证通过后停止。同一方法失败两次就换有依据的办法。需要你实测的先搁置，其他能做的做完后集中报告

User: “/goal 确认以上五条，开始验证，先不正式迁移。” The agent invokes `deliver` for code fixes and checks each workflow. Final report: “4 种里 3 种已和旧版对上。3ω 还需要你在 Mac 上跑下面这条命令验证。未正式迁移。”

For “最近开发太慢了，自主探索怎么提高效率”, the Metric would be something like “从提需求到 PR 合并的时间”, with a measured baseline before any change.
