#!/usr/bin/env bash

set -Eeuo pipefail

sys_path="/usr/bin:/bin:/usr/sbin:/sbin"
if [ -z "${INSTALL_SH_TEST_WORK:-}" ]; then
  work="$(mktemp -d)"
  trap 'rm -rf "$work"' EXIT
  mkdir "$work/home"
  rc=0
  env -i INSTALL_SH_TEST_WORK="$work" HOME="$work/home" PATH="$sys_path" GIT_CONFIG_NOSYSTEM=1 \
    "$BASH" "${BASH_SOURCE[0]}" "$@" || rc=$?
  exit "$rc"
fi
work="$INSTALL_SH_TEST_WORK"
[ "$HOME" = "$work/home" ] || { echo "FAIL: test HOME is not the temporary home" >&2; exit 1; }
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
bash_bin="$BASH"

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

pass() {
  echo "PASS: $1"
  printf '%s\n' "$1" >>"$work/passes"
}

show_log() {
  tail -n 40 "$1" | sed 's/^/    | /' >&2
}

fake="$work/dotfiles"
mkdir -p "$fake/bin"
git -C "$repo" ls-files -z -- install.sh config |
  tar -C "$repo" --null -T - -cf - | tar -C "$fake" -xf -
: >"$fake/Brewfile"
printf '#!/bin/sh\n' >"$fake/bin/placeholder"
chmod +x "$fake/bin/placeholder"

exec 3>&1
safe_sys="$work/sys"
mkdir -p "$safe_sys"
for dir in ${sys_path//:/ }; do
  for tool in "$dir"/*; do
    name="${tool##*/}"
    case "$name" in sudo | chsh | curl | brew | zsh | zsh-*) continue ;; esac
    [ -x "$tool" ] && [ ! -e "$safe_sys/$name" ] && ln -s "$tool" "$safe_sys/$name"
  done
done
real_mkdir="$(command -v mkdir)"
etc_shells_default="$work/etc-shells"
printf '/bin/sh\n' >"$etc_shells_default"
guard="$work/guard"
guard_brew="$work/guard-brew"
no_brew_prefix="$work/no-system-brew-prefix"
mkdir -p "$guard" "$guard_brew" "$no_brew_prefix"
for name in sudo chsh curl; do
  printf '#!/bin/sh\necho "UNEXPECTED %s $*" >>"%s/guard.log"\nexit 97\n' "$name" "$work" >"$guard/$name"
  chmod +x "$guard/$name"
done
printf '#!/bin/sh\necho "UNEXPECTED brew $*" >>"%s/guard.log"\nexit 97\n' "$work" >"$guard_brew/brew"
chmod +x "$guard_brew/brew"
base_path="$guard_brew:$guard:$safe_sys"

