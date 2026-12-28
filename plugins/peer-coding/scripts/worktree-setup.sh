#!/usr/bin/env bash
# Materialize uncommitted context into a worker's worktree.
#
# A git worktree contains only committed files. Local agent settings, personal
# instruction overrides and knowledge-tool output (e.g. a code graph) are usually
# ignored, so workers would silently run without them. This copies or links the
# paths listed in the manifest from the main tree into the worktree.
#
# Manifest (.claude-x-codex/context-manifest), one entry per line:
#   copy <path>    # default; the worker gets its own copy
#   link <path>    # symlink to the main tree; for large read-only artifacts
#   <path>         # same as copy
#   # comment
#
# What the worktree already has is kept. A `copy` entry adds only what the main tree's last
# commit doesn't have: a committed file the worktree lacks was removed on its branch.
# Nothing is written through a symlink inside the worktree: it may lead to the main tree or
# to another worker's files.
#
# Usage: worktree-setup.sh <worktree-path> [manifest]
# Works from the main tree or from inside the worktree itself.
set -euo pipefail

WT="${1:?usage: worktree-setup.sh <worktree-path> [manifest]}"
# The main tree, even when run from inside a linked worktree (where --show-toplevel
# would return the worktree): the common git dir always belongs to the main tree.
ROOT="$(cd "$(git rev-parse --git-common-dir)/.." && pwd)"
MAN="${2:-$ROOT/.claude-x-codex/context-manifest}"

[ -d "$WT" ] || { echo "worktree not found: $WT" >&2; exit 2; }
[ -f "$MAN" ] || { echo "no manifest at $MAN — nothing to materialize"; exit 0; }

# True when a directory above the path is a symlink in the worktree.
behind_link() {
  local dir
  dir="$(dirname "$1")"
  while [ "$dir" != . ] && [ "$dir" != / ]; do
    [ -L "$WT/$dir" ] && return 0
    dir="$(dirname "$dir")"
  done
  return 1
}

# Copy the files under a directory that the worktree lacks: untracked, ignored, or added but not committed yet.
fill() {
  local file added=0
  while IFS= read -r -d '' file; do
    file="${file%/}"   # an embedded repository is listed as a directory
    if [ -e "$WT/$file" ] || [ -L "$WT/$file" ]; then continue; fi
    if behind_link "$file"; then echo "skip (behind a symlink in the worktree): $file"; continue; fi
    mkdir -p "$(dirname "$WT/$file")"
    cp -R "$ROOT/$file" "$WT/$file"
    added=$((added + 1))
  done < <(git -C "$ROOT" ls-files -z --others -- ":(literal)$1"
           git -C "$ROOT" diff --cached --name-only -z --no-renames --diff-filter=A -- ":(literal)$1")
  echo "copy: $1 ($added missing file(s) added)"
}

while IFS= read -r line || [ -n "$line" ]; do
  line="${line%$'\r'}"
  case "$line" in ''|\#*) continue ;; esac
  case "$line" in
    "copy "*) mode="copy"; path="${line#copy }" ;;
    "link "*) mode="link"; path="${line#link }" ;;
    *)        mode="copy"; path="$line" ;;
  esac
  path="${path%/}"
  src="$ROOT/$path"; dst="$WT/$path"
  if [ ! -e "$src" ]; then echo "skip (not in main tree): $path"; continue; fi
  if behind_link "$path"; then echo "skip (behind a symlink in the worktree): $path"; continue; fi
  if [ "$mode" = copy ] && [ -d "$src" ] && [ ! -L "$src" ] && [ ! -L "$dst" ] && { [ -d "$dst" ] || [ ! -e "$dst" ]; }; then
    fill "$path"; continue
  fi
  if [ -e "$dst" ] || [ -L "$dst" ]; then echo "skip (already in worktree): $path"; continue; fi
  if [ "$mode" = copy ] && git -C "$ROOT" cat-file -e "HEAD:$path" 2>/dev/null; then
    echo "skip (removed on the worktree's branch): $path"; continue
  fi
  mkdir -p "$(dirname "$dst")"
  if [ "$mode" = link ]; then ln -s "$src" "$dst"; else cp -R "$src" "$dst"; fi
  echo "$mode: $path"
done < "$MAN"
