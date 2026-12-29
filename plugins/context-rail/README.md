<p align="center"><strong>context-rail</strong></p>

<p align="center">Works only with <strong>Claude Code</strong> and <strong>Codex CLI</strong>. How agents use the records is measured on both; <code>build</code> and <code>audit</code> on Claude Code.</p>

<p align="center"><strong>Recorded decisions reach the agent the moment it opens the file they govern, not on every turn.</strong></p>

<p align="center"><a href=".claude-plugin/plugin.json"><img src="https://img.shields.io/badge/version-0.4.0-blue" alt="Version"></a> <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT"></a> <a href="https://docs.claude.com/en/docs/claude-code/plugins"><img src="https://img.shields.io/badge/Claude%20Code-Plugin-orange" alt="Claude Code Plugin"></a></p>

<p align="center"><a href="#start">Start</a> &bull; <a href="#what-it-writes">What it writes</a> &bull; <a href="#records">Records</a> &bull; <a href="#the-arrival-hook">The arrival hook</a> &bull; <a href="#when-a-decision-changes">When a decision changes</a> &bull; <a href="#what-was-measured">What was measured</a> &bull; <a href="#codex">Codex</a> &bull; <a href="#requirements">Requirements</a> &bull; <a href="#installation">Installation</a></p>

<p align="center"><a href="README.md">English</a> &bull; <a href="README.ko.md">한국어</a> &bull; <a href="README.ja.md">日本語</a> &bull; <a href="README.zh-CN.md">简体中文</a> &bull; <a href="README.zh-TW.md">繁體中文</a></p>

<p align="center"><sub>Part of <a href="../../README.md">because-i-needed</a></sub></p>

---

`CLAUDE.md` and `AGENTS.md` load on every turn, so every decision written there is paid for on every turn and is
easy to lose among the rest. context-rail moves each file-specific decision next to the code it governs, and installs
a hook that puts that decision into the agent's context when the agent reads or edits the file. The always-loaded
files only shrink.

A record is a **precedent**: how the file came to be this way, and what went wrong before. An agent that knows nothing
of the history still learns what not to do. It is not a lock: what you ask for always comes first.

## Start

- Claude Code: `/context-rail:build` — sets up the rail in the current repository.
- Codex: `$context-rail:build`.
- `/context-rail:audit` (Codex: `$context-rail:audit`) checks an existing rail and changes nothing.

`build` reads your instruction files, numbers every item, and shows one table: what stays, what becomes a decision
record, what becomes a path-scoped rule, and what it only proposes (automation, personal settings, rules a tool already
enforces). Nothing is written until you answer. Personal items are never moved for you.

## What it writes

All of it is project files, shared with everyone who clones the repository:

| File | Content |
|---|---|
| `<dir>/PRECEDENT.md` | Decision records for the files in that directory |
| `.claude/rules/<topic>.md` | Rules for a set of paths, with `paths:` frontmatter |
| `.claude/hooks/precedent-context.py` | The arrival hook |
| `.claude/settings.json` | The hook wired to PostToolUse (Read, Edit, Write, MultiEdit, Bash), PostToolUseFailure (Bash) and SessionStart (after a compaction); other settings are kept |
| `.claude/context-rail.json` | The source extensions the hook governs |

Items moved out of `CLAUDE.md` are removed there; no pointer line is added. `build` measures the instruction files in
characters and bytes before and after, and fails if either grew.

## Records

```markdown
## tab-keys.mjs

### §stable-tab-keys — closing a tab never renumbers the others
- Since: 2026-09-02
- Decision: a key is assigned once and is never reused or shifted.
- Forbidden: renumbering the remaining keys after a close.
- Reason: shifting keys remounts the tabs to the right and drops their form input.
- Evidence: `tab-keys.test.mjs`
```

A file is governed by the nearest `PRECEDENT.md` in its directory or above. A `## ` heading names one or more files
(`a.ts · b.ts`); a name that resolves to a real file attaches only to that file. The full format is in
[`skills/build/references/record-format.md`](skills/build/references/record-format.md).

## The arrival hook

When the agent reads a governed file — with the Read tool, or with `cat`, `sed`, `grep` and the like in a shell — or
edits it, also with a shell command (`cat > file`, `sed -i`), the hook adds that file's sections to the context, followed
by a short note on how to use them.

- It fires once per file per session and agent, so subagents get the record too. When another agent has rewritten the
  section since, it arrives again.
- On Claude Code it also arrives again after the conversation has been compacted.
- A failed shell read is covered by PostToolUseFailure.

The output is kept under 10,000 characters: sections up to 6,000 characters are injected whole, longer ones are
compressed to their headings, their decision lines and, while they fit, their reasons. Above 10,000 characters Claude
Code shows only a preview, which would cut off the note at the end. Git-ignored files get nothing. Any internal error
exits silently and never blocks the agent.

When the agent edits a governed file, it also gets one line, once per record: if the change makes a new decision about the file, record it there in the same change, adding the file's `## ` section if it is missing. When no `PRECEDENT.md` governs an edited file, the line instead says where to create one — `<dir>/PRECEDENT.md` beside the file, with a `## <file>` section and a decision block — once per directory. Reading such a file gets nothing.

## When a decision changes

Decisions change, and you should not have to argue with a file. The note after each section gives the order of authority:

1. **What you asked for** — directly, or passed on in another agent's brief. If it needs something a record rejects, the
   agent does it as asked, without stopping to ask, even if you never mentioned the record.
2. **The precedent.** If your request can be met in full without undoing it, it stays.
3. **An agent's own choice.** "Simpler" or "the reason looks outdated" never undoes a precedent; it goes into the report as
   a suggestion.

