#!/usr/bin/env bash

set -Eeuo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

allowlist=(CLAUDE.md settings.json statusline-command.sh skills agents commands hooks)

mkdir -p "$work/bin" "$work/cwd"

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
    HOME="$FAKE_SBX_HOME" exec "$@"
    ;;
  cp)
    [[ "$#" -eq 2 && "$2" == "$FAKE_SBX_NAME":/* ]] || { echo "fake sbx: unsupported cp $*" >&2; exit 1; }
    printf '%s\n' "${2#*:}" >>"$FAKE_SBX_COPIES"
    cp -R "$1" "${2#*:}"
    ;;
  *)
    echo "fake sbx: unsupported verb $verb" >&2
    exit 1
    ;;
esac
FAKE

for tool in claude codex; do
  printf '#!/bin/sh\necho "%s 0.0.0 (fake)"\n' "$tool" >"$work/bin/$tool"
done
chmod +x "$work/bin/"*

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
  : >"$case_dir/sbx.log"
  : >"$case_dir/violations"
  : >"$case_dir/copies"
  (
    cd "$work/cwd"
    PATH="$work/bin:$PATH" \
      HOME="$case_dir/host" \
      FAKE_SBX_NAME=test-sandbox \
      FAKE_SBX_HOME="$case_dir/sandbox" \
      FAKE_SBX_LOG="$case_dir/sbx.log" \
      FAKE_SBX_VIOLATIONS="$case_dir/violations" \
      FAKE_SBX_COPIES="$case_dir/copies" \
      "$repo/bin/sbx-sync" test-sandbox "$agent"
  ) >"$case_dir/run.log" 2>&1 || {
    cat "$case_dir/run.log" >&2
    fail "sbx-sync $agent exited non-zero"
  }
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

c="$work/claude"
dotfiles="$c/dotfiles"
mkdir -p "$dotfiles/config/claude" "$dotfiles/config/skills/demo"
printf 'repo CLAUDE.md\n' >"$dotfiles/config/claude/CLAUDE.md"
printf '{"repo": "settings"}\n' >"$dotfiles/config/claude/settings.json"
printf -- '---\nname: demo\n---\n' >"$dotfiles/config/skills/demo/SKILL.md"

h="$c/host/.claude"
mkdir -p "$h/skills" "$h/agents" "$h/commands" "$h/hooks" \
  "$h/projects/-srv-project" "$h/shell-snapshots" "$h/session-env/abc" \
  "$h/ssh" "$h/backups" "$h/todos"
ln -s "$dotfiles/config/claude/CLAUDE.md" "$h/CLAUDE.md"
ln -s "$dotfiles/config/claude/settings.json" "$h/settings.json"
printf '#!/bin/sh\necho status\n' >"$h/statusline-command.sh"
ln -s "$dotfiles/config/skills/demo" "$h/skills/demo"
printf 'agent\n' >"$h/agents/reviewer.md"
printf 'command\n' >"$h/commands/ship.md"
printf 'hook\n' >"$h/hooks/pre.sh"
printf 'HOST-ONLY transcript\n' >"$h/projects/-srv-project/session.jsonl"
printf 'HOST-ONLY history\n' >"$h/history.jsonl"
printf 'HOST-ONLY snapshot\n' >"$h/shell-snapshots/snapshot-zsh.sh"
printf 'HOST-ONLY session env\n' >"$h/session-env/abc/env"
printf 'HOST-ONLY ssh\n' >"$h/ssh/config"
printf 'HOST-ONLY backup\n' >"$h/backups/claude.json.backup"
printf 'HOST-ONLY todo\n' >"$h/todos/todo.json"
printf 'HOST-ONLY login state\n' >"$h/.credentials.json"

s="$c/sandbox/.claude"
mkdir -p "$s/projects/-home-agent-workspace" "$s/skills/sandbox-only" "$s/statsig"
printf 'SANDBOX login state\n' >"$s/.credentials.json"
printf 'SANDBOX transcript\n' >"$s/projects/-home-agent-workspace/session.jsonl"
printf 'SANDBOX history\n' >"$s/history.jsonl"
printf 'SANDBOX statsig\n' >"$s/statsig/cache"
printf 'SANDBOX old settings\n' >"$s/settings.json"
printf 'SANDBOX old skill\n' >"$s/skills/sandbox-only/SKILL.md"

before_top="$(top_level "$s")"
before_state="$(snapshot "$s" "${allowlist[@]}")"

run_sync "$c" claude

after_top="$(top_level "$s")"
new_top="$(LC_ALL=C comm -13 <(printf '%s\n' "$before_top") <(printf '%s\n' "$after_top"))"
for name in $new_top; do
  case " ${allowlist[*]} " in
    *" $name "*) ;;
    *) fail "claude sync created non-allowlisted entry ~/.claude/$name in the sandbox" ;;
  esac
done
for name in shell-snapshots session-env ssh backups todos; do
  [[ ! -e "$s/$name" ]] || fail "claude sync copied ~/.claude/$name into the sandbox"
done
if grep -rl 'HOST-ONLY' "$s" >"$c/leaked" 2>/dev/null; then
  fail "host-only content reached the sandbox: $(tr '\n' ' ' <"$c/leaked")"
fi

for name in "${allowlist[@]}"; do
  [[ -e "$s/$name" ]] || fail "allowlisted ~/.claude/$name missing in the sandbox"
done
while IFS= read -r path; do
  fail "symlink arrived as a link instead of content: ${path#"$s"/} -> $(readlink "$path")"
done < <(find "$s" -type l)
[[ "$(cat "$s/CLAUDE.md")" == "repo CLAUDE.md" ]] || fail "CLAUDE.md content differs"
[[ "$(cat "$s/settings.json")" == '{"repo": "settings"}' ]] || fail "settings.json content differs"
[[ -f "$s/skills/demo/SKILL.md" ]] || fail "linked skill demo did not arrive as a directory"
[[ ! -e "$s/skills/sandbox-only" ]] || fail "skills was merged instead of replaced"
[[ -f "$s/agents/reviewer.md" && -f "$s/commands/ship.md" && -f "$s/hooks/pre.sh" ]] ||
  fail "agents, commands or hooks did not arrive"

after_state="$(snapshot "$s" "${allowlist[@]}")"
diff -u <(printf '%s\n' "$before_state") <(printf '%s\n' "$after_state") >"$c/state.diff" || {
  cat "$c/state.diff" >&2
  fail "sandbox state outside the allowlist changed"
}

assert_no_side_effects "$c"

e="$work/claude-empty"
mkdir -p "$e/host/.claude/projects" "$e/sandbox/.claude"
printf 'HOST-ONLY transcript\n' >"$e/host/.claude/projects/session.jsonl"
printf 'SANDBOX login state\n' >"$e/sandbox/.claude/.credentials.json"
before_state="$(snapshot "$e/sandbox")"
run_sync "$e" claude
[[ "$(snapshot "$e/sandbox")" == "$before_state" ]] || fail "sync without allowlisted entries changed the sandbox"
assert_no_side_effects "$e"

x="$work/codex"
mkdir -p "$x/dotfiles/skills/demo" "$x/host/.codex/sessions/2026" "$x/sandbox/.codex"
printf -- '---\nname: demo\n---\n' >"$x/dotfiles/skills/demo/SKILL.md"
ln -s "$x/dotfiles/skills" "$x/host/.codex/skills"
printf 'model = "test"\n' >"$x/host/.codex/config.toml"
printf 'HOST-ONLY session\n' >"$x/host/.codex/sessions/2026/rollout.jsonl"
printf 'HOST-ONLY auth\n' >"$x/host/.codex/auth.json"
printf 'SANDBOX auth\n' >"$x/sandbox/.codex/auth.json"

run_sync "$x" codex

[[ "$(cat "$x/sandbox/.codex/config.toml")" == 'model = "test"' ]] || fail "codex config.toml did not arrive"
[[ -f "$x/sandbox/.codex/skills/demo/SKILL.md" && ! -L "$x/sandbox/.codex/skills" ]] ||
  fail "codex skills link did not arrive as content"
[[ ! -e "$x/sandbox/.codex/sessions" ]] || fail "codex sessions reached the sandbox"
[[ "$(cat "$x/sandbox/.codex/auth.json")" == "SANDBOX auth" ]] || fail "sandbox codex auth.json changed"
assert_no_side_effects "$x"

echo "PASS: sbx-sync copies only the allowlist, dereferences links and keeps sandbox state"
