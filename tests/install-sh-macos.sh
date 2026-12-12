#!/usr/bin/env bash

set -Eeuo pipefail

if [ "${GITHUB_ACTIONS:-}" != true ] || [ "$(uname)" != Darwin ]; then
  echo "refusing: this test changes the login shell and /etc/shells and installs a Homebrew formula; it runs only on a GitHub Actions macOS runner" >&2
  exit 2
fi

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'chmod -R u+w "$work" 2>/dev/null; rm -rf "$work"' EXIT
sys_path="/usr/bin:/bin:/usr/sbin:/sbin"
user="$(id -un)"
failed=""

fail_case() {
  echo "FAIL: $1" >&2
  failed="$failed|$1"
}

user_shell() {
  dscl . -read "/Users/$user" UserShell | awk '{print $2}'
}

brew_bin="$(command -v brew)" || {
  echo "FAIL: the runner has no brew on PATH" >&2
  exit 1
}
prefix="$("$brew_bin" --prefix)"
echo "arch=$(uname -m) macOS=$(sw_vers -productVersion) brew=$brew_bin prefix=$prefix bash=/bin/bash $(/bin/bash -c 'echo $BASH_VERSION')"
if [ -e "$prefix/bin/zsh" ]; then
  echo "Homebrew zsh present: $(ls -l "$prefix/bin/zsh")"
  expected_zsh="$prefix/bin/zsh"
else
  echo "Homebrew zsh absent: $prefix/bin/zsh does not exist"
  expected_zsh="/bin/zsh"
fi

cp /etc/shells "$work/shells.before"
shell_before="$(user_shell)"
home="$work/home-shell"
mkdir -p "$home/.local/share/zinit/zinit.git"
set +e
env -i HOME="$home" USER="$user" LOGNAME="$user" SHELL=/bin/false PATH="$prefix/bin:$sys_path" \
  /bin/bash "$repo/install.sh" shell >"$work/shell.log" 2>&1
rc=$?
set -e
shell_after="$(user_shell)"
echo "--- install.sh shell (rc=$rc)"
cat "$work/shell.log"
echo "--- /etc/shells lines added"
diff "$work/shells.before" /etc/shells | sed -n 's/^> //p' | tee "$work/shells.added" || true
echo "--- UserShell before=$shell_before after=$shell_after"
[ "$rc" = 0 ] || fail_case "install.sh shell exited $rc"
while IFS= read -r line; do
  [ -f "$line" ] && [ -x "$line" ] || fail_case "/etc/shells gained a path that is not an executable file: $line"
done <"$work/shells.added"
[ -f "$shell_after" ] && [ -x "$shell_after" ] || fail_case "login shell is now a path that is not an executable file: $shell_after"
[ "$shell_after" = "$expected_zsh" ] || fail_case "login shell is $shell_after; expected $expected_zsh"

fake="$work/dotfiles"
standin="$work/standin"
home="$work/home-brew"
mkdir -p "$fake" "$standin" "$home"
cp "$repo/install.sh" "$fake/install.sh"
printf 'brew "fzf"\n' >"$fake/Brewfile"
cat >"$standin/curl" <<EOF
#!/bin/sh
echo "curl \$*" >>"$work/curl.log"
echo 'echo "stand-in Homebrew installer: Homebrew is already installed at $prefix"'
EOF
chmod +x "$standin/curl"
set +e
env -i HOME="$home" USER="$user" LOGNAME="$user" PATH="$standin:$sys_path" \
  HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1 HOMEBREW_NO_ENV_HINTS=1 HOMEBREW_NO_ANALYTICS=1 \
  /bin/bash "$fake/install.sh" homebrew >"$work/brew.log" 2>&1
rc=$?
set -e
echo "--- install.sh homebrew with brew off PATH (rc=$rc)"
cat "$work/brew.log"
[ -s "$work/curl.log" ] || fail_case "the installer step did not run, so brew was not off PATH at the start"
[ "$rc" = 0 ] || fail_case "install.sh homebrew exited $rc with brew off PATH at the start"
[ -f "$home/.fzf.zsh" ] || fail_case "fzf install did not run (no ~/.fzf.zsh)"

if [ -n "$failed" ]; then
  echo "FAIL: real macOS install.sh checks:$failed" >&2
  exit 1
fi
echo "PASS: real macOS: only an existing zsh reaches /etc/shells and chsh; brew is usable after the Homebrew step"
