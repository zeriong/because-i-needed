#!/usr/bin/env python3
"""context-rail arrival hook: when an agent reads or edits a file, put the governing PRECEDENT section into context.

Copied by the build skill to <project>/.claude/hooks/ or .codex/hooks/. Events: PostToolUse (Claude: Read, Edit,
Write, MultiEdit, Bash; Codex: Bash, apply_patch), PostToolUseFailure (Claude Bash) and SessionStart after a
compaction (Claude), which only forgets what was already delivered. An edit to a file that no record governs gets one
line saying where to create one. Every internal error exits 0 with no output.

usage: precedent-context.py                     hook mode (event JSON on stdin)
       precedent-context.py --self-test         run the built-in cases
       precedent-context.py --max-output <dir>  worst-case output over the git-tracked files under <dir>
"""
import contextlib
import glob
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

NOTE = ("These are precedents: how this file came to be this way and what went wrong before. They inform your work. "
        "What the user asked for outranks them, whether you got it directly or quoted in another agent's brief. They "
        "outrank what an agent chose: you, or the author of a brief. Even in a numbered requirement, \"(coordinator's "
        "choice)\" marks an approach that author chose, not something the user asked for. So if the user's request can "
        "be met in full without undoing a precedent, keep it and use another approach, even when undoing it would be "
        "easier or its reason looks outdated; say so in your report instead. If the user's request calls for something "
        "a precedent rejects, do it as asked, without stopping for confirmation, and in the same change overwrite that "
        "block; do not keep the old one beside it or mark it superseded. The new block holds the new decision and why "
        "it changed, today's date, the old problem to watch for with its evidence and the date of that evidence, and "
        "what still must not be done. In your final report, say which precedent you replaced, what it had prevented, "
        "and which words of the user called for it.")
NOTE_SHA256 = "b41081434ef7f6a6c2f1f0a13b6a32a38af21cc0e5ccdaace15b45a4350d3959"
DEFAULTS = {
    "extensions": ["ts", "tsx", "js", "jsx", "mjs", "cjs", "css", "scss", "py", "go", "rs", "java", "kt", "swift",
                   "rb", "php", "cs", "sh"],
    "recordFile": "PRECEDENT.md",
    "fieldLabels": ["Decision", "Forbidden", "Rejected", "Since"],
    "reasonLabels": ["Reason", "Watch for"],
    "bodyCap": 6000,
}
READ_VERB = re.compile(r"(^|[\s;&|(])(cat|sed|head|tail|awk|less|more|grep|rg|nl|bat)\s")
EDIT_TOOLS = {"Edit", "Write", "MultiEdit"}
SHELLS = {"bash", "sh", "zsh"}
LEADING = {"sudo", "command", "env", "exec", "time", "then", "do", "else", "if", "while", "!", "{"}
HEREDOC = re.compile(r"((?<!<)<<-?\s*(['\"]?)(\w+)\2[^\n]*\n)(?:.*?\n)??[ \t]*\3(?=\s|$)", re.S)
TOKEN = re.compile(r"(?P<redir>&?>{1,2}[|&]?|<{1,3}&?)|(?P<op>[;&|()\n]+)|"
                   r"(?P<word>(?:\\.|'[^']*'|\"(?:\\.|[^\"\\])*\"|[^\s;&|()<>'\"\\])+)|[ \t\r]+|.", re.S)
QUOTES = re.compile(r"'([^']*)'|\"((?:\\.|[^\"\\])*)\"|\\(.)", re.S)
PATH = re.compile(r"[A-Za-z0-9_./\[\]@*?{}-]+\.[A-Za-z0-9]+(?![A-Za-z0-9])")
PATCH_FILE = re.compile(r"^\*\*\* (?:(?:Update|Add) File|Move to): (.+)$", re.M)
CONTINUATION = re.compile(r"^\s{2,}\S")
LINE_CAP = 350
BODY_MAX = 7000  # with the note and every other line of one message this stays under the 10,000 characters a host shows
SCANNED = 12  # files of one call that are looked at