preflight() {
  local path="$1" prefixes="$2" shells="${3:-$etc_shells_default}" name resolved shown="" prefix
  for name in brew sudo chsh curl zsh; do
    resolved="$(env -i PATH="$path" /bin/sh -c "command -v $name" || true)"
    case "$resolved" in
    "$work"/*) ;;
    "")
      case "$name" in
      brew | zsh) ;;
      *) echo "FAIL: preflight: $name does not resolve to a stand-in under PATH=$path" >&3; exit 1 ;;
      esac
      ;;
    *)
      echo "FAIL: preflight: $name resolves to the real $resolved under PATH=$path" >&3
      exit 1
      ;;
    esac
    shown="$shown $name=${resolved:-absent}"
  done
  for prefix in $prefixes; do
    case "$prefix" in
    "$work"/*) ;;
    *)
      echo "FAIL: preflight: fixed-prefix lookup points outside the test dir: $prefix" >&3
      exit 1
      ;;
    esac
  done
  case "$shells" in
  "$work"/*) ;;
  *)
    echo "FAIL: preflight: the /etc/shells query points outside the test dir: $shells" >&3
    exit 1
    ;;
  esac
  echo "    preflight:${shown//$work/\$W} DOTFILES_BREW_PREFIXES=${prefixes//$work/\$W} DOTFILES_ETC_SHELLS=${shells//$work/\$W}" >&3
}

if (preflight "$sys_path" "$no_brew_prefix") 3>/dev/null; then
  fail "preflight accepted PATH=$sys_path, where sudo and chsh are the real binaries"
fi
if [ -n "$(env -i PATH="$sys_path" /bin/sh -c 'command -v zsh' || true)" ] &&
  (preflight "$guard_brew:$guard:$sys_path" "$no_brew_prefix") 3>/dev/null; then
  fail "preflight accepted a PATH that reaches the system zsh"
fi
if (preflight "$base_path" "/opt/homebrew /usr/local") 3>/dev/null; then
  fail "preflight accepted the system Homebrew prefixes"
fi
if (preflight "$base_path" "$no_brew_prefix" /etc/shells) 3>/dev/null; then
  fail "preflight accepted the system /etc/shells"
fi
preflight "$base_path" "$no_brew_prefix"

run_install() {
  local home="$1" path="$2" prefixes="$3" shells="${ETC_SHELLS:-$etc_shells_default}"
  shift 3
  preflight "$path" "$prefixes" "$shells"
  env -i HOME="$home" PATH="$path" GIT_CONFIG_NOSYSTEM=1 DOTFILES_BREW_PREFIXES="$prefixes" DOTFILES_ETC_SHELLS="$shells" "$@"
}

skill_count="$(find "$fake/config/skills" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"
[ "$skill_count" -gt 0 ] || fail "no shared skills found under config/skills"

test_copy_skills() {
  local home="$work/copy-home" log="$work/copy.log" dir links dirs missing broken
  mkdir -p "$home"
  run_install "$home" "$base_path" "$no_brew_prefix" "$bash_bin" "$fake/install.sh" copy >"$log" 2>&1 ||
    { show_log "$log"; fail "install.sh copy exited non-zero"; }
  for dir in .codex/skills .copilot/skills .claude/skills; do
    links="$(find "$home/$dir" -type l | wc -l | tr -d ' ')"
    [ "$links" = 0 ] || fail "HOME/$dir holds $links symlink(s) after copy; expected real skill content"
    dirs="$(find "$home/$dir" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"
    [ "$dirs" = "$skill_count" ] || fail "HOME/$dir holds $dirs skill dir(s); expected $skill_count"
    missing="$(find "$home/$dir" -mindepth 1 -maxdepth 1 -type d ! -exec test -f '{}/SKILL.md' ';' -print)"
    [ -z "$missing" ] || fail "skill dir(s) without SKILL.md in ~/$dir: $missing"
  done
  broken="$(find -L "$home" -type l)"
  [ -z "$broken" ] || fail "broken symlink(s) after copy:"$'\n'"$broken"
  pass "copy delivers $skill_count real skill dirs into ~/.codex, ~/.copilot and ~/.claude, no broken link"
}

write_standin_sudo() {
  cat >"$1/sudo" <<EOF
#!/bin/sh
printf 'sudo' >>"$2"
for a in "\$@"; do printf ' [%s]' "\$a" >>"$2"; done
printf '\n' >>"$2"
if [ "\$1" = tee ]; then
  while IFS= read -r line; do printf 'tee-stdin [%s]\n' "\$line" >>"$2"; done
fi
EOF
  chmod +x "$1/sudo"
}

write_standin_brew_prefix() {
  cat >"$1/brew" <<EOF
#!/bin/sh
case "\$1" in
--prefix) [ "$3" = fail ] && exit 42; echo "$2" ;;
*) exit 0 ;;
esac
EOF
  chmod +x "$1/brew"
}

shell_case() {
  local name="$1" with_zsh="$2" with_brew_zsh="$3" brew_mode="${4:-ok}" listed="${5:-0}"
  local base="$work/shell-$name"
  local bin="$base/bin" prefix="$base/prefix" home="$base/home" calls="$base/calls.log" log="$base/run.log"
  local shells="$base/etc-shells"
  mkdir -p "$bin" "$prefix/bin" "$home/.local/share/zinit/zinit.git"
  : >"$calls"
  printf '/bin/sh\n' >"$shells"
  if [ "$listed" = 1 ]; then
    printf '%s\n' "$bin/zsh" >>"$shells"
  fi
  cp "$shells" "$base/etc-shells.orig"
  write_standin_sudo "$bin" "$calls"
  write_standin_brew_prefix "$bin" "$prefix" "$brew_mode"
  if [ "$with_zsh" = 1 ]; then
    printf '#!/bin/sh\n' >"$bin/zsh"
    chmod +x "$bin/zsh"
  fi
  if [ "$with_brew_zsh" = 1 ]; then
    printf '#!/bin/sh\n' >"$prefix/bin/zsh"
    chmod +x "$prefix/bin/zsh"
  fi
  set +e
  ETC_SHELLS="$shells" run_install "$home" "$bin:$guard:$safe_sys" "$no_brew_prefix" SHELL=/bin/false "$bash_bin" "$fake/install.sh" shell >"$log" 2>&1
  SHELL_RC=$?
  set -e
  cmp -s "$shells" "$base/etc-shells.orig" || fail "the shells fixture was written directly instead of through sudo tee"
  SHELL_SHELLS="$shells"
  SHELL_CALLS="$calls"
  SHELL_LOG="$log"
  SHELL_BIN="$bin"
  SHELL_PREFIX="$prefix"
}

assert_shell_paths_exist() {
  local calls="$1" p
  while IFS= read -r p; do
    [ -x "$p" ] && [ -f "$p" ] || fail "non-existent shell path passed to sudo: $p"$'\n'"$(cat "$calls")"
  done < <(sed -n -e 's/^tee-stdin \[\(.*\)\]$/\1/p' -e 's/^sudo \[chsh\] \[-s\] \[\([^]]*\)\].*/\1/p' "$calls")
}

