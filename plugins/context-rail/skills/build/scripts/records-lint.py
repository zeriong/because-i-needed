#!/usr/bin/env python3
"""Read-only checks of a project's decision records against references/record-format.md.

usage: records-lint.py --project <dir> [--host claude|codex]
Prints JSON. Exit 1 when a record has an orphan heading (names no governed file), a heading that names a file whose
nearest record is another one (the hook never delivers the block for it), a heading with a path that is gone (the hook
falls back to the file name, so the block may reach the wrong file), or a decision block without a Decision line.
Governed files without a section are reported, not failed: most files need no record. Exit 2 when git cannot list the
project. Records written but not yet added to git count. --host picks whose settings apply when both hosts have a rail.
"""
import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "assets" / "precedent-context.py"
spec = importlib.util.spec_from_file_location("precedent_context", HOOK)
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", type=Path, required=True)
    ap.add_argument("--host", choices=("claude", "codex"), default="claude")
    a = ap.parse_args()
    root = str(a.project.resolve(strict=True))
    prefer = "." + a.host
    cfg = hook.config(hook.rail_dir(root, prefer) or os.path.join(root, prefer))
    files = hook.project_files(root)
    if files is None:
        print(f"records-lint: git cannot list the files of {root}", file=sys.stderr)
        return 2
    source = tuple("." + e for e in cfg["extensions"])
    records = [p for p in files if os.path.basename(p) == cfg["recordFile"]]
    governed = {}
    for f in files:
        if f.endswith(source):
            r = hook.nearest_record(f, root, cfg["recordFile"])
            if r:
                governed.setdefault(r, []).append(f)
    report = {"records": len(records), "orphan_headings": [], "unreached_names": [], "stale_paths": [],
              "blocks_without_decision": [],
              "governed_files": sum(len(v) for v in governed.values()), "governed_without_section": 0}
    decision = hook.field_line(cfg["fieldLabels"][:1])
    for r in records:
        lines = open(r, encoding="utf-8").read().split("\n")
        rel = os.path.relpath(r, root)
        own = governed.get(r, [])
        for i, line in enumerate(lines, 1):
            if not line.startswith("## "):
                continue
            names = hook.heading_names(line)
            report["stale_paths"] += [f"{rel}:{i} {n}" for n in names if "/" in n and
                                      not os.path.isfile(os.path.join(os.path.dirname(r), n))]
            missed = [n for n in names if not any(hook.matches(n, os.path.dirname(r), f) for f in own)]
            if len(missed) == len(names):
                report["orphan_headings"].append(f"{rel}:{i}")
            else:
                report["unreached_names"] += [f"{rel}:{i} {n}" for n in missed]
        block = None
        for i, line in enumerate(lines + ["## end"], 1):
            if line.startswith(("### ", "## ")):
                if block and not block[1]:
                    report["blocks_without_decision"].append(f"{rel}:{block[0]}")
                block = (i, False) if line.startswith("### ") else None
            elif block and decision.match(line):
                block = (block[0], True)
        report["governed_without_section"] += sum(1 for f in own if not hook.sections(r, f))
    print(json.dumps(report, indent=2))
    return 1 if any(isinstance(v, list) and v for v in report.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
