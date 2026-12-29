#!/usr/bin/env python3
"""free-hands hook guard. Usage: guard.py prompt|session|ask|stop|shell|post  (hook JSON on stdin) | guard.py status

While `.free-hands/goal.md` is active and has open items (`- [ ]`), it denies the ask tool, keeps the session from
stopping (up to max_iterations) and re-injects the rules after a restart or compaction — in the session named by the
goal's `owner:` only. Other sessions in the same repository are left alone. With no active goal it only routes the word
"free-hands" in a prompt to the entry question. Any error means "no effect": a hook must never trap a session because of
a broken goal file. The same hooks of the owner session feed eta.py, which times each checklist item.
"""
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eta  # noqa: E402
import shellguard  # noqa: E402

GOAL = Path(".free-hands") / "goal.md"
# budget's open question for a session (plugins/budget/scripts/budget.py): the one question free-hands lets through.
BUDGET_PENDING = (Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "because-i-needed" / "budget"
                  / "pending")
SKILL = Path(__file__).resolve().parents[1] / "skills" / "run" / "SKILL.md"
WORD = re.compile(r"free[-_ ]?hands", re.IGNORECASE)
COMMAND = re.compile(r"^\s*[/$]free-hands:run\b")
OPEN_ITEM = re.compile(r"^\s*- \[ \]", re.MULTILINE)
SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
NOTIFICATION = re.compile(r"<task-notification>.*?</task-notification>", re.DOTALL)