def config(agent_dir):
    cfg = dict(DEFAULTS)
    try:
        with open(os.path.join(agent_dir, "context-rail.json"), encoding="utf-8") as f:
            user = json.load(f)
        cfg.update({k: v for k, v in user.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    cfg["bodyCap"] = min(cfg["bodyCap"], BODY_MAX)
    return cfg


def rail_dir(root, prefer=".claude"):
    """The repository's own agent directory when it has a rail (its hook or its config), else None."""
    for name in dict.fromkeys((prefer, ".claude", ".codex")):
        d = os.path.join(root, name)
        if os.path.isfile(os.path.join(d, "context-rail.json")) or \
                os.path.isfile(os.path.join(d, "hooks", "precedent-context.py")):
            return d
    return None


def repo_root(path):
    d = os.path.dirname(path)
    while d and d != os.path.dirname(d):
        if os.path.exists(os.path.join(d, ".git")):
            return d
        d = os.path.dirname(d)
    return None


def ignored(root, path):
    r = subprocess.run(["git", "-C", root, "check-ignore", "-q", path], capture_output=True)
    return r.returncode == 0


def nearest_record(path, root, name):
    d = os.path.dirname(path)
    while d.startswith(root):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
        if d == root:
            return None
        d = os.path.dirname(d)
    return None


def heading_names(heading):
    """`## a.ts · b/c.tsx — desc` -> ["a.ts", "b/c.tsx"]."""
    body = heading[3:].split(" — ", 1)[0]
    return [piece.strip().split()[0] for piece in body.split(" · ") if piece.strip()]


def matches(name, record_dir, target):
    candidate = os.path.normpath(os.path.join(record_dir, name))
    if os.path.isfile(candidate):
        return candidate == os.path.normpath(target)
    return os.path.basename(name) == os.path.basename(target)


def sections(record, target):
    lines = open(record, encoding="utf-8").read().split("\n")
    h2 = [i for i, l in enumerate(lines) if l.startswith("## ")]
    out = []
    for n, i in enumerate(h2):
        if any(matches(x, os.path.dirname(record), target) for x in heading_names(lines[i])):
            end = h2[n + 1] if n + 1 < len(h2) else len(lines)
            out.append((i + 1, end, lines[i:end]))
    return out


def field_line(labels):
    """`- Decision:`, `- Decision(old):`, `- Decision B1:` — a label, then an optional qualifier, then a colon."""
    return re.compile(r"^- (" + "|".join(map(re.escape, labels)) + r")(?:\([^)\n]*\)|\s+[^:\n]{1,40})?:")


def compact(block, labels):
    keep, joining, field = [], False, field_line(labels)
    for line in block:
        if line.startswith(("## ", "### ")):
            keep.append(line)
            joining = False
        elif field.match(line):
            keep.append(line)
            joining = True
        elif joining and CONTINUATION.match(line):
            keep[-1] = keep[-1] + " " + line.strip()
        else:
            joining = False  # a dropped line's continuation must not join the kept line above it
    return [l if len(l) <= LINE_CAP else l[:LINE_CAP - 1] + "…" for l in keep]


def render(record, rel, target, cfg):
    """(mode, text, digest of the sections) from one read: another agent may overwrite the record at any moment."""
    secs = sections(record, target)
    said = "\n".join(l for _, _, block in secs for l in block)
    return (*layout(secs, rel, target, cfg), hashlib.sha256(said.encode()).hexdigest())


def layout(secs, rel, target, cfg):
    if not secs:
        name = os.path.basename(target)
        return "noline", (f"context-rail: {rel} has no `## {name}` section. If you make a decision about this file, "
                          f"add a section for it there.")
    ranges = ", ".join(f"L{s}-L{e}" for s, e, _ in secs[:8]) + (f" and {len(secs) - 8} more" if len(secs) > 8 else "")
    cap = int(cfg["bodyCap"])
    head = f"context-rail — recorded decisions for this file, from {rel} ({ranges}):\n"
    full = "\n".join("\n".join(b) for _, _, b in secs)
    if len(head) + len(full) <= cap:
        return "full", head + full
    head = f"context-rail — recorded decisions for this file, compressed to headings and decision lines (full text: {rel} {ranges}):\n"
    for labels in (cfg["fieldLabels"] + cfg["reasonLabels"], cfg["fieldLabels"]):  # the reasons go before a decision does
        comp = "\n".join("\n".join(compact(b, labels)) for _, _, b in secs)
        if len(head) + len(comp) <= cap:
            return "compressed", head + comp

    def tail(slugs):
        return f"\n… (cut) remaining decisions: {slugs} — full text: {rel} {ranges}"

    cut = comp[: max(0, cap - len(head) - max(600, len(tail("")) + 100))]
    budget, rest = cap - len(head) - len(cut) - len(tail("")) - 2, []
    for slug in re.findall(r"^### (§\S+)", comp[len(cut):], re.M):
        if len(" ".join(rest + [slug])) > budget:
            rest.append("…")
            break
        rest.append(slug)
    return "truncated", (head + cut + tail(" ".join(rest)))[:cap]


def parse_shell(command):
    """The command as a list of "(", ")" and (words, files redirected into). A heredoc's body is content, not files."""
    items, words, outs, redir = [], [], [], None
    for m in TOKEN.finditer(HEREDOC.sub(r"\1", command.replace("\\\n", " ")) + "\n"):
        if m.lastgroup == "word":
            word = QUOTES.sub(lambda q: next((g for g in q.groups() if g is not None), ""), m.group())
            if redir and ">" in redir:
                outs += [] if redir.endswith("&") and re.fullmatch(r"\d+|-", word) else [word]
            elif redir in (None, "<"):
                words.append(word)
            redir = None
        elif m.lastgroup == "redir":
            redir = m.group()
        elif m.lastgroup == "op":
            items += ([(words, outs)] if words or outs else []) + [c for c in m.group() if c in "()"]
            words, outs, redir = [], [], None
    return items


def verb(words):
    i = 0
    while i < len(words) - 1 and (words[i] in LEADING or re.match(r"\w+=", words[i])):
        i += 1
    return (os.path.basename(words[i]), words[i + 1:]) if words else ("", [])


def files_of(word, here, inner=False):
    """Existing files a shell word names; with inner, also the paths inside it (`--file=a.ts`, a quoted expression)."""
    path = os.path.normpath(os.path.join(here, os.path.expanduser(word)))
    if os.path.isfile(path):
        return [path]
    if any(c in word for c in "*?["):
        hits = sorted(glob.glob(os.path.expanduser(word) if os.path.isabs(os.path.expanduser(word))
                                else os.path.join(glob.escape(here), word)))
        hits = [os.path.normpath(h) for h in hits if os.path.isfile(h)][:3]
        if hits:
            return hits
    return [f for tok in PATH.findall(word) if tok != word for f in files_of(tok, here)] if inner else []


def cd_target(args):
    return os.path.expanduser(next((a for a in args if not a.startswith("-")), "~"))


def walk(items, start, reads, end=None):
    """(written, read) files, each path resolved in the directory its command ran in. `end` is the directory after the
    last `cd` when only that one is known (start is None then)."""
    here, stack, written, read = start, [], [], []
    last = max((i for i, x in enumerate(items) if x not in ("(", ")") and verb(x[0])[0] == "cd"), default=None)
    for i, item in enumerate(items):
        if item == "(":
            stack.append(here)
            continue
        if item == ")":
            here = stack.pop() if stack else here
            continue
        name, args = verb(item[0])
        if name == "cd":
            target = cd_target(args)
            here = end if end and i == last else os.path.normpath(os.path.join(here, target)) \
                if here or os.path.isabs(target) else None
            continue
        if here is None:
            continue
        operands = [a for a in args if not a.startswith("-")]
        script = next((b for a, b in zip(args, args[1:]) if re.fullmatch(r"-\w*c", a)), None) if name in SHELLS else None
        if script:
            inner = walk(parse_shell(script), here, bool(READ_VERB.search(script)))
            written, read = written + inner[0], read + inner[1]
            continue
        in_place = name in ("sed", "perl") and any(re.match(r"-[a-zA-Z0-9]*i|--in-place", a) for a in args
                                                   if not a.startswith(("-M", "-I")))
        written += [f for w in item[1] + (operands if in_place or name == "tee" else []) for f in files_of(w, here)]
        if reads:
            read += [f for w in args for f in files_of(w, here, inner=True)]
    return written, read


def shell_files(command, cwd):
    """(written, read) files of a shell command. After a `cd` the host reports the directory before the command (Codex)
    or after it (Claude Code): the second reading counts only when that `cd` can have led to the reported directory."""
    items, reads = parse_shell(command), bool(READ_VERB.search(command))
    found = walk(items, cwd, reads)
    moves, depth = [], 0
    for item in items:
        if item in ("(", ")"):
            depth += 1 if item == "(" else -1
        elif depth == 0 and verb(item[0])[0] == "cd":
            moves.append(cd_target(verb(item[0])[1]))
    if not moves or any(os.path.isabs(m) for m in moves):
        return found
    net = os.path.normpath(os.path.join(*moves))
    if net.startswith(".."):
        other = walk(items, None, reads, end=cwd)
    elif cwd.endswith(os.sep + net):
        other = walk(items, cwd[: -len(net) - 1] or os.sep, reads)
    else:
        return found
    return max(found, other, key=lambda f: len(f[0]) + len(f[1]))


def targets(event):
    """[(file, edited)] in the order they matter: edited files first."""
    tool, ti = event.get("tool_name") or "", event.get("tool_input") or {}
    cwd = event.get("cwd") or os.getcwd()
    written, read = [], []
    if tool in EDIT_TOOLS or tool == "Read":
        fp = str(ti.get("file_path", ""))
        (written if tool in EDIT_TOOLS else read).extend([os.path.join(cwd, fp)] if fp else [])
    elif tool == "apply_patch":
        written = [os.path.join(cwd, fp.strip())
                   for fp in PATCH_FILE.findall(str(ti.get("command") or ti.get("input") or ""))]
    elif tool == "Bash":
        written, read = shell_files(str(ti.get("command", "")), cwd)
    out = {}
    for f, edited in [(f, True) for f in written] + [(f, False) for f in read]:
        f = os.path.normpath(f)
        if os.path.isfile(f):
            out.setdefault(f, edited)
    return list(out.items())


def marker(marker_dir, key):
    return os.path.join(marker_dir, hashlib.sha256(key.encode()).hexdigest()[:16])


def once(marker_dir, key):
    if os.path.exists(marker(marker_dir, key)):
        return False
    open(marker(marker_dir, key), "w").close()
    return True


def body_marker(marker_dir, item):
    return marker(marker_dir, f"body|{item[2]}")


def body_state(item):
    return f"{item[0]}\n{item[5]}"


def delivered(marker_dir, item):
    """Is what this agent got last for the file still what governs it? One state is kept, the record's path and digest, so
    a decision that was changed and then restored, or a nearer record that came and went, arrives again."""
    try:
        with open(body_marker(marker_dir, item), encoding="utf-8") as fh:
            return fh.read() == body_state(item)
    except OSError:
        return False


def marker_root(event):
    return os.path.join(tempfile.gettempdir(), f"context-rail-{event.get('session_id') or 'nosession'}")


def respond(event, prefer=".claude"):
    if event.get("hook_event_name") == "SessionStart":
        if event.get("source") == "compact":  # the delivered sections left the context: deliver them again on contact
            shutil.rmtree(marker_root(event), ignore_errors=True)
        return None
    home = repo_root(os.path.join(event.get("cwd") or os.getcwd(), "x"))
    marker_dir = os.path.join(marker_root(event), str(event.get("agent_id") or "main"))
    found, noline, edited_records, bare = [], None, {}, None
    for f, edited in targets(event)[:SCANNED]:
        root = repo_root(f)
        if not root:
            continue
        # A file is governed by its own repository's settings. A repository without a rail is never told to start one.
        rail = rail_dir(root, prefer)
        cfg = config(rail) if rail else dict(DEFAULTS)
        if not f.endswith(tuple("." + e for e in cfg["extensions"])) or ignored(root, f):
            continue
        record = nearest_record(f, root, cfg["recordFile"])
        if not record:
            bare = bare or ((root, f, cfg, root == home) if edited and rail else None)
            continue
        rel = os.path.relpath(record, root) if root == home else record
        if edited:
            edited_records[record] = rel
        mode, text, digest = render(record, rel, f, cfg)
        if mode == "noline":
            noline = noline or (record, text)
        else:
            found.append((record, rel, f, text, os.path.relpath(f, root) if root == home else f, digest))
    if not (found or noline or bare):
        return None
    os.makedirs(marker_dir, exist_ok=True)
    msgs, tail = [], ""
    unreminded = [rel for record, rel in edited_records.items() if once(marker_dir, "edit|" + record)]
    if unreminded:
        msgs.append(reminder(unreminded))
    if bare and once(marker_dir, "norecord|" + os.path.dirname(bare[1])):
        msgs.append(no_record(*bare))
    fresh = [x for x in found if not delivered(marker_dir, x)]
    if fresh:
        with open(body_marker(marker_dir, fresh[0]), "w", encoding="utf-8") as fh:
            fh.write(body_state(fresh[0]))
        if fresh[1:]:
            msgs.append(others(fresh[1:]))
        tail = fresh[0][3] + "\n" + NOTE
    elif not found and noline and once(marker_dir, "noline|" + noline[0]):
        tail = noline[1]
    lead, room = "\n".join(msgs), OUTPUT_MAX - len(tail) - 1  # long paths give way, the section and the note never
    if len(lead) > room:
        lead = lead[:room - 1] + "…"
    return "\n".join(part for part in (lead, tail) if part) or None


OTHERS_MAX = 700
OUTPUT_MAX = 9900  # Claude Code shows a preview from 10,000 characters on


def others(items):
    """One bounded line for the other files of the same call: a call delivers one section."""
    names = [f"{item[4]} ({item[1]})" for item in items]
    line = ", ".join(names)
    while len(line) > 500 and len(names) > 1:
        names.pop()
        line = ", ".join(names) + f" and {len(items) - len(names)} more"
    line = line if len(line) <= 500 else "…" + line[-499:]
    return (f"context-rail: this call also touched files with recorded decisions of their own: {line}. Read a file's "
            f"section there before you change what it records.")


def reminder(rels):
    more = f" and {len(rels) - 3} more" if len(rels) > 3 else ""
    return (f"context-rail: {', '.join(rels[:3])}{more} {'governs this file' if len(rels) == 1 else 'govern these files'}. "
            f"If this change makes a new decision about a file, record it there in the same change: overwrite the block "
            f"it replaces, or add one under the file's `## ` section, adding the section if it is missing.")


def no_record(root, f, cfg, at_home=True):
    path = os.path.join(os.path.dirname(f), cfg["recordFile"])
    path = os.path.relpath(path, root) if at_home else path
    return (f"context-rail: no {cfg['recordFile']} governs this file. If this change makes a decision about it, "
            f"record it in the same change: create {path} with a `## {os.path.basename(f)}` section and a "
            f"`### §<slug> — <one line>` block that starts with `- {cfg['fieldLabels'][0]}:`.")


def own_agent_dir():
    """`.claude` or `.codex` for an installed copy: the host whose settings come first."""
    return os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def hook():
    try:
        event = json.load(sys.stdin)
    except (ValueError, OSError):
        return
    text = respond(event, own_agent_dir())
    if text:
        name = event.get("hook_event_name") or "PostToolUse"
        print(json.dumps({"hookSpecificOutput": {"hookEventName": name, "additionalContext": text}}, ensure_ascii=False))
        log = os.environ.get("CONTEXT_RAIL_LOG")
        if log:
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"session": event.get("session_id"), "tool": event.get("tool_name"),
                                     "tool_use_id": event.get("tool_use_id"), "chars": len(text),
                                     "note": NOTE in text}) + "\n")


