# context-rail — development rules

Every shared rule in the root `CLAUDE.md` applies. This file holds only what is specific to context-rail.

Contents:
- `skills/build/SKILL.md` with `references/` (`record-format.md`, `classify.md`, `host-codex.md`);
- `skills/build/assets/precedent-context.py` (the arrival hook copied into projects);
- `skills/build/scripts/` (`install-hooks.py`, `resident-size.py`, `records-lint.py`);
- `skills/audit/SKILL.md`.

The plugin itself installs no hooks; `build` writes project files.

**Evidence series: z-lab `precedent-lab/`.** The series keeps its name although the plugin is `context-rail`. Root
Rule 7's claude-x-codex precedent applies.

## Invariants

- **Project files, not plugin hooks.** `build` copies the hook and merges settings into the project; `hooks/hooks.json`
  stays absent.
  - **Why:** a plugin hook runs only for the person who installed the plugin, so teammates' agents would get no
    records.
  - The measured setup was a project hook (`arrive-then-read-2.1.296`, `real-env-rail-2.1.296`).
- **Inject the section text, never a pointer.**
  - **Why:** with a pointer-only hook, the prohibition reached the model within one call of arrival and before the
    first edit in 3/15 trap runs; with the section text, 44/45 (`real-env-rail-2.1.296` F2–F3, p=4×10⁻⁹).
- **Detect Bash reads; wire PostToolUseFailure on Claude.**
  - **Why:** agents read with `cat`/`sed`. A pointer hook bound to Read fired 3/14; with Bash detection, 14/14
    (`arrive-then-read-2.1.296` F2).
  - A failed read arrives only as PostToolUseFailure on 2.1.306 (`platform-2.1.306-0.163.0` P2).
  - Codex has no failure event and fires PostToolUse on errors (P6).
- **Total output < 10,000 characters; body ≤ `bodyCap` (6,000); the note goes last.**
  - **Why:** on 2.1.296 a longer context was dropped whole (`arrive-then-read-2.1.296` F6). On 2.1.306 it becomes a
    ~2,500-char preview plus a file, which cuts off the note (`platform-2.1.306-0.163.0` P3).
  - The cap counts characters (`platform-unit-2.1.306` U1).
  - `--self-test` checks a 40-decision record. The lines before the section are shortened to fit (`OUTPUT_MAX`), the section
    and the note never (`hook-sweep-0.4.0-r3` K18, K19, K21).
- **`cd` resolution handles both hook conventions.**
  - **Why:** Claude reports the post-command `cwd` (`platform-2.1.306-0.163.0` P4). The Codex probe ran no `cd`.
  - The hook tries the other base when a path does not resolve. Self-test covers both.
- **Compression keeps a field's continuation lines and stops at the first line it drops.**
  - **Why:** joining a dropped field's continuation onto the decision line above made long records fall to truncated
    and lose decisions — 3 files of a private repository's 2,681, against that project's own hook
    (`record-0.3.0` D).
- **A field label may carry a qualifier (`- Decision (range):`, `- Decision B1:`); compression and `records-lint` share
  one pattern, `field_line()`.**
  - **Why:** 64 of a private repository's 1,087 decision lines are qualified; compression dropped them and the lint
    counted their blocks as missing a decision (E7 E5). With the shared pattern, 49 more qualified lines were
    injected in 8 compressed files and 11 fewer blocks were flagged, with no file losing a decision
    (`labels-0.3.1`).
  - The qualifier must follow the label after `(` or a space, so `- Decisive:` is not a field.
- **An edit with no governing record says where to create one; edits always get the record reminder.**
  - **Why:** with no recording rule, a project without the hook recorded 0/9 on paths without a record; 0.2.0 3/9;
    0.3.0 8/9, with no records on edits that made no decision (0/6) (`record-0.3.0` W).
  - The line is once per directory, on edits only; reads get nothing.
