#!/usr/bin/env python3
"""Install the context-rail arrival hook into a project without replacing unrelated host settings."""
import argparse
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import tempfile

HOOK = "precedent-context.py"
ASSET = Path(__file__).resolve().parent.parent / "assets" / HOOK
# sha256 of the hook each earlier release installed. An unmodified copy holds nothing of the project's own, so it is
# upgraded in place; any other difference needs --replace-hook.
RELEASED = {
    "3c31c65ff0affd88e7bcaee83ecf0fcbda736b0b1e957925c0e4e3020d1d3fbd": "0.1.0",
    "fd8ae6cb0ec4f48502106233dd00454d801f69524a861e4f7f9c04613c965e9e": "0.2.0",
    "dadedc1ce382c7ee228303dd4258574c274efe775b8d613fd17338f3e30774b2": "0.3.0",
    "f4933a7c1de3ad71ad6cce3170e9f04502093eb3783ce9a6bf1ec8eaa211fd50": "0.3.1",
}
WIRING = {
    "claude": {
        "config": "settings.json",
        "command": f'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/{HOOK}"',
        "events": (("PostToolUse", "Read|Edit|Write|MultiEdit|Bash"), ("PostToolUseFailure", "Bash"),
                   ("SessionStart", "compact")),
    },
    # Codex has no failure event; a failed shell call still fires PostToolUse (z-lab platform-2.1.306-0.163.0 P6).
    "codex": {
        "config": "hooks.json",
        "command": f'python3 "$(git rev-parse --show-toplevel)/.codex/hooks/{HOOK}"',
        "events": (("PostToolUse", None),),
    },
}


def merge(hooks, event, matcher, command, config):
    entries = hooks.setdefault(event, [])
    if not isinstance(entries, list):
        raise ValueError(f"{config}: {event} must be a list")
    seen, merged = False, []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("hooks"), list):
            raise ValueError(f"{config}: invalid {event} entry")
        kept = []
        for item in entry["hooks"]:
            if not isinstance(item, dict):
                raise ValueError(f"{config}: invalid hook declaration")
            ours = item.get("type") == "command" and item.get("command") == command
            if ours and (seen or entry.get("matcher") != matcher):
                continue
            seen |= ours
            kept.append(item)
        if kept or not entry["hooks"]:
            merged.append({**entry, "hooks": kept})
    if not seen:
        entry = {"hooks": [{"type": "command", "command": command}]}
        if matcher:
            entry = {"matcher": matcher, **entry}
        merged.append(entry)
    hooks[event] = merged


def hook_state(hook, source):
    """What is installed: missing, current, "released <version>" (unmodified) or modified."""
    if not hook.exists():
        return "missing"
    installed = hook.read_bytes()
    if installed == source:
        return "current"
    version = RELEASED.get(hashlib.sha256(installed).hexdigest())
    return f"released {version}" if version else "modified"


OTHER = {"claude": ".codex", "codex": ".claude"}


def read_settings(path):
    value = json.loads(path.read_text()) if path.exists() else {}
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


def conflicts(root, planned):
    """Settings in which the two hosts' rails differ: the same file would get different decisions on each host."""
    rails = []
    for name in (".claude", ".codex"):
        path = root / name / "context-rail.json"
        if path in planned:
            rails.append(json.loads(planned[path]))
        elif path.exists() or (root / name / "hooks" / HOOK).exists() or root / name / "hooks" / HOOK in planned:
            rails.append(read_settings(path))
    if len(rails) < 2:
        return []
    spec = importlib.util.spec_from_file_location("precedent_context", ASSET)
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    return [k for k, default in hook.DEFAULTS.items() if rails[0].get(k, default) != rails[1].get(k, default)]


