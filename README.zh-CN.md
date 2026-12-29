<p align="center">
  <strong>because-i-needed</strong>
</p>

<p align="center">仅适用于 <strong>Claude Code</strong> 和 <strong>Codex CLI</strong>。</p>

<p align="center">
  <strong>因为自己需要而做的 Claude Code 和 Codex 插件——项目 harness、基于实测的 UI、Claude × Codex 编排和自主目标执行、全部模式的仪表盘、用量门禁，以及随文件送达的决定记录。</strong>
</p>

<p align="center">
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT"></a>
  <a href="https://docs.claude.com/en/docs/claude-code/plugins"><img src="https://img.shields.io/badge/Claude%20Code-Plugin%20Marketplace-orange" alt="Claude Code Plugin Marketplace"></a>
</p>

<p align="center">
  <a href="README.md">English</a> &bull;
  <a href="README.ko.md">한국어</a> &bull;
  <a href="README.ja.md">日本語</a> &bull;
  <a href="README.zh-CN.md">简体中文</a> &bull;
  <a href="README.zh-TW.md">繁體中文</a>
</p>

---

本仓库是一个 Claude Code 和 Codex **插件市场**，包含七个相互独立的插件。按需安装即可。

## Codex

这7个插件也支持 Codex CLI 0.158.0 及以上版本。选择需要的插件安装：

```bash
curl -fsSL https://raw.githubusercontent.com/zeriong/because-i-needed/main/install.sh | bash -s -- --host codex --only harness,ux-ui,peer-coding,free-hands,dashboard,budget,context-rail
```

也可以直接使用 CLI：

```bash
codex plugin marketplace add https://github.com/zeriong/because-i-needed.git
codex plugin add harness@because-i-needed
codex plugin add ux-ui@because-i-needed
codex plugin add peer-coding@because-i-needed
codex plugin add free-hands@because-i-needed
codex plugin add dashboard@because-i-needed
codex plugin add budget@because-i-needed
codex plugin add context-rail@because-i-needed
```

在新的 Codex 会话中调用 `$harness:build`、`$ux-ui:build`、`$ux-ui:build-mobile`、`$peer-coding:run` 或 `$free-hands:run`。使用 `$peer-coding:mode on` 开启自动编排，使用 `$peer-coding:audit` 检查上下文，使用 `$dashboard:audit` 查看全部模式，使用 `$budget:mode 80` 在达到用量阈值时停止，使用 `$context-rail:build` 设置决定记录。在依赖自动路由、UI 提交门禁、free-hands 强制执行和 budget 门禁之前，请通过 `/hooks` 审核并信任已安装的钩子。

安装器默认使用 Claude Code；`--host codex` 选择 Codex。Codex 仅支持用户范围：省略 `--scope` 或使用 `--scope user`，project/local 范围会被拒绝。两个宿主共享技能、脚本和工作流程，每个插件另附 Codex 清单。Codex 使用自己的提问工具和独立代理。生成的 harness 使用 `.codex/hooks.json`、`.codex/hooks/`、`.codex/scripts/review-gate.sh`、`.codex/scripts/latest-model.py` 和 `.agents/skills/`，保留现有 Claude 文件。UI 实测仍需要对应的浏览器或移动工具。详情参阅各插件的 Codex 章节。

各插件的 Codex 章节提供配置方法。可分别指定编写者和评审者的模型及推理强度；未配置的角色将运行当前会话所属系列的最新模型，但 ux-ui 的艺术总监使用最新的 Terra，推理强度为 `medium`。harness 可生成 Claude、Codex 或双方配置。CXC 保留原有跨供应商路由。仍需满足浏览器、设备条件及钩子信任要求。

## 插件

### [harness](plugins/harness) · `v1.4.0`

**基于事实分析而非模板，构建为项目量身定制的 Claude Code 或 Codex harness。** 它直接读取仓库中实际的分层与关注点分离，推导出每条都引用你代码中 `file:line` 的规则，然后生成 `project-rules`、确定性的 `review-gate.sh`、`UserPromptSubmit` 钩子以及 `harness-engineering` 技能。

- **适用场景：** 在还没有 harness 配置的项目上开始使用 Claude Code 或 Codex，或者项目结构变化太大、旧配置已不再适用时。
- **入口：** `/harness:build` 或 *“build harness”*

[查看 harness 简体中文 README →](plugins/harness/README.zh-CN.md)

### [ux-ui](plugins/ux-ui) · `v1.6.0`

