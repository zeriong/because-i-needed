#!/usr/bin/env python3
"""budget's Codex hooks. Usage: gate.py pretool|prompt  (hook JSON on stdin)

Codex has no ask dialog for a plugin, so past the threshold PreToolUse denies the call and tells the agent to end its
turn with the question; the user's next prompt answers it. The window is the newest rate-limit record among this
session's rollout and the account's recent rollouts beside it (a fresh session's own rollout has none before its first
call — z-lab budget-lab codex-gate-0.1.0 B01, r2 B04). Codex reports the 7-day window (window_minutes 10080); a record
without it, or of a window that has already reset, does not count. A question is dropped as soon as it no longer applies:
budget off, a raised threshold, usage back under it, or the window over. When the user's prompt asks to change budget
itself, that change runs even while everything else is held: turning the gate off must not need a yes to spending more.
Any error means no effect: the gate never traps a session because of its own failure.
"""
import json
from pathlib import Path
import re
import shlex
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import budget  # noqa: E402

SEVEN_DAYS = 10080
QUESTION = "지정한 {n}%에 도달했습니다, 작업을 이어서 진행하시겠어요?"
# The same two patterns are in hooks/register.ts. ASCII word boundaries, as in JavaScript: "budget를" names budget too.
ABOUT_BUDGET = re.compile(r"\bbudget\b|threshold|임계|사용량", re.I | re.A)
ASKS_OFF = re.compile(r"\b(?:off|disable)\b|꺼|끄|끌|끔|해제|비활성|없애|オフ|無効|解除|关|關|取消|禁用|停用", re.I | re.A)
SCRIPT = Path(budget.__file__).resolve()
MANAGE = f'python3 "{SCRIPT}" set <1-100> | off | status'
EXPLICIT = "It runs when their own words say off or name the number; if it is refused, ask them to type $budget:mode off or "\
           "$budget:mode <n>."
YES = {"예", "네", "yes", "y", "계속", "continue"}


def seven_day(limits):
    """The running 7-day window in one rate-limit record, or None."""
    for key in ("primary", "secondary"):
        window = limits.get(key)
        if isinstance(window, dict) and window.get("window_minutes") == SEVEN_DAYS and \
                not budget.expired(window.get("resets_at")):
            return window
    return None


def last_window(path):
    """(timestamp, window) of the file's newest record that has a running 7-day window, or None."""
    found = None
    try:
        lines = Path(path).read_text().splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    for line in lines:
        if '"rate_limits"' not in line:
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        stack = [event]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                limits = node.get("rate_limits")
                window = seven_day(limits) if isinstance(limits, dict) else None
                if window:
                    found = (str(event.get("timestamp") or ""), window)
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
    return found


def newest_window(transcript):
    """The 7-day window of the newest record among this session's rollout and the 20 most recently written beside it."""
    if not transcript:
        return None
    path = Path(transcript)
    files = [path]
    sessions = path.parents[3] if len(path.parents) > 3 else None
    if sessions is not None and sessions.is_dir():
        files += sorted(sessions.rglob("rollout-*.jsonl"), key=lambda f: f.stat().st_mtime, reverse=True)[:20]
    records = [r for r in (last_window(f) for f in dict.fromkeys(files)) if r]
    return max(records, key=lambda r: r[0])[1] if records else None


def requested(prompt):
    """What the user's prompt allows while a question is open: `off` when it says so, `set` to a number it names."""
    if not ABOUT_BUDGET.search(prompt):
        return None
    return {"off": bool(ASKS_OFF.search(prompt)), "set": re.findall(r"\d+", prompt)}


