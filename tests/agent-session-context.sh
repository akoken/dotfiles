#!/usr/bin/env bash
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
export HOME="$temp/home dir"
export LAVISH_AXI_STATE_DIR="$temp/state dir"
mkdir -p "$HOME/bin" "$LAVISH_AXI_STATE_DIR"
settings="$repo/config/claude/settings.json"
hook='"$HOME/bin/agent-session-context" claude'
jq -e --arg hook "$hook" '
  [.hooks.SessionStart[].hooks[].command] as $commands
  | ([$commands[] | select(. == $hook)] | length == 1)
    and (all($commands[]; test("gh-axi|chrome-devtools-axi|lavish-axi|caveman-activate[.]js") | not))
    and (.enabledPlugins["caveman@caveman"] == false)
' "$settings" >/dev/null || { echo "Unexpected Claude startup hooks" >&2; exit 1; }

cp "$repo/bin/agent-session-context" "$HOME/bin/"
for tool in lavish-axi gh-axi chrome-devtools-axi; do
  printf '%s\n' '#!/bin/sh' 'touch "$HOME/unexpected-call"' >"$HOME/bin/$tool"
  chmod +x "$HOME/bin/$tool"
done
export PATH="$HOME/bin:$PATH"
state="$LAVISH_AXI_STATE_DIR/state.json"
check() {
  local actual
  actual=$("$HOME/bin/agent-session-context" codex 2>"$temp/errors")
  [[ "$actual" == "$1" && ! -s "$temp/errors" ]] || { echo "Unexpected startup summary" >&2; exit 1; }
}
check ""
printf '%s' 'not json' >"$state"
check ""
printf '%s' '{"sessions":{"a":{"status":"open","pending_prompts":0},"b":{"status":"ended","pending_prompts":1},"c":{"status":"feedback","pending_prompts":"private"}}}' >"$state"
check ""
printf '%s' '{"sessions":{"a":{"status":"feedback","pending_prompts":2},"b":false}}' >"$state"
check "Lavish has pending feedback in 1 session. Run lavish-axi for details."
for count in 1 2 17 128; do
  jq -n --argjson n "$count" '{sessions: ([range($n) | {key: tostring, value: {status:"feedback", pending_prompts: 3, file:"private", prompts:["private"]}}] | from_entries)}' >"$state"
  noun=sessions
  if [[ $count == 1 ]]; then noun=session; fi
  check "Lavish has pending feedback in $count $noun. Run lavish-axi for details."
done
actual=$(/bin/sh -c "$hook")
[[ "$actual" == *gh-axi* && "$actual" == *chrome-devtools-axi* && "$actual" == *"128 session"* && "$actual" != *private* && ${#actual} -lt 200 ]]
mkdir -p "$HOME/.lavish-axi"
cp "$state" "$HOME/.lavish-axi/state.json"
unset LAVISH_AXI_STATE_DIR
check "Lavish has pending feedback in 128 sessions. Run lavish-axi for details."
[[ ! -e "$HOME/unexpected-call" ]]
echo "PASS: compact startup context and on-demand dashboards"