**以真实渲染的实测结果为依据构建 Web 与移动端 UI。** 它截取真实截图（Web 用 chrome-devtools；React Native / Flutter / iOS / Android 用移动端 MCP 或 CLI 快照 harness），让艺术总监智能体评审这些实测快照，反复迭代直到 UI 正确且优雅，并且在暂存的 diff 本身获得 APPROVED 之前拦截 UI 的 `git commit`。

- **适用场景：** 新建或修改任何组件、页面或界面，并希望在真实渲染上验证、而不是凭想象时。
- **入口：** `/ux-ui:build`（Web）· `/ux-ui:build-mobile`（移动端），或者直接让它构建 UI
- **注意：** 安装后会注册一个 `PreToolUse` 提交门禁钩子（在每次 `Bash` 调用前运行，只拦截 UI 提交）以及四个 MCP 服务器。

[查看 ux-ui 简体中文 README →](plugins/ux-ui/README.zh-CN.md)

### [peer-coding](plugins/peer-coding) · `v1.3.0`

**Claude × Codex 同伴编排。** 主智能体负责规划并做出每个关卡的决定，把工作分派给快速的 Claude 工作者或批量处理的 Codex 工作者，工作者的模型和推理强度由你选择（Claude Code 的 `/config` 或 `/peer-coding:mode`），两个厂商互相评审对方的工作——包括主智能体自己的计划。反驳只有一轮，裁定依据的是证据而不是角色。审计功能确保两个厂商从同样的项目指令出发。非官方社区插件。

- **适用场景：** 同时使用 Claude Code 和 Codex，并希望功能的每个阶段都经过另一个厂商的评审时。
- **入口：** `/peer-coding:run`，或用 `/peer-coding:mode on` 开启后，实现类请求都会走这个流程
- **注意：** 安装后会注册一个 `UserPromptSubmit` 钩子（在每条提示时运行，模式关闭时不输出任何内容）。

[查看 peer-coding 简体中文 README →](plugins/peer-coding/README.zh-CN.md)

### [free-hands](plugins/free-hands) · `v0.8.0`

**将有限目标的清单逐项完成，不提问、不停下。** 遇到原本需要用户决定的问题时，由五角色讨论面板提供建议，主智能体依据证据作决定。

- **适用场景：** 希望智能体完成范围明确的目标、记录决策，并能在中断后恢复时。
- **入口：** `/free-hands:run <目标>`（Claude Code）· `$free-hands:run <目标>`（Codex），也可在提示中写“free-hands”以先收到一次开始确认
- **预计完成时间：** 钩子在智能体上下文之外启动的独立 Haiku 估算器为清单每一项给出估计；钩子把每一项的实际用时记入项目的 `.free-hands/timings.jsonl`，[dashboard](plugins/dashboard) 显示按实测的模型系数和该项目自身记录校正后的预计完成时间。
- **注意：** 钩子会在每次提示、会话开始、工具调用、提问、shell 命令和停止时运行；清单新增事项时，还会用你的账户在后台启动一个简短的 Haiku 会话来估计（budget 插件看不到它，可用 `FREE_HANDS_ESTIMATOR=off` 关闭）。没有活动目标时保持静默，只有提示中出现“free-hands”时会发送一次开始问题。有未完成事项时，Stop 最多让当前轮继续40次；目标处于活动状态时，辅助钩子会拒绝列表中合并到默认分支、远程删除、部署或发布的 shell 命令（见插件 README）。两者都只在启动本次运行的会话中生效，不影响同一仓库中的其他会话。

[查看 free-hands 简体中文 README →](plugins/free-hands/README.zh-CN.md)

### [dashboard](plugins/dashboard) · `v0.4.0`

**一行看清你开启的所有 because-i-needed 模式。** 在 Claude Code 中，提示上方的一行会显示每个已启用的 because-i-needed 插件所声明的开关——peer-coding 的模式、free-hands 目标、budget 阈值，以及之后新增的任何开关——并标明由哪一级设置。在 Codex 中，同样的内容通过命令查看。

- **适用场景：** 在项目级或全局级保持某些模式开启，并希望无需询问就能看到它们时。
- **入口：** 在 Claude Code 中自动显示；`/dashboard:audit` · `$dashboard:audit` 查看各级设置
- **注意：** 在 Claude Code 中会添加一个插件钩子模块，在会话开始时、每一轮之后以及用量窗口变化时运行 `python3`；没有插件声明开关时不绘制任何内容。

[查看 dashboard 简体中文 README →](plugins/dashboard/README.zh-CN.md)

### [budget](plugins/budget) · `v0.2.0`