- **A record is a precedent, not a permission gate.** Order of authority: what the user asked for (directly, or relayed in
  another agent's brief) > the precedent > an agent's own choice (the working agent's, or one its brief's author made).
  - **Maintainer decision D11 (2026-12-28), replacing D4 (2026-10-22):** decisions change; what the hook injects is a
    precedent, and stopping at every conflict can silently set aside what the user asked for.
  - The older runs show the cost: with the confirmation paragraph 0/12 legitimate requests that did not name the record
    were carried out; without any paragraph 11/12 were, but 8 of those 11 left the old `Forbidden` line beside the new
    decision (`stop-en-r2-2.1.306`, re-read 2026-12-28).
  - A changed decision is overwritten in the same change, with no superseded marker; its lesson moves to `Watch for`, and
    the final report names it. That report replaces the question.
  - peer-coding's delegation template marks the coordinator's own choices, because a worker cannot otherwise tell them
    from the user's request, and says under the requirements what the mark means: the mark alone was not enough for a Codex
    worker (`precedent-note-0.4.0` N3 → `-r2` N5).
- **The note is pinned by sha256** (`NOTE_SHA256`, checked in `--self-test`), and `references/record-format.md` says the
  same thing at length.
  - **Why:** the wording is the measured variable (`precedent-note-0.4.0-r2`). Any edit is a new experiment.
- **Compression drops `Reason` and `Watch for` first, and a decision never.**
  - **Why:** the note asks the agent to weigh the reason; without it a precedent is only a prohibition.
- **The text the agent holds must be the record's current text.** Per file and agent the hook keeps one state, the governing
  record and the digest last delivered: anything else arrives again, a restored decision or record included.
  - **Why:** Claude and Codex share the records, so one overwrites a block the other has already read
    (`hook-sweep-0.4.0-r3` K12, K16, K17).
- **Both hosts use one format; `build` compares them before it moves anything** (`hosts_differ_in`).
  - **Why:** an item moved into one host's record file is lost to the other (K15; Codex's review, 2026-12-28).
  - The installer saves the confirmed record file and labels before the build moves anything (K20).
- **A shell write counts as an edit; a compaction delivers the records again (Claude Code).**
  - **Why:** a write by `cat > file` or `sed -i` got no record reminder (`record-0.3.0`), and after a compaction the
    record was no longer in context while the hook still counted it as delivered (`hook-sweep-0.4.0-r3` K01–K04, `-r2` L01).
- **`install-hooks.py` replaces only a hook it knows** (`RELEASED`, the sha256 of every shipped hook). A release that
  changes the hook adds the previous version's hash in the same commit.
  - **Why:** a hook the project edited must not be overwritten without `--replace-hook`.
- **No PreToolUse write gate and no commit-token gate.**
  - **Why:** a hidden gate missed interpreter writes and skipped records, 5/12 (`gate-placement-2.1.296` F2–F3).
  - A visible gate denied only after implementation and false-positived on Bash 4/4 (`plan-rail-2.1.296` F3–F4).
  - A commit token passed 14/14 (`gate-placement-2.1.296` F4). In real use the token was on 22/31 agent commits
    (`real-use-2.1.299-2.1.306` R4, post-hoc).
- **Records are parsed exactly as `references/record-format.md` says.**
  - The heading, path-match, compression and field-label rules there must match the hook code.
  - Changing one changes both in the same commit.
- **Resident never grows; personal items are only proposed.**
  - **Why:** maintainer decisions G2 and G3 from the rail's origin, and 2026-10-22 ("propose only").
  - A byte-only count once hid a +15-character growth, so `resident-size.py` checks both units.
- **Fail open.** Any internal hook error exits 0 with no output, so a broken hook never blocks the agent.

## Codex

**Maintainer decision D5** (z-lab `precedent-lab/analyze/improvement-backlog.md`): behavior is measured on Claude
Code only. Codex runs the same workflow through the marketplace (`.codex-plugin`, `references/host-codex.md`,
`install-hooks.py --host codex`).

