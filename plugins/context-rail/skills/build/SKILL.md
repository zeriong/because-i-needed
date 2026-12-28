---
name: build
description: "Sets up a context rail in the current project: moves file-specific decisions out of always-loaded instruction files (CLAUDE.md, AGENTS.md) into PRECEDENT.md records beside the code, moves path-specific rules into path-scoped rule files, and installs an arrival hook that injects a file's recorded decisions as precedents the moment an agent reads or edits it: they say what went wrong before, and what the user asks for outranks them. Resident instructions only shrink. Trigger keywords — \"context rail 깔아줘\", \"규칙 정규화\" (normalize the rules), \"set up context rail\", \"normalize project rules\", \"context-rail:build\"."
---

# context-rail:build

## Host setup

Claude Code uses `/context-rail:build`; Codex uses `$context-rail:build` and reads
[references/host-codex.md](references/host-codex.md) first. Set `host=claude|codex|both` from the request; default to
the current host. `<plugin>` is `${CLAUDE_PLUGIN_ROOT}` on Claude Code, or the directory two levels above this skill's
directory on Codex — resolve it from the loaded SKILL.md path, never from the project's working directory. `<skill>` is
`<plugin>/skills/build`. Python 3.9+ and git are required.

## What this produces

1. `.claude/hooks/precedent-context.py` and its wiring in `.claude/settings.json` (PostToolUse
   `Read|Edit|Write|MultiEdit|Bash`, PostToolUseFailure `Bash`, SessionStart `compact`) — Codex: `.codex/hooks/…` and
   `.codex/hooks.json`.
2. `.claude/context-rail.json` — the source extensions the hook governs, and the record file name and field labels when
   the project does not use the defaults.
3. `PRECEDENT.md` records beside the code, in [references/record-format.md](references/record-format.md). A project's
   `context-rail.json` may name another file in `recordFile`; that name then replaces `PRECEDENT.md` in every step below,
   because the hook reads no other.
4. Path-scoped rule files for rules that apply to a set of paths.
5. Smaller resident files: each moved item is removed from where it was.

Everything is a project file, shared with everyone who clones the repository. Nothing is installed per user.

## Absolute rules

1. **Every claim cites a `file:line`** read in this run. No item is classified from memory.
2. **No invented decisions.** Records hold what the resident item or the user said; a missing field stays missing.
3. **One confirmation before writing.** The disposition table goes to the user once (Phase 3); nothing is moved,
   removed or created before the answer. Personal items are only proposed, never moved.
4. **Resident context never grows** — measured in characters and in bytes (`resident-size.py`).
5. **Done means verified** (Phase 5). A step that fails is reported as failed with its output; nothing is claimed
   without it.

## Upgrading the hook only