**在用量窗口达到你选定的比例时，让每个运行中的会话停下，并由你决定是否继续。** 超过阈值后，每个会话的下一次工具调用都会等待一个问题——“지정한 n%에 도달했습니다, 작업을 이어서 진행하시겠어요?”——在 Claude Code 中通过其自带对话框（五小时窗口），在 Codex 中作为智能体的最后一条消息（7 天窗口）。

- **适用场景：** 多个会话中的智能体可能在你察觉之前就用完用量窗口时。
- **入口：** `/budget:mode 80` · `$budget:mode 80`；`off` 关闭
- **注意：** 在 Claude Code 中会添加一个插件钩子模块，检查每一次工具调用；在 Codex 中则是 `PreToolUse` 和 `UserPromptSubmit` 钩子。未达到阈值时，一切照常放行。

[查看 budget 简体中文 README →](plugins/budget/README.zh-CN.md)

### [context-rail](plugins/context-rail) · `v0.4.0`

**已记录的决定不是每一轮都加载，而是在智能体打开它所管辖的文件时送达。** 它把针对具体文件的决定从 `CLAUDE.md`/`AGENTS.md` 移到代码旁的 `PRECEDENT.md` 记录中，并安装一个项目钩子：当智能体读取或编辑该文件时注入这些决定。它们作为先例送达：说明代码怎样变成现在的样子，以及以前出过什么问题。你的要求始终优先；决定改变时，智能体覆盖原记录，并告诉你替换了哪一条。

- **适用场景：** 指令文件因针对具体文件的决定而不断膨胀，或不了解来龙去脉的智能体重复你已经付过代价的错误时。
- **入口：** `/context-rail:build` · `$context-rail:build`；检查用 `/context-rail:audit` · `$context-rail:audit`
- **注意：** 插件本身不添加钩子；`build` 在你确认后把钩子和设置写入项目。`build` 和 `audit` 只在 Claude Code 上测量过；智能体如何使用记录则在两个宿主上都测量过。

[查看 context-rail 简体中文 README →](plugins/context-rail/README.zh-CN.md)

## 已退役的插件

### plan-smith — 于 2026-09-30 退役（最后版本 1.8.0）

