# Changelog

## [1.3.0] - 2026-12-28

### Added

- The delegation template asks for the user's own words, with any method they named, and marks a choice the coordinator
  made. A worker could not tell the two apart, so the coordinator's choice arrived with the user's authority. A fixed
  paragraph under the requirements says what the mark means: it gives way to a recorded precedent, the user's words do not.
- Workers report every recorded decision they replaced (`### Replaced precedents`). At the task gate the coordinator checks
  it against what the user asked for and names it, with its risk, in the final summary and the PR description.
- A child that the budget plugin holds is not a failed run, and not a finished one: a held Codex reviewer returned valid
  JSON with no findings, a held Claude reviewer exited 0 with nothing. The skill gives a check to run before reading a
  return, and says how to continue the child (`codex exec resume <id> "예"`; a Claude child is dispatched again).

### Fixed

- The task gate lists new files too. A plain `git diff` leaves them out, so a file outside the scope could pass unseen.
- The mode status and the context audit work in a read-only Codex sandbox, where bash cannot write the temporary file of a
  heredoc; the dashboard showed `error` there.
- The coordinator commits a worker's accepted files before merging, and the template tells workers to leave their changes
  uncommitted. A sandboxed Codex worker cannot write the repository's git directory, so a merge brought nothing.
- `worktree-setup.sh`: when the worktree already has part of a directory (some of it is committed), the ignored and
  untracked files it lacks are added. Before, the whole directory was skipped, so a worker missed local skills. What the
  branch removed does not come back, and nothing is written through a symlink in the worktree.
- The audit skill describes the `CHECK` row the script prints for a Codex fallback instead of promising `ok`.

### Why

Found in a review of every plugin with Codex as the second reviewer (2026-12-28); the first two additions are
Codex's own points on context-rail 0.4.0.

Evidence: z-lab `claude-x-codex-lab/worktree-handoff-1.3.0`: S01–S12, and L01: a real Codex worker left its files uncommitted
under both versions; the feature branch received none with 1.2.0's steps and both with 1.3.0's (one run each).
`precedent-lab/precedent-note-0.4.0-r2` for the marked choice and the report: with the mark alone a Codex worker kept the
precedent in 0/8 runs, with the paragraph and context-rail's clearer note in 10/10 (Sonnet 8/8 and 10/10).
Not measured: a coordinator following Gate 2's new check in a full run.

## [1.2.0] - 2026-10-30

### Added

- Six persistent settings choose the lanes' and reviewers' models and efforts: `codex-worker`, `codex-reviewer`,
  `claude-worker`, `claude-reviewer`, `worker-effort`, `review-effort` (the `CXC_*` variables of the same meaning keep
  working). Each resolves like the mode: its `CXC_*` variable → this project (`.claude-x-codex/settings`) → Claude
  Code's `/config` → your global file (`~/.config/claude-x-codex/settings`) → the default (`scripts/settings.py`).
- Set them with `/peer-coding:mode <setting> <value>|unset [--global]` (Codex `$peer-coding:mode …`); `status` lists
  all six with where each comes from, and a `note:` says when a higher level shadows what you set.
- On Claude Code the six are pickers in `/config` (plugin `userConfig` options). Codex has no settings menu for
  plugins, so the command is the route there.
- The dashboard shows the workers' and reviewers' models and efforts next to the mode (two `dashboard.json` entries).

### Changed

- The Codex worker default is now `terra` (was `luna`). `/peer-coding:mode codex-worker luna --global` keeps the old one.
- A model or effort the user set runs as set, `astra` or `max` included; `run` still asks before any escalation of its
  own, and doesn't offer the high-risk extra review when the configured reviewer already is that model.
- Every documented dispatch loads the settings in its own subshell, before any `cd` into a worker's worktree.

### Why

The models and efforts were environment variables only, so a choice lasted one shell and nothing showed which models
ran. User decisions (2026-10-30): persistent like the mode, `/config` above the global file, efforts per role; Codex
worker default `terra` (maintainer decision — no quality comparison was measured).

Evidence: z-lab `claude-x-codex-lab/model-settings-probes-1.2.0` (P01–P09: `/config` draws `userConfig` options as
pickers and saves them to the user settings file, P03; project settings files carry no plugin options, P05; Codex has
no plugin options, P06; terra and astra run in the documented forms, P08), `model-settings-probes-r2-1.2.0` (R01), and
`model-settings-1.2.0` (M01 resolution order 16/16, M02 dashboard on both hosts, M03 the mode skill on Claude Code and
Codex, M04 the standalone Codex worker, Codex reviewer and Claude worker blocks resolve the configured model and effort;
the Claude reviewer block and the Orca form were not run).

## [1.1.1] - 2026-10-16

### Changed

- `dashboard.json` declares the icon `🤝` that dashboard 0.2.0 shows before the label. Nothing else changes.

### Why

Delivery release: installed copies need the new declaration for dashboard 0.2.0 to show the icon (evidence: z-lab
`dashboard-lab/run-0.2.0` D06–D08).

