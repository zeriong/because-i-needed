<p align="center">
  <strong>because-i-needed</strong>
</p>

<p align="center">Works only with <strong>Claude Code</strong> and <strong>Codex CLI</strong>.</p>

<p align="center">
  <strong>Claude Code and Codex plugins I built because I needed them — project harnesses, measured UI, Claude × Codex orchestration, autonomous goal runs, a dashboard of every mode, a usage gate, and decision records that arrive with the file.</strong>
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

This repository is a Claude Code and Codex **plugin marketplace** with seven independent plugins. Install only the ones you need.

## Codex

The same seven plugins also support Codex CLI 0.158.0 or later. Install a chosen subset:

```bash
curl -fsSL https://raw.githubusercontent.com/zeriong/because-i-needed/main/install.sh | bash -s -- --host codex --only harness,ux-ui,peer-coding,free-hands,dashboard,budget,context-rail
```

Or use the CLI directly:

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

Start a new Codex session and invoke `$harness:build`, `$ux-ui:build`, `$ux-ui:build-mobile`, `$peer-coding:run`, or `$free-hands:run`. Use `$peer-coding:mode on` for automatic orchestration, `$peer-coding:audit` to inspect context parity, `$dashboard:audit` to see every mode, `$budget:mode 80` to stop at a usage threshold, and `$context-rail:build` to set up decision records. Review and trust installed hooks with `/hooks` before relying on automatic routing, the UI commit gate, free-hands enforcement, or the budget gate.

The installer defaults to Claude Code; `--host codex` selects Codex. Codex installs at user scope: omit `--scope` or use `--scope user`; project/local scope is rejected. Skills, scripts and workflow contracts are shared; each plugin includes a Codex manifest. Codex execution uses its own questions and independent agents. The harness generates `.codex/hooks.json`, `.codex/hooks/`, `.codex/scripts/review-gate.sh`, `.codex/scripts/latest-model.py` and `.agents/skills/`; existing Claude artifacts are preserved. UI measurement still requires the relevant browser/mobile tools. See each plugin's Codex section for details.

Each plugin documents its Codex settings below. Models and effort can be selected per writer/reviewer role; unconfigured roles run the newest model of the active session's family, except ux-ui's art directors, which run the newest Terra at `medium` effort. The harness can generate Claude, Codex or both layouts. CXC retains its cross-vendor model routing. Browser/device requirements and hook trust still apply.

## Plugins

### [harness](plugins/harness) · `v1.4.0`

**Build a project-tailored Claude Code or Codex harness from fact-based analysis, not a template.** It reads your repo's actual layering and separation of concerns, derives rules that each cite a `file:line` in your code, and generates `project-rules`, a deterministic `review-gate.sh`, a `UserPromptSubmit` hook, and a `harness-engineering` skill.

- **Use it when** you start Claude Code or Codex work on a project without a harness, or the structure changed enough that the old one no longer fits.
- **Entry:** `/harness:build` or *"build harness"*

[Read the harness README →](plugins/harness)

### [ux-ui](plugins/ux-ui) · `v1.6.0`

**Build web and mobile UI measured on the real render.** It captures real screenshots (chrome-devtools for web; a mobile MCP or CLI snapshot harness for React Native / Flutter / iOS / Android), has an art-director agent critique those measured snapshots, iterates until the UI is correct and elegant, and blocks `git commit` of UI until the exact staged diff is APPROVED.

- **Use it when** you build or change any component, page, or screen and want it verified on the actual render, not imagined.
- **Entry:** `/ux-ui:build` (web) · `/ux-ui:build-mobile` (mobile), or just ask to build a UI
- **Heads-up:** installing it registers a `PreToolUse` commit-gate hook (runs before every `Bash` call, blocks only UI commits) and four MCP servers.

[Read the ux-ui README →](plugins/ux-ui)

### [peer-coding](plugins/peer-coding) · `v1.3.0`

**Claude × Codex peer orchestration.** The main agent plans and owns every gate, routes work to fast Claude or bulk Codex workers whose models and efforts you choose (Claude Code `/config` or `/peer-coding:mode`), and the two vendors review each other's work — the main agent's own plan included — with one rebuttal round and evidence, not role, deciding. An audit makes sure both vendors start from the same project instructions. Unofficial community plugin.

- **Use it when** you have both Claude Code and Codex and want a second vendor's review on every phase of a feature.
- **Entry:** `/peer-coding:run`, or turn on `/peer-coding:mode on` so implementation requests go through it
- **Heads-up:** installing it registers a `UserPromptSubmit` hook (runs on every prompt, prints nothing while the mode is off).

[Read the peer-coding README →](plugins/peer-coding)

### [free-hands](plugins/free-hands) · `v0.8.0`

