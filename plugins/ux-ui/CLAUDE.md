# ux-ui — development rules

Every shared rule in the root `CLAUDE.md` applies. This file holds only what is specific to ux-ui.
The original repository had no development-rules file for this plugin. Everything below was derived from facts checked in the code as of 2026-09-23.

Contents: two skills (`skills/build` for web, `skills/build-mobile` for mobile), two agents (`agents/ux-ui-art-director.md`,
`agents/ux-ui-mobile-art-director.md`, both `model: sonnet`, `effort: medium`), the hook `hooks/hooks.json` (PreToolUse → commit gate),
three scripts (`scripts/ui-commit-gate.sh`, `scripts/commit-roots.py`, `scripts/mobile-snapshot.sh`), and four MCP servers in `plugin.json`
(`chrome-devtools`, `mobile-mcp`, `ios-simulator`, `flutter`).

---

## Rule 1 — The plugin name and the MCP server keys are part of tool names

The agents' `tools:` and SKILL.md reference MCP tools as `mcp__plugin_ux-ui_<server-key>`
(`agents/*.md` frontmatter, the Bootstrap step of `skills/build/SKILL.md`). That name is built from **the plugin name + the `mcpServers` keys in `plugin.json`**.

- Renaming the plugin or a server key changes the agents' `tools:` and the SKILL.md reference in the same commit.
  Otherwise the art directors lose their measurement tools.
- Check: `grep -rn 'mcp__plugin_' plugins/ux-ui`
- The plugin name is also embedded in the ten READMEs' `/ux-ui:build` and `/ux-ui:build-mobile` and in the commit gate's block message. Before 1.2.0 the name was `ux-ui-builder`.

## Rule 2 — Copies of one fact change in the same commit

| Fact | Source | Copies |
|---|---|---|
| UI file types | `DEFAULT_GLOBS` in `scripts/ui-commit-gate.sh` | five READMEs (Features, Commit gate, FAQ), `skills/build-mobile/SKILL.md` Roles |
| Mobile measurement backend matrix | the §2 table in `skills/build-mobile/references/backend-detection.md` | the "Mobile measurement backends" table in five READMEs |
| Approval artifact JSON format | the JSON written by `ui-commit-gate.sh approve` | `skills/build/references/review-rubric.md`, `skills/build-mobile/references/mobile-review-rubric.md` |
| Script paths and subcommands | `scripts/*.sh` | `hooks/hooks.json`, both SKILL.md files, `backend-detection.md` (`${CLAUDE_PLUGIN_ROOT}/scripts/...`) |
| Bundled MCP list | `plugin.json` `mcpServers` | agents' `tools:`, five READMEs (Installation, Requirements) |
| Art director model and effort, Claude Code | `model:` and `effort:` in `agents/*.md` | resolver line in both SKILL.md files, five READMEs |
| Art director model and effort, Codex | the resolver line in `skills/build/references/host-codex.md` | its settings table, both SKILL.md files, five READMEs, the Codex paragraph of the five root READMEs |

## Rule 3 — Commit gate invariants

`ui-commit-gate.sh` runs **right before every Bash call** an installed user makes. Therefore:

- Keep the fast path that exits `0` immediately for anything that is not `git commit`.
- **Fail open**: unparseable input, no command, not a git repository → allow (`exit 0`). Never wedge the user's shell (the intent stated in the script's comments).
- Blocking is `exit 2` plus a stderr message. The stderr reaches the agent as the reason for the block.
- `git commit` counts when a shell operator follows it directly (`git commit;`, `(git commit)`, `git commit>log`).
  **Why (z-lab `ux-ui-lab/gate-and-paths-1.5.0-r3`, C01–C05, C11):** those forms passed without an approval.
  Controls: an ordinary commit stays blocked (C06); `git commit-tree` and `git log --grep commit` are no commits (C07, C08).
