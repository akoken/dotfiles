#!/usr/bin/env bash

# Regression test for config/claude/settings.json: no hook command runs a
# package install or build, no hook command is registered twice for the same
# event and matcher, and no OTEL_* entry is set while
# CLAUDE_CODE_ENABLE_TELEMETRY is not "1".
#
# Runs the check against synthetic fixtures in a temporary directory first (a
# healthy file must pass, each broken variant must fail), then against the
# tracked file or the path given as $1. It never reads the live ~/.claude.

set -Eeuo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="${1:-$repo/config/claude/settings.json}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

command -v jq >/dev/null || fail "jq is required"

filter=$(cat <<'JQ'
def norm:
  gsub("[\"']"; "")
  | gsub("\\$\\{HOME\\}|\\$HOME|~|/(Users|home)/[^/\\s]+"; "$HOME")
  | gsub("\\s+"; " ")
  | ltrimstr(" ")
  | rtrimstr(" ");
def installs:
  test("(^|[^A-Za-z0-9_-])(npm|pnpm|yarn|bun)(\\s+[^;&|]*)?\\s+(ci|install|i|add|build|run\\s+build|run-script\\s+build)(\\s|$|[;&|])");
[
  (.hooks // {}) | to_entries[] | .key as $ev
  | .value[]? | (.matcher // "") as $m
  | .hooks[]? | .command? // empty | select(type == "string")
  | {ev: $ev, m: $m, c: .}
] as $cmds
| ($cmds[] | select(.c | installs)
    | "install/build hook in \(.ev) matcher \(.m | @json): \(.c)"),
  ($cmds | group_by([.ev, .m, (.c | norm)])[] | select(length > 1)
    | "duplicate hook in \(.[0].ev) matcher \(.[0].m | @json): \(map(.c) | join(" | "))"),
  ((.env // {}) as $env
    | select(($env.CLAUDE_CODE_ENABLE_TELEMETRY // "") != "1")
    | $env | keys[] | select(startswith("OTEL_"))
    | "OTEL entry while telemetry is off: \(.)")
JQ
)

check() {
  local problems shape status
  [ -f "$1" ] || { echo "missing file: $1"; return 1; }
  if [ "$(head -c 3 "$1" | od -An -tx1 | tr -d ' \n')" = "efbbbf" ]; then
    echo "UTF-8 BOM is not allowed: $1"
    return 1
  fi
  status=0
  shape=$(jq -es 'length == 1 and (.[0] | type == "object")' "$1" 2>&1) || status=$?
  case "$status" in
    0) ;;
    1) echo "not exactly one JSON object: $1"; return 1 ;;
    *) echo "jq failed on $1: $shape"; return 1 ;;
  esac
  problems=$(jq -r "$filter" "$1" 2>&1) || { echo "jq failed on $1: $problems"; return 1; }
  [ -z "$problems" ] || { printf '%s\n' "$problems"; return 1; }
}

base="$work/base.json"
cat >"$base" <<'JSON'
{
  "env": {
    "CLAUDE_CODE_ENABLE_TELEMETRY": "0",
    "DISABLE_TELEMETRY": "1"
  },
  "hooks": {
    "PreToolUse": [
      {"matcher": "Bash", "hooks": [{"type": "command", "command": "\"$HOME/bin/agent-env-guard\"", "timeout": 10}]}
    ],
    "SessionStart": [
      {"hooks": [{"type": "command", "command": "\"$HOME/bin/agent-env-guard\"", "timeout": 10}]},
      {"matcher": "^(startup|resume)$", "hooks": [{"type": "command", "command": "bash \"$HOME/.claude/hooks/herdr-agent-state.sh\" session", "timeout": 10}]},
      {"matcher": "", "hooks": [{"type": "command", "command": "gh-axi", "timeout": 10}]},
      {"matcher": "", "hooks": [{"type": "command", "command": "chrome-devtools-axi", "timeout": 10}]}
    ]
  }
}
JSON

expect_pass() {
  local out
  out=$(check "$2") || fail "$1: want pass, got: $out"
  echo "ok: $1"
}

expect_fail() {
  local out
  if out=$(check "$2"); then
    fail "$1: want failure, check passed"
  fi
  case "$out" in
    *"$3"*) echo "ok: $1" ;;
    *) fail "$1: want '$3' in: $out" ;;
  esac
}