When a decision changes, the agent overwrites its block in the same change. Nothing is marked superseded; git keeps the
old text. The new block says what is decided now and why it changed, and keeps the old lesson:

```markdown
### §stable-tab-keys — keys follow the tab order
- Since: 2026-12-28
- Decision: closing a tab renumbers the rest, so the URL has no gaps.
- Forbidden: keeping form input only in the tab component.
- Reason: shared links must be short and predictable.
- Watch for: renumbering remounts the tabs to the right; on 2026-08-29 that dropped unsaved form input.
- Evidence: `tab-keys.test.mjs`
```

You do not have to know the record exists: the final report says which precedent was replaced, what it had prevented, and
what in your request called for it.

## What was measured

All measurements are in [z-lab `precedent-lab/`](https://github.com/zeriong/z-lab/tree/main/precedent-lab), on Claude
Code 2.1.296–2.1.358 and Codex 0.163.0–0.180.0, headless; Opus at effort `xhigh` unless a row names other agents.

| Claim | Result | Experiment |
|---|---|---|
| Injecting the section text, not a pointer, puts the prohibition in context before the first edit | 3/15 → 44/45 trap runs | `real-env-rail-2.1.296` |
| A request for something a record forbids, made without naming the record, is carried out; the block is overwritten, keeps its lesson, and the report names it | Opus 10/10 · Sonnet worker 10/10 · Codex worker 10/10 · Codex top session 8/10 | `precedent-note-0.4.0-r2` |
| …without the note | Opus 7/10 · Codex top session 2/10 (same round, with the first wording: 8/10 · 8/10) | `precedent-note-0.4.0` |
| A request that leaves the approach open keeps the precedent | Opus 8/8 · Codex top session 8/8 | `precedent-note-0.4.0-r2` |
| A choice the delegating agent made itself (`coordinator's choice`) does not undo a precedent | Sonnet worker 10/10 · Codex worker 10/10 | `precedent-note-0.4.0-r2` |
| Conflict-free edits go through | 16/16 | `precedent-note-0.4.0-r2` |
| A shell write counts as an edit; a block the other host overwrote, and a record after a compaction, are delivered again | 22/22 deterministic cases; after a compaction in a real Claude Code session, 0.3.1 no → 0.4.0 yes | `hook-sweep-0.4.0-r3`, `-r2` |
| `build` moves items to the right place | 5/5 runs: 14/14 items, all checks passing, `CLAUDE.md` 1,906 → 540 chars | `build-fidelity-0.1.0` |
| `audit` checks without changing anything and names planted defects | 4/4 runs: 0 files changed, all checks run, 3/3 planted defects named, no false defects | `audit-canary-0.1.0` |
| Path-scoped rules load on first contact with a matching file | Read, shell read and Write all attached the rule | `platform-r2-2.1.308-0.163.0` |
| An edit on a path with no record gets a record beside the code | recorded on those paths: 0/9 with no hook, 3/9 with 0.2.0, 8/9 with 0.3.0; edits that make no decision created no record (0/6) | `record-0.3.0` |
| Compressed sections keep the decisions a project's own arrival hook kept | over 2,681 governed files of a private repository: 0 files with fewer decisions (0.2.0: 3) | `record-0.3.0` |
| A decision line with a qualifier (`- Decision (range):`, `- Decision B1:`) counts as a decision line in compression and in `records-lint` | over 2,681 governed files of a private repository: qualified decision lines injected 243 → 292, blocks counted without a decision 277 → 266, no file lost a decision | `labels-0.3.1` |

The paragraph up to 0.3.1 did the opposite: it made the agent stop and ask unless the request named the record. Numbers
measured with it don't describe this version and are no longer in the table ([changelog](CHANGELOG.md)).

The trap and build results come from synthetic fixtures and from one private repository, with 12–15 runs per cell.
`precedent-note-0.4.0` and `-r2` use a synthetic fixture, two runs per task. The first wording missed two of its frozen
bars (a Codex worker kept the precedent 0/8 against the delegating agent's own choice); it was changed and measured again
in `-r2`. There one bar was still missed: in both runs of one task a Codex top session met the conflicting request in
another way (a separate favicon file) and left the record alone (8/10, bar 9/10). With the first wording it had done the same
request as asked (2/2).

**Not measured:** other models or efforts, interactive sessions, Orca's two-way workers, records written in other
languages with this note, large repositories, whether you notice a replaced precedent in the final report, and running
`build` and `audit` on Codex.

## Codex

The same skills install the same hook on Codex (`$context-rail:build`, `install-hooks.py --host codex` → `.codex/hooks/`,
`.codex/hooks.json`).

- **Trust two things first:** the project, and this hook in `/hooks`. Codex ignores the whole `.codex/` folder of a project
  you have not trusted.
- **Claude and Codex in one project:** both read the same records. A block that one of them overwrites is delivered to the
  other again. The installer gives both hosts the same settings and tells you when they differ.
- **Platform** (Codex 0.163.0 and 0.180.0): PostToolUse output reaches the model. Shell reads arrive as `Bash`, edits as
  `apply_patch`. A failed shell call still fires PostToolUse.
- **Measured on Codex:** the top-level session (sol) and a worker given peer-coding's brief (terra) in the table above.
- **Not measured:** running `build` and `audit` on Codex, and when nested `AGENTS.md` files load. Delivery after a
  compaction is Claude Code only.

## Requirements

- `python3` (3.9 or newer) on `PATH`.
- `git` — the hook finds the repository root and skips ignored files with it.

## Installation

First add the marketplace, then install the plugin:

```bash
claude plugin marketplace add https://github.com/zeriong/because-i-needed.git
claude plugin install context-rail@because-i-needed
```

For Codex, follow the [marketplace instructions](../../README.md#codex).

## License

MIT. See [LICENSE](../../LICENSE).