- `approve` takes the hash that `hash` printed before measuring and refuses any other; both refuse while a staged UI file
  has unstaged edits. The hash is over raw index entries (modes, full blob ids, paths). **Why (C12–C15):** two sessions
  share one index, so an approval covered what the other had staged; a binary file or a diff tool hid a change.
- **The gate judges the UI the commit would hold, not only the present index.** `commit-roots.py` copies the index, adds the
  UI files that the same call stages first or the commit takes itself, and the gate hashes that copy. The user's index and
  object store stay untouched, and nothing from the command is run.
  - **Why:** maintainer decision, 2026-12-28; `git commit -a` and `git add … && git commit` went through without an approval
    (`gate-and-paths-1.5.0-r3` C16–C22, C32). Hashing the copy, instead of refusing the forms, lets approved UI and calls without
    UI pass (C23–C27, C33, C34).
  - Not seen, and in the README: aliases, scripts, `$VAR` paths, other staging commands, a file the same call writes first.
- **Exemption is a committed `.gitattributes` entry (`ux-ui-exempt`), read from HEAD.** **Why:** the lab's specimens must not be
  reviewed (z-lab Article 7), and committing makes the exemption visible in the history (C28–C31).
- Keep the default extensions conservative: no bare `.ts`/`.js`/`.java`, no non-layout `.xml` (so backend-only commits are never blocked).
- Keep the JSON parser fallback (`jq` → `python3` → `node`). Some environments have no `jq`.
- Scripts keep their executable bit (git mode `100755`). A new script gets `chmod +x` before its commit.

## Rule 4 — After editing the gate, run the source script directly

The hook running in a session is **the script in the installed cache**. Editing the source does not change the current session's hook, so run the source directly.
From the repository root (verified 2026-09-23):

```bash
G="$PWD/plugins/ux-ui/scripts/ui-commit-gate.sh"
t=$(mktemp -d) && git -C "$t" init -q && echo '<p/>' > "$t/a.html" && git -C "$t" add a.html
c='{"tool_input":{"command":"git commit -m x"}}'
echo "$c" | CLAUDE_PROJECT_DIR="$t" bash "$G" 2>/dev/null; echo "exit=$?"          # 2 — unapproved UI commit blocked
echo '{"tool_input":{"command":"ls"}}' | CLAUDE_PROJECT_DIR="$t" bash "$G"; echo "exit=$?"  # 0 — fast path
(cd "$t" && bash "$G" approve demo dir "$(bash "$G" hash)" >/dev/null)
echo "$c" | CLAUDE_PROJECT_DIR="$t" bash "$G"; echo "exit=$?"                     # 0 — passes once this diff is approved
rm -rf "$t"
```

If you changed the extensions, run it once more with a file of that extension.

## Rule 5 — Host adapters and resource paths

- Codex uses the shared art-director bodies through an independent read-only execution route;
  Claude retains its registered agents and MCP tool allowlists. Discover actual MCP tool
  names on Codex instead of requiring Claude's namespaced prefix.
- Keep script commands in SKILL.md's host setup, with a plugin-root alias that works on both
  hosts. Backend references point to those commands. Never depend on a shell expanding an
  unset CLAUDE_PLUGIN_ROOT in a reference file.
- An agent body names a plugin file as `${CLAUDE_PLUGIN_ROOT}/…`; the Codex adapter tells the main agent to fill it in.
  **Why (`ux-ui-lab/gate-and-paths-1.5.0`, L01):** an agent runs in the user's project, where the relative path does not
  exist: 0/4 directors opened their reference with it, 4/4 with the absolute path.
- The gate's diagnostic names both web and mobile skills and both host invocation prefixes.
  Its exit semantics, extension list and staged-diff hash remain shared.
- Both host manifests must declare the same four MCP servers inline; do not add a second
  default `.mcp.json` that Claude might also discover.
- Resolve `UX_UI_CODEX_REVIEW_MODEL` and `UX_UI_CODEX_REVIEW_EFFORT` for both directors.
  CLI reviewers use `CXC_MODE=off`; native reviewers receive the same delegated role.
  Missing or disabled MCP backends must remain visible in the measurement report.

