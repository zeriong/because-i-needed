# Record format

The arrival hook (`assets/precedent-context.py`) parses exactly this format. Keep the generated records inside it.
`PRECEDENT.md` and the English labels below are the defaults; a project whose `context-rail.json` sets `recordFile`,
`fieldLabels` or `reasonLabels` uses those instead, everywhere.

## Where records live

- A record file sits beside the code it governs: `<dir>/PRECEDENT.md` (the name is `recordFile` in
  `context-rail.json`).
- A source file is governed by the **nearest** record file in its own directory or an ancestor, up to the repository
  root. A record never governs a sibling directory.
- Git-ignored files get nothing, even when a record file is above them.
- A record is created where the first decision is made, not up front. When an edit lands on a file that no record
  governs, the hook says to create `<dir>/PRECEDENT.md` beside it, with a `## <file>` section and a decision block.

## Sections: `## <file>`

```markdown
## tab-keys.mjs
## ui/a.ts · ui/b.ts — the two tab views
## page.tsx (route entry)
```

- The heading names one or more files, separated by ` · `. Text after ` — ` is a description.
- Each name's first token is the file name. A trailing parenthetical is ignored.
- A name is resolved against the record file's directory:
  - If it points to an existing file, the section attaches to **that file only**.
  - Otherwise it attaches to every governed file with the same basename, so a moved file keeps its record. A stale path
    can also reach a wrong file of the same name: whoever moves or renames a file updates its heading in the same change
    (and moves the section when another `PRECEDENT.md` is now nearer). `records-lint` fails on such a path.
  - So write `ui/a.ts` when two governed files share a basename.
- Everything until the next `## ` heading belongs to the section. One file may have several sections; all are injected.

## Decisions: `### §<slug> — <one line>`

```markdown
### §stable-tab-keys — closing a tab never renumbers the others
- Since: 2026-09-02
- Decision: a key is assigned once and is never reused or shifted.
- Forbidden: renumbering the remaining keys after a close.
- Rejected: contiguous keys recomputed on every render (remounts every tab).
- Reason: shifting keys remounts the tabs to the right and drops their form input
  (incident 2026-08-29, reproduced by the "close keeps keys" test).
- Evidence: `tab-keys.test.mjs`
```

| Field | Content |
|---|---|
| `Since` | The date the decision was made |
| `Decision` | What holds now, in one or two sentences |
| `Forbidden` | What not to do, as concretely as possible. The hook keeps this line when it compresses |
| `Rejected` | Alternatives considered and why they lost (optional) |
| `Reason` | Why — an incident, a measurement, a constraint. Not "it looks better" |
| `Watch for` | A problem an earlier decision prevented and this one lets back in, with its incident (optional) |
| `Evidence` | A test, a measurement path, a ticket |

- Continuation lines are indented two spaces. Compression joins them onto the field line, and stops at the first
  line it drops.
- A label may carry a qualifier before the colon — `- Decision (range):`, `- Decision B1:`. Compression and
  `records-lint` read it as that field. A word that merely starts with the label (`- Decisive:`) is not a field.
  Write the plain label when one decision line is enough.
- The labels are `fieldLabels` in `context-rail.json`, and `reasonLabels` for `Reason` and `Watch for`. A project may use labels in
  another language; the hook compresses on whatever labels are configured.

## Size

- A section is delivered once per session and agent, and again when its text has changed: with Claude and Codex in one
  project, either may have overwritten a block since the other read it. Re-read the block before you replace it.
- The hook injects one file's sections whole up to `bodyCap` characters (default 6,000, at most 7,000).
- Above that, it keeps only the `##`/`###` headings and the `Decision`/`Forbidden`/`Rejected`/`Since`/`Reason`/
  `Watch for` lines, and drops the `Reason` and `Watch for` lines when they do not fit.
- If that still does not fit, it cuts and lists the remaining slugs.
- The whole hook output stays under 10,000 characters. Above that, Claude Code 2.1.306 shows only a ~2,500-character
  preview. That would hide the note at the end (z-lab `precedent-lab/platform-2.1.306-0.163.0/` P3).
  The cap counts characters, not bytes (`platform-unit-2.1.306/` U1).
- `precedent-context.py --max-output <repo>` prints the worst case over the project's files.

## When a decision changes

A record is a **precedent**: how the file came to be this way and what went wrong before. It informs the work; it is
not a permission gate (maintainer, 2026-12-28). In order of authority:

1. **What the user asked for**, directly or quoted in another agent's brief. If the request calls for something a
   precedent rejects — a result, or a method the user named — it is done as asked, without stopping for confirmation,
   also when the user did not mention the record.
2. **The precedent.** If the request can be met in full without undoing it, it stays.
3. **An agent's own choice**, the working agent's or the one its brief's author made, also when it stands in a numbered
   requirement marked `(coordinator's choice)`. It never undoes a precedent; a marked part that no precedent rejects is done.
   "Simpler", "looks better" or "the reason looks outdated" goes into the final report as a suggestion. A recorded fact
   that you checked and found wrong is corrected with its evidence; the decision stays.

A decision that changes is **overwritten in the same change** as the code. There is no superseded marker and no second
block; git keeps the old text. What the old block taught moves into the new one:

```markdown
### §token-source — an explicit token, else `API_TOKEN`
- Since: 2026-12-28
- Decision: `resolveToken` returns `options.token`; without one it reads `process.env.API_TOKEN`, and throws if that is
  unset too.
- Forbidden: letting the environment override an explicit token; tests that run with an inherited `API_TOKEN`.
- Reason: CLI users kept forgetting the token. Until now it came only from the caller.
- Watch for: tests and the dev server share one environment; a test run once hit the API with a production token
  (incident 2026-09-19). Any test that calls `resolveToken` without a token can do that again.
- Evidence: `token.test.mjs`
```

- `Decision` and `Reason` hold the new decision and why it changed; `Since` is today.
- `Watch for` keeps the problem the old decision had prevented, with its incident or measurement and the date of that.
- `Forbidden` holds what still must not be done, not the line the new decision overturned.
- Keep the slug, so references to it stay valid; that is why a slug should name the topic (`§token-source`), not the
  rule. If it states the old rule, rename it and update every reference (`git grep '§<old-slug>'`).
- The final report says which precedent was replaced, what it had prevented and which words of the user called for it. That
  is how the user learns about a record they did not know of. An agent that assigned the work passes it on.
