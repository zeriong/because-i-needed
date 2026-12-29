---
name: audit
description: "Read-only check of a project's context rail: resident instruction size, the arrival hook's wiring and self-test, the worst-case injection size, and the PRECEDENT.md records' format. Changes nothing; proposes fixes. Trigger keywords — \"context rail 점검\" (check the context rail), \"audit context rail\", \"context-rail:audit\"."
---

# context-rail:audit

Read-only. Never edits a file, never installs, never moves an item; if a fix is needed, name it and point to
`/context-rail:build` (Codex: `$context-rail:build`). `<plugin>` is `${CLAUDE_PLUGIN_ROOT}` on Claude Code, or the
directory two levels above this skill's directory on Codex. `<build>` is `<plugin>/skills/build`.

Run each check and report its output; a check that cannot run is reported as not run, with the reason.

```bash
python3 "<build>/scripts/resident-size.py" --project "<project>"
python3 "<build>/scripts/install-hooks.py" --project "<project>" --host <claude|codex|both> --check
python3 "<project>/.<host>/hooks/precedent-context.py" --self-test
python3 "<project>/.<host>/hooks/precedent-context.py" --max-output "<project>"
python3 "<build>/scripts/records-lint.py" --project "<project>" --host <claude|codex>
```

`<host>` is `claude` or `codex`; when both are installed, run the last three lines once for each. `--check` exits 1
when anything would change. Its `hook` value per host is `current`, `missing`, `released <version>` (an older release,
unmodified: building again upgrades it) or `modified` (changed in the project: show the difference before replacing).
Run it with `both` when the project has a `.claude/` and a `.codex/` rail: `hosts_differ_in` names settings in which they
differ, so Claude and Codex get different decisions for the same file.

Also read each record once as a precedent: two blocks that contradict each other, a block marked superseded, or a
`Forbidden` line that its own `Decision` overturns should be merged into one current block.

Report:

```
## context-rail:audit
- Resident: <files with lines / chars / bytes>
- Hook: wired <yes/no per host> · self-test <pass/fail> · version <current/released x.y.z/modified/missing> · worst case <n> chars (< 10,000) · hosts differ in <settings, or nothing>
- Records: <n> files · orphan headings <list> · names no hook delivers <list> · headings with a path that is gone <list> · blocks without a decision line <list> · contradicting or superseded blocks <list> ·
  governed files without a section <n>
- Proposed fixes: <each with the file:line it rests on>
```
