---
name: build
description: "Build or change any frontend UI end-to-end, measured and reviewed, without extra user instruction. Use whenever implementing/editing UI — components, pages, screens, styles, layout, design tweaks. Drives chrome-devtools to MEASURE the real render, has the ux-ui-art-director agent critique the measured snapshots, iterates until elegant and correct, then records the approval that unblocks commit. Trigger on: build/implement/fix/redesign/style a component, page, screen, form, dashboard, modal, layout."
---

# UX/UI Builder — measure, critique, iterate, gate

## Host setup

Claude Code uses `/ux-ui:build` and its registered art director. Codex uses
`$ux-ui:build`; first read [references/host-codex.md](references/host-codex.md) for
MCP discovery, independent reviewer dispatch and hook trust.
`<plugin>` is `${CLAUDE_PLUGIN_ROOT}` when expanded by Claude Code, or the absolute
path two directories above this skill's directory on Codex. Resolve it from the
loaded SKILL.md path, never from the target project's working directory.
The art director runs the newest Sonnet (Claude Code) or Terra (Codex) at `medium` effort, resolved right
before every dispatch, re-critiques included. Codex: the resolver command in the host reference. Claude Code:
the agent definition sets both and its `sonnet` alias is the newest, so first run
`python3 "<plugin>/scripts/latest-model.py" claude sonnet --effort medium --project "<project root>"`; exit 2
means an `ANTHROPIC_DEFAULT_SONNET_MODEL` override would silently run an older model. Pass no `model` or
`effort` in the Agent call: a value there replaces the definition's. If your own session runs a Sonnet, the
director runs on that same version: name it in your report, and when it is not the newest, add that a session
on the newest Sonnet or on another family gets the newest director. On exit 2 or 3, do
not dispatch, do not substitute another model, and do not review the render yourself: tell the
user the resolver's `latest-model:` message and stop that step.
The commit-target resolver requires Python 3.8+. Check `python3 --version` before
claiming the commit gate is active. Stage and approve the exact UI diff, then commit in a
separate literal `git commit` call. The gate also counts what a call stages itself (`git add … && git commit`,
`git commit -a`, `git commit <path>`): anything beyond the approved UI is refused. It cannot see
shell aliases, generated commands, `$VAR` paths, or a file the same call writes first: don't combine those with a commit.

Agents implement UI poorly when they work from imagination. This skill removes
imagination from the loop: **every UI change is measured on the real render, critiqued
by an art director against the measured snapshots, and iterated until it is both
correct and elegant.** A commit hard-gate enforces it — you cannot commit UI that the
art director has not APPROVED against the exact staged diff.

Run this loop autonomously (no extra user prompting) whenever you build or change UI.

## Roles
- **You (main loop)** — plan, write the code, and MEASURE. You have the
  `chrome-devtools` MCP tools and the file tools. Measurement is *your* job and is
  mandatory; never hand the director imaginary states.
- **`ux-ui-art-director` agent** — critiques the measured artifacts and returns a
  verdict. It cannot edit code (reviewer/implementer separation). It may re-measure.
- **The gate** (`scripts/ui-commit-gate.sh`, wired as a PreToolUse hook) — blocks
  `git commit` of UI unless an APPROVED artifact matches the staged diff hash.

## References (read the relevant one when you reach that step)
- `references/design-principles.md` — the correctness + elegance bar (self-contained).
- `references/measurement-protocol.md` — the exact chrome-devtools capture protocol.
- `references/review-rubric.md` — verdict format + the APPROVED artifact contract.

---

## The loop

### 0. Bootstrap (self-check — zero-config)
- Confirm the `chrome-devtools` MCP tools are present in this session
  (Claude Code: `mcp__plugin_ux-ui_chrome-devtools__*`; Codex: discover the actual server tools). If missing, the plugin's MCP
  server failed to start (needs Node + Chrome). Tell the user how to fix, then stop.
- Find the dev server URL (project config; default `http://localhost:3000`). If it is
  not running, start it (prefer the project's own run/dev script) and wait until it
  responds. Never measure against a dead server.
- Pick a `<feature-slug>` for this change; artifacts live in `.ux-ui/measure/<slug>/`.

### 1. Plan the design (before writing code)
- Read `references/design-principles.md`. If the host project defines its own design
  rules (an `AGENTS.md` / `CLAUDE.md` design section, design tokens, a component library), read those
  — they win.
- Brainstorm a compact design intent for this specific feature: hierarchy, spacing
  scale, type roles, states, and the one signature element. Avoid the templated AI
  defaults called out in the principles. Keep this short; record it into
  `context.md` so the director knows the intent.

### 2. Build
- Implement the UI following the plan and existing app conventions. Reuse existing
  components/tokens; match the surrounding code's style.

### 3. Measure (mandatory — follow `references/measurement-protocol.md` exactly)
- First stage this change's UI files by name and run, from the project root,
  `"<plugin>/scripts/ui-commit-gate.sh" hash`. Record the printed hash in `context.md` and give it to the director: it
  names what is being measured, and the approval is refused for anything else. Do this again on every cycle. If the
  index holds UI files of another session, stop and say so; work in a separate worktree.
- Navigate, settle, and capture the required state × breakpoint matrix
  (default / hover / focus / loading / empty / error / long-content across
  mobile / tablet / desktop as applicable).
- Capture both screenshots and DOM/a11y snapshots. Record console errors, network
  failures, and a lighthouse audit.
- Write everything into `.ux-ui/measure/<slug>/` including `snapshots.md`,
  `signals.md`, and `context.md` (feature, route, what changed, design intent, which
  cells were skipped and why).

### 4. Critique (hard gate)
- Spawn the `ux-ui-art-director` through the host setup above. Give it the `.ux-ui/measure/<slug>/` path and
  the context. It reviews the measured artifacts and returns
  `VERDICT: APPROVED | CHANGES_REQUIRED` with findings (see `review-rubric.md`).

### 5. Iterate (autonomous, cap = 3)
- If `CHANGES_REQUIRED`: apply every critical/major finding exactly as instructed,
  then GO BACK TO STEP 3 (re-measure — the fix must be verified on the real render,
  not assumed). Re-critique with a fresh spawn of the director.
- Repeat until `APPROVED` or 3 cycles. If still not approved after 3, STOP and report
  the remaining blocking findings to the user. Do **not** write an approval — the
  commit stays blocked by design.

### 6. Record approval (unblocks commit)
- Only when the director returns `APPROVED`, run from the project root:
  `"<plugin>/scripts/ui-commit-gate.sh" approve <feature-slug> .ux-ui/measure/<slug>/ <hash from step 3>`
- It refuses when the staged UI is no longer what was measured → back to step 3.
- This writes `.ux-ui/approvals/<hash>.json`. The gate will now allow the commit for
  exactly this diff. Any further UI edit changes the hash → re-run the loop.

## Rules
- Measurement is never optional and never faked. No screenshot → no review → no commit.
- The director judges only measured artifacts. If a state is missing, capture it.
- Fully autonomous: do not ask the user between steps; only stop at the cap-3 failure
  or a broken environment.
- The approval binds to the diff hash, so "approve once and keep editing" is impossible.