test_shell() {
  shell_case fallback 1 0
  [ "$SHELL_RC" = 0 ] || { show_log "$SHELL_LOG"; fail "install.sh shell exited $SHELL_RC with only a non-Homebrew zsh"; }
  assert_shell_paths_exist "$SHELL_CALLS"
  grep -qF "sudo [chsh] [-s] [$SHELL_BIN/zsh]" "$SHELL_CALLS" ||
    fail "expected chsh to the existing zsh $SHELL_BIN/zsh:"$'\n'"$(cat "$SHELL_CALLS")"
  grep -qF "sudo [tee] [-a] [$SHELL_SHELLS]" "$SHELL_CALLS" ||
    fail "expected the zsh to be appended to the shells fixture through sudo tee:"$'\n'"$(cat "$SHELL_CALLS")"
  pass "shell falls back to the zsh on PATH when Homebrew has none"

  shell_case prefix-fails 1 0 fail
  [ "$SHELL_RC" = 0 ] || { show_log "$SHELL_LOG"; fail "install.sh shell exited $SHELL_RC when brew --prefix failed and a zsh is on PATH"; }
  assert_shell_paths_exist "$SHELL_CALLS"
  grep -qF "sudo [chsh] [-s] [$SHELL_BIN/zsh]" "$SHELL_CALLS" ||
    fail "expected chsh to the zsh on PATH after brew --prefix failed:"$'\n'"$(cat "$SHELL_CALLS")"
  grep -q 'brew --prefix failed' "$SHELL_LOG" || { show_log "$SHELL_LOG"; fail "no warning that brew --prefix failed"; }
  pass "shell falls back to the zsh on PATH when brew --prefix fails"

  shell_case listed 1 0 ok 1
  [ "$SHELL_RC" = 0 ] || { show_log "$SHELL_LOG"; fail "install.sh shell exited $SHELL_RC with a zsh already in the shells list"; }
  if grep -q '^sudo \[tee\]' "$SHELL_CALLS"; then
    fail "zsh was appended to the shells list although it is already listed:"$'\n'"$(cat "$SHELL_CALLS")"
  fi
  pass "shell reads the shells list and does not append a zsh that is already listed"

  shell_case homebrew 1 1
  [ "$SHELL_RC" = 0 ] || { show_log "$SHELL_LOG"; fail "install.sh shell exited $SHELL_RC with a Homebrew zsh"; }
  assert_shell_paths_exist "$SHELL_CALLS"
  grep -qF "sudo [chsh] [-s] [$SHELL_PREFIX/bin/zsh]" "$SHELL_CALLS" ||
    fail "expected chsh to the Homebrew zsh $SHELL_PREFIX/bin/zsh:"$'\n'"$(cat "$SHELL_CALLS")"
  pass "shell prefers an existing Homebrew zsh"

  shell_case nozsh 0 0
  [ -z "$(env -i PATH="$SHELL_BIN:$guard:$safe_sys" /bin/sh -c 'command -v zsh' || true)" ] ||
    fail "a zsh is reachable on the no-zsh PATH; the refusal case would not test anything"
  [ "$SHELL_RC" != 0 ] || fail "install.sh shell succeeded although no zsh exists"
  [ ! -s "$SHELL_CALLS" ] || fail "sudo was called although no zsh exists:"$'\n'"$(cat "$SHELL_CALLS")"
  pass "shell refuses, without calling sudo, when no zsh exists"
}