**Carry a finite goal through its checklist without asking or stopping.** When a decision would normally go to you, a five-role panel advises and the main agent decides from evidence.

- **Use it when** you want an agent to work through a bounded goal while recording decisions and resuming across interruptions.
- **Entry:** `/free-hands:run <goal>` (Claude Code) · `$free-hands:run <goal>` (Codex), or include “free-hands” in a prompt to get one entry question
- **Expected finish:** a separate Haiku estimator, started by a hook outside the agent's context, estimates each checklist item; the hooks time every item into the project's `.free-hands/timings.jsonl`, and the [dashboard](plugins/dashboard) shows when the goal should be done, corrected by measured model factors and the project's own record.
- **Heads-up:** hooks run on every prompt, session start, tool call, ask, shell command and stop, and when the checklist gains items they start a short background Haiku session on your account to estimate them (the budget plugin does not see it; `FREE_HANDS_ESTIMATOR=off` turns it off); with no active goal they are silent except for a one-question entry note when a prompt says “free-hands”. While items are open, Stop keeps the turn going up to 40 times; while a goal is active, a backstop hook denies the listed shell commands that merge into the default branch, delete remotely, deploy or publish (see the plugin README). Both act only in the session that started the run; other sessions in the repository are left alone.

[Read the free-hands README →](plugins/free-hands)

### [dashboard](plugins/dashboard) · `v0.4.0`

**See every because-i-needed mode you have on, in one line.** On Claude Code a line above the prompt shows each switch an enabled because-i-needed plugin declares — peer-coding's mode, a free-hands goal, a budget threshold, and any added later — with the level that sets it. On Codex the same is a command.

- **Use it when** you keep modes on at the project or global level and want to see them without asking.
- **Entry:** shows by itself on Claude Code; `/dashboard:audit` · `$dashboard:audit` for the levels
- **Heads-up:** on Claude Code it adds a plugin hooks module that runs `python3` at session start, after each turn and when the usage window moves; it draws nothing when no plugin declares a switch.

[Read the dashboard README →](plugins/dashboard)

### [budget](plugins/budget) · `v0.2.0`

**Stop every running session at a share of your usage window you choose, and decide whether to go on.** Past the threshold, each session's next tool call waits for one question — "지정한 n%에 도달했습니다, 작업을 이어서 진행하시겠어요?" — on Claude Code in its own dialog (five-hour window), on Codex as the agent's last message (7-day window).

- **Use it when** agents in several sessions could use up your window before you look.
- **Entry:** `/budget:mode 80` · `$budget:mode 80`; `off` to turn it off
- **Heads-up:** on Claude Code it adds a plugin hooks module that checks every tool call; on Codex, `PreToolUse` and `UserPromptSubmit` hooks. Under the threshold they let everything through.

[Read the budget README →](plugins/budget)

### [context-rail](plugins/context-rail) · `v0.4.0`

**Recorded decisions reach the agent when it opens the file they govern, not on every turn.** It moves file-specific decisions out of `CLAUDE.md`/`AGENTS.md` into `PRECEDENT.md` records beside the code, and installs a project hook that injects a file's decisions when the agent reads or edits the file. They arrive as precedents: how the code came to be this way and what went wrong before. What you ask for comes first; a changed decision overwrites its record, and the agent tells you which one it replaced.

- **Use it when** your instruction files keep growing with decisions about specific files, or agents that don't know the history repeat a mistake you already paid for.
- **Entry:** `/context-rail:build` · `$context-rail:build`; `/context-rail:audit` · `$context-rail:audit` to check
- **Heads-up:** the plugin adds no hooks of its own; `build` writes a hook and settings into your project after you confirm. `build` and `audit` are measured on Claude Code only; how agents use the records is measured on both hosts.

[Read the context-rail README →](plugins/context-rail)

## Retired plugins

### plan-smith — retired 2026-09-30 (last version 1.8.0)

