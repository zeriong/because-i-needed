<p align="center"><strong>context-rail</strong></p>

<p align="center">仅适用于 <strong>Claude Code</strong> 和 <strong>Codex CLI</strong>。智能体如何使用记录在两者上都测量过；<code>build</code> 和 <code>audit</code> 在 Claude Code 上测量。</p>

<p align="center"><strong>已记录的决定不是每一轮都加载，而是在智能体打开它所管辖的文件时送达。</strong></p>

<p align="center"><a href=".claude-plugin/plugin.json"><img src="https://img.shields.io/badge/version-0.4.0-blue" alt="Version"></a> <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT"></a> <a href="https://docs.claude.com/en/docs/claude-code/plugins"><img src="https://img.shields.io/badge/Claude%20Code-Plugin-orange" alt="Claude Code Plugin"></a></p>

<p align="center"><a href="#开始">开始</a> &bull; <a href="#写入的内容">写入的内容</a> &bull; <a href="#记录">记录</a> &bull; <a href="#到达钩子">到达钩子</a> &bull; <a href="#当决定改变时">当决定改变时</a> &bull; <a href="#测量了什么">测量了什么</a> &bull; <a href="#codex">Codex</a> &bull; <a href="#要求">要求</a> &bull; <a href="#安装">安装</a></p>

<p align="center"><a href="README.md">English</a> &bull; <a href="README.ko.md">한국어</a> &bull; <a href="README.ja.md">日本語</a> &bull; <a href="README.zh-CN.md">简体中文</a> &bull; <a href="README.zh-TW.md">繁體中文</a></p>

<p align="center"><sub><a href="../../README.zh-CN.md">because-i-needed</a> 的一部分</sub></p>

---

`CLAUDE.md` 和 `AGENTS.md` 每一轮都会加载，所以写在里面的每条决定每一轮都要付出成本，也容易被其他内容淹没。context-rail 把针对具体文件的决定移到它所管辖的代码旁边，并安装一个钩子：当智能体读取或编辑该文件时，把这条决定放进上下文。始终加载的文件只会变小。

记录是**先例**：它说明这个文件怎样变成现在的样子，以及以前出过什么问题。不了解来龙去脉的智能体也能知道不该做什么。它不是锁：你的要求始终优先。

## 开始

- Claude Code：`/context-rail:build` —— 在当前仓库设置 rail。
- Codex：`$context-rail:build`。
- `/context-rail:audit`（Codex：`$context-rail:audit`）只检查已有的 rail，不做任何修改。

`build` 读取你的指令文件，为每一项编号，并给出一张表。表中分为：

- 保留的项
- 变成决定记录的项
- 变成路径规则的项
- 只提出建议的项（自动化、个人设置、工具已经强制的规则）

在你回答之前不会写入任何内容。个人项不会替你移动。

## 写入的内容

全部是项目文件，与每个克隆该仓库的人共享：

| 文件 | 内容 |
|---|---|
| `<dir>/PRECEDENT.md` | 该目录中文件的决定记录 |
| `.claude/rules/<topic>.md` | 作用于一组路径的规则，带 `paths:` frontmatter |
| `.claude/hooks/precedent-context.py` | 到达钩子 |
| `.claude/settings.json` | 把钩子接到 PostToolUse（Read、Edit、Write、MultiEdit、Bash）、PostToolUseFailure（Bash）和 SessionStart（压缩之后）；其他设置保持不变 |
| `.claude/context-rail.json` | 钩子管辖的源文件扩展名 |

从 `CLAUDE.md` 移出的项会从原处删除，不添加指针行。`build` 在前后分别以字符数和字节数测量指令文件，任一项增长即判为失败。

## 记录

```markdown
## tab-keys.mjs

### §stable-tab-keys — closing a tab never renumbers the others
- Since: 2026-09-02
- Decision: a key is assigned once and is never reused or shifted.
- Forbidden: renumbering the remaining keys after a close.
- Reason: shifting keys remounts the tabs to the right and drops their form input.
- Evidence: `tab-keys.test.mjs`
```

文件由其所在目录或上层目录中最近的 `PRECEDENT.md` 管辖。`## ` 标题写一个或多个文件名（`a.ts · b.ts`）；若名称指向一个真实文件，则只附加到该文件。完整格式见 [`skills/build/references/record-format.md`](skills/build/references/record-format.md)。