write_standin_installer() {
  local bin="$1" prefix="$2" calls="$3" creates_brew="$4"
  cat >"$bin/curl" <<EOF
#!/bin/sh
echo "curl \$*" >>"$calls"
if [ "$creates_brew" != 1 ]; then
  echo 'echo stand-in installer: installs nothing'
  exit 0
fi
cat <<'INSTALLER'
mkdir -p "$prefix/bin" "$prefix/opt/fzf"
cat >"$prefix/bin/brew" <<'BREW'
#!/bin/sh
echo "brew \$*" >>"$calls"
case "\$1" in
--prefix) echo "$prefix" ;;
shellenv) printf 'export HOMEBREW_PREFIX="%s"; export PATH="%s/bin:\$PATH";\n' "$prefix" "$prefix" ;;
esac
BREW
printf '#!/bin/sh\necho "fzf-install \$*" >>"$calls"\n' >"$prefix/opt/fzf/install"
chmod +x "$prefix/bin/brew" "$prefix/opt/fzf/install"
INSTALLER
EOF
  chmod +x "$bin/curl"
  printf '#!/bin/sh\necho Darwin\n' >"$bin/uname"
  chmod +x "$bin/uname"
}

test_homebrew() {
  local base="$work/brew" bin prefix home calls log rc
  bin="$base/bin"
  prefix="$base/prefix"
  home="$base/home"
  calls="$base/calls.log"
  log="$base/run.log"
  mkdir -p "$bin" "$home"
  : >"$calls"
  write_standin_installer "$bin" "$prefix" "$calls" 1
  set +e
  run_install "$home" "$bin:$guard:$safe_sys" "$prefix" HOMEBREW_NO_AUTO_UPDATE=1 "$bash_bin" "$fake/install.sh" homebrew >"$log" 2>&1
  rc=$?
  set -e
  [ "$rc" = 0 ] || { show_log "$log"; fail "install.sh homebrew exited $rc after a fresh macOS Homebrew install"; }
  grep -q '^curl ' "$calls" || fail "the Homebrew installer was not run although brew was not on PATH"
  grep -qF "brew bundle --file=$fake/Brewfile" "$calls" || fail "brew bundle did not run:"$'\n'"$(cat "$calls")"
  grep -q '^fzf-install ' "$calls" || fail "fzf install did not run:"$'\n'"$(cat "$calls")"
  pass "homebrew puts a freshly installed brew on PATH for the rest of the run (Darwin stand-in)"

  base="$work/brew-missing"
  bin="$base/bin"
  prefix="$base/prefix"
  home="$base/home"
  calls="$base/calls.log"
  log="$base/run.log"
  mkdir -p "$bin" "$home"
  : >"$calls"
  write_standin_installer "$bin" "$prefix" "$calls" 0
  set +e
  run_install "$home" "$bin:$guard:$safe_sys" "$prefix" HOMEBREW_NO_AUTO_UPDATE=1 "$bash_bin" "$fake/install.sh" homebrew >"$log" 2>&1
  rc=$?
  set -e
  [ "$rc" = 1 ] || { show_log "$log"; fail "install.sh homebrew exited $rc when no brew exists after the installer; expected 1"; }
  grep -q 'Error: ' "$log" || { show_log "$log"; fail "no error message when brew is still missing"; }
  pass "homebrew stops with an error when brew is still missing after the installer"
}

