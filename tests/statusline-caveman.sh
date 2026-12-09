#!/usr/bin/env bash

# Regression test for config/claude/statusline-command.sh: the caveman badge
# comes from the installed plugin's own statusline script, only while the
# plugin is enabled, and the script exits 0 whenever it printed the line.
#
# Runs inside a temporary CLAUDE_CONFIG_DIR with a stub plugin script, so it
# never touches the real ~/.claude.

set -Eeuo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
script="$repo/config/claude/statusline-command.sh"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

command -v jq >/dev/null || fail "jq is required"

plugin_root="$work/plugin/9.9.9"
mkdir -p "$plugin_root/src/hooks"
cat >"$plugin_root/src/hooks/caveman-statusline.sh" <<'STUB'
#!/bin/bash
[ -f "$CLAUDE_CONFIG_DIR/.caveman-active" ] || exit 0
sid=$(jq -r '.session_id // empty')
printf '[CAVEMAN:%s]' "$sid"
STUB

input='{"session_id":"sess-1","model":{"display_name":"Opus 5"},"workspace":{"current_dir":"/tmp","project_dir":"__PROJECT__"},"context_window":{"used_percentage":42.4},"rate_limits":{"five_hour":{"used_percentage":12.3},"seven_day":{"used_percentage":55.5}}}'

new_case() {
  cfg="$work/$1"
  proj="$work/$1-project"
  mkdir -p "$cfg/plugins" "$proj/.claude"
}

install_record() {
  printf '{"plugins":{"caveman@caveman":[{"installPath":"%s"}]}}\n' "$plugin_root" >"$cfg/plugins/installed_plugins.json"
}

run() {
  status=0
  out=$(printf '%s' "${input/__PROJECT__/$proj}" | CLAUDE_CONFIG_DIR="$cfg" bash "$script") || status=$?
}

expect() {
  [ "$status" -eq 0 ] || fail "$1: exit $status, want 0"
  case "$out" in
    *'5h 12% 7d 56%'*) ;;
    *) fail "$1: status line body missing: $out" ;;
  esac
  case "$2" in
    badge) case "$out" in *'[CAVEMAN:sess-1]'*) ;; *) fail "$1: badge missing: $out" ;; esac ;;
    none) case "$out" in *CAVEMAN*) fail "$1: unexpected badge: $out" ;; esac ;;
  esac
  echo "ok: $1"
}

new_case enabled
install_record
echo '{"enabledPlugins":{"caveman@caveman":true}}' >"$cfg/settings.json"
echo caveman >"$cfg/.caveman-active"
run
expect "enabled + flag => badge, stdin JSON reaches plugin" badge

new_case disabled-stale-flag
install_record
echo '{"enabledPlugins":{"caveman@caveman":false}}' >"$cfg/settings.json"
echo caveman >"$cfg/.caveman-active"
run
expect "installed + disabled + stale flag => no badge" none

new_case not-listed
install_record
echo '{"enabledPlugins":{}}' >"$cfg/settings.json"
echo caveman >"$cfg/.caveman-active"
run
expect "installed + not in enabledPlugins + flag => no badge" none

new_case project-disables
install_record
echo '{"enabledPlugins":{"caveman@caveman":true}}' >"$cfg/settings.json"
echo '{"enabledPlugins":{"caveman@caveman":false}}' >"$proj/.claude/settings.local.json"
echo caveman >"$cfg/.caveman-active"
run
expect "project settings.local.json disables => no badge" none

new_case project-enables
install_record
echo '{"enabledPlugins":{"caveman@caveman":false}}' >"$cfg/settings.json"
echo '{"enabledPlugins":{"caveman@caveman":true}}' >"$proj/.claude/settings.json"
echo caveman >"$cfg/.caveman-active"
run
expect "project settings.json enables => badge" badge

new_case enabled-no-flag
install_record
echo '{"enabledPlugins":{"caveman@caveman":true}}' >"$cfg/settings.json"
run
expect "enabled + flag absent => no badge" none

new_case no-install-record
echo '{"enabledPlugins":{"caveman@caveman":true}}' >"$cfg/settings.json"
echo caveman >"$cfg/.caveman-active"
run
expect "plugin not installed => no badge" none

new_case dangling-install-path
echo '{"plugins":{"caveman@caveman":[{"installPath":"/nonexistent/x"}]}}' >"$cfg/plugins/installed_plugins.json"
echo '{"enabledPlugins":{"caveman@caveman":true}}' >"$cfg/settings.json"
echo caveman >"$cfg/.caveman-active"
run
expect "install path missing => no badge" none

new_case no-settings
install_record
echo caveman >"$cfg/.caveman-active"
run
expect "no settings file => no badge" none

new_case malformed-settings
install_record
echo '{not json' >"$cfg/settings.json"
echo caveman >"$cfg/.caveman-active"
run
expect "malformed settings => no badge" none

echo "all statusline caveman cases passed"
