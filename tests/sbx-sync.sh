#!/usr/bin/env bash

set -Eeuo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
work="$(cd "$work" && pwd -P)"

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

allowlist=(CLAUDE.md settings.json statusline-command.sh skills agents commands hooks)

dotfiles="$work/dotfiles"
mkdir -p "$dotfiles/bin" "$dotfiles/config/claude/agents" "$dotfiles/config/skills/demo" \
  "$dotfiles/config/codex/skills/demo"
cp "$repo/bin/sbx-sync" "$dotfiles/bin/sbx-sync"
printf 'REPO-ROOT not config\n' >"$dotfiles/install.sh"
printf 'repo CLAUDE.md\n' >"$dotfiles/config/claude/CLAUDE.md"
printf '{"repo": "settings"}\n' >"$dotfiles/config/claude/settings.json"
printf 'repo agent\n' >"$dotfiles/config/claude/agents/reviewer.md"
printf -- '---\nname: demo\n---\n' >"$dotfiles/config/skills/demo/SKILL.md"
printf -- '---\nname: demo\n---\n' >"$dotfiles/config/codex/skills/demo/SKILL.md"

mkdir -p "$work/bin" "$work/sandbox-bin" "$work/cwd" "$work/outside/dir"
printf 'OUTSIDE file\n' >"$work/outside/secret.txt"
printf 'OUTSIDE dir file\n' >"$work/outside/dir/data.txt"
printf '{"OUTSIDE": true}\n' >"$work/outside/settings.json"