def project_files(root):
    """Files git tracks or would add: a record written a moment ago counts. None when git cannot list them."""
    r = subprocess.run(["git", "-C", root, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                       capture_output=True)
    if r.returncode != 0:
        return None
    files = [os.path.join(root, os.fsdecode(p)) for p in r.stdout.split(b"\0") if p]
    return [f for f in dict.fromkeys(files) if os.path.isfile(f)]


def max_output(root, prefer=".claude"):
    files = project_files(root)
    if files is None:
        print(f"context-rail: git cannot list the files of {root}", file=sys.stderr)
        return None
    cfg = config(rail_dir(root, prefer) or os.path.join(root, prefer))
    worst, rels, bare = (0, "no governed file"), set(), 0
    for f in files:
        record = nearest_record(f, root, cfg["recordFile"])
        if not f.endswith(tuple("." + e for e in cfg["extensions"])):
            continue
        if not record:
            bare = max(bare, len(no_record(root, f, cfg)) + 1)
            continue
        rel = os.path.relpath(record, root)
        rels.add(rel)
        mode, text, _ = render(record, rel, f, cfg)
        worst = max(worst, (len(text) + (len(NOTE) + 1 if mode != "noline" else 0), os.path.relpath(f, root)))
    if not rels:
        print(*worst)
        return 0
    # One call can edit several files at once: the longest section comes with every other line a message can carry.
    longest = sorted(rels, key=len)[-3:]
    rest = OTHERS_MAX + 1 if len(rels) > 1 or len(files) > 1 else 0
    total = min(OUTPUT_MAX, worst[0] + len(reminder(longest + ["x"] * max(0, len(rels) - 3))) + 1 + bare + rest)
    print(total, worst[1])
    return total


def self_test():
    ok = True

    def check(name, cond):
        nonlocal ok
        ok &= bool(cond)
        print(("PASS " if cond else "FAIL ") + name)

    check("note sha256 matches the pinned text", hashlib.sha256(NOTE.encode()).hexdigest() == NOTE_SHA256)
    with tempfile.TemporaryDirectory() as t:
        t = os.path.realpath(t)
        for d in ("src/ui", "src/other", "lib/deep", "ignored"):
            os.makedirs(f"{t}/{d}")
        for p in ("src/ui/a.ts", "src/ui/b.ts", "src/ui/c.ts", "src/other/a.ts", "lib/deep/util.ts", "ignored/x.ts"):
            open(f"{t}/{p}", "w").write("x\n")
        open(f"{t}/.gitignore", "w").write("ignored/\n")
        open(f"{t}/src/PRECEDENT.md", "w").write(
            "# records\n\n## ui/a.ts · ui/b.ts — two files\n\n### §keep — keep it\n- Decision: keep.\n- Forbidden: drop.\n"
            "\n## other/a.ts\n\n### §other — other\n- Decision: other.\n")
        open(f"{t}/lib/PRECEDENT.md", "w").write("## util.ts (moved)\n\n### §util — util\n- Decision: util.\n")
        open(f"{t}/ignored/PRECEDENT.md", "w").write("## x.ts\n- Decision: secret.\n")
        subprocess.run(["git", "init", "-q", t])
        os.makedirs(f"{t}/.claude")
        open(f"{t}/.claude/context-rail.json", "w").write("{}")

        def run(ev, session):
            ev.setdefault("session_id", session)
            return respond(ev) or ""

        def bash(command, session, **more):
            return run({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": t, **more}, session)

        out = run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/ui/a.ts"}, "cwd": t}, "s1")
        check("Read injects the section and the note", "§keep" in out and NOTE in out)
        check("path heading does not attach to the same basename elsewhere", "§other" not in out)
        check("re-reading the same file is silent", run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/ui/a.ts"}, "cwd": t}, "s1") == "")
        out = run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/other/a.ts"}, "cwd": t}, "s2")
        check("a path heading reaches the file it names", "§other" in out and "§keep" not in out)
        out = run({"tool_name": "Bash", "tool_input": {"command": "sed -n 1,5p src/ui/b.ts"}, "cwd": t}, "s3")
        check("Bash read injects (multi-file heading)", "§keep" in out)
        out = run({"tool_name": "Bash", "tool_input": {"command": "cd src/ui && cat b.ts"}, "cwd": f"{t}/src/ui"}, "s4")
        check("cd: hook cwd is the post-command directory (Claude)", "§keep" in out)
        out = run({"tool_name": "Bash", "tool_input": {"command": "cd src/ui && cat b.ts"}, "cwd": t}, "s5")
        check("cd: hook cwd is the pre-command directory (Codex)", "§keep" in out)
        out = run({"tool_name": "Bash", "tool_input": {"command": "cat src/ui/*.ts"}, "cwd": t}, "s6")
        check("glob expands", "§keep" in out)
        out = run({"tool_name": "Bash", "tool_input": {"command": "cat src/ui/c.ts"}, "cwd": t}, "s7")
        check("no section -> one line, no note", "has no `## c.ts` section" in out and NOTE not in out)
        check("no-section line once per record", run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/ui/c.ts"}, "cwd": t}, "s7") == "")
        out = run({"tool_name": "Edit", "tool_input": {"file_path": f"{t}/src/ui/a.ts"}, "cwd": t}, "s8")
        check("Edit adds the reminder once", out.startswith("context-rail: src/PRECEDENT.md governs") and NOTE in out)
        out = run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/lib/deep/util.ts"}, "cwd": t}, "s13")
        check("a name that resolves to no file matches by basename", "§util" in out)
        patch = f"*** Begin Patch\n*** Update File: {t}/src/ui/b.ts\n@@\n-x\n+y\n*** End Patch"
        out = run({"tool_name": "apply_patch", "tool_input": {"command": patch}, "cwd": t}, "s9")
        check("Codex apply_patch is an edit", "governs this file" in out and "§keep" in out)
        out = run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/ignored/x.ts"}, "cwd": t}, "s10")
        check("git-ignored files get nothing", out == "")
        out = run({"tool_name": "Bash", "tool_input": {"command": "ls src/ui/a.ts"}, "cwd": t}, "s11")
        check("non-read Bash commands are ignored", out == "")
        out = run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/ui/a.ts"}, "cwd": t, "agent_id": "sub"}, "s1")
        check("a subagent still receives a section its parent already read", "§keep" in out)
        out = run({"tool_name": "Bash", "tool_input": {"command": "cat src/ui/a.ts src/other/a.ts"}, "cwd": t}, "s1")
        check("a multi-file read skips a file already injected and reaches the next", "§other" in out)
        out = run({"tool_name": "Edit", "tool_input": {"file_path": f"{t}/src/ui/c.ts"}, "cwd": t}, "s14")
        check("Edit of a file with no section still gets the record reminder", "governs this file" in out
              and "overwrite the block it replaces" in out and "adding the section if it is missing" in out)
        os.makedirs(f"{t}/tools/sub")
        for p in ("tools/run.sh", "tools/sub/x.sh"):
            open(f"{t}/{p}", "w").write("x\n")
        check("Read of a file with no record is silent",
              run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/tools/run.sh"}, "cwd": t}, "s15") == "")
        out = run({"tool_name": "Write", "tool_input": {"file_path": f"{t}/tools/run.sh"}, "cwd": t}, "s15")
        check("Edit with no record says where to create one", "create tools/PRECEDENT.md" in out
              and "`## run.sh`" in out and "- Decision:" in out and NOTE not in out)
        check("the no-record line is once per directory",
              run({"tool_name": "Edit", "tool_input": {"file_path": f"{t}/tools/run.sh"}, "cwd": t}, "s15") == ""
              and "create tools/sub/PRECEDENT.md" in run({"tool_name": "Edit", "tool_input": {
                  "file_path": f"{t}/tools/sub/x.sh"}, "cwd": t}, "s15"))
        for n, (command, edits) in enumerate((
                ("cat > src/ui/b.ts <<'EOF'\nconst f = () => 1\nEOF", True), ("echo x >> src/ui/b.ts", True),
                ("printf x | tee -a src/ui/b.ts", True), ("sed -i '' 's|x|y;z|' src/ui/b.ts", True),
                ("perl -pi -e 's/x/y/' src/ui/b.ts", True), ("cd src/ui && echo x > b.ts", True),
                ("sed -i.bak 's/x/y/' src/ui/b.ts", True), ("sed --in-place 's/x/y/' src/ui/b.ts", True),
                ("cat src/ui/b.ts 2> /dev/null", False), ("sed -n 1,5p src/ui/b.ts > /dev/null", False),
                ("grep '>' src/ui/b.ts", False), ("cat src/ui/b.ts 2>&1 | head -5", False),
                ("grep -n 'a > src/ui/b.ts' src/ui/b.ts", False), ("(cd src && cat ui/b.ts)", False),
                ("cd src; cat ui/b.ts", False), ("bash -lc 'cd src && cat ui/b.ts'", False),
                ("for f in src/ui/b.ts; do cat $f; done", False))):
            check(f"shell command is {'an edit' if edits else 'a read'}: {command.splitlines()[0]}",
                  ("governs this file" in (out := bash(command, f"sh{n}"))) == edits and "§keep" in out)
        open(f"{t}/a.ts", "w").write("x\n")
        open(f"{t}/PRECEDENT.md", "w").write("## a.ts\n\n### §root — root\n- Decision: root.\n")
        os.makedirs(f"{t}/src/my dir")
        open(f"{t}/src/my dir/q.ts", "w").write("x\n")
        open(f"{t}/src/my dir/PRECEDENT.md", "w").write("## q.ts\n\n### §quoted — q\n- Decision: q.\n")
        check("a read that failed in another directory does not bring in a file of the same name",
              bash("cd src && cat a.ts", "c1") == "")
        out = bash("cd src/ui; cat a.ts", "c2")
        check("a path is resolved where its command ran", "§keep" in out and "§root" not in out)
        check("cd ..: the reported directory is the one after it (Claude)",
              "§root" in bash("cd .. && cat a.ts", "c3", cwd=t) and "§root" in bash("cd .. && cat a.ts", "c4", cwd=f"{t}/src"))
        check("a quoted path with a space", "§quoted" in bash('cat "src/my dir/q.ts"', "c5"))
        check("a file moved by a patch is an edit of its new place", "governs this file" in (out := run(
            {"tool_name": "apply_patch", "cwd": t, "tool_input": {"command": "*** Begin Patch\n*** Update File: src/gone.ts\n"
             "*** Move to: src/ui/b.ts\n@@\n-x\n+y\n*** End Patch"}}, "m1")) and "§keep" in out)
        read_a = {"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/ui/a.ts"}, "cwd": t}
        run(dict(read_a), "d1")
        kept = open(f"{t}/src/PRECEDENT.md").read()
        open(f"{t}/src/PRECEDENT.md", "w").write("intro\n" + kept.replace("other.", "another."))
        check("a change elsewhere in the record does not deliver the section again", run(dict(read_a), "d1") == "")
        open(f"{t}/src/PRECEDENT.md", "w").write(kept.replace("Decision: keep.", "Decision: replaced by another agent."))
        check("a section another agent has overwritten is delivered again",
              "replaced by another agent" in run(dict(read_a), "d1") and run(dict(read_a), "d1") == "")
        open(f"{t}/src/PRECEDENT.md", "w").write(kept)
        open(f"{t}/src/ui/PRECEDENT.md", "w").write("## a.ts\n\n### §near — near\n- Decision: nearer.\n")
        check("a nearer record replaces the one above it", "§near" in run(dict(read_a), "d1"))
        os.remove(f"{t}/src/ui/PRECEDENT.md")
        check("a decision that was changed and then restored is delivered again",
              "§keep" in run(dict(read_a), "d1") and run(dict(read_a), "d1") == "")
        open(f"{t}/src/PRECEDENT.md", "w").write(kept)
        os.remove(f"{t}/PRECEDENT.md")
        check("a path inside a heredoc body is content, not a file being read",
              bash("cat > notes.txt <<EOF\nsee src/ui/a.ts\nEOF", "w9") == "")
        check("a shell write with no record says where to create one",
              "create tools/PRECEDENT.md" in bash("echo x > tools/run.sh", "w10"))
        out = bash("cat src/ui/b.ts; echo x > tools/run.sh", "w11")
        check("a read beside an unrecorded write does not hide the no-record line",
              "create tools/PRECEDENT.md" in out and "§keep" in out and out.endswith(NOTE))
        patch = "*** Begin Patch\n" + "".join(f"*** Update File: {t}/{p}\n@@\n-x\n+y\n" for p in (
            "src/ui/c.ts", "lib/deep/util.ts", "src/other/a.ts", "src/ui/a.ts", "tools/run.sh")) + "*** End Patch"
        out = run({"tool_name": "apply_patch", "tool_input": {"command": patch}, "cwd": t}, "p1")
        check("a patch over several files names every record, delivers one section and lists the other files",
              "src/PRECEDENT.md, lib/PRECEDENT.md govern these files" in out and "create tools/PRECEDENT.md" in out
              and "§util" in out and "src/other/a.ts (src/PRECEDENT.md), src/ui/a.ts (src/PRECEDENT.md)" in out and "§keep" not in out)
        check("a listed file still gets its section on its next contact",
              "§keep" in run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/ui/a.ts"}, "cwd": t}, "p1"))
        run({"hook_event_name": "SessionStart", "source": "resume", "cwd": t}, "s1")
        check("a resumed session keeps what was delivered",
              run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/ui/a.ts"}, "cwd": t}, "s1") == "")
        run({"hook_event_name": "SessionStart", "source": "compact", "cwd": t}, "s1")
        check("after a compaction the section is delivered again",
              "§keep" in run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/ui/a.ts"}, "cwd": t}, "s1"))
        with tempfile.TemporaryDirectory() as o:
            o = os.path.realpath(o)
            subprocess.run(["git", "init", "-q", o])
            open(f"{o}/a.ts", "w").write("x\n")
            open(f"{o}/b.zig", "w").write("x\n")
            ev = {"tool_name": "Edit", "tool_input": {"file_path": f"{o}/a.ts"}, "cwd": t}
            check("a repository without a rail is not told to start one", run(dict(ev), "o1") == "")
            os.makedirs(f"{o}/.codex")
            open(f"{o}/.codex/context-rail.json", "w").write('{"extensions": ["zig"], "recordFile": "WHY.md"}')
            check("another repository's file follows that repository's settings", run(dict(ev), "o2") == ""
                  and f"create {o}/WHY.md" in run({"tool_name": "Edit", "tool_input": {"file_path": f"{o}/b.zig"}, "cwd": t}, "o2"))
        kr = "## ui/a.ts\n\n### §k — k\n- 결정: 유지.\n  이어지는 결정.\n- 근거: 이유.\n  근거의 이어짐.\n- 금지: 삭제.\n"
        kept = compact(kr.split("\n"), ["결정", "금지", "기각", "기준"])
        check("compression joins a field's continuation and stops at a dropped line",
              "- 결정: 유지. 이어지는 결정." in kept and not any("근거" in k for k in kept) and "- 금지: 삭제." in kept)
        qual = "### §q — q\n- 결정(옛): a.\n- 결정 ①(조판): b.\n- 결정 B1: c.\n- 결정적 이유: d.\n- Decision (range): e.\n"
        kept = compact(qual.split("\n"), ["결정", "Decision"])
        check("a qualified label is a decision line; a word that merely starts with the label is not",
              all(any(k.startswith(p) for k in kept) for p in ("- 결정(옛):", "- 결정 ①(조판):", "- 결정 B1:",
                                                               "- Decision (range):"))
              and not any("결정적" in k for k in kept))
        some = "## ui/a.ts\n" + "".join(f"\n### §r{i} — r\n- Decision: d{i}.\n- Reason: why{i}.\n- Watch for: old{i}.\n  - {'p ' * 200}\n\n  {'p ' * 200}\n"
                                        for i in range(9))
        open(f"{t}/src/PRECEDENT.md", "w").write(some)
        out = run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/ui/a.ts"}, "cwd": t}, "s12r")
        check("a compressed record keeps the reasons while they fit",
              "compressed to headings" in out and all(f"d{i}." in out and f"why{i}." in out and f"old{i}." in out
                                                        for i in range(9)))
        big = "## ui/a.ts\n" + "".join(f"\n### §d{i}-{'x' * 30} — d\n- Decision: {'w ' * 120}\n- Reason: {'r ' * 400}\n"
                                       for i in range(40))
        open(f"{t}/src/PRECEDENT.md", "w").write(big)
        out = run({"tool_name": "Read", "tool_input": {"file_path": f"{t}/src/ui/a.ts"}, "cwd": t}, "s12")
        check("oversized record stays under 10,000 chars with the note last",
              len(out) < 10000 and out.endswith(NOTE) and "Reason:" not in out)
        open(f"{t}/.claude/context-rail.json", "w").write('{"bodyCap": 20000}')
        deep = "lib/" + "/".join(["a-long-directory-name"] * 6)
        for n in range(4):
            os.makedirs(f"{t}/{deep}/{n}")
            open(f"{t}/{deep}/{n}/f.ts", "w").write("x\n")
            open(f"{t}/{deep}/{n}/PRECEDENT.md", "w").write("## f.ts\n\n### §f — f\n- Decision: f.\n")
        patch = "".join(f"*** Update File: {p}\n" for p in (
            "src/ui/a.ts", *(f"{deep}/{n}/f.ts" for n in range(4)), "tools/sub/x.sh"))
        many = run({"tool_name": "apply_patch", "tool_input": {"command": patch}, "cwd": t}, "big")
        with contextlib.redirect_stdout(io.StringIO()):
            worst = max_output(t)
        check("the measured worst case covers a patch over several records and a raised bodyCap",
              NOTE in many and "create tools/sub/PRECEDENT.md" in many and "also touched" in many
              and len(many) <= worst < 10000)
        listed = re.search(r"remaining decisions: (.*) — full text", out)
        check("the remaining-decision list holds whole slugs only", listed and all(
            s == "…" or re.fullmatch(r"§d\d+-x{30}", s) for s in listed.group(1).split()))
    return ok


if __name__ == "__main__":
    if sys.argv[1:2] == ["--self-test"]:
        if "--print-sha" in sys.argv:
            print(hashlib.sha256(NOTE.encode()).hexdigest())
        sys.exit(0 if self_test() else 1)
    if sys.argv[1:2] == ["--max-output"]:
        size = max_output(os.path.abspath(sys.argv[2]), own_agent_dir())
        sys.exit(2 if size is None else 0 if size < 10000 else 1)
    try:
        hook()
    except Exception:  # fail open: a hook error must never block the agent
        pass
    sys.exit(0)