def prepare(root, host, source, chosen):
    agent = root / ("." + host)
    wiring = WIRING[host]
    config = agent / wiring["config"]
    hook = agent / "hooks" / HOOK
    data = json.loads(config.read_text()) if config.exists() else {}
    if not isinstance(data, dict):
        raise ValueError(f"{config}: expected a JSON object")
    data = copy.deepcopy(data)
    hooks = data.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        raise ValueError(f"{config}: hooks must be an object")
    for event, matcher in wiring["events"]:
        merge(hooks, event, matcher, wiring["command"], config)
    original = config.read_bytes() if config.exists() else None
    config_bytes = original if original and json.loads(original) == data else (
        json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
    plan = [(hook, source, 0o755),
            (config, config_bytes, config.stat().st_mode & 0o777 if config.exists() else 0o644)]
    settings = agent / "context-rail.json"
    # Both hosts read the same records: a host that has no settings yet starts from the other one's.
    current = read_settings(settings)
    base = current if settings.exists() else read_settings(root / OTHER[host] / "context-rail.json")
    if chosen or base:
        wanted = {**base, **chosen}
        if wanted != current:
            plan.append((settings, (json.dumps(wanted, ensure_ascii=False, indent=2) + "\n").encode(), 0o644))
    return plan


def names(text):
    return [part.strip() for part in text.split(",") if part.strip()]


def chosen_settings(args):
    """The settings given on the command line; every selected host gets the same ones."""
    chosen = {}
    if args.extensions:
        chosen["extensions"] = [e.lstrip(".") for e in names(args.extensions)]
    if args.record_file:
        if args.record_file in (".", "..") or re.search(r"[/\\\n]", args.record_file):
            raise ValueError("--record-file is a file name, not a path")
        chosen["recordFile"] = args.record_file
    for key, value in (("fieldLabels", args.field_labels), ("reasonLabels", args.reason_labels)):
        if value:
            chosen[key] = names(value)
    if [] in chosen.values():
        raise ValueError("a list given on the command line is empty")
    return chosen


def write_atomic(path, content, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".context-rail-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--host", choices=("claude", "codex", "both"), required=True)
    parser.add_argument("--extensions", help="comma-separated source extensions to govern, e.g. ts,tsx,css")
    parser.add_argument("--record-file", help="the record file's name, when the project does not use PRECEDENT.md")
    parser.add_argument("--field-labels", help="comma-separated, the decision label first: Decision,Forbidden,Rejected,Since")
    parser.add_argument("--reason-labels", help="comma-separated: Reason,Watch for")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--dry-run", action="store_true")
    action.add_argument("--check", action="store_true")
    parser.add_argument("--replace-hook", action="store_true",
                        help="replace a locally modified hook copy, only after reviewing its customizations")
    args = parser.parse_args()
    root = args.project.resolve(strict=True)
    source = ASSET.read_bytes()
    chosen = chosen_settings(args)
    hosts = ("claude", "codex") if args.host == "both" else (args.host,)
    plan = []
    # Validate every target before making the first change.
    for host in hosts:
        plan.extend(prepare(root, host, source, chosen))
    states = {host: hook_state(root / ("." + host) / "hooks" / HOOK, source) for host in hosts}
    changed = [(p, b, mode) for p, b, mode in plan
               if not p.exists() or p.read_bytes() != b or p.stat().st_mode & 0o777 != mode]
    differ = conflicts(root, {p: b for p, b, _ in plan})
    if args.check or args.dry_run:
        print(json.dumps({"host": args.host, "hook": states, "hosts_differ_in": differ,
                          "changes": [str(p.relative_to(root)) for p, _, _ in changed]}))
        return 1 if args.check and (changed or differ) else 0
    modified = [str(root / ("." + host) / "hooks" / HOOK) for host in hosts if states[host] == "modified"]
    if modified and not args.replace_hook:
        raise ValueError(f"{', '.join(modified)}: existing hook differs; review it before --replace-hook")
    written = []
    try:
        for path, content, mode in changed:
            previous = (path.read_bytes(), path.stat().st_mode & 0o777) if path.exists() else None
            write_atomic(path, content, mode)
            written.append((path, previous))
    except OSError:
        for path, previous in reversed(written):
            if previous is None:
                path.unlink()
            else:
                write_atomic(path, *previous)
        raise
    result = {"host": args.host, "changed": [str(p.relative_to(root)) for p, _, _ in changed]}
    if differ:
        result["hosts_differ_in"] = differ
    if "codex" in hosts:
        result["activation"] = "Codex runs the hook only in a trusted project (an untrusted one ignores .codex/) and "\
                               "after the hook is trusted in /hooks."
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(f"context-rail hook setup: {error}", file=sys.stderr)
        sys.exit(2)