## 到达钩子

当智能体读取或编辑受管文件时，钩子会把该文件的章节放进上下文，后面附上一段说明如何使用这些记录的短文。读取包括 Read 工具，也包括 shell 中的 `cat`、`sed`、`grep` 等；编辑也包括 shell 命令（`cat > file`、`sed -i`）。

- 每个文件在每个会话、每个智能体中只触发一次，所以子智能体也会收到记录。如果期间有另一个智能体改写了该章节，会再次送达。
- 在 Claude Code 上，对话压缩之后也会再次送达。
- 失败的 shell 读取由 PostToolUseFailure 处理。

输出保持在 10,000 字符以下。不超过 6,000 字符的章节整段注入；更长的章节压缩为标题和决定行，放得下时也保留理由。超过 10,000 字符时，Claude Code 只显示预览，末尾的短文会被截掉。被 git 忽略的文件不会收到任何内容。内部出错时静默退出，绝不阻塞智能体。

编辑受管文件时，每条记录还会多一行提示：如果这次改动对该文件作出了新决定，就在同一次改动中记录下来。如果没有 `PRECEDENT.md` 管辖该文件，这一行会说明应在哪里创建（文件旁的 `<dir>/PRECEDENT.md`，每个目录一次）。只是读取这样的文件则什么都没有。

## 当决定改变时

决定会改变，你不必和一个文件争论。每个章节后面的短文给出了优先顺序：

1. **你的要求** —— 无论是直接提出，还是通过另一个智能体的分派说明转达。如果它需要做记录所禁止的事，智能体会照做，不会停下来询问，即使你从未提到那条记录。
2. **先例。** 如果不推翻先例也能完整满足你的要求，就保留先例。
3. **智能体自己的选择。** “更简单”或“理由看起来过时了”不足以推翻先例；它会作为建议写进报告。

决定改变时，智能体在同一次改动中覆盖原来的块。不会留下“已被取代”的标记；旧文本在 git 中。新的块写明现在的决定和改变的原因，并保留以前的教训：

```markdown
### §stable-tab-keys — keys follow the tab order
- Since: 2026-12-28
- Decision: closing a tab renumbers the rest, so the URL has no gaps.
- Forbidden: keeping form input only in the tab component.
- Reason: shared links must be short and predictable.
- Watch for: renumbering remounts the tabs to the right; on 2026-08-29 that dropped unsaved form input.
- Evidence: `tab-keys.test.mjs`
```

你不需要知道有这条记录：最终报告会说明替换了哪条先例、它原本防止了什么，以及你的要求中哪一部分需要这样做。

## 测量了什么

