# skills

个人 AI Skills 仓库，包含科研专用能力与跨领域的通用 Agent 能力。**一个 Skill 对应一个稳定目录和一个当前有效入口**（`SKILL.md`）；历史版本通过 Git 恢复。

> **说明：** Engineering Workflow 已迁移至 [`Jiaze-Li/reviewloop/engineering/`](https://github.com/Jiaze-Li/reviewloop/tree/main/engineering)。历史旧任务的工程规范与合同按其各自记录的完整 commit SHA 从 Git 历史恢复。

## Skill 索引

### Scientific Computing — 科研数据处理

| Skill | 职责 | 何时使用 | 入口 |
| --- | --- | --- | --- |
| **AFM Gwyddion Style** | 从 AFM `.ibw` 数据生成指定 Gwyddion 风格科研图，内含处理脚本、固定配色与回归样例 | 已提供 AFM 数据，需要按既定流程处理并出图时 | [`afm-gwyddion-style/SKILL.md`](afm-gwyddion-style/SKILL.md) |

脚本、配色与测试文件属于该 Skill 的实现资产，不另计为独立 Skill。

### Research Communication — 科研表达

| Skill | 职责 | 何时使用 | 入口 |
| --- | --- | --- | --- |
| **Research Presenter** | 按既定物理科研汇报风格制作、修改和审核幻灯片 | 准备或修改本人的组会、学术报告 deck 时 | [`research-presenter/SKILL.md`](research-presenter/SKILL.md) |

### Agent Methods — 通用 Agent 方法

| Skill | 职责 | 何时使用 | 入口 |
| --- | --- | --- | --- |
| **Intent-driven Execution** | 把一句话目标写成五条（Goal、Metric、Constraints、Feedback、Termination），确认后自主执行到停止条件；改代码的部分交给 `deliver` | 开放式目标（迁移、提速、调查、功能探索、“自主推进”）；一句话能说清的改动和问答直接做 | [`intent-driven-execution/SKILL.md`](intent-driven-execution/SKILL.md) |

该 Skill 是跨领域方法，不替代 [`deliver`](https://github.com/Jiaze-Li/agent-delivery)、领域 Skill 或项目授权规则：它负责把目标写成五条并决定做什么，每个代码 PR 仍由 deliver 交付。

### 工程方法

| 方法 | Claude Code 和 agy | Codex | 职责 |
| --- | --- | --- | --- |
| [调查](investigate/SKILL.md) | `/investigate` | `$investigate` | 只读调查，给出根因、证据和仍待验证的判断 |
| [设计](architect/SKILL.md) | `/architect` | `$architect` | 只读比较两种结构，说明职责归属、关键取舍和验证方法 |
| [测试先行](tdd/SKILL.md) | `/tdd` | `$tdd` | 先复现失败再实施，用对照和必要的变异测试验证关键保护 |

**共用一份源码**。每个方法只维护一个 `SKILL.md`。Claude Code 从 `~/.claude/skills` 读取，Codex 和 Antigravity CLI（agy）共用 `~/.agents/skills`。以下命令只创建目录链接。以后在仓库根目录运行一次 `git pull --ff-only` 即可更新。

**首次设置（macOS / Linux）**。已有仓库可直接进入根目录。首次克隆可用 `git clone https://github.com/Jiaze-Li/skills.git ~/src/skills`，再执行 `cd ~/src/skills`。在仓库根目录运行以下命令，遇到同名文件或链接会保留原件。

```sh
if [ -f investigate/SKILL.md ] && [ -f architect/SKILL.md ] && [ -f tdd/SKILL.md ]; then
  for dir in "$HOME/.claude/skills" "$HOME/.agents/skills"; do
    mkdir -p "$dir" || continue
    for name in investigate architect tdd; do
      dst="$dir/$name"
      if [ -e "$dst" ] || [ -L "$dst" ]; then
        printf 'Already present: %s\n' "$dst"
      else
        ln -s "$PWD/$name" "$dst"
      fi
    done
  done
else
  echo "请先进入 skills 仓库根目录" >&2
fi
```

**从旧版升级**。确认共享目录的三个链接指向本仓库后，若 `${CODEX_HOME:-$HOME/.codex}/skills` 下还有指向同一位置的旧链接，可移除这些重复链接。保留其他文件及源码。若曾在 shell 配置中定义 `agy-method` 别名，可删除该定义，直接使用表中的命令。

## 新增与维护约定

1. **先判断是否真需要新 Skill。** 可重复调用、职责清晰、具有稳定输入/输出或操作约束的能力适合独立成 Skill；一般说明书、脚本资产应留在所属 Skill 目录。
2. **先登记到本 README。** 新增 Skill 时填上领域、职责、触发条件和实际入口路径；本表作为唯一总索引，避免维护多份彼此冲突的分类清单。
3. **稳定路径优先。** 现有目录名、`SKILL.md` 大小写及内部相对路径保持稳定，避免破坏现有外部引用与本地加载路径。
4. **保持轻量。** 维护科研专用与跨领域通用 Skills；工程交付规范仍在 Engineering Workflow 仓库维护。采用根目录平铺 + README 逻辑分类。
