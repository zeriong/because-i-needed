#!/usr/bin/env python3
"""Measure the always-loaded instruction files of a project in lines, characters and bytes.

usage: resident-size.py --project <dir> [--compare <earlier.json>]
Prints JSON. `_claude` and `_codex` add up the files each host reads by name. With --compare, also prints the delta per
file and in total, and exits 1 if the total or one host's sum grew in characters or in bytes (the rail's rule: resident
context is only replaced or shrunk, on either host). Files not yet added to git count.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

NAMES = ("CLAUDE.md", "AGENTS.md", "AGENTS.override.md")
UNITS = ("lines", "chars", "bytes")


def resident_files(root):
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            capture_output=True).stdout.split(b"\0")
    found = {p for p in map(os.fsdecode, listed) if Path(p).name in NAMES and (root / p).is_file()}
    for extra in (".claude/CLAUDE.md", "CLAUDE.local.md"):
        if (root / extra).is_file():
            found.add(extra)
    return sorted(found)


def measure(root):
    out = {}
    for rel in resident_files(root):
        data = (root / rel).read_bytes()
        text = data.decode("utf-8", errors="replace")
        out[rel] = {"lines": text.count("\n"), "chars": len(text), "bytes": len(data)}
    files = list(out.items())
    for key, prefix in (("_total", ""), ("_claude", "CLAUDE"), ("_codex", "AGENTS")):
        out[key] = {u: sum(v[u] for f, v in files if Path(f).name.startswith(prefix)) for u in UNITS}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--compare", type=Path)
    a = ap.parse_args()
    now = measure(a.project.resolve(strict=True))
    if not a.compare:
        print(json.dumps(now, indent=2))
        return 0
    before = json.loads(a.compare.read_text())
    keys = sorted(set(before) | set(now))
    zero = dict.fromkeys(UNITS, 0)
    delta = {k: {m: now.get(k, zero)[m] - before.get(k, zero)[m] for m in zero} for k in keys}
    sums = [k for k in ("_total", "_claude", "_codex") if k in before]
    grew = any(delta[k]["chars"] > 0 or delta[k]["bytes"] > 0 for k in sums)
    print(json.dumps({"now": now, "delta": delta, "grew": grew}, indent=2))
    return 1 if grew else 0


if __name__ == "__main__":
    sys.exit(main())
