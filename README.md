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

### 手动调用的工程方法

| 入口 | Claude Code | Codex | Antigravity CLI | 使用场景 |
| --- | --- | --- | --- | --- |
| [调查](investigate/SKILL.md) | `/investigate` | `$investigate` | `agy-method investigate` | 只读复现、追踪原因和证据，说明未确定的部分 |
| [设计](architect/SKILL.md) | `/architect` | `$architect` | `agy-method architect` | 只读比较可行方案，说明复用、迁移与删除范围 |
| [测试先行](tdd/SKILL.md) | `/tdd` | `$tdd` | `agy-method tdd` | 在授权范围内先验证失败，再实施、复验和重构 |

三者独立，只有用户点名才启用。按需任选，不互相调用，不接管项目权限或交付流程。Claude Code 和 Codex 中可直接输入命令加任务，例如 `/tdd 按刚才确认的方案执行`。无需启动模式、模型配置或后台服务。

**只维护一份**。GitHub 是源仓库。三个工具共用同一份本地检出，Claude Code 和 Codex 通过目录链接读取，agy 通过下面的命令读取。更新时只需在仓库根目录运行一次 `git pull --ff-only`。工具若已缓存命令，在新会话确认版本。不要把整个仓库放进自动发现目录。

**首次使用（macOS / Linux）** 在共享技能扫描目录之外克隆仓库，例如 `git clone https://github.com/Jiaze-Li/skills.git ~/src/skills`。已有克隆直接进入其根目录，执行以下命令。遇到同名文件或链接会保留原件，请检查冲突。

```sh
if [ -f ./agy-method ] && [ -f ./investigate/SKILL.md ] && [ -f ./architect/SKILL.md ] && [ -f ./tdd/SKILL.md ]; then
  for dir in "$HOME/.claude/skills" "${CODEX_HOME:-$HOME/.codex}/skills"; do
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
  alias agy-method="sh \"$PWD/agy-method\""
else
  echo "请先进入 skills 仓库根目录" >&2
fi
```

Claude Code 使用 `disable-model-invocation: true`，Codex 使用 `agents/openai.yaml` 的 `allow_implicit_invocation: false`。请勿再把这三个目录放到 `~/.agents/skills`、项目的 `.agents/skills` 或 agy 的自动发现目录中。检查并移除自己设置过的同名自动加载规则或覆盖配置。

**agy** 在目标项目目录运行 `agy-method investigate "复现导入失败并定位原因"`。上面的别名仅当前终端有效，可在 shell 配置中用仓库绝对路径定义，或直接用 `sh ~/src/skills/agy-method architect "比较两个迁移方案"`。它只向新的 `agy -i` 会话传入所选方法和任务。跨会话请附上计划或文件路径。已有会话可直接要求读取指定的 `SKILL.md` 并执行。无需注册可自动发现的 agy 技能。

## 新增与维护约定

1. **先判断是否真需要新 Skill。** 可重复调用、职责清晰、具有稳定输入/输出或操作约束的能力适合独立成 Skill；一般说明书、脚本资产应留在所属 Skill 目录。
2. **先登记到本 README。** 新增 Skill 时填上领域、职责、触发条件和实际入口路径；本表作为唯一总索引，避免维护多份彼此冲突的分类清单。
3. **稳定路径优先。** 现有目录名、`SKILL.md` 大小写及内部相对路径保持稳定，避免破坏现有外部引用与本地加载路径。
4. **保持轻量。** 维护科研专用与跨领域通用 Skills；工程交付规范仍在 Engineering Workflow 仓库维护。采用根目录平铺 + README 逻辑分类。