## [1.1.0] - 2026-10-14

### Added

- `mode.sh status --json` and `dashboard.json`: the mode in effect, its source (`env`, `project`, `global`, `default`)
  and the value at each level show on the dashboard plugin (root Rule 11).

### Why

Every because-i-needed mode must show on the dashboard (maintainer decision, 2026-10-14).

Evidence: z-lab `dashboard-lab/run-0.1.0` D01 (Claude Code: `peer-coding on (project)` in the line), D02 (the audit's
levels), D04 (Codex); the contract in `tests/test_dashboard_contract.py`.

## [1.0.0] - 2026-10-02

### Changed

- Renamed from `claude-x-codex` to `peer-coding`. Commands are now `/peer-coding:run`, `/peer-coding:mode` and
  `/peer-coding:audit` (Codex `$peer-coding:…`), the install id is `peer-coding@because-i-needed`, and the mode note
  reads `[peer-coding: ON]`. Behavior is unchanged.
- Kept under the old name, because existing setups already use them: the state folder `.claude-x-codex/`, the user flag
  `~/.config/claude-x-codex/mode`, and the `CXC_*` variables. An existing mode setting still applies.

### Why

Claude Code 2.1.287 rejects plugin names that start with `claude-` ("Plugin name \"claude-x-codex\" is reserved"), so
the marketplace no longer validated. MAJOR because the install id and every command change. Existing installs move by
updating the marketplace, uninstalling the old plugin and installing the new one:

```bash
claude plugin marketplace update because-i-needed
claude plugin uninstall claude-x-codex@because-i-needed
claude plugin install peer-coding@because-i-needed
# Codex
codex plugin marketplace upgrade
codex plugin remove claude-x-codex@because-i-needed
codex plugin add peer-coding@because-i-needed
```

No experiment: a rename is a packaging change (root Rule 9).

## [0.3.1] - 2026-09-30

### Changed

- The README no longer points to plan-smith, which the marketplace retired. `run` still hands planning to a
  repository's dedicated planning skill when one is available.

### Why

plan-smith left the marketplace, so the README pointed to a plugin that can no longer be installed. `run` never named it, so its behavior is unchanged.

## [0.3.0] - 2026-09-30

### Changed

- Model settings now name a family. Every worker, reviewer, rebuttal and delta re-review resolves the newest model immediately before dispatch; versioned settings are raised to that family's newest. If the newest cannot be determined, the lane stops and reports why without a fallback. A sandboxed Codex main reruns that resolver command outside the sandbox first.
- Dispatch logs record the model id from the run itself, never a worker self-report. The Claude reviewer's raw JSON is retained.

### Fixed

- Quote plugin paths in documented shell commands so install paths containing spaces remain a single argument.

### Why

Pinned model ids age out, while a silent fallback or self-reported id cannot establish which model actually ran. Quoted paths make the documented commands work from installations whose path contains spaces.

Evidence: z-lab `claude-x-codex-lab/latest-model-0.3.0/` (W01–W03) and `latest-model-0.3.0-own-id/` (W04); shared resolver evidence in `plugin-platform-lab/latest-model-0.159.0/` (L01–L07), `latest-model-r2-0.159.0/` (L04r, L06r, L07r, L08), `latest-model-r3-0.159.0/` (L08i, L09), and `latest-model-r4-0.159.0/` (L02x). Not measured: a full orchestration run; a Codex main escalating the resolver out of its sandbox (the cache stayed fresh in W01–W04; L08i shows only that the same stale home refreshed when the lab reran the resolver outside the sandbox); Linux/WSL and other Claude override sources; access-restricted or retiring models; model quality; Orca workers reaching readiness; and repeated W04 runs. The resolver's platform and override-channel limits are recorded in the shared findings.

## [0.2.0] - 2026-09-29

### Changed

- Codex packaging and explicit mode invocation policy; emit structured prompt-hook context on both hosts, audit Codex hooks and uncommitted context, and resolve scripts from the installed skill path.

- Linked-worktree mode exclusions, host-aware invocation hints, AGENTS.override.md precedence and malformed-hook audit diagnostics.

### Fixed

- Host routing consistently honors configured reviewer model/effort. Audit reports pointer/fallback mentions as checks rather than treating a filename substring as proof of equivalent instructions.

### Why

Codex invoked the plain-text hook without delivering its context; structured additionalContext reached both Codex and Claude.

Evidence: z-lab `claude-x-codex-lab/codex-compat-0.2.0/` and `codex-mode-json-0.2.0/` (C01–C04). Compatibility checks cover the recorded fixtures, not
comparative model quality or every browser/device environment.
Additional setting-parity evidence: z-lab `claude-x-codex-lab/codex-parity-0.2.0/` (C05, C06).


Re-review evidence: z-lab `claude-x-codex-lab/codex-rereview-0.2.0/` (C07, C08); the source snapshot and pre-edit specification are in `plugin-platform-lab/codex-rereview-0.158.0/`.