variant() {
  jq "$2" "$base" >"$work/$1.json"
  echo "$work/$1.json"
}

session_hook='.hooks.SessionStart += [{"hooks": [{"type": "command", "command": $c, "timeout": 300}]}]'

expect_pass "healthy settings, same command under another event and matcher" "$base"
expect_pass "telemetry on keeps OTEL entries" "$(variant otel-on '.env.CLAUDE_CODE_ENABLE_TELEMETRY = "1" | .env.OTEL_LOGS_EXPORTER = "otlp"')"
expect_pass "same command under a different matcher" "$(variant other-matcher '.hooks.SessionStart += [{"matcher": "^clear$", "hooks": [{"type": "command", "command": "bash \"$HOME/.claude/hooks/herdr-agent-state.sh\" session"}]}]')"
expect_pass "npm that does not install" "$(jq --arg c 'npm --version' "$session_hook" "$base" >"$work/npm-version.json"; echo "$work/npm-version.json")"

jq --arg c 'if [ -f package.json ]; then [ -d node_modules ] || npm ci; fi' "$session_hook" "$base" >"$work/npm-ci.json"
expect_fail "npm ci in a hook" "$work/npm-ci.json" "install/build hook in SessionStart"
jq --arg c '[ -d cli/dist ] || npm run build --workspace cli' "$session_hook" "$base" >"$work/npm-build.json"
expect_fail "npm run build in a hook" "$work/npm-build.json" "install/build hook in SessionStart"
jq --arg c 'pnpm install --frozen-lockfile' "$session_hook" "$base" >"$work/pnpm-install.json"
expect_fail "pnpm install in a hook" "$work/pnpm-install.json" "install/build hook in SessionStart"
jq --arg c "bash '/Users/someone/.claude/hooks/herdr-agent-state.sh' session" '.hooks.SessionStart += [{"matcher": "^(startup|resume)$", "hooks": [{"type": "command", "command": $c}]}]' "$base" >"$work/dup-abs.json"
expect_fail "same hook again through an absolute home path" "$work/dup-abs.json" "duplicate hook in SessionStart"
expect_fail "same hook twice with no matcher and an empty matcher" "$(variant dup-empty '.hooks.SessionStart += [{"hooks": [{"type": "command", "command": "gh-axi"}]}]')" "duplicate hook in SessionStart"
expect_fail "OTEL entry while telemetry is 0" "$(variant otel-off '.env.OTEL_LOG_USER_PROMPTS = "1"')" "OTEL entry while telemetry is off: OTEL_LOG_USER_PROMPTS"
expect_fail "OTEL entry while telemetry is unset" "$(variant otel-unset 'del(.env.CLAUDE_CODE_ENABLE_TELEMETRY) | .env.OTEL_METRICS_EXPORTER = "otlp"')" "OTEL entry while telemetry is off: OTEL_METRICS_EXPORTER"
printf '{' >"$work/broken.json"
expect_fail "unparsable settings" "$work/broken.json" "jq failed"
expect_fail "missing settings" "$work/absent.json" "missing file"
: >"$work/empty.json"
expect_fail "empty settings file" "$work/empty.json" "not exactly one JSON object"
printf '  \n\t\n' >"$work/blank.json"
expect_fail "whitespace-only settings file" "$work/blank.json" "not exactly one JSON object"
echo null >"$work/null.json"
expect_fail "null instead of an object" "$work/null.json" "not exactly one JSON object"
echo '[]' >"$work/array.json"
expect_fail "array instead of an object" "$work/array.json" "not exactly one JSON object"
printf '{}\n{}\n' >"$work/two.json"
expect_fail "two JSON documents" "$work/two.json" "not exactly one JSON object"
{ printf '\357\273\277'; cat "$base"; } >"$work/bom.json"
expect_fail "healthy settings behind a UTF-8 BOM" "$work/bom.json" "UTF-8 BOM is not allowed"

out=$(check "$target") || fail "$target:
$out"
echo "ok: $target"