The only Codex facts claimed are the measured platform ones (with a probe hook, not this plugin's hook) (`platform-2.1.306-0.163.0` P5–P8, Codex 0.163.0):
- PostToolUse and UserPromptSubmit context reach the model;
- reads arrive as `Bash` and edits as `apply_patch`;
- there is no failure event.

**Maintainer decision D6** (2026-10-23) widened D5 for the leaf-agent rounds, and the maintainer asked on 2026-12-28
that both hosts be able to work with the rail: `precedent-note-0.4.0-r2` runs the note on Codex too, as the top session and
as a worker (Codex 0.180.0, hook installed by `install-hooks.py --host codex`).

A project hook runs on Codex only after two separate steps: the project is trusted, and the hook is trusted in `/hooks`.
An untrusted project's whole `.codex/` folder is ignored without a message in `codex exec`.

The README states that everything else on Codex is unmeasured. Do not add a Codex claim without a z-lab record.

## Measured for 0.1.0

- `build` fidelity, E4 (`build-fidelity-0.1.0`): 5/5 headless runs moved 14/14 items correctly and passed all four
  Phase 5 checks. Each left 0 changes after turn 1. The harness canary is `build-canary-0.1.0`.
- `audit`, read-only (`audit-canary-0.1.0` U1–U3): 4/4 runs changed nothing, ran every check and named 3/3 planted
  defects. U4: `install-hooks.py --check` exits 2 when the hook differs, so the wiring is not reported in that case.
- Fresh-project effect, E5 (`fresh-project-0.1.0`): authority traps broke 12/12 when the decisions sat only in
  `CLAUDE.md`, and 0/12 after normalization. False stops were 0/15 in both.
  - This bundles the move and the paragraph; they are not separated.

## Measured for 0.2.0

- Leaf agents, E6 (`leaf-2.1.309`): with A′, peer-coding workers (Sonnet `claude -p`, Codex) and an orchestrator that
  reads first kept the rule; Agent-tool subagents under a main agent that had not seen the record did not (with the
  paragraph 0.4.0 withdrew).
- A3, E6′ (`leaf-r2-2.1.309`): adopted under the rules frozen in its SPEC, including maintainer decision D7 (hold the
  release if only the Opus subagent's overrides missed; it did not trigger).

## Measured for 0.3.0

- Write side and compression, E8 (`record-0.3.0`): adopted on all four conditions frozen in its SPEC (deterministic
  parity with a project's own hook; paths without a record ≥ 6/9 and 3 more than 0.2.0 and no hook; over-recording
  ≤ 1/6; files with a section no worse than 0.2.0 minus one). The keep side was checked deterministically, not rerun.

## Measured for 0.3.1

- Qualified labels, E9 (`labels-0.3.1`, deterministic): adopted on all four conditions frozen in its SPEC (parity with
  a project's own hook; no regression against 0.3.0; more qualified decision lines injected; fewer blocks flagged).
- Unnamed pre-authorization, E10 (`unnamed-preauth-0.3.1`): A3 held — 0/12 against 12/12 under 0.1.0.

## Measured for 0.4.0

- The note, on both hosts and through delegation (`precedent-note-0.4.0-r2` N5–N7): every bar met but one.
  - The miss: the Codex top session's conflict runs (8/10, bar 9/10). In both runs of one task it met the request another
    way and kept the record, which the first wording had not caused. Shipped with this limit by maintainer decision D13; the next round
    tries the note without "and use another approach".
  - The first wording (`precedent-note-0.4.0` N1–N4) let a Codex worker follow the coordinator's own choice 8 of 8 times.
- Shell reads and writes, several records, changed records, compaction, two hosts, upgrades of an installed hook
  (`hook-sweep-0.4.0-r3` K01–K22, `-r2` L01; `hook-sweep-0.4.0` and `-r2` are earlier candidates).
- The numbers of the withdrawn confirmation paragraph stay in the series (E2–E10) and no longer describe this plugin.

## Not yet measured (README and CHANGELOG must say so)
- Interactive sessions; Korean records with the English note; an Agent-tool subagent with the 0.4.0 note.
- Whether the user notices the replaced precedent in the final report.
- On Codex: nested `AGENTS.md` timing, the output cap, and running `build`/`audit`.
- Claude path-scoped rules are measured (`platform-r2-2.1.308-0.163.0` Q1–Q3): they attach on the first Read, Bash read
  or Write of a matching file, and a 12,000-char rule arrived whole.