write_pty_driver() {
  cat >"$work/pty_drive.py" <<'PY'
import os
import pty
import sys

answers = sys.argv[1].encode()
pid, fd = pty.fork()
if pid == 0:
    os.execvp(sys.argv[2], sys.argv[2:])
os.write(fd, answers)
out = b""
while True:
    try:
        chunk = os.read(fd, 4096)
    except OSError:
        break
    if not chunk:
        break
    out += chunk
_, status = os.waitpid(pid, 0)
sys.stdout.write(out.decode(errors="replace"))
sys.exit(os.WEXITSTATUS(status) if os.WIFEXITED(status) else 128)
PY
}

git_in_home() {
  local home="$1"
  shift
  env -i HOME="$home" XDG_CONFIG_HOME="$home/xdg" GIT_CONFIG_NOSYSTEM=1 PATH="$base_path" DOTFILES_BREW_PREFIXES="$no_brew_prefix" DOTFILES_ETC_SHELLS="$etc_shells_default" "$@"
}

test_git() {
  local py home="$work/git-home" log="$work/git.log" tracked="$fake/config/git/.gitconfig"
  local orig="$work/gitconfig.orig" helper name
  py="$(command -v python3)" || fail "python3 is required for the pty driver"
  write_pty_driver
  mkdir -p "$home/xdg"
  cp "$tracked" "$orig"
  ln -s "$tracked" "$home/.gitconfig"

  name="$(git_in_home "$home" git config user.name)" ||
    fail "git config user.name failed before setup_git (a missing ~/.gitconfig-local must be harmless)"
  [ -n "$name" ] || fail "tracked .gitconfig yields no user.name"

  preflight "$base_path" "$no_brew_prefix"
  git_in_home "$home" "$py" -I "$work/pty_drive.py" $'Test User\ntest@example.invalid\ntestuser\nn' \
    "$bash_bin" "$fake/install.sh" git >"$log" 2>&1 ||
    { show_log "$log"; fail "install.sh git exited non-zero"; }

  cmp -s "$orig" "$tracked" ||
    fail "setup_git changed the tracked .gitconfig through the ~/.gitconfig symlink:"$'\n'"$(diff "$orig" "$tracked" || true)"
  [ -f "$home/.gitconfig-local" ] || fail "HOME/.gitconfig-local was not written"
  helper="$(git config -f "$home/.gitconfig-local" --get credential.helper)" ||
    fail "credential.helper is not in ~/.gitconfig-local"
  [ -n "$helper" ] || fail "credential.helper in ~/.gitconfig-local is empty"
  name="$(git_in_home "$home" git config user.name)"
  [ "$name" = "Test User" ] || fail "effective user.name is '$name'; ~/.gitconfig-local is not included last"
  grep -qxF "$helper" < <(git_in_home "$home" git config --get-all credential.helper) ||
    fail "effective config does not see credential.helper '$helper'"
  pass "git writes identity and credential helper ($helper) to ~/.gitconfig-local; tracked .gitconfig byte-identical"
}

tree_digest() {
  (
    cd "$1"
    find . -type f -exec cksum {} + | sort
    find . -type l -exec sh -c 'for l; do printf "%s -> %s\n" "$l" "$(readlink "$l")"; done' sh {} + | sort
  )
}

