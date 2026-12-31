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

### 工程方法

| 方法 | Claude Code 和 agy | Codex | 职责 |
| --- | --- | --- | --- |
| [意图执行](intent/SKILL.md) | `/intent` | `$intent` | 把多步骤开放目标写成五条约定，确认后自主推进到停止条件；代码改动遵循所在仓库和全局交付规则 |
| [调查](investigate/SKILL.md) | `/investigate` | `$investigate` | 只读调查，给出根因、证据和仍待验证的判断 |
| [设计](architect/SKILL.md) | `/architect` | `$architect` | 只读比较两种结构，说明职责归属、关键取舍和验证方法 |
| [测试先行](tdd/SKILL.md) | `/tdd` | `$tdd` | 先复现失败再实施，用对照和必要的变异测试验证关键保护 |

**共用一份源码**。每个方法只维护一个 `SKILL.md`。Claude Code 从 `~/.claude/skills` 读取，Codex 和 Antigravity CLI（agy）共用 `~/.agents/skills`。在仓库根目录运行 `git pull --ff-only` 即可更新已链接的技能。

**配置引用**。本仓库只维护技能正本。使用 [MacHost 资源管理](https://github.com/Jiaze-Li/MacHost#资源管理) 的机器，在私有策略中登记仓库路径和各客户端所需的链接。先用 `skill-catalog` 预览，再运行 `skill-links` 补齐缺失的目录链接。已有独立副本或错误链接时，先核实差异和恢复方式，不覆盖。其他系统沿用各自的客户端配置，避免同时启用多个安装器。

## 新增与维护约定

1. **先判断是否真需要新 Skill。** 可重复调用、职责清晰、具有稳定输入/输出或操作约束的能力适合独立成 Skill；一般说明书、脚本资产应留在所属 Skill 目录。
2. **先登记到本 README。** 新增 Skill 时填上领域、职责、触发条件和实际入口路径；本表作为唯一总索引，避免维护多份彼此冲突的分类清单。
3. **稳定路径优先。** 现有目录名、`SKILL.md` 大小写及内部相对路径保持稳定，避免破坏现有外部引用与本地加载路径。
4. **保持轻量。** 维护科研专用与跨领域通用 Skills；工程交付规范仍在 Engineering Workflow 仓库维护。采用根目录平铺 + README 逻辑分类。
