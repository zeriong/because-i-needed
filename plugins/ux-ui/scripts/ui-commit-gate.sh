#!/usr/bin/env bash
# ui-commit-gate.sh — hard gate: block `git commit` of UI changes that the
# ux-ui-art-director has not APPROVED against the exact staged diff.
#
# Modes:
#   (no args)                     PreToolUse hook mode. Reads the tool call JSON on
#                                 stdin; blocks (exit 2) a UI git-commit lacking a
#                                 matching APPROVED artifact. Allows everything else.
#   hash                          Print the current staged-UI hash (or empty). Run it before
#                                 measuring; fails when a staged UI file has unstaged edits,
#                                 because the render would show something else.
#   approve <feature> <measDir> <hash>
#                                 Write the APPROVED artifact, only while the staged UI still
#                                 has the hash printed before measuring. Call ONLY after the
#                                 director returns APPROVED.
#
# The approval is bound to a sha256 over the staged UI files' modes, blob ids and paths, so
# any further edit to the UI invalidates it and the gate blocks again. No time-based
# staleness needed.
#
# The hook hashes what the commit would take: the index, plus the UI files that the same call stages first
# (`git add … && git commit`) or the commit takes itself (`git commit -a`, `git commit <path>`).
#
# UI that is not the product's (fixtures, experiment specimens) is exempt when the committed .gitattributes says so:
#   fixtures/** ux-ui-exempt
set -euo pipefail

APPROVAL_DIR=".ux-ui/approvals"

# UI file extensions/paths that trigger the gate. Deliberately conservative (no bare
# .ts/.js/.java, no bare .xml) so backend-only commits are never blocked. Covers web and
# mobile UI: iOS (.swift/.storyboard/.xib), Android (Kotlin + res/layout XML), Flutter
# (.dart). Override with UX_UI_GLOBS.
DEFAULT_GLOBS='*.tsx *.jsx *.vue *.svelte *.astro *.css *.scss *.sass *.less *.html *.swift *.kt *.dart *.storyboard *.xib res/layout*/**/*.xml'

hash_cmd() {
  if command -v shasum >/dev/null 2>&1; then shasum -a 256
  elif command -v sha256sum >/dev/null 2>&1; then sha256sum
  else return 1; fi
}

# Drop the paths marked `ux-ui-exempt` from a NUL-separated list. The attribute is read from HEAD, so an edit to
# .gitattributes exempts nothing before it is committed. git before 2.40 cannot do that: nothing is exempt there.
not_exempt() {
  git check-attr --source=HEAD ux-ui-exempt -- . >/dev/null 2>&1 || { cat; return 0; }
  local path attribute value
  git check-attr --source=HEAD -z --stdin ux-ui-exempt |
    while IFS= read -r -d '' path && IFS= read -r -d '' attribute && IFS= read -r -d '' value; do
      [ "$value" = set ] || printf '%s\0' "$path"
    done
}

# List staged UI files (added/copied/modified/renamed), excluding our own artifacts and exempt paths.
ui_files() (
  # Expand the configured list into words, never against files in the shell cwd.
  set -f
  local globs="${UX_UI_GLOBS:-$DEFAULT_GLOBS}"
  local pathspecs=() g
  for g in $globs; do pathspecs+=( ":(glob)**/$g" ); done
  git diff --cached --name-only -z --no-renames --diff-filter=ACMR -- \
    "${pathspecs[@]}" ':(exclude,glob).ux-ui/**' 2>/dev/null | not_exempt || true
)