In z-lab, plan-smith 1.6.0's pipeline (Claude Code, one task) was a net cost when the same model planned and implemented: planning alone used about 1.65× (Fable 5.1, completed) and at least 2.41× (Opus 5.5, cut off) the tokens of a whole base plan-and-implement chain, and the base plans already worked on the first try. Each figure is a single run per model. Savings were measured only on an approximated pipeline; a weaker implementer and plan quality on the real pipeline were not measured. See the [measurement](https://github.com/zeriong/z-lab/tree/main/plan-smith-lab/real-skill-tco-1.6.0) and the [retirement decision](https://github.com/zeriong/z-lab/tree/main/plan-smith-lab/analyze). The last source (1.8.0) remains in this repository's git history; versions up to 1.4.2 are at [zeriong/plan-smith](https://github.com/zeriong/plan-smith).

To remove an installed copy:

- Claude Code: `claude plugin uninstall plan-smith@bin` (add `--scope project` or `--scope local` if you installed it there). <!-- legacy-id -->
- Codex: `codex plugin remove plan-smith@bin`. <!-- legacy-id -->

## Installation

The installer lists the plugins and installs the ones you pick:

```bash
curl -fsSL https://raw.githubusercontent.com/zeriong/because-i-needed/main/install.sh | bash
```

↑/↓ (or j/k) to move, space to toggle, `a` for all, enter to install, `q` to quit — everything starts selected. Options: `--all`, `--only a,b`, `--list`, `--dry-run`, `--scope user|project|local`; through a pipe, pass them after `bash -s --` (e.g. `… | bash -s -- --only harness`). It runs the same `claude plugin` commands shown below.

Or add the marketplace yourself, then install the plugins you want:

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

Or in Claude Code: `/plugin` → Marketplaces → Add Marketplace → `https://github.com/zeriong/because-i-needed.git`, then install from the list.

Or wire it directly in `~/.claude/settings.json`:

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

### Installed as `bin` before?

The marketplace was renamed from `bin` to `because-i-needed`; plugin names and commands are unchanged. Uninstall, then install again as above:

```bash
# Claude Code — removing the marketplace also uninstalls its plugins
claude plugin marketplace remove bin
# Codex — remove each installed plugin first, or the old copies keep loading
codex plugin remove harness@bin
codex plugin remove ux-ui@bin
codex plugin remove claude-x-codex@bin
codex plugin marketplace remove bin
```

Settings keyed by the old id (`<plugin>@bin`) do not carry over.

### Installed claude-x-codex before?

The plugin `claude-x-codex` is now `peer-coding` (1.0.0): Claude Code reserves plugin names that start with `claude-`. Commands change from `/claude-x-codex:…` to `/peer-coding:…` (Codex `$peer-coding:…`). Update the marketplace, uninstall the old plugin, then install `peer-coding` as above:

```bash
claude plugin marketplace update because-i-needed
claude plugin uninstall claude-x-codex@because-i-needed
# Codex
codex plugin marketplace upgrade
codex plugin remove claude-x-codex@because-i-needed
```

The mode flag (`.claude-x-codex/mode`, `~/.config/claude-x-codex/mode`) and the `CXC_*` variables keep their names, so an existing setting still applies. In a project's `.claude/settings.json`, rename `claude-x-codex@because-i-needed` to `peer-coding@because-i-needed`; a run in `.claude-x-codex/<feature>/` resumes with `/peer-coding:run`.

## Naming

Every command reads **subject : action** — `/<plugin>:<skill>`.

- **The plugin is the subject** — what it works on (`harness`, `ux-ui`).
- **The skill is a verb** from one shared vocabulary, and a verb means the same thing in every plugin.
- Plugins stay separate, so you install only what you need and one plugin's hooks or MCP servers never come along with another.

| Verb | Meaning |
|---|---|
| `build` | Create an artifact in your project (a harness, a UI) |
| `forge` | Distill the conversation into a document (a plan) |
| `run` | Execute a task |
| `mode` | Switch a behavior on or off |
| `audit` | Inspect, read-only |
| `review` | Evaluate a result |

`forge` and `review` have no plugin at the moment.

## Repository layout

```
because-i-needed/
├── .claude-plugin/marketplace.json   # lists the seven plugins
├── install.sh                        # interactive installer (--host claude|codex)
└── plugins/
    ├── harness/                      # skill
    ├── ux-ui/                        # 2 skills + 2 agents + commit-gate hook + 4 MCPs
    ├── peer-coding/                  # 3 skills + prompt hook + 3 scripts
    ├── free-hands/                   # 1 skill + 5 agents + 4 hooks + 4 scripts
    ├── dashboard/                    # 1 skill + hooks module + 1 script
    ├── budget/                       # 1 skill + hooks module + 2 Codex hooks + 2 scripts
    └── context-rail/                 # 2 skills + project hook asset + 3 scripts
```

Each plugin folder is self-contained: its README, manifest, and everything it ships live under `plugins/<name>/`.

## Language policy

- Every README in this repository — this one and each plugin's — ships in **five languages**: `README.md` (English, the source), `README.ko.md` (한국어), `README.ja.md` (日本語), `README.zh-CN.md` (简体中文), `README.zh-TW.md` (繁體中文).
- A README change updates all five in the same commit. A new plugin ships all five from its first commit.
- READMEs are the only translated files. Everything else — `CLAUDE.md`, `SKILL.md`, `references/*.md`, `agents/*.md`, `CHANGELOG.md`, hook messages — is written in English. Trigger phrases that must match what a user types stay in the user's language.

## License

MIT. See [LICENSE](LICENSE).
