#!/bin/bash
# Claude Code statusLine: single compact line with subtle ANSI colors.
# Segments (each omitted gracefully when its data is absent):
#   1. model display name
#   2. current directory name + git branch (when cwd is inside a repo)
#   3. context window usage percentage
#   4. rate limit usage: 5-hour and weekly, when reported

input=$(cat)

GREY=$'\033[90m'
BLUE=$'\033[34m'
CYAN=$'\033[36m'
YELLOW=$'\033[33m'
MAGENTA=$'\033[35m'
RESET=$'\033[0m'

model=$(printf '%s' "$input" | jq -r '.model.display_name // empty')
cwd=$(printf '%s' "$input" | jq -r '.workspace.current_dir // empty')
used_pct=$(printf '%s' "$input" | jq -r '.context_window.used_percentage // empty')
five_hour=$(printf '%s' "$input" | jq -r '.rate_limits.five_hour.used_percentage // empty')
seven_day=$(printf '%s' "$input" | jq -r '.rate_limits.seven_day.used_percentage // empty')

segments=()

# 1. model
[ -n "$model" ] && segments+=("${GREY}${model}${RESET}")

# 2. directory name + git branch
if [ -n "$cwd" ]; then
  dir_name=$(basename "$cwd")
  dir_segment="${BLUE}${dir_name}${RESET}"
  if git -C "$cwd" --no-optional-locks rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    branch=$(git -C "$cwd" --no-optional-locks symbolic-ref --short HEAD 2>/dev/null)
    [ -z "$branch" ] && branch=$(git -C "$cwd" --no-optional-locks rev-parse --short HEAD 2>/dev/null)
    [ -n "$branch" ] && dir_segment="${dir_segment} ${CYAN}${branch}${RESET}"
  fi
  segments+=("$dir_segment")
fi

# 3. context window usage
if [ -n "$used_pct" ]; then
  ctx_pct=$(printf '%.0f' "$used_pct" 2>/dev/null)
  [ -n "$ctx_pct" ] && segments+=("${YELLOW}ctx ${ctx_pct}%${RESET}")
fi

# 4. rate limit usage (5-hour and weekly, each optional)
rate_segment=""
if [ -n "$five_hour" ]; then
  five_pct=$(printf '%.0f' "$five_hour" 2>/dev/null)
  [ -n "$five_pct" ] && rate_segment="5h ${five_pct}%"
fi
if [ -n "$seven_day" ]; then
  week_pct=$(printf '%.0f' "$seven_day" 2>/dev/null)
  if [ -n "$week_pct" ]; then
    [ -n "$rate_segment" ] && rate_segment="${rate_segment} "
    rate_segment="${rate_segment}7d ${week_pct}%"
  fi
fi
[ -n "$rate_segment" ] && segments+=("${MAGENTA}${rate_segment}${RESET}")

out=""
for seg in "${segments[@]}"; do
  if [ -n "$out" ]; then
    out="${out} ${GREY}|${RESET} ${seg}"
  else
    out="$seg"
  fi
done

printf '%s' "$out"

# preserve the caveman plugin badge (if active) alongside the status line
CLAUDE_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"
PLUGINS_JSON="$CLAUDE_DIR/plugins/installed_plugins.json"
project_dir=$(printf '%s' "$input" | jq -r '.workspace.project_dir // .workspace.current_dir // empty')
settings_files=()
[ -f "$CLAUDE_DIR/settings.json" ] && settings_files+=("$CLAUDE_DIR/settings.json")
if [ -n "$project_dir" ]; then
  [ -f "$project_dir/.claude/settings.json" ] && settings_files+=("$project_dir/.claude/settings.json")
  [ -f "$project_dir/.claude/settings.local.json" ] && settings_files+=("$project_dir/.claude/settings.local.json")
fi
CAVEMAN_SCRIPT=""
caveman_enabled=false
if [ "${#settings_files[@]}" -gt 0 ]; then
  caveman_enabled=$(jq -rs '[.[] | (.enabledPlugins // {})["caveman@caveman"] | select(. != null)] | last // false' "${settings_files[@]}" 2>/dev/null)
fi
if [ "$caveman_enabled" = "true" ] && [ -f "$PLUGINS_JSON" ]; then
  caveman_root=$(jq -r '.plugins["caveman@caveman"][0].installPath // empty' "$PLUGINS_JSON" 2>/dev/null)
  [ -n "$caveman_root" ] && CAVEMAN_SCRIPT="$caveman_root/src/hooks/caveman-statusline.sh"
fi
if [ -n "$CAVEMAN_SCRIPT" ] && [ -f "$CAVEMAN_SCRIPT" ]; then
  # hide the cached savings suffix; it only refreshes on /caveman-stats
  caveman_out=$(printf '%s' "$input" | CAVEMAN_STATUSLINE_SAVINGS=0 bash "$CAVEMAN_SCRIPT" 2>/dev/null)
  [ -n "$caveman_out" ] && printf '  %s' "$caveman_out"
fi

exit 0