test_backup() {
  local home="$work/backup-home" lhome="$work/backup-linkhome" log="$work/backup.log" p
  local dirs first second leftover expected
  mkdir -p "$home" "$lhome"
  run_install "$home" "$base_path" "$no_brew_prefix" "$bash_bin" "$fake/install.sh" copy >"$log" 2>&1 ||
    { show_log "$log"; fail "install.sh copy (backup fixture) exited non-zero"; }
  mkdir -p "$home/.claude/projects/p" "$home/.codex/sessions" "$home/.copilot/session-state" "$home/.pi/agent/sessions"
  dd if=/dev/zero of="$home/.claude/projects/p/transcript.jsonl" bs=1024 count=8192 2>/dev/null
  dd if=/dev/zero of="$home/.codex/sessions/s.jsonl" bs=1024 count=2048 2>/dev/null
  printf '{}\n' >"$home/.copilot/session-state/s.json"
  printf '{}\n' >"$home/.pi/agent/sessions/s.jsonl"
  printf 'machine\n' >"$home/.vimrc"

  run_install "$lhome" "$base_path" "$no_brew_prefix" "$bash_bin" "$fake/install.sh" link >"$log" 2>&1 ||
    { show_log "$log"; fail "install.sh link (manifest fixture) exited non-zero"; }
  (cd "$lhome" && find . \( -type l -o -type f \) ! -name .DS_Store | sed 's#^\./##' | sort) >"$work/link-targets"
  [ -s "$work/link-targets" ] || fail "link created no targets; manifest comparison would be vacuous"

  run_install "$home" "$base_path" "$no_brew_prefix" "$bash_bin" "$fake/install.sh" --dry-run backup >"$log" 2>&1 ||
    { show_log "$log"; fail "install.sh --dry-run backup exited non-zero"; }
  [ ! -e "$home/dotfiles-backup" ] || fail "--dry-run backup created ~/dotfiles-backup"

  run_install "$home" "$base_path" "$no_brew_prefix" "$bash_bin" "$fake/install.sh" backup >"$log" 2>&1 ||
    { show_log "$log"; fail "install.sh backup exited non-zero"; }
  dirs="$(find "$home/dotfiles-backup" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"
  [ "$dirs" = 1 ] || fail "expected one timestamped dir under ~/dotfiles-backup, found $dirs"
  first="$(find "$home/dotfiles-backup" -mindepth 1 -maxdepth 1 -type d)"

  expected=0
  while IFS= read -r p; do
    [ -e "$home/$p" ] || continue
    expected=$((expected + 1))
    [ -e "$first/$p" ] || fail "managed target ~/$p exists as a real entry but is missing from the backup"
  done <"$work/link-targets"
  [ "$expected" -gt 0 ] || fail "no managed target was present in the fixture home"

  cp -R "$first" "$work/leftover"
  while IFS= read -r p; do
    rm -rf "${work:?}/leftover/${p:?}"
  done <"$work/link-targets"
  leftover="$(cd "$work/leftover" && find . \( -type f -o -type l \) | sed 's#^\./##')"
  [ -z "$leftover" ] || fail "backup holds entries the repository does not write:"$'\n'"$leftover"

  echo "    synthetic home: $(du -sk "$home" | cut -f1) KiB without backup, transcripts $(du -sk "$home/.claude/projects" | cut -f1) KiB"
  echo "    backup: $(du -sk "$first" | cut -f1) KiB, $expected managed entries"

  run_install "$home" "$base_path" "$no_brew_prefix" "$bash_bin" "$fake/install.sh" backup >"$log" 2>&1 ||
    { show_log "$log"; fail "second install.sh backup exited non-zero"; }
  dirs="$(find "$home/dotfiles-backup" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"
  [ "$dirs" = 2 ] || fail "a second backup must land in a new timestamped dir; found $dirs dir(s)"
  second="$(find "$home/dotfiles-backup" -mindepth 1 -maxdepth 1 -type d ! -path "$first")"
  [ "$(tree_digest "$first")" = "$(tree_digest "$second")" ] ||
    fail "second backup differs from the first for an unchanged home"
  pass "backup copies only the $expected managed entries into a new timestamped dir per run"
}

same_second_backup_fixture() {
  local base="$1"
  mkdir -p "$base/home" "$base/bin"
  printf 'machine\n' >"$base/home/.gitconfig"
  printf 'machine\n' >"$base/home/.zshenv"
  printf '#!/bin/sh\necho 20261212-101010\n' >"$base/bin/date"
  chmod +x "$base/bin/date"
}

