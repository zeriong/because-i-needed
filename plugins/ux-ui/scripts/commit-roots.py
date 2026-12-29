#!/usr/bin/env python3
"""Resolve literal git commit targets without executing the submitted shell command.

argv: <cwd> <empty folder>; stdin: the shell command; UX_UI_GLOBS: the UI globs. For every commit it prints the repository
root and an index file, NUL-terminated. The index file is empty when the commit takes the index as it is now; otherwise it
is a copy, written to the folder, that also holds the UI files the same call stages first (`git add … && git commit`) or
the commit takes itself (`git commit -a`, `git commit <path>`)."""
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys


COMMENT = re.compile(r"""('[^']*'|"(?:\\.|[^"\\])*"|\\.)|(^|[\s;&|()])#[^\n]*""", re.S)


# Options that take the next word as their value.
VALUES = {"add": ("", {"--chmod", "--pathspec-from-file"}),
          "commit": ("mFCct", {"--message", "--file", "--reuse-message", "--reedit-message", "--template", "--author",
                               "--date", "--fixup", "--squash", "--cleanup", "--trailer", "--pathspec-from-file"})}
# Options that stage without naming a path. Which files a list or a prompt picks is unknown here: take them all.
WHOLE_TREE = {"add": {"-A", "--all", "-u", "--update", "-p", "--patch", "-i", "--interactive", "-e", "--edit",
                      "--pathspec-from-file"},
              "commit": {"-a", "--all", "-p", "--patch", "--interactive", "--pathspec-from-file"}}


def options_and_paths(verb, words):
    letters, names = VALUES[verb]
    options, paths, words = set(), [], iter(words)
    for word in words:
        if word == "--":
            paths.extend(words)
        elif word.startswith("--"):
            name, attached, _ = word.partition("=")
            options.add(name)
            if name in names and not attached:
                next(words, None)
        elif word.startswith("-"):
            for at, letter in enumerate(word[1:], 2):
                if letter in letters:  # `-am x`; the rest of `-ma` is the message
                    if at == len(word):
                        next(words, None)
                    break
                if verb == "commit" and letter in "Su":  # `-S<key>`, `-u<mode>`
                    break
                options.add("-" + letter)
        elif re.match(r"\d*[<>]", word):  # `2>/dev/null`, or `>` and its target
            if word.endswith((">", "<")):
                next(words, None)
        else:
            paths.append(re.split("[<>]", word)[0])
    return options, paths


def names(git, cwd, *args):
    out = subprocess.run([*git, "ls-files", "-z", "--full-name", *args], cwd=cwd, capture_output=True).stdout
    return {os.fsdecode(name) for name in out.split(b"\0") if name}


def ui_files_staged_by(verb, words, git, cwd):
    """The UI files, relative to the root, that this `git add` or `git commit` puts into the index itself."""
    options, paths = options_and_paths(verb, words)
    if not paths and not options & WHOLE_TREE[verb] or verb == "add" and options & {"-n", "--dry-run"}:
        return set()
    if verb == "commit" and options & WHOLE_TREE[verb]:
        paths = []
    kinds = ["-m"]
    if verb == "add" and not options & {"-u", "--update"}:
        kinds.append("-o")
    if not options & {"-f", "--force"}:
        kinds.append("--exclude-standard")
    ui = [":(top,glob)**/" + glob for glob in os.environ.get("UX_UI_GLOBS", "").split()]
    if not ui:
        return set()
    return names(git, cwd, *kinds, "--", *(paths or [":/"])) & names(git, cwd, *kinds, "--", *ui)


def index_with(files, root, target):
    """Copy the index and bring the files' entries up to date in the copy; nothing is written to the repository."""
    source = subprocess.run(["git", "rev-parse", "--git-path", "index"], cwd=root, capture_output=True, check=True).stdout
    source = Path(root, os.fsdecode(source.rstrip(b"\n")))
    if source.exists():  # not before the first `git add` of a repository
        shutil.copy2(source, target)  # with its time: git compares contents only when a file is not older than the index
    subprocess.run(["git", "update-index", "--add", "--remove", "--info-only", "-z", "--stdin"], cwd=root, capture_output=True,
                   env={**os.environ, "GIT_INDEX_FILE": str(target)}, input=b"".join(os.fsencode(f) + b"\0" for f in files))


def commits(command, cwd, folder):
    # shlex drops a comment together with its newline, which would join the next command to this one.
    # A backslash before a line break joins the two lines.
    command = COMMENT.sub(lambda m: "" if m.group(1) == "\\\n" else m.group(1) or m.group(2), command)
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    segments, segment = [], []
    for word in lexer:
        if word and all(c in ";&|()\n" for c in word):
            segments.append(segment)
            segment = []
        else:
            segment.append(word)
    segments.append(segment)
    staged = {}  # root -> UI files that an earlier `git add` of this call stages
    for number, words in enumerate(segments):
        if not words:
            continue
        if words[0] in ("command", "exec", "env"):
            words = words[1:]
        # Inspect syntax only. Never import PATH or other command-supplied environment
        # values into the resolver process used for read-only Git discovery.
        while words and "=" in words[0] and not words[0].startswith("-"):
            words.pop(0)
        if not words:
            continue
        # Expansions and shell aliases are outside static inspection. Never eval them.
        if words[0] == "cd" and len(words) == 2:
            if not any(c in words[1] for c in "$`~"):
                target = Path(cwd, words[1]).resolve()
                if target.is_dir():
                    cwd = str(target)
            continue
        if Path(words[0]).name != "git":
            continue
        prefix, index = ["git"], 1
        while index < len(words):
            arg = words[index]
            if arg in ("-C", "--git-dir", "--work-tree", "-c"):
                if index + 1 >= len(words):
                    break
                value = words[index + 1]
                if any(c in value for c in "$`~"):
                    break
                # Configuration overrides are unnecessary for worktree discovery.
                if arg != "-c":
                    prefix.extend((arg, value))
                index += 2
                continue
            if arg.startswith(("--git-dir=", "--work-tree=", "-C")):
                if any(c in arg for c in "$`~"):
                    break
                prefix.append(arg)
            elif arg in ("--no-pager", "--paginate", "--literal-pathspecs", "--no-optional-locks"):
                pass
            else:
                verb = {"add": "add", "stage": "add", "commit": "commit"}.get(re.split("[<>]", arg)[0])  # `commit>log`
                if not verb:
                    break
                result = subprocess.run(prefix + ["rev-parse", "--show-toplevel"],
                                        cwd=cwd, capture_output=True)
                if result.returncode != 0:
                    break
                root = os.fsdecode(result.stdout[:-1] if result.stdout.endswith(b"\n") else result.stdout)
                files = staged.setdefault(root, set())
                files |= ui_files_staged_by(verb, words[index + 1:], prefix, cwd)
                if verb == "commit":
                    target = Path(folder, str(number)) if files else ""
                    if files:
                        index_with(files, root, target)
                    yield root, str(target)
                break
            index += 1


if __name__ == "__main__":
    try:
        for root, index in dict.fromkeys(commits(sys.stdin.read(), sys.argv[1], sys.argv[2])):
            sys.stdout.buffer.write(os.fsencode(root) + b"\0" + os.fsencode(index) + b"\0")
    except (OSError, ValueError, subprocess.SubprocessError):
        # Keep the hook's existing fail-open policy for unresolvable input.
        pass
