# Changelog

## [0.2.0] - 2026-12-28

### Fixed

- An open question ends when it no longer applies: `budget off`, a threshold raised above the usage, or a new window
  removes `pending/<session>.json`. On Codex the leftover question kept answering every later prompt with "do not run
  tools", and free-hands stood aside for it.
- A window that has already reset no longer counts: the Codex gate, the Claude Code module and `status` ignore a figure
  whose reset time has passed. A session that started after a reset could be stopped by last week's 99%.
- The gate can be turned off or changed while it holds a session, on both hosts. The user's own prompt decides what passes:
  `off` when it says so, a new threshold when it names the number, `status` when it is about budget. Until now the user had
  to answer 예 to more spending first. The agent's own attempt stays held.
- Codex: the prompt hook compares the open question with the newest reading, so usage that is back under the threshold
  ends it at once.
- Codex: the newest record that carries the 7-day window is read. A newer record with only the 5-hour window hid it and
  let calls through.

### Changed

- `budget:mode` on Codex says that the hooks act only after they are trusted in `/hooks`.

### Why

Found in a review of every plugin with Codex as the second reviewer (2026-12-28).

Evidence: z-lab `budget-lab/state-0.2.0-r4` (W01–W25, 0.1.1 and 0.2.0 on the same inputs; the scripts run directly, the
Claude Code module with a stand-in host; L01, held `codex exec` sessions: budget off 0/2 → 2/2, and 예 through
`codex exec resume` 2/2; L02, interactive Claude Code sessions, one per situation: `/budget:mode off` ran without a
question, the same command from a notes file was held). `state-0.2.0`, `-r2` and `-r3` hold the dropped candidates and why.
Known limit: the gate reads the words of the prompt, not its intent, so a prompt about budget that says "off" about
something else, or holds one of the other languages' words inside another word (关于, 가끔), also lets `off` pass.
Not measured: the fixes in a live session at a real window's reset.

## [0.1.1] - 2026-10-16

### Changed

- `dashboard.json` declares the icon `💰` that dashboard 0.2.0 shows before the label. Nothing else changes.

### Why

Delivery release: installed copies need the new declaration for dashboard 0.2.0 to show the icon (evidence: z-lab
`dashboard-lab/run-0.2.0` D06–D08).

## [0.1.0] - 2026-10-14

### Added

- `budget:mode <1-100> | off | status`: one user-level threshold for Claude Code and Codex
  (`~/.config/because-i-needed/budget.json`).
- Claude Code: a hooks module that, once the five-hour window is at or above the threshold, holds the next tool call
  (subagents' too) and asks "지정한 n%에 도달했습니다, 작업을 이어서 진행하시겠어요?" in Claude Code's own dialog; 예 goes on
  for that window, 아니오 refuses the call and stops the turn.
- Codex: command hooks that read the 7-day window from the account's newest session log, refuse the call with the same
  question for the agent to end its turn with, and take 예 from the next prompt.
- `dashboard.json`: the threshold and the last measured window show on the dashboard plugin.

### Why

Agents in several sessions can use up a usage window before the user looks. A threshold the user picked stops all of
them at one point and leaves the decision to the user (maintainer request, 2026-10-14).

Evidence: z-lab `budget-lab/run-0.1.0` (R01–R09) and `run-0.1.0-r2` (R10–R12) on Claude Code 2.1.299 and Codex 0.162.1,
one run per case: the dialog, 예 and 아니오, one question for parallel subagents, the Codex end-of-turn question and its
answer, and free-hands 0.4.0 letting it through. R08 (Codex's reset time moving by a second re-asked the question) was
fixed before release and re-measured (R10–R12). Not measured: a crossing during a running turn, several interactive
sessions at once, `claude -p` at the threshold, Codex's five-hour window, `/hooks` trust.