assert_two_backup_dirs() {
  local home="$1" what="$2" names name
  names="$(find "$home/dotfiles-backup" -mindepth 1 -maxdepth 1 -exec basename {} \; | sort | tr '\n' ' ')"
  [ "$(printf '%s' "$names" | wc -w | tr -d ' ')" = 2 ] || fail "$what must reserve two dirs; found: $names"
  for name in $names; do
    case "$name" in
    20261212-101010.??????) ;;
    *) fail "$what must name each dir 20261212-101010.<suffix>; found: $names" ;;
    esac
    [ -d "$home/dotfiles-backup/$name" ] || fail "$name is not a directory"
    cmp -s "$home/.gitconfig" "$home/dotfiles-backup/$name/.gitconfig" || fail "$name lacks a full copy of ~/.gitconfig"
    cmp -s "$home/.zshenv" "$home/dotfiles-backup/$name/.zshenv" || fail "$name lacks a full copy of ~/.zshenv"
  done
}

test_backup_reservation() {
  local base="$work/backup-reserve" home bin run
  home="$base/home"
  bin="$base/bin"
  same_second_backup_fixture "$base"
  cat >"$bin/mkdir" <<EOF
#!/bin/sh
for arg in "\$@"; do last="\$arg"; done
case " \$* " in
*" -p "*) ;;
*) [ ! -d "\$last" ] || exit 0 ;;
esac
exec "$real_mkdir" "\$@"
EOF
  chmod +x "$bin/mkdir"
  for run in first second; do
    run_install "$home" "$bin:$base_path" "$no_brew_prefix" "$bash_bin" "$fake/install.sh" backup >"$base/$run.log" 2>&1 ||
      { show_log "$base/$run.log"; fail "$run backup exited non-zero when mkdir reports success for an existing dir"; }
  done
  assert_two_backup_dirs "$home" "two backups in the same second, with a mkdir that reports success for an existing dir,"
  pass "a backup reserves its own dir even when mkdir reports success for an existing dir"
}

test_backup_no_dir() {
  local base="$work/backup-no-dir" home bin log rc
  home="$base/home"
  bin="$base/bin"
  log="$base/backup.log"
  same_second_backup_fixture "$base"
  printf '#!/bin/sh\necho "mktemp: stand-in failure" >&2\nexit 1\n' >"$bin/mktemp"
  chmod +x "$bin/mktemp"
  set +e
  run_install "$home" "$bin:$base_path" "$no_brew_prefix" "$bash_bin" "$fake/install.sh" backup >"$log" 2>&1
  rc=$?
  set -e
  [ "$rc" = 1 ] || { show_log "$log"; fail "backup exited $rc when its dir could not be created; expected 1"; }
  grep -q 'cannot create a backup directory under' "$log" ||
    { show_log "$log"; fail "backup did not report that its dir could not be created"; }
  [ -z "$(find "$home/dotfiles-backup" -mindepth 1)" ] || fail "backup copied entries although no dir was reserved"
  pass "backup stops with an error when its dir cannot be created"
}

test_backup_concurrent() {
  local base="$work/backup-race" home bin sync id rc_a rc_b pid_a pid_b
  home="$base/home"
  bin="$base/bin"
  sync="$base/sync"
  same_second_backup_fixture "$base"
  mkdir -p "$sync"
  cat >"$bin/mkdir" <<EOF
#!/bin/sh
if [ ! -e "$sync/\$SYNC_ID" ]; then
  : >"$sync/\$SYNC_ID"
  i=0
  while [ "\$(ls "$sync" | wc -l)" -lt 2 ]; do
    i=\$((i + 1))
    [ \$i -le 200 ] || { : >"$base/barrier-timeout"; break; }
    sleep 0.05
  done
fi
exec "$real_mkdir" "\$@"
EOF
  chmod +x "$bin/mkdir"
  for id in a b; do
    run_install "$home" "$bin:$base_path" "$no_brew_prefix" SYNC_ID="$id" "$bash_bin" "$fake/install.sh" backup >"$base/$id.log" 2>&1 &
    eval "pid_$id=\$!"
  done
  set +e
  wait "$pid_a"
  rc_a=$?
  wait "$pid_b"
  rc_b=$?
  set -e
  [ ! -e "$base/barrier-timeout" ] || fail "the two backups never met at their first mkdir; the race was not exercised"
  [ "$rc_a" = 0 ] && [ "$rc_b" = 0 ] ||
    { show_log "$base/a.log"; show_log "$base/b.log"; fail "concurrent backups exited $rc_a and $rc_b"; }
  assert_two_backup_dirs "$home" "two concurrent backups in the same second"
  pass "two concurrent backups in the same second each reserve their own dir"
}