所有测量都在 [z-lab `precedent-lab/`](https://github.com/zeriong/z-lab/tree/main/precedent-lab)。条件为 Claude Code 2.1.296–2.1.358 和 Codex 0.163.0–0.180.0、headless；除非该行写明其他智能体，否则为 Opus、effort `xhigh`。

| 结论 | 结果 | 实验 |
|---|---|---|
| 注入章节正文而不是指针，禁止行会在第一次编辑前进入上下文 | 陷阱运行 3/15 → 44/45 | `real-env-rail-2.1.296` |
| 用户要求做记录所禁止的事时，即使没有提到记录，也会照做、覆盖原块、保留教训并在报告中说明 | Opus 10/10 · Sonnet 工作者 10/10 · Codex 工作者 10/10 · Codex 顶层会话 8/10 | `precedent-note-0.4.0-r2` |
| ……没有这段短文时 | Opus 7/10 · Codex 顶层会话 2/10 (同一轮中使用第一版短文时: 8/10 · 8/10) | `precedent-note-0.4.0` |
| 要求没有限定做法时，保留先例 | Opus 8/8 · Codex 顶层会话 8/8 | `precedent-note-0.4.0-r2` |
| 分派任务的智能体自己的选择（`coordinator's choice`）不会推翻先例 | Sonnet 工作者 10/10 · Codex 工作者 10/10 | `precedent-note-0.4.0-r2` |
| 无冲突的编辑照常进行 | 16/16 | `precedent-note-0.4.0-r2` |
| shell 写入也算编辑；另一个宿主改写的块和压缩后的记录会再次送达 | 确定性用例 22/22；真实 Claude Code 会话中压缩后送达：0.3.1 否 → 0.4.0 是 | `hook-sweep-0.4.0-r3`, `-r2` |
| `build` 把各项移到正确位置 | 5/5 次运行：14/14 项、全部检查通过、`CLAUDE.md` 1,906 → 540 字符 | `build-fidelity-0.1.0` |
| `audit` 在不做任何修改的情况下检查，并指出预先植入的缺陷 | 4/4 次运行：零修改、全部检查都执行、植入缺陷 3/3 被指出、误报 0 | `audit-canary-0.1.0` |
| 路径规则在首次接触匹配文件时加载 | Read、shell 读取、Write 都附上了规则 | `platform-r2-2.1.308-0.163.0` |
| 编辑没有记录的路径，会在代码旁边留下记录 | 这些路径的记录：无钩子 0/9，0.2.0 3/9，0.3.0 8/9；不产生决定的编辑没有创建记录（0/6） | `record-0.3.0` |
| 压缩后的节仍给出项目自身到达钩子给出的决定 | 私有仓库 2,681 个受管文件中，决定变少的文件 0 个（0.2.0：3 个） | `record-0.3.0` |
| 带限定语的决定行（`- 决定(范围):`、`- 决定 B1:`）在压缩和 `records-lint` 中也算作决定行 | 私有仓库 2,681 个受管文件：注入的带限定语决定行 243 → 292，被算作没有决定的块 277 → 266，决定缺失的文件 0 个 | `labels-0.3.1` |

0.3.1 及更早版本的短文作用相反：对没有点名记录的请求，它让智能体停下来请求确认。用那段文字测得的数字不适用于这个版本，因此已从上表移除（见[变更记录](CHANGELOG.md)）。

陷阱和 build 的结果来自合成 fixture 和一个私有仓库，每格 12–15 次运行。`precedent-note-0.4.0` 和 `-r2` 使用合成 fixture，每个任务 2 次运行。第一版短文有两项没有达到事先定下的标准（Codex 工作者保留先例 0/8），修改后在 `-r2` 中重新测量。`-r2` 仍有一项未达标：在其中一个冲突任务的两次运行中，Codex 顶层会话都用另一种办法（单独的 favicon 文件）满足了要求，记录保持不变（8/10，标准 9/10）。使用第一版短文时，它按要求完成了同一任务（2/2）。

**未测量**
- 其他模型或 effort、交互式会话、Orca 的双向工作者
- 用其他语言写的记录与这段短文的组合、大型仓库
- 用户是否会在最终报告中注意到被替换的先例
- 在 Codex 上运行 `build` 和 `audit`

## Codex

在 Codex 上，同样的技能会安装同样的钩子（`$context-rail:build`、`install-hooks.py --host codex` → `.codex/hooks/`、`.codex/hooks.json`）。

- **先信任两样东西：** 项目，以及 `/hooks` 中的这个钩子。未受信任的项目，其 `.codex/` 会被整个忽略。
- **在同一个项目中同时使用 Claude 和 Codex：** 两者读取相同的记录。一方覆盖的块会再次送达另一方。安装程序会给两个宿主相同的设置，不一致时会提示。
- **平台**（Codex 0.163.0、0.180.0）：PostToolUse 输出会送达模型。shell 读取以 `Bash` 到达，编辑以 `apply_patch` 到达。失败的 shell 调用仍会触发 PostToolUse。
- **在 Codex 上测量的：** 上表中的顶层会话（sol），以及接到 peer-coding 分派说明的工作者（terra）。
- **未测量：** 在 Codex 上运行 `build` 和 `audit`、嵌套的 `AGENTS.md` 何时加载。压缩后的再次送达仅限 Claude Code。

## 要求

- `PATH` 上的 `python3`（3.9 或更新）。
- `git` —— 钩子用它找到仓库根目录并跳过被忽略的文件。

## 安装

先添加市场，再安装插件：

```bash
claude plugin marketplace add https://github.com/zeriong/because-i-needed.git
claude plugin install context-rail@because-i-needed
```

Codex 请按照[市场说明](../../README.zh-CN.md#codex)操作。

## 许可证

MIT。见 [LICENSE](../../LICENSE)。