## Rule 6 — Every art director runs the newest Sonnet or Terra at `medium` effort

Web and mobile directors run on `sonnet` (Claude Code) or `terra` (Codex) at `medium` effort, whatever the main session runs (one known limit below)
(maintainer decision, 2026-12-29; up to 1.5.0 it was `opus`, and on Codex the main session's family and effort). They run the
newest model of that family that the installed CLI and account offer, resolved right before each dispatch (each retry too) with
`scripts/latest-model.py` (byte-identical in every plugin). The maintainer upgrades the CLIs; the plugin only chooses the newest
available model.

- Codex: `UX_UI_CODEX_REVIEW_MODEL` names a family or an id and is resolved to its family's newest; unset, `terra`.
  `UX_UI_CODEX_REVIEW_EFFORT` unset is `medium`. The command lives in `skills/build/references/host-codex.md`.
- Claude Code: the agent files set `model: sonnet` and `effort: medium`; both SKILL.md files run the resolver's `claude` mode
  first, because an `ANTHROPIC_DEFAULT_SONNET_MODEL` override would silently run an older model. Keep the `effort:` line although
  Sonnet's own default is `medium` too: without it a director took the main session's `high` (z-lab
  `ux-ui-lab/director-model-1.6.0`, E01–E04). The Agent call passes neither value, because one given there replaces the
  definition's (`-r2` M04, M05). `CLAUDE_CODE_EFFORT_LEVEL` wins over the definition (E07); the README says so.
- Claude Code, known limit: under a main session on an older Sonnet the alias runs that version (`-r2` M01; other families get the
  newest, M02). The Agent call takes only aliases and Rule 6 forbids a pinned id, so the skill has the main session report it (`-r3` S04).
- Exit 2 or 3 stops the step: no fallback model, and the main agent never reviews the render itself.
- Write no versioned model id in a skill, reference, agent or script — use placeholders (`<resolved id>`); a pin-scan test fails on one.
- Record the id that ran with the review, taken from the run (Codex run header `model:`, a native reviewer's receipt), never from the reviewer's report.

**Why:** measured in z-lab `plugin-platform-lab/latest-model-0.159.0/` (L01–L07) and
`latest-model-r2-0.159.0/`, `-r3-`, `-r4-` (L04r–L09, L02x; L08/L08i: a sandboxed shell cannot refresh the catalog,
so a sandboxed main reruns the resolver outside the sandbox before stopping): the live Codex catalog listed a newer model than the
bundled one, `-m <resolved id>` ran it, an `ANTHROPIC_DEFAULT_SONNET_MODEL` override made the `sonnet` alias run Haiku, and a
Codex agent's statement of its own model was wrong (plan-smith-lab N03). Wired skill: z-lab `ux-ui-lab/latest-model-1.4.0/` (R01, R02; R01: from a sandboxed Codex main the separate `codex exec`
director route could not start). Sonnet and Terra at `medium`, from both skills and the Codex adapter:
`ux-ui-lab/director-model-1.6.0/` (S01–S03, X01–X03; review quality against Opus was not measured).

## Codex compatibility evidence — 1.3.0

See z-lab `ux-ui-lab/codex-compat-1.3.0/` and `codex-compat-1.3.0-full-access/` (U01–U03) and the shared
`plugin-platform-lab/codex-final-0.158.0/` packaging/installer checks. These records
cover host wiring and the named fixture paths, not quality improvements. Keep the
existing workflow invariants when changing an adapter.

Additional setting-parity checks: z-lab `ux-ui-lab/codex-parity-1.3.0/` (U04, U05).

Re-review fixes: z-lab `ux-ui-lab/codex-rereview-1.3.0/` (U06–U08).
UI hashing no longer expands configured globs in the shell or loses Unicode/newline filenames. Resolve literal commit targets (including git -C), and store approvals at the worktree root even from nested directories. The target resolver requires Python 3.8+.

Approval metadata must remain valid JSON for quoted names and measurement paths.