test_refused_start() {
  local caller="$work/caller-dir" log="$work/refused.log" rc
  mkdir -p "$caller/home"
  printf 'keep\n' >"$caller/marker"
  set +e
  env -i INSTALL_SH_TEST_WORK="$caller" HOME="$work/not-the-caller-home" PATH="$sys_path" \
    "$bash_bin" "$repo/tests/install-sh.sh" >"$log" 2>&1
  rc=$?
  set -e
  [ "$rc" = 1 ] || { show_log "$log"; fail "a start with a foreign HOME exited $rc; expected 1"; }
  grep -q 'test HOME is not the temporary home' "$log" || { show_log "$log"; fail "a start with a foreign HOME was not refused"; }
  [ -f "$caller/marker" ] && [ -d "$caller/home" ] ||
    fail "a refused start removed the directory passed in through INSTALL_SH_TEST_WORK"
  pass "a refused start leaves a caller's directory in place"
}

test_usage() {
  local dispatch usage
  dispatch="$(awk '/^case "\$\{args\[0\]:-\}" in$/{f=1;next} f&&/^esac$/{exit} f&&/^[^ \t#].*\)$/{sub(/\)$/,""); print}' "$fake/install.sh" |
    tr '|' '\n' | tr -d ' ' | grep -v -e '^-' -e '^\*$' | sort)"
  usage="$(awk '/^Commands:$/{f=1;next} f&&/^$/{exit} f&&/^  [a-z]/{print $1}' "$fake/install.sh" | sort)"
  [ "$(printf '%s\n' "$dispatch" | wc -l)" -ge 10 ] || fail "parsed too few dispatcher commands: $dispatch"
  [ "$(printf '%s\n' "$usage" | wc -l)" -ge 10 ] || fail "parsed too few usage() commands: $usage"
  [ "$dispatch" = "$usage" ] ||
    fail "usage() and the dispatcher disagree:"$'\n'"$(diff <(printf '%s\n' "$dispatch") <(printf '%s\n' "$usage") || true)"
  pass "usage() lists every dispatcher command ($(printf '%s\n' "$dispatch" | wc -l | tr -d ' '))"
}

failed=""
for case in test_refused_start test_usage test_copy_skills test_shell test_homebrew test_git test_backup test_backup_reservation test_backup_no_dir test_backup_concurrent; do
  set +e
  (
    set -e
    "$case"
  )
  rc=$?
  set -e
  [ "$rc" = 0 ] || failed="$failed $case"
done
[ ! -s "$work/guard.log" ] || fail "a guard stand-in was called:"$'\n'"$(cat "$work/guard.log")"
[ -z "$failed" ] || fail "install.sh behaviour:$failed"
required_passes=(
  "a refused start leaves a caller's directory in place"
  "usage() lists every dispatcher command"
  "copy delivers"
  "shell falls back to the zsh on PATH when Homebrew has none"
  "shell falls back to the zsh on PATH when brew --prefix fails"
  "shell reads the shells list and does not append a zsh that is already listed"
  "shell prefers an existing Homebrew zsh"
  "shell refuses, without calling sudo, when no zsh exists"
  "homebrew puts a freshly installed brew on PATH for the rest of the run"
  "homebrew stops with an error when brew is still missing after the installer"
  "git writes identity and credential helper"
  "backup copies only the"
  "a backup reserves its own dir even when mkdir reports success for an existing dir"
  "backup stops with an error when its dir cannot be created"
  "two concurrent backups in the same second each reserve their own dir"
)
missing=""
for marker in "${required_passes[@]}"; do
  grep -qF -- "$marker" "$work/passes" 2>/dev/null || missing="$missing"$'\n'"  $marker"
done
[ -z "$missing" ] || fail "these cases did not run to their PASS line (skipped or returned early):$missing"
echo "PASS: install.sh behaviour"