def manages_budget(data, allowed):
    """The call is exactly one budget.py command, with nothing beside it, and one that the prompt asked for."""
    command = (data.get("tool_input") or {}).get("command")
    if data.get("tool_name") != "Bash" or not isinstance(command, str) or re.search(r"[;&|<>`$()\n]", command):
        return False
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    if len(words) < 3 or not re.fullmatch(r"python3?", Path(words[0]).name) or Path(words[1]).resolve() != SCRIPT:
        return False
    args = words[2:]
    return args in (["status"], ["status", "--json"]) or (args == ["off"] and allowed.get("off") is True) or \
        (len(args) == 2 and args[0] == "set" and args[1] in allowed.get("set", []))


def open_question(sid, transcript):
    """This session's open question, or None. One that no longer applies, by the newest reading of any session, is
    removed, so nothing keeps acting on it (free-hands stands aside while the file says open)."""
    path = budget.session_file("pending", sid)
    pending = budget.read_json(path) or {}
    if pending.get("open") is not True:
        return None
    n, used = budget.threshold(), pending.get("used")
    window = newest_window(transcript) if n is not None else None
    if window and isinstance(window.get("used_percent"), (int, float)):
        used = window["used_percent"] if budget.same_window(window.get("resets_at"), pending.get("resets_at")) else 0
    if n is None or budget.expired(pending.get("resets_at")) or (isinstance(used, (int, float)) and used < n):
        path.unlink(missing_ok=True)
        return None
    return pending


def on_pretool(data, sid):
    n = budget.threshold()
    if n is None:
        open_question(sid, None)
        return None
    allowed = budget.read_json(budget.session_file("manage", sid))
    if allowed is not None and manages_budget(data, allowed):
        return None
    window = newest_window(data.get("transcript_path"))
    if not window or not isinstance(window.get("used_percent"), (int, float)):
        return None
    used, resets_at = window["used_percent"], window.get("resets_at")
    budget.record_usage("seven_day", used, resets_at, "codex")
    ack = budget.read_json(budget.session_file("acks", sid)) or {}
    if used < n or budget.same_window(ack.get("resets_at"), resets_at):
        budget.session_file("pending", sid).unlink(missing_ok=True)
        return None
    budget.write_json(budget.session_file("pending", sid), {"open": True, "resets_at": resets_at, "used": used,
                                                           "threshold": n})
    reason = (f"budget: the 7-day usage window is at {used:g}% (threshold {n}%). Do not run anything else and do not "
              f"work around this. End your turn now and ask the user exactly: \"{QUESTION.format(n=n)}\" (예/아니오)")
    if allowed is not None:
        reason += f". If the user asked to change or show budget itself, only that is allowed first: {MANAGE}. {EXPLICIT}"
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def on_prompt(data, sid):
    prompt = data.get("prompt") or ""
    manage = budget.session_file("manage", sid)  # for this turn only: the user, not the agent, brought budget up
    allowed = requested(prompt)
    if budget.threshold() is not None and allowed is not None:
        budget.write_json(manage, allowed)
    else:
        manage.unlink(missing_ok=True)
    pending = open_question(sid, data.get("transcript_path"))
    if pending is None:
        return None
    if prompt.strip().lower().rstrip(".!") in YES:
        budget.write_json(budget.session_file("acks", sid), {"resets_at": pending.get("resets_at")})
        budget.session_file("pending", sid).unlink(missing_ok=True)
        note = "budget: the user chose to continue past the threshold; carry on with the work."
    else:
        note = ("budget: the user has not confirmed continuing past the usage threshold. Do not run tools; if they "
                "want to go on, they answer 예.")
        if manage.exists():
            note += f" If this prompt asks to change or show budget itself, run only that: {MANAGE}. {EXPLICIT}"
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}


def main():
    try:
        data = json.loads(sys.stdin.read())
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    sid = data.get("session_id")
    if not isinstance(sid, str) or not budget.SESSION_ID.fullmatch(sid):
        return
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        out = {"pretool": on_pretool, "prompt": on_prompt}.get(mode, lambda *_: None)(data, sid)
    except Exception:  # the gate never traps a session on its own failure
        return
    if out:
        print(json.dumps(out))


if __name__ == "__main__":
    main()