def read_input():
    """The hook's JSON object, or None when it is missing or malformed (then the guard does nothing)."""
    try:
        data = json.loads(sys.stdin.read())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def project_root(data):
    cwd = data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    try:
        top = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=5)
        if top.returncode == 0 and top.stdout.strip():
            return Path(top.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return Path(cwd)


def session_of(data):
    """The host's session id from the hook input (both hosts send it on every event, z-lab S01), or None."""
    sid = data.get("session_id")
    return sid if isinstance(sid, str) and SESSION_ID.fullmatch(sid) else None


def field(text, name):
    """A metadata line of the header, the part above the first `## ` heading. A line quoted further down (an example
    under Decisions, say) is not metadata."""
    header = re.split(r"^##\s", text, maxsplit=1, flags=re.MULTILINE)[0]
    match = re.search(rf"^{name}:[ \t]*(\S*)[ \t]*$", header, re.MULTILINE)
    return match.group(1) if match else ""


def number(text, name):
    value = field(text, name)
    return int(value) if value.isdigit() else None


def parse(text):
    """Goal metadata, or None when the file is not a well-formed goal (missing or invalid status/counters)."""
    if text is None:
        return None
    maximum, current = number(text, "max_iterations"), number(text, "iterations")
    if not field(text, "status") or maximum is None or maximum < 1 or current is None:
        return None
    return {"status": field(text, "status"), "max": maximum, "iterations": current, "items": open_items(text),
            "owner": field(text, "owner")}


def load(goal):
    try:
        return goal.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def open_items(text):
    """`- [ ]` lines under `## Checklist` only, outside fenced code — a checkbox quoted in Decisions or Resume is not an
    open item."""
    items, in_checklist, fence = [], False, None
    for line in text.splitlines():
        stripped = line.strip()
        if fence is None:
            opening = re.match(r"(`{3,}|~{3,})", stripped)
            if opening:
                fence = opening.group(1)  # CommonMark: closed by the same character, at least as long, nothing after
                continue
        else:
            closing = re.match(r"(`{3,}|~{3,})\s*$", stripped)
            if closing and closing.group(1)[0] == fence[0] and len(closing.group(1)) >= len(fence):
                fence = None
            continue
        if re.match(r"^##\s", line):
            in_checklist = re.match(r"^##\s+Checklist\s*$", line) is not None
            continue
        if in_checklist and OPEN_ITEM.match(line):
            items.append(stripped)
    return items


def emit(event, context):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": context}}), flush=True)


def restore_note(goal, info):
    owner = f" This session owns the run: keep `owner: {info['owner']}` in the goal file." if info["owner"] else ""
    if info["items"] and info["iterations"] >= info["max"]:
        return (f"[free-hands: LIMIT] Goal file: {goal} reached max_iterations with {len(info['items'])} items open. "
                f"Set `status: paused`, report the open items to the user, and stop; asking is allowed again. If the user "
                f"asks to go on instead, raise `max_iterations` by 40, keep `iterations`, set `status: active` and continue.{owner}")
    wrong = (f" The goal file says `status: {info['status']}` but {len(info['items'])} items are still `- [ ]`: set "
             "it back to active and continue, or mark each such item `- [-] … — needs the user: <why>`; if the user "
             "asked you to stop or wait, set `status: paused`." if info["status"] in FINISHED else "")
    return (f"[free-hands: ACTIVE]{wrong}{owner} Goal file: {goal}. If the free-hands rules are not in your context, "
            f"read {SKILL} and the goal file before anything else. Until the goal is done: (1) never ask the user — "
            "decide with the brainstorming panel or yourself, record it under ## Decisions, continue (the one exception: "
            "when the budget plugin stops you at the user's usage threshold, do what it says); (2) never merge a "
            "PR or into the default branch, delete irreversibly, deploy or send anything outside — mark such items "
            "`- [-] … — needs the user: <why>`; (3) keep the goal file current (`- [x]` when an item is done; status "
            "done, waiting or paused at the end); (4) if the user asks to pause or stop, set `status: paused` first.")


ENTRY_NOTE = (
    "[free-hands: entry] The prompt mentions free-hands. If it asks to run something in free-hands mode, ask exactly "
    "one question first, in the user's language, before any reasoning or work: \"Enter free-hands mode?\" (yes/no). "
    "Claude Code: AskUserQuestion. Codex: ask it as a plain question and end the turn. On the next turn: yes → start "
    "the mode with the goal from the earlier prompt (Claude Code: the Skill tool, skill `free-hands:run`; Codex: read "
    f"{SKILL} and follow it); no → propose possible directions and end the turn without doing the work. A mention "
    "that explains, quotes or looks back at free-hands is not a request — answer it normally. When unsure, ask the "
    "entry question.")


def session_note(sid, owner):
    """The id the agent writes as `owner:` when it starts or resumes a run, and who owns the run now."""
    if not sid:
        return ""
    other = (f" Session {owner} owns the free-hands run in this repository now; starting or resuming free-hands here "
             "moves the run to this session." if owner and owner != sid else "")
    return f" [free-hands: session] This session's id is {sid}: write `owner: {sid}` in the goal file header.{other}"


CORRECTION_NOTE = (
    " The user mentioned free-hands again during the run: treat it as a correction — the current way of working is not "
    "free-hands (for example you asked, waited or stopped). Apply it without asking. If the message asks to pause or "
    "stop, set `status: paused` first instead.")


FINISHED = ("done", "waiting")


def guarded(info):
    """Active, or marked done/waiting while `- [ ]` items are still open (an agent cannot end the run that way)."""
    return info is not None and (info["status"] == "active" or (info["status"] in FINISHED and info["items"]))


def active_goal(data):
    """(goal path, metadata, owner of a guarded goal held by another session) — metadata is None unless the goal is
    well formed, guarded and this session's. A goal without `owner:` becomes the first session's that sees it."""
    goal = project_root(data) / GOAL
    info = parse(load(goal))
    if not guarded(info):
        return goal, None, None
    sid = session_of(data)
    if sid is None:  # a host without session ids keeps the repository-wide guard
        return goal, info, None
    if not info["owner"]:
        info = claim(goal, sid)
    if info is None or info["owner"] != sid:
        return goal, None, info and info["owner"]
    return goal, info, None


def engaged(info):
    return info is not None and info["items"] and info["iterations"] < info["max"]


def peek_owner(data):
    """The owner of the repository's guarded goal, read without claiming it."""
    info = parse(load(project_root(data) / GOAL))
    return info["owner"] if guarded(info) else ""


def timed(info, folder, text):
    """Guarded, or the edit that checks the last item and ends the run (no item open in the file, one still open on the
    clock). A paused goal with items open is not timed."""
    return guarded(info) or (not info["items"] and eta.pending(folder, text))


def eta_target(data):
    """(goal path, text) when this hook event belongs to the run that eta.py times: the goal is this session's (or has
    no owner, or the host sends no session id) and timed. A goal file left from a finished run is turned away before
    any subprocess."""
    near = has_goal(data)
    info = parse(load(near)) if near else None
    if info is None or not timed(info, near.parent, load(near)):
        return None
    goal = project_root(data) / GOAL
    text = load(goal)
    info = parse(text)
    if info is None:
        return None
    sid = session_of(data)
    if sid and info["owner"] and info["owner"] != sid:
        return None
    if not timed(info, goal.parent, text):
        return None
    return goal, text


ESTIMATOR = Path(__file__).resolve().parent / "estimator.py"
SPAWN_GAP = 60  # seconds between two estimator starts for one goal folder (a failing estimator must not run per call)


def claude_cli():
    """The Claude Code CLI to run the estimator with, or None outside Claude Code: a hook under Claude Code gets
    `CLAUDECODE=1` and runs as a child of the `CLAUDE_PID` process, but gets no path to the CLI, which is on `PATH`
    (z-lab eta-isolated-probes-r3 I06, I07). Both variables are inherited by anything started inside a Claude Code
    session — a Codex session, for one — so the parent process decides."""
    if os.environ.get("CLAUDECODE") != "1":
        return None
    try:
        if int(os.environ.get("CLAUDE_PID", "")) != os.getppid():
            return None
    except ValueError:
        return None
    return os.environ.get("CLAUDE_CODE_EXECPATH") or shutil.which("claude")


def start_estimator(folder, root, text):
    """Start the isolated estimator (estimator.py) when open items have no estimate — detached, with no inherited
    stdio, so the hook returns at once and nothing reaches the main agent (z-lab eta-isolated-probes I01, I05). Only
    under Claude Code; `FREE_HANDS_ESTIMATOR=off` turns it off."""
    cli = claude_cli()
    if os.environ.get("FREE_HANDS_ESTIMATOR", "").lower() == "off" or not cli:
        return
    _, keys = eta.unestimated(folder, text)
    if not keys:
        return
    marker = folder / "estimator.json"
    try:
        last = json.loads(marker.read_text()).get("started")
    except (OSError, ValueError, AttributeError):
        last = None
    now = time.time()
    if isinstance(last, (int, float)) and 0 <= now - last < SPAWN_GAP:
        return
    eta.write_json(marker, {"started": now})
    subprocess.Popen([sys.executable, str(ESTIMATOR), str(folder), str(root), cli], cwd=str(root),
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def record(data, event, ended=False):
    """Feed the ETA clock and start the estimator; their failure never changes what the guard decided."""
    try:
        target = eta_target(data)
        if target:
            eta.observe(target[0].parent, target[1], event, data, ended=ended)
            start_estimator(target[0].parent, target[0].parent.parent, load(target[0]) or target[1])
    except Exception:
        return


def has_goal(data):
    """The nearest `.free-hands/goal.md` from the hook's cwd up, found without a subprocess (most tool calls of most
    sessions have none), or None."""
    cwd = data.get("cwd")
    start = Path(cwd if isinstance(cwd, str) and cwd else os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    return next((folder / GOAL for folder in (start, *start.parents) if (folder / GOAL).is_file()), None)


def on_post(data):
    record(data, "post")


def on_prompt(data):
    prompt = data.get("prompt") or ""
    sid = session_of(data)
    if COMMAND.match(prompt):  # the skill is starting: tell it the id to write as owner (z-lab S05)
        note = session_note(sid, peek_owner(data))
        if note:
            emit("UserPromptSubmit", note.strip())
        return
    # A background task's completion arrives as a prompt made only of <task-notification> blocks; it is not something
    # the user typed. A notification quoted inside a real prompt is removed and the rest is kept.
    prompt = NOTIFICATION.sub("", prompt)
    goal, info, other = active_goal(data)
    if info is not None:
        emit("UserPromptSubmit", restore_note(goal, info) + (CORRECTION_NOTE if WORD.search(prompt) else ""))
        # a prompt made only of task notifications (panel roles finishing) is the run's own time, not the user's
        record(data, "prompt" if prompt.strip() else "notice")
    elif WORD.search(prompt):
        emit("UserPromptSubmit", ENTRY_NOTE + session_note(sid, other))


def on_session(data):
    goal, info, _ = active_goal(data)
    if info is not None:
        emit("SessionStart", restore_note(goal, info))
        record(data, "session")


def budget_question_open(data):
    """budget is asking this session whether to go on past the user's usage threshold (z-lab plugin-platform-lab
    mod-interactive-2.1.299 I05, budget-lab codex-gate-0.1.0 B03): the user's spending decision outranks never-ask. A
    question about a window that has reset since is left over from a session that ended with it open."""
    sid = session_of(data)
    if sid is None:
        return False
    try:
        pending = json.loads((BUDGET_PENDING / f"{sid}.json").read_text())
        return pending.get("open") is True and not window_over(pending.get("resets_at"))
    except (OSError, ValueError, AttributeError):
        return False


def window_over(resets_at):
    """budget stores the reset time as its host reports it: epoch seconds (Codex) or ISO 8601 (Claude Code)."""
    if isinstance(resets_at, str):
        resets_at = datetime.fromisoformat(resets_at.replace("Z", "+00:00")).timestamp()
    return isinstance(resets_at, (int, float)) and resets_at <= time.time()


def on_ask(data):
    goal, info, _ = active_goal(data)
    if not engaged(info) or budget_question_open(data):
        return
    reason = (f"free-hands: asking the user is off while the goal is open ({len(info['items'])} items left in "
              f"{goal}). Decide with the brainstorming panel or yourself, record the decision under ## Decisions, "
              "and continue.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


def on_shell(data):
    """Deny a shell command that breaks a hard limit while the goal is guarded (core scope: merge, remote deletion,
    deploy/publish/send). The limits last as long as the run, not as long as items are open."""
    goal, info, _ = active_goal(data)
    if info is None:
        return
    command = (data.get("tool_input") or {}).get("command")
    if isinstance(command, list):
        command = shlex.join(str(part) for part in command)
    if not isinstance(command, str) or not command.strip():
        return
    cwd = data.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    declared = field(load(goal) or "", "default_branch") or None
    hit, source = shellguard.check(command, cwd, declared)
    if not hit:
        return
    category, part = hit
    branches = f" Default branch: {declared}." if declared else f" Default branch from {source}."
    if category == "unparsable":
        reason = ("free-hands: this command mentions a tool the hard limits cover but could not be parsed safely. "
                  "Split it into simple commands without heredocs or unbalanced quotes and run them one by one.")
    else:
        reason = (f"free-hands hard limit ({category}): `{part}` is never run during a free-hands run.{branches} "
                  "Do not reach the same effect another way. Mark the item `- [-] … — needs the user: <why>` in "
                  f"{goal} and continue with the other items.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


def rewrite(goal, change):
    """Apply change(text, info) -> new text or None under the goal's lock; return the metadata now on disk, or None when
    nothing was written or the write cannot be confirmed."""
    lock_path = goal.with_name(goal.name + ".lock")
    with open(lock_path, "a", opener=eta.no_follow) as lock:
        deadline = time.monotonic() + 5
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > deadline:
                    return None
                time.sleep(0.05)
        text = load(goal)
        info = parse(text)
        updated = change(text, info) if guarded(info) else None
        if updated is None:
            return None
        fd, tmp = tempfile.mkstemp(dir=goal.parent, prefix=goal.name + ".tmp.")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as out:
                out.write(updated)
                out.flush()
                os.fsync(out.fileno())
            os.replace(tmp, goal)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return parse(load(goal))


def claim(goal, sid):
    """Write `owner: <sid>` into a guarded goal that has no owner yet; return the metadata on disk afterwards."""
    def change(text, info):
        if info["owner"]:
            return None
        return re.sub(r"^(iterations:.*)$", rf"\1\nowner: {sid}", text, count=1, flags=re.MULTILINE)
    return rewrite(goal, change) or parse(load(goal))


def bump(goal, sid=None):
    """Increment iterations under a lock, only while the goal is still this session's; return (new, max, open items)
    only if the new value reached the disk."""
    expected = {}

    def change(text, info):
        if not engaged(info) or (sid and info["owner"] != sid):
            return None
        expected["new"] = info["iterations"] + 1
        return re.sub(r"^iterations:.*$", f"iterations: {expected['new']}", text, count=1, flags=re.MULTILINE)
    after = rewrite(goal, change)
    if after is None or after["iterations"] != expected.get("new"):
        return None
    return after["iterations"], after["max"], after["items"]


def on_stop(data):
    blocked = False
    try:
        blocked = stop_block(data)
    finally:
        record(data, "stop", ended=not blocked)


def stop_block(data):
    """Print the block that keeps the run going; True when it did."""
    goal, info, _ = active_goal(data)
    if not engaged(info) or budget_question_open(data):
        return False
    result = bump(goal, session_of(data))
    if result is None:
        return False
    new, maximum, items = result
    last = (" This is the last continuation: if items are still open when you stop, set `status: paused` and report "
            "them." if new >= maximum else "")
    status = field(load(goal) or "", "status")
    wrong = (f" `status: {status}` does not end the run while items are open — set it back to active, mark items "
             "`- [-] … — needs the user: <why>`, or set `status: paused` if the user asked you to stop or wait."
             if status in FINISHED else "")
    reason = (f"free-hands: {len(items)} items still open — keep working, do not stop or ask (continuation "
              f"{new}/{maximum}).{wrong}{last} Goal file: {goal}; rules: {SKILL}.\nOpen items:\n" + "\n".join(items))
    print(json.dumps({"decision": "block", "reason": reason}), flush=True)  # delivered before the clock is fed
    return True


def status():
    """The goal's state for the dashboard (root Rule 11): one JSON object, read-only."""
    goal = project_root({}) / GOAL
    text = load(goal)
    info = parse(text)
    notes = []
    if info is None:
        state = None
    elif info["items"]:
        state = f"{info['status']} {info['iterations']}/{info['max']} · {len(info['items'])} open"
        try:  # the expected finish is extra: its failure never costs the goal's state
            expected = eta.predict(goal.parent, text) if info["status"] == "active" else None
            if expected:
                shown = (f" · ETA {eta.clock(expected['eta'])}{'+' if expected['unestimated'] else ''}",
                         f"~{eta.duration(expected['minutes'])} left")
                state += shown[0]
                notes.append(shown[1])
        except Exception:
            pass
    else:
        state = info["status"]
    if info and info["owner"]:
        notes.append(f"owner {info['owner'][:8]}")
    print(json.dumps({"value": state or "off", "source": "project" if state else "default", "project": state,
                      "global": None, "detail": " · ".join(notes) or None,
                      "watch": [str(goal), str(goal.parent / eta.ESTIMATES), str(goal.parent / eta.TICK)]}))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "status":
        status()
        return
    if os.environ.get("FREE_HANDS_ROLE"):
        return
    data = read_input()
    if data is None:
        return
    try:
        {"prompt": on_prompt, "session": on_session, "ask": on_ask, "stop": on_stop, "shell": on_shell,
         "post": on_post}.get(mode, lambda _: None)(data)
    except Exception:  # a hook never traps the session on its own failure
        return


if __name__ == "__main__":
    main()
    sys.exit(0)
