# Changelog

## [1.6.0] - 2026-12-29

### Changed

- The web and mobile art directors review on the newest Sonnet (Claude Code) or the newest Terra (Codex), at `medium` effort,
  whatever the main session runs (one exception: Known limit below). Up to 1.5.0 they ran on Opus on Claude Code, and on the main session's family and effort on Codex.
- Codex: `UX_UI_CODEX_REVIEW_MODEL` and `UX_UI_CODEX_REVIEW_EFFORT` now default to `terra` and `medium`. Values you set still
  apply. The skill no longer has to know the main session's model, so it no longer asks for it.
- Claude Code: the check before each dispatch covers the `sonnet` alias, so `ANTHROPIC_DEFAULT_SONNET_MODEL` stops the review and
  `ANTHROPIC_DEFAULT_OPUS_MODEL` no longer does. `CLAUDE_CODE_EFFORT_LEVEL`, if you set it, replaces `medium`.

### Known limit

- On Claude Code, a main session on an older Sonnet gets a director on that same version (`director-model-1.6.0-r2` M01). The
  same held for Opus up to 1.5.0 (M03). The skill now has the main session say so in its report (`-r3` S04).

### Why

Maintainer decision, 2026-12-29.

Evidence: z-lab `ux-ui-lab/director-model-1.6.0`. On Claude Code both directors ran on Sonnet at `medium` from a Sonnet main session
at `high` (E01, E02, S01, S02); without the `effort` line they took over its `high` (E03, E04). On Codex a Sol main at `high` started
the web director on Terra at `medium` (X01), and the documented command, started directly, did so for both directors (X02, X03).
Not measured: whether they find as many defects as Opus did.

## [1.5.0] - 2026-12-28

### Fixed

- The commit gate sees a `git commit` followed directly by a shell operator: `git commit;`, `git commit&&…`,
  `(git commit)`, `git commit>log`, continued on the next line, or preceded by a line that ends in a comment. These passed without an approval.
- The hash covers binary UI files (a UTF-16 storyboard) and no longer depends on the user's diff settings. An approval
  written by an earlier version does not match: measure and approve once more.
- The two art directors name their references by the plugin's absolute path. The relative path does not exist in the
  user's project, so a director could not open the bar it judges by. The Codex adapter says how to fill in the path there.
- The rubric shows only the fields that `approve` writes to the approval file.

### Changed

- `approve` needs the hash that `hash` printed before measuring, and refuses when the staged UI has changed since. Claude
  and Codex in one working tree could approve a component that only the other one had staged.
- `hash` and `approve` fail when a staged UI file has unstaged edits: the render would show something else.
- The gate counts the UI files that a call stages itself: `git commit -a`, `git add … && git commit`, `git commit <path>`.
  These went through without an approval, which 1.4.1 left as a known gap (maintainer decision, 2026-12-28). Approved UI
  still passes in these forms, and so does a call that stages no UI.

### Added

- Exempt paths: UI files that a committed `.gitattributes` marks `ux-ui-exempt` (fixtures, experiment specimens) need no
  approval. It needs git 2.40 or later; an uncommitted entry exempts nothing.

### Why

Found in a review of every plugin with Codex as the second reviewer (2026-12-28).

Evidence: z-lab `ux-ui-lab/gate-and-paths-1.5.0-r3`: C01–C34 (1.4.1 and 1.5.0 on the same inputs), and
`gate-and-paths-1.5.0` (the first candidate, whose `approve` missed an edit made after `hash`) L01: in real Claude
Code sessions each director, dispatched as a subagent in another project, opened its reference 0/4 times with 1.4.1 and
4/4 with 1.5.0. Not measured: whether a director that reads its reference reviews better. The README lists what the gate
still cannot see.

## [1.4.1] - 2026-09-30

### Changed

- The Codex reference names this plugin's install id as `ux-ui@because-i-needed`, after the marketplace was renamed from `bin`. Nothing else changed.

## [1.4.0] - 2026-09-30

### Changed

- Codex directors default to the newest model of the main session's family. `UX_UI_CODEX_REVIEW_MODEL` may name a family or model id and is raised to that family's newest. It is resolved before every director dispatch and retry.
- If the newest model cannot be determined, the review stops and explains why without falling back. When a sandboxed Codex main cannot refresh the catalog, it asks to rerun that resolver command outside the sandbox first. If the main cannot see its own model or family, it asks the user to set `UX_UI_CODEX_REVIEW_MODEL`.
- On Claude Code, a redirected `opus` alias stops the dispatch instead of starting a different model.

### Why

A fixed director id can become stale, and a redirected Claude alias can silently run a different reviewer. Resolving immediately before dispatch preserves the selected family and stops when that cannot be established.

Evidence: z-lab `ux-ui-lab/latest-model-1.4.0/` (R01, R02); shared resolver evidence in `plugin-platform-lab/latest-model-0.159.0/` (L01–L07), `latest-model-r2-0.159.0/` (L04r, L06r, L07r, L08), `latest-model-r3-0.159.0/` (L08i, L09), and `latest-model-r4-0.159.0/` (L02x). R01 could not start the separate `codex exec` director route from a sandboxed Codex main. R01 took the own-family branch, so the stop-and-ask branch was not exercised. Not measured: a Codex main escalating the resolver out of its sandbox (L08i shows only that the same stale home refreshed when the lab reran the resolver outside); a director actually running on the resolved Codex id; the mobile director; a Claude-host director without an override; model quality; Linux/WSL and other Claude override sources; or access-restricted and retiring models.

## [1.3.0] - 2026-09-29

### Added

- Codex manifest, matching MCP configuration and independent read-only art-director dispatch. Shared staged-diff gate, mobile script resolution, and diagnostics for both hosts.

- Configurable Codex director model and reasoning effort, per-server MCP setup guidance, and explicit missing-measurement reporting for both web and mobile.

### Fixed

- UI hashing no longer expands configured globs in the shell or loses Unicode/newline filenames. Resolve literal commit targets (including git -C), and store approvals at the worktree root even from nested directories. The target resolver requires Python 3.8+.

- Serialize approval metadata as JSON so quoted names and backslashes remain valid.

### Why

Codex tool discovery and reviewer dispatch differ while measurement and approval contracts must stay shared.

Evidence: z-lab `ux-ui-lab/codex-compat-1.3.0/` and `codex-compat-1.3.0-full-access/` (U01–U03). Compatibility checks cover the recorded fixtures, not
comparative model quality or every browser/device environment.
Additional setting-parity evidence: z-lab `ux-ui-lab/codex-parity-1.3.0/` (U04, U05).


Re-review evidence: z-lab `ux-ui-lab/codex-rereview-1.3.0/` (U06–U08); the source snapshot and pre-edit specification are in `plugin-platform-lab/codex-rereview-0.158.0/`.