在 z-lab 中，plan-smith 1.6.0 的流水线（Claude Code，一个任务）在同一模型负责规划和实现时总体上增加了成本。仅规划阶段就使用了完整基础规划与实现链 token 数的约 1.65 倍（Fable 5.1，已完成）和至少 2.41 倍（Opus 5.5，中止）；基础计划已在首次尝试时完成。每个数值都是对应模型的一次运行结果。节省只在近似流水线中测量过；真实流水线中的较弱实现者影响和计划质量都没有测量。[测量结果](https://github.com/zeriong/z-lab/tree/main/plan-smith-lab/real-skill-tco-1.6.0)和[退役决定](https://github.com/zeriong/z-lab/tree/main/plan-smith-lab/analyze)详见链接。最后的源代码（1.8.0）仍保留在本仓库的 git 历史中；截至 1.4.2 的版本位于[zeriong/plan-smith](https://github.com/zeriong/plan-smith)。

移除已安装副本：

- Claude Code：`claude plugin uninstall plan-smith@bin`（如果安装在 project 或 local 范围，请添加 `--scope project` 或 `--scope local`。） <!-- legacy-id -->
- Codex：`codex plugin remove plan-smith@bin` <!-- legacy-id -->

## 安装

安装脚本会列出插件，并只安装你选中的：

```bash
curl -fsSL https://raw.githubusercontent.com/zeriong/because-i-needed/main/install.sh | bash
```

↑/↓（或 j/k）移动，空格切换选择，`a` 全选，回车安装，`q` 退出——初始为全部选中。选项：`--all`、`--only a,b`、`--list`、`--dry-run`、`--scope user|project|local`；通过管道运行时，把它们放在 `bash -s --` 之后（例如 `… | bash -s -- --only harness`）。它执行的就是下面这些 `claude plugin` 命令。

或者自己添加插件市场，再安装需要的插件：

```bash
claude plugin marketplace add https://github.com/zeriong/because-i-needed.git
claude plugin install harness@because-i-needed
claude plugin install ux-ui@because-i-needed
claude plugin install peer-coding@because-i-needed
claude plugin install free-hands@because-i-needed
claude plugin install dashboard@because-i-needed
claude plugin install budget@because-i-needed
claude plugin install context-rail@because-i-needed
```

或者在 Claude Code 中：`/plugin` → Marketplaces → Add Marketplace → 输入 `https://github.com/zeriong/because-i-needed.git`，然后从列表中安装。

或者直接写入 `~/.claude/settings.json`：

```json
{
  "extraKnownMarketplaces": {
    "because-i-needed": {
      "source": { "source": "git", "url": "https://github.com/zeriong/because-i-needed.git" }
    }
  },
  "enabledPlugins": {
    "harness@because-i-needed": true,
    "ux-ui@because-i-needed": true,
    "peer-coding@because-i-needed": true,
    "free-hands@because-i-needed": true,
    "dashboard@because-i-needed": true,
    "budget@because-i-needed": true,
    "context-rail@because-i-needed": true
  }
}
```

### 以前以 `bin` 安装过？

插件市场已从 `bin` 更名为 `because-i-needed`，插件名称和命令不变。请先卸载，再按上文重新安装：

```bash
# Claude Code — 删除插件市场时也会卸载其中的插件
claude plugin marketplace remove bin
# Codex — 先删除已安装的每个插件，否则旧副本会继续加载
codex plugin remove harness@bin
codex plugin remove ux-ui@bin
codex plugin remove claude-x-codex@bin
codex plugin marketplace remove bin
```

绑定旧 ID（`<plugin>@bin`）的设置不会迁移。

### 以前安装过 claude-x-codex？

插件现已从 `claude-x-codex` 更名为 `peer-coding`（1.0.0）：Claude Code 会保留以 `claude-` 开头的插件名称。命令从 `/claude-x-codex:…` 改为 `/peer-coding:…`（Codex 使用 `$peer-coding:…`）。请更新插件市场、卸载旧插件，然后按上文安装 `peer-coding`：

```bash
claude plugin marketplace update because-i-needed
claude plugin uninstall claude-x-codex@because-i-needed
# Codex
codex plugin marketplace upgrade
codex plugin remove claude-x-codex@because-i-needed
```

模式标志（`.claude-x-codex/mode`、`~/.config/claude-x-codex/mode`）和 `CXC_*` 变量仍使用原名称，因此现有设置仍然有效。如果项目的 `.claude/settings.json` 中有 `claude-x-codex@because-i-needed`，请改为 `peer-coding@because-i-needed`。`.claude-x-codex/<feature>/` 中进行中的工作可用 `/peer-coding:run` 继续。

## 命名规则

每条命令都读作 **对象 : 动作** —— `/<插件>:<技能>`。

- **插件 = 对象** —— 它处理什么（`harness`、`ux-ui`）。
- **技能 = 动词** —— 从同一套共享词汇中选取，同一个动词在所有插件中含义相同。
- 插件保持独立：你只安装需要的插件，一个插件的钩子或 MCP 服务器不会随另一个插件一起装上。

| 动词 | 含义 |
|---|---|
| `build` | 在项目中生成产物（harness、UI 等） |
| `forge` | 把对话上下文提炼成文档（如计划） |
| `run` | 执行任务 |
| `mode` | 开启或关闭某种行为 |
| `audit` | 只读检查 |
| `review` | 评审结果 |

目前没有使用 `forge` 或 `review` 的插件。

## 仓库结构

```
because-i-needed/
├── .claude-plugin/marketplace.json   # 登记七个插件
├── install.sh                        # 交互式安装脚本（--host claude|codex）
└── plugins/
    ├── harness/                      # 技能
    ├── ux-ui/                        # 2 个技能 + 2 个智能体 + 提交门禁钩子 + 4 个 MCP
    ├── peer-coding/                  # 3 个技能 + 提示钩子 + 3 个脚本
    ├── free-hands/                   # 1 个技能 + 5 个智能体 + 4 个钩子 + 4 个脚本
    ├── dashboard/                    # 1 个技能 + 钩子模块 + 1 个脚本
    ├── budget/                       # 1 个技能 + 钩子模块 + 2 个 Codex 钩子 + 2 个脚本
    └── context-rail/                 # 2 个技能 + 项目钩子资产 + 3 个脚本
```

每个插件目录都是自包含的：它的 README、清单文件以及随插件发布的所有内容都位于 `plugins/<名称>/` 下。

## 语言策略

- 本仓库的每一份 README——包括本文件和各插件的 README——都提供**五种语言**：`README.md`（英语，原文）、`README.ko.md`（한국어）、`README.ja.md`（日本語）、`README.zh-CN.md`（简体中文）、`README.zh-TW.md`（繁體中文）。
- 修改 README 时，在同一次提交中同步更新全部五种语言。新插件从第一次提交起就提供全部五种语言。
- 只有 README 需要翻译。其他所有文件——`CLAUDE.md`、`SKILL.md`、`references/*.md`、`agents/*.md`、`CHANGELOG.md`、钩子消息——都用英文编写。必须与用户输入相匹配的触发短语保留原语言。

## 许可证

MIT。详见 [LICENSE](LICENSE)。