# sha256 over those files' raw index entries. Empty if none staged. Full blob ids cover binary
# files too, and no diff setting of the user or the host changes them.
staged_ui_hash() {
  local file files=()
  while IFS= read -r -d '' file; do files+=("$file"); done < <(ui_files)
  [ ${#files[@]} -eq 0 ] && { printf ''; return 0; }
  git --literal-pathspecs diff --cached --raw -z --no-abbrev --no-renames -- "${files[@]}" 2>/dev/null \
    | hash_cmd | awk '{print $1}'
}

# Staged UI files whose working copy differs from the index: the render shows the working copy.
unstaged_ui() {
  local file files=()
  while IFS= read -r -d '' file; do files+=("$file"); done < <(ui_files)
  [ ${#files[@]} -eq 0 ] && return 0
  git --literal-pathspecs diff --name-only -- "${files[@]}" 2>/dev/null
}

# The render shows the working copy, so an approval of the index is worth something only while the two are the same.
refuse_unstaged() {
  local dirty
  dirty="$(unstaged_ui)"
  [ -z "$dirty" ] && return 0
  printf 'ux-ui-gate: staged UI files have unstaged edits; stage them, then measure:\n%s\n' "$dirty" >&2
  exit 1
}

# Extract a JSON string field from stdin content using whatever parser exists.
json_field() { # $1 = full json, $2 = jq-style path, $3 = python/node dotted path
  local json="$1" jqpath="$2" pypath="$3"
  if command -v jq >/dev/null 2>&1; then
    printf '%s' "$json" | jq -r "$jqpath // empty" 2>/dev/null || true
  elif command -v python3 >/dev/null 2>&1; then
    printf '%s' "$json" | python3 -c "import sys,json
try:
  d=json.load(sys.stdin)
  for k in '$pypath'.split('.'):
    d=d.get(k,{}) if isinstance(d,dict) else {}
  print(d if isinstance(d,str) else '')
except Exception:
  print('')" 2>/dev/null || true
  elif command -v node >/dev/null 2>&1; then
    printf '%s' "$json" | node -e "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{try{let o=JSON.parse(s);for(const k of '$pypath'.split('.'))o=(o&&o[k])||'';console.log(typeof o==='string'?o:'')}catch(e){console.log('')}})" 2>/dev/null || true
  else
    printf ''
  fi
}

mode="${1:-hook}"

case "$mode" in
  hash)
    cd "$(git rev-parse --show-toplevel)"
    refuse_unstaged
    staged_ui_hash
    ;;

  approve)
    cd "$(git rev-parse --show-toplevel)"
    feature="${2:-unknown}"
    measdir="${3:-}"
    h="$(staged_ui_hash)"
    if [ -z "$h" ]; then
      echo "ux-ui-gate: no staged UI files to approve." >&2
      exit 1
    fi
    if [ "${4:-}" != "$h" ]; then
      echo "ux-ui-gate: not approved. Pass the hash that 'hash' printed before measuring; the staged UI is now $h." >&2
      echo "If they differ, the UI changed after it was measured, here or in another session: measure and review again." >&2
      exit 1
    fi
    refuse_unstaged
    mkdir -p "$APPROVAL_DIR"
    python3 -c 'import json, sys, time
print(json.dumps({"verdict": "APPROVED", "feature": sys.argv[1],
                  "diffHash": sys.argv[2], "measureDir": sys.argv[3],
                  "approvedAtEpoch": int(time.time())}, ensure_ascii=False))' \
      "$feature" "$h" "$measdir" > "$APPROVAL_DIR/$h.json"
    echo "ux-ui-gate: wrote $APPROVAL_DIR/$h.json"
    ;;

  hook)
    # Read the PreToolUse payload. Fail OPEN on any parse trouble — this gate must
    # never wedge the user's shell; when unsure whether it's even a commit, allow.
    input="$(cat 2>/dev/null || true)"
    [ -z "$input" ] && exit 0

    # cd into the project so git sees the right repo.
    proj="$(json_field "$input" '.cwd' 'cwd')"
    [ -z "$proj" ] && proj="${CLAUDE_PROJECT_DIR:-}"
    [ -n "$proj" ] && [ -d "$proj" ] && cd "$proj"

    cmd="$(json_field "$input" '.tool_input.command' 'tool_input.command')"
    [ -z "$cmd" ] && exit 0

    # Fast path, on the command with its continued lines joined; commit-roots.py then decides whether it is a commit.
    case "${cmd//\\$'\n'/}" in *git*commit*) ;; *) exit 0 ;; esac

    command -v python3 >/dev/null 2>&1 || {
      echo 'ux-ui gate: python3 is required to resolve commit targets; gate inactive.' >&2
      exit 0
    }
    resolver="$(cd "$(dirname "$0")" && pwd)/commit-roots.py"
    folder="$(mktemp -d)" || exit 0
    trap 'rm -rf "${folder:?}"' EXIT
    blocked=0
    while IFS= read -r -d '' root && IFS= read -r -d '' index; do
      cd "$root" || continue
      h="$([ -z "$index" ] || export GIT_INDEX_FILE="$index"; staged_ui_hash)"
      [ -z "$h" ] && continue
      if [ ! -f "$APPROVAL_DIR/$h.json" ] \
         || ! grep -q '"verdict"[[:space:]]*:[[:space:]]*"APPROVED"' "$APPROVAL_DIR/$h.json"; then
        blocked=1
        break
      fi
    done < <(printf '%s' "$cmd" | UX_UI_GLOBS="${UX_UI_GLOBS:-$DEFAULT_GLOBS}" python3 "$resolver" "$PWD" "$folder")
    [ "$blocked" = 0 ] && exit 0

    # Blocked. stderr is fed back to the agent as the reason.
    cat >&2 <<'MSG'
⛔ ux-ui gate: this commit changes UI, but no ux-ui-art-director APPROVAL
matches the exact UI it would commit. UI files that this call stages itself (git add … &&
git commit, git commit -a, git commit <path>) count too.

Run the UI build/review loop before committing:
  → invoke ux-ui:build (web) or ux-ui:build-mobile (mobile).
Use /plugin:skill in Claude Code or $plugin:skill in Codex.
The skill will measure the real render, have the art director critique
the measured snapshots, apply fixes until APPROVED, then record the approval.
The approval is bound to the diff hash, so re-edit → re-review is required.

If you did not mean to commit UI, leave those files out of the index and of this call.
(UI that is not the product's, such as test fixtures, can be marked `ux-ui-exempt` in a
committed .gitattributes; that is the user's decision. UX_UI_GLOBS sets what counts as UI.)
MSG
    exit 2
    ;;

  *)
    echo "ux-ui-gate: unknown mode '$mode' (use: hash | approve <feature> <measDir> <hash> | <hook stdin>)" >&2
    exit 1
    ;;
esac