When the rail is already set up and the user only wants the newer hook, skip Phases 0–4: run `install-hooks.py` with
`--dry-run`, then without it (no `--extensions`; the project's settings are kept), then Phase 5, and report it. The
records stay as they are.

## Phase 0 — Intake

- Confirm the project is a git repository and note uncommitted changes; do not stash or discard them.
- List the resident files: tracked `CLAUDE.md` and `AGENTS.md` at any depth, `.claude/CLAUDE.md`, and
  `CLAUDE.local.md` if present.
- List existing rule files (`.claude/rules/*.md`), existing hook settings, and existing record files (`recordFile` of
  those settings, `PRECEDENT.md` without one).
- If either host already has a rail (`.claude/context-rail.json`, `.codex/context-rail.json` or an installed hook),
  compare the two before planning anything, whichever host you were asked for:
  `python3 "<skill>/scripts/install-hooks.py" --project "<project>" --host both --check` (exit 1 is normal while
  something is not installed). `hosts_differ_in` names the settings in which they differ — record file, labels,
  extensions: the same file would deliver different decisions, and an item moved into one host's record file would be
  lost to the other. Take one agreed format to Phase 3.
- Record the baseline:
  `python3 "<skill>/scripts/resident-size.py" --project "<project>" > "<scratch>/resident-before.json"`
  (`<scratch>` is outside the project, e.g. the session's scratch directory).

## Phase 1 — Inventory

Read every resident file whole. Split it into items — one rule, fact or decision each — and number them (`R1`, `R2`,
…) with `file:line`. Items in code blocks or tables count. Keep the item's exact wording.

## Phase 2 — Classify

Apply [references/classify.md](references/classify.md) to every item. For each, open the code or config it talks about
and cite what you read. Record the target: the record file and `## <file>` heading, or the rule file and its `paths:`
globs, or "stays".

## Phase 3 — Confirm

Show one table — `id · source file:line · quoted item (shortened) · disposition · destination · evidence` — plus the
baseline sizes, and one line with the hook's settings: hosts, record file, labels, governed extensions (chosen from
`git ls-files`: the source extensions that hold the governed code), and what changes for a host that differs. Ask once with the host's question tool: apply as shown / apply with changes (the user names them) /
stop. Apply exactly what the answer allows.

## Phase 4 — Generate

1. Run the first command below with every setting confirmed in Phase 3, defaults included (`PRECEDENT.md`,
   `Decision,Forbidden,Rejected,Since`, `Reason,Watch for`; the decision label first): an option you leave out keeps what
   an earlier `context-rail.json` says. Use `--host both` when both hosts have a rail. Go on only when `hosts_differ_in`
   is empty and no hook is `modified`: nothing has been moved yet.
2. Install the hook: the second command, with the same options. It saves the settings, so the hook, the lint and the next
   agent read the records you are about to write.
3. Write or extend the records, under the confirmed file name and labels, and the path-scoped rule files.
4. Remove each moved item from its resident file once its destination holds it. Do not add pointer lines.

```bash
python3 "<skill>/scripts/install-hooks.py" --project "<project>" --host <claude|codex|both> --extensions <e1,e2,…> --record-file <name> --field-labels "<l1,l2,…>" --reason-labels "<l1,l2,…>" --dry-run
python3 "<skill>/scripts/install-hooks.py" --project "<project>" --host <claude|codex|both> --extensions <e1,e2,…> --record-file <name> --field-labels "<l1,l2,…>" --reason-labels "<l1,l2,…>"
```

An installed hook that a release shipped unmodified is upgraded in place. A locally modified one stops the install; show
the difference to the user before `--replace-hook`.

## Phase 5 — Verify

Run all of these; each must pass. With `host=both`, run the hook and lint lines once with `claude` and once with
`codex`: each host has its own settings file.

```bash
python3 "<project>/.<host>/hooks/precedent-context.py" --self-test
python3 "<project>/.<host>/hooks/precedent-context.py" --max-output "<project>"
python3 "<skill>/scripts/records-lint.py" --project "<project>" --host <host>
python3 "<skill>/scripts/resident-size.py" --project "<project>" --compare "<scratch>/resident-before.json"
python3 "<skill>/scripts/install-hooks.py" --project "<project>" --host <host> --check
```

When both hosts have a rail, run records-lint and the installed hook's `--max-output` once per host, and
`hosts_differ_in` must be empty.

Then check fidelity by hand: every item id from Phase 1 has exactly one disposition, and every moved item's wording
is present at its destination. On Codex, the hook runs only in a project the user trusts and after
they trust the hook in `/hooks`; report both as pending until they are done.

## Phase 6 — Report

```
## context-rail:build complete
- Resident: <chars before> → <after> chars, <bytes before> → <after> bytes
- Items: <n> total — <k> stayed · <m> records · <p> path rules · <q> proposed (automation / personal / drop)
- Records: <files>; path rules: <files>; hook: <host paths>
- Checks: self-test · max-output <n> chars · records-lint · resident-size · install --check
- Not established by this run: whether agents now follow the records better (measured only in the maintainer's
  experiments; see the plugin README)
```