cat >"$work/bin/sbx" <<'FAKE'
#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' "$*" >>"$FAKE_SBX_LOG"
verb="$1"
shift
case "$verb" in
  exec)
    while [[ "$1" == -* ]]; do shift; done
    [[ "$1" == "$FAKE_SBX_NAME" ]] || { echo "fake sbx: no sandbox $1" >&2; exit 125; }
    shift
    [[ "${1:-}" == -- ]] && shift
    if [[ "$*" == *"find / "* ]]; then
      echo "exec scanned the sandbox file system with find /" >>"$FAKE_SBX_VIOLATIONS"
      printf '%s\n' "$PWD"
      exit 0
    fi
    if [[ "${1:-}" == sh && "${2:-}" == -lc ]]; then
      set -- sh -c "${@:3}"
    fi
    PATH="$FAKE_SBX_BIN:$PATH" HOME="$FAKE_SBX_HOME" exec "$@"
    ;;
  cp)
    [[ "$#" -eq 2 && "$2" == "$FAKE_SBX_NAME":/* ]] || { echo "fake sbx: unsupported cp $*" >&2; exit 1; }
    printf '%s\n' "${2#*:}" >>"$FAKE_SBX_COPIES"
    if [[ -n "${FAKE_CP_FAIL:-}" ]]; then
      head -c 100 "$1" >"${2#*:}"
      echo "fake sbx: cp failed" >&2
      exit 1
    fi
    cp -R "$1" "${2#*:}"
    ;;
  *)
    echo "fake sbx: unsupported verb $verb" >&2
    exit 1
    ;;
esac
FAKE

cat >"$work/sandbox-bin/mv" <<'FAKE'
#!/bin/sh
case "$1" in
  */stage/*)
    if [ -n "${FAKE_MV_FAIL:-}" ]; then
      n=$(($(cat "$FAKE_MV_COUNT" 2>/dev/null || echo 0) + 1))
      echo "$n" >"$FAKE_MV_COUNT"
      if [ "$n" -eq "${FAKE_MV_FAIL#*:}" ]; then
        case "${FAKE_MV_FAIL%%:*}" in
          exit) echo "fake mv: failed" >&2; exit 74 ;;
          int) kill -INT "$PPID"; exit 130 ;;
          kill) kill -KILL "$PPID"; exit 137 ;;
        esac
      fi
    fi
    ;;
esac
PATH=${PATH#*:}
exec mv "$@"
FAKE

for tool in claude codex; do
  printf '#!/bin/sh\necho "%s 0.0.0 (fake)"\n' "$tool" >"$work/bin/$tool"
done
chmod +x "$work/bin/"* "$work/sandbox-bin/"*

snapshot() {
  local dir="$1"
  shift
  local prune=()
  local name
  for name in "$@"; do
    prune+=(-path "./$name" -prune -o)
  done
  (
    cd "$dir"
    find . -mindepth 1 ${prune[@]+"${prune[@]}"} -print | LC_ALL=C sort | while IFS= read -r path; do
      if [[ -L "$path" ]]; then
        printf '%s link %s\n' "$path" "$(readlink "$path")"
      elif [[ -d "$path" ]]; then
        printf '%s dir\n' "$path"
      else
        printf '%s file %s\n' "$path" "$(cksum <"$path")"
      fi
    done
  )
}

top_level() {
  (cd "$1" && find . -mindepth 1 -maxdepth 1 | sed 's#^\./##' | LC_ALL=C sort)
}

run_sync() {
  local case_dir="$1"
  local agent="$2"
  local expect="$3"
  shift 3
  local status=0
  : >"$case_dir/sbx.log"
  : >"$case_dir/violations"
  : >"$case_dir/copies"
  rm -f "$case_dir/mv-count"
  (
    cd "$work/cwd"
    env PATH="$work/bin:$PATH" \
      HOME="$case_dir/host" \
      FAKE_SBX_NAME=test-sandbox \
      FAKE_SBX_HOME="$case_dir/sandbox" \
      FAKE_SBX_BIN="$work/sandbox-bin" \
      FAKE_SBX_LOG="$case_dir/sbx.log" \
      FAKE_SBX_VIOLATIONS="$case_dir/violations" \
      FAKE_SBX_COPIES="$case_dir/copies" \
      FAKE_MV_COUNT="$case_dir/mv-count" \
      "$@" "$dotfiles/bin/sbx-sync" test-sandbox "$agent"
  ) >"$case_dir/run.log" 2>&1 || status=$?
  if [[ "$expect" == ok && "$status" -ne 0 ]]; then
    cat "$case_dir/run.log" >&2
    fail "sbx-sync $agent ($case_dir) exited $status"
  fi
  if [[ "$expect" == fail && "$status" -eq 0 ]]; then
    cat "$case_dir/run.log" >&2
    fail "sbx-sync $agent ($case_dir) succeeded but had to fail"
  fi
}

assert_no_side_effects() {
  local case_dir="$1"
  local leftovers
  local copied
  [[ ! -s "$case_dir/violations" ]] || fail "$(cat "$case_dir/violations")"
  leftovers="$(top_level "$work/cwd")"
  [[ -z "$leftovers" ]] || fail "files left in the host working directory: $leftovers"
  while IFS= read -r copied; do
    [[ ! -e "$copied" ]] || fail "archive left in the sandbox: $copied"
  done <"$case_dir/copies"
}

assert_unchanged() {
  local case_dir="$1"
  local label="$2"
  diff -u "$case_dir/before-full" <(snapshot "$case_dir/sandbox") >"$case_dir/full.diff" || {
    cat "$case_dir/full.diff" >&2
    fail "$label changed the sandbox home"
  }
}

make_claude_case() {
  local c="$1"
  local h="$c/host/.claude"
  local s="$c/sandbox/.claude"
  mkdir -p "$h/skills/.trash/old-skill" "$h/commands" "$h/hooks" \
    "$h/projects/-srv-project" "$h/shell-snapshots" "$h/session-env/abc" \
    "$h/ssh" "$h/backups" "$h/todos"
  ln -s "$dotfiles/config/claude/CLAUDE.md" "$h/CLAUDE.md"
  ln -s "$dotfiles/config/claude/settings.json" "$h/settings.json"
  ln -s "$dotfiles/config/claude/agents" "$h/agents"
  printf '#!/bin/sh\necho status\n' >"$h/statusline-command.sh"
  ln -s "$dotfiles/config/skills/demo" "$h/skills/demo"
  printf 'HOST-ONLY trashed skill\n' >"$h/skills/.trash/old-skill/SKILL.md"
  printf 'command\n' >"$h/commands/ship.md"
  printf 'hook\n' >"$h/hooks/pre.sh"
  printf 'backslash hook\n' >"$h/hooks/back\\slash.sh"
  printf 'HOST-ONLY transcript\n' >"$h/projects/-srv-project/session.jsonl"
  printf 'HOST-ONLY history\n' >"$h/history.jsonl"
  printf 'HOST-ONLY snapshot\n' >"$h/shell-snapshots/snapshot-zsh.sh"
  printf 'HOST-ONLY session env\n' >"$h/session-env/abc/env"
  printf 'HOST-ONLY ssh\n' >"$h/ssh/config"
  printf 'HOST-ONLY backup\n' >"$h/backups/claude.json.backup"
  printf 'HOST-ONLY todo\n' >"$h/todos/todo.json"
  printf 'HOST-ONLY login state\n' >"$h/.credentials.json"

  mkdir -p "$s/projects/-home-agent-workspace" "$s/skills/sandbox-only" "$s/statsig"
  printf 'SANDBOX login state\n' >"$s/.credentials.json"
  printf 'SANDBOX transcript\n' >"$s/projects/-home-agent-workspace/session.jsonl"
  printf 'SANDBOX history\n' >"$s/history.jsonl"
  printf 'SANDBOX statsig\n' >"$s/statsig/cache"
  printf 'SANDBOX old settings\n' >"$s/settings.json"
  printf 'SANDBOX old skill\n' >"$s/skills/sandbox-only/SKILL.md"
  printf 'SANDBOX old command file\n' >"$s/commands"

  top_level "$s" >"$c/before-top"
  snapshot "$s" "${allowlist[@]}" >"$c/before-state"
  snapshot "$c/sandbox" >"$c/before-full"
}

assert_claude_synced() {
  local c="$1"
  local s="$c/sandbox/.claude"
  local name
  local path
  for name in $(LC_ALL=C comm -13 "$c/before-top" <(top_level "$s")); do
    case " ${allowlist[*]} " in
      *" $name "*) ;;
      *) fail "claude sync created non-allowlisted entry ~/.claude/$name in the sandbox" ;;
    esac
  done
  for name in shell-snapshots session-env ssh backups todos; do
    [[ ! -e "$s/$name" ]] || fail "claude sync copied ~/.claude/$name into the sandbox"
  done
  if grep -rl -e 'HOST-ONLY' -e 'OUTSIDE' -e 'REPO-ROOT' "$s" >"$c/leaked" 2>/dev/null; then
    fail "content from outside the allowlist reached the sandbox: $(tr '\n' ' ' <"$c/leaked")"
  fi
  [[ ! -e "$s/skills/.trash" ]] || fail "skills/.trash reached the sandbox"
  while IFS= read -r path; do
    fail "symlink arrived as a link instead of content: ${path#"$s"/} -> $(readlink "$path")"
  done < <(find "$s" -type l)
  [[ "$(cat "$s/CLAUDE.md")" == "repo CLAUDE.md" ]] || fail "CLAUDE.md content differs"
  [[ -f "$s/skills/demo/SKILL.md" ]] || fail "linked skill demo did not arrive as a directory"
  [[ "$(cat "$s/agents/reviewer.md")" == "repo agent" ]] || fail "linked agents directory did not arrive"
  [[ ! -e "$s/skills/sandbox-only" ]] || fail "skills was merged instead of replaced"
  [[ -f "$s/commands/ship.md" && -f "$s/hooks/pre.sh" && -f "$s/statusline-command.sh" ]] ||
    fail "commands, hooks or statusline-command.sh did not arrive"
  [[ "$(cat "$s/hooks/back\\slash.sh")" == "backslash hook" ]] || fail "file name with a backslash did not arrive"
  diff -u "$c/before-state" <(snapshot "$s" "${allowlist[@]}") >"$c/state.diff" || {
    cat "$c/state.diff" >&2
    fail "sandbox state outside the allowlist changed"
  }
  [[ ! -e "$c/sandbox/.claude.sbx-sync" ]] || fail "sandbox work directory left behind"
}

c="$work/claude"
make_claude_case "$c"
run_sync "$c" claude ok
assert_claude_synced "$c"
[[ "$(cat "$c/sandbox/.claude/settings.json")" == '{"repo": "settings"}' ]] || fail "settings.json content differs"
assert_no_side_effects "$c"

u="$work/claude-unapproved"
make_claude_case "$u"
uh="$u/host/.claude"
rm "$uh/settings.json"
ln -s "$work/outside/settings.json" "$uh/settings.json"
ln -s "$work/outside/dir" "$uh/skills/outside-dir"
mkdir -p "$uh/skills/local"
printf 'local skill\n' >"$uh/skills/local/SKILL.md"
ln -s "$work/outside/secret.txt" "$uh/skills/local/leak.txt"
ln -s "$uh/projects" "$uh/hooks/state"
ln -s "$dotfiles/install.sh" "$uh/commands/repo-root.sh"
ln -s "$uh/skills" "$uh/skills/loop"
ln -s "$work/nowhere" "$uh/skills/dangling"
run_sync "$u" claude ok
assert_claude_synced "$u"
[[ "$(cat "$u/sandbox/.claude/settings.json")" == "SANDBOX old settings" ]] ||
  fail "unapproved top-level settings.json link replaced the sandbox's own"
[[ -f "$u/sandbox/.claude/skills/local/SKILL.md" ]] || fail "approved content next to an unapproved link did not arrive"
for name in skills/outside-dir skills/local/leak.txt hooks/state commands/repo-root.sh skills/loop skills/dangling; do
  [[ ! -e "$u/sandbox/.claude/$name" ]] || fail "unapproved link $name reached the sandbox"
  grep -qF "$uh/$name" "$u/run.log" || fail "no warning for the skipped link $name"
done
assert_no_side_effects "$u"

for mode in exit int; do
  f="$work/claude-mv-$mode"
  make_claude_case "$f"
  run_sync "$f" claude fail FAKE_MV_FAIL="$mode:2"
  assert_unchanged "$f" "a placement failure ($mode)"
  assert_no_side_effects "$f"
done

k="$work/claude-killed"
make_claude_case "$k"
run_sync "$k" claude fail FAKE_MV_FAIL="kill:2"
run_sync "$k" claude fail FAKE_CP_FAIL=1
assert_unchanged "$k" "recovery of a killed placement"
assert_no_side_effects "$k"
run_sync "$k" claude ok
assert_claude_synced "$k"

e="$work/claude-empty"
mkdir -p "$e/host/.claude/projects" "$e/sandbox/.claude"
printf 'HOST-ONLY transcript\n' >"$e/host/.claude/projects/session.jsonl"
printf 'SANDBOX login state\n' >"$e/sandbox/.claude/.credentials.json"
snapshot "$e/sandbox" >"$e/before-full"
run_sync "$e" claude ok
assert_unchanged "$e" "a sync without allowlisted entries"
assert_no_side_effects "$e"

make_codex_case() {
  local x="$1"
  mkdir -p "$x/host/.codex/sessions/2026" "$x/sandbox/.codex/skills/old"
  ln -s "$dotfiles/config/codex/skills" "$x/host/.codex/skills"
  printf 'model = "test"\n' >"$x/host/.codex/config.toml"
  printf 'backslash\n' >"$x/host/.codex/back\\slash.toml"
  printf 'HOST-ONLY session\n' >"$x/host/.codex/sessions/2026/rollout.jsonl"
  printf 'HOST-ONLY auth\n' >"$x/host/.codex/auth.json"
  ln -s "$work/outside/secret.txt" "$x/host/.codex/outside.toml"
  printf 'SANDBOX auth\n' >"$x/sandbox/.codex/auth.json"
  printf 'model = "sandbox"\n' >"$x/sandbox/.codex/config.toml"
  printf 'SANDBOX old skill\n' >"$x/sandbox/.codex/skills/old/SKILL.md"
  snapshot "$x/sandbox" >"$x/before-full"
}

x="$work/codex"
make_codex_case "$x"
run_sync "$x" codex ok
xs="$x/sandbox/.codex"
[[ "$(cat "$xs/config.toml")" == 'model = "test"' ]] || fail "codex config.toml did not arrive"
[[ "$(cat "$xs/back\\slash.toml")" == "backslash" ]] || fail "codex file name with a backslash did not arrive"
[[ -f "$xs/skills/demo/SKILL.md" && ! -L "$xs/skills" ]] || fail "codex skills link did not arrive as content"
[[ ! -e "$xs/sessions" ]] || fail "codex sessions reached the sandbox"
[[ ! -e "$xs/outside.toml" ]] || fail "unapproved codex link reached the sandbox"
grep -qF "$x/host/.codex/outside.toml" "$x/run.log" || fail "no warning for the skipped codex link"
[[ "$(cat "$xs/auth.json")" == "SANDBOX auth" ]] || fail "sandbox codex auth.json changed"
[[ ! -e "$x/sandbox/.codex.sbx-sync" ]] || fail "codex sandbox work directory left behind"
assert_no_side_effects "$x"

xf="$work/codex-mv-exit"
make_codex_case "$xf"
run_sync "$xf" codex fail FAKE_MV_FAIL="exit:2"
assert_unchanged "$xf" "a codex placement failure"
assert_no_side_effects "$xf"

echo "PASS: sbx-sync copies only approved config, keeps sandbox state and rolls back failed placements"
