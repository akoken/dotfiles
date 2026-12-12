#!/usr/bin/env bash

set -Eeuo pipefail
umask 022

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
work="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$work"' EXIT

fail() {
  echo "FAIL: $1" >&2
  for f in "${log:-}" "${err:-}" "${audit:-}"; do
    [ -n "$f" ] && [ -s "$f" ] && sed "s|^|  $(basename "$f"): |" "$f" >&2
  done
  exit 1
}

command -v zsh >/dev/null || fail "zsh is required"
command -v python3 >/dev/null || fail "python3 is required"

stub="$work/stub"
mkdir -p "$stub"
printf '#!/bin/sh\nexit 0\n' >"$stub/brew"
chmod +x "$stub/brew"
base_path="$stub:/usr/bin:/bin:/usr/sbin:/sbin"

cwd="$work/cwd"
mkdir -p "$cwd/bin" "$cwd/config/zsh/functions"

fixture="$work/fixture tree"
mkdir -p "$fixture/config" "$fixture/bin"
cp "$repo/install.sh" "$fixture/install.sh"
cp -R "$repo/config/zsh" "$fixture/config/zsh"
mkdir -p "$fixture/config/zsh/functions"

new_case() {
  name="$1"
  home="${2:-$work/$1/home}"
  out="$work/$1/out"
  log="$work/$1/log"
  err="$work/$1/err"
  zdotdir=""
  audit=""
  mkdir -p "$home/.local/share/zinit/zinit.git" "$out"
  : >"$log"
  : >"$err"
  printf 'zinit() { :; }\n' >"$home/.local/share/zinit/zinit.git/zinit.zsh"
}

run_zsh() {
  local flags="$1" script="$2"
  if [ -n "$zdotdir" ]; then
    (cd "$cwd" && env -i HOME="$home" PATH="$base_path" TERM=dumb OUT="$out" ZDOTDIR="$zdotdir" zsh "$flags" -c "$script")
  else
    (cd "$cwd" && env -i HOME="$home" PATH="$base_path" TERM=dumb OUT="$out" zsh "$flags" -c "$script")
  fi
}

audit_fpath() {
  local dirs=() d
  audit="$work/$name/compaudit"
  while IFS= read -r d; do dirs+=("$d"); done <"$out/fpath"
  env -i PATH="$base_path" zsh -fc '
    fpath=("$@")
    autoload -Uz compaudit
    compaudit 2>/dev/null | while IFS= read -r d; do ls -ld -- "$d"; done
  ' zsh "${dirs[@]}" >"$audit" 2>&1 || true
}

probe() {
  run_zsh -i '
    print -r -- "${DOTFILES-__unset__}" >"$OUT/dotfiles"
    print -rl -- $path >"$OUT/path"
    print -rl -- $fpath >"$OUT/fpath"
  ' >>"$log" 2>"$err" || fail "$name: interactive zsh exited non-zero"
  [ -f "$out/dotfiles" ] || fail "$name: interactive zsh did not reach the probe"
  if [ -s "$err" ]; then
    audit_fpath
    fail "$name: interactive zsh startup wrote to stderr"
  fi
  run_zsh -du 'print -r -- "${DOTFILES-__unset__}" >"$OUT/dotfiles-nounset"' >>"$log" 2>"$err" \
    || fail "$name: zsh -du exited non-zero"
  [ ! -s "$err" ] || fail "$name: zsh -du (nounset) startup wrote to stderr"
  [ "$(cat "$out/dotfiles-nounset")" = "$(cat "$out/dotfiles")" ] \
    || fail "$name: DOTFILES differs between zsh -i and zsh -du"
  dotfiles="$(cat "$out/dotfiles")"
}

no_relative() {
  local entry
  while IFS= read -r entry; do
    case "$entry" in
      /*) ;;
      *) fail "$name: relative $1 entry [$entry]" ;;
    esac
  done <"$out/$1"
}

has_entry() {
  grep -qxF -- "$2" "$out/$1"
}

index_of() {
  grep -nxF -- "$1" "$out/path" | head -n 1 | cut -d: -f1
}

expect_unset() {
  [ "$dotfiles" = __unset__ ] || fail "$name: DOTFILES is [$dotfiles], want unset"
  no_relative path
  no_relative fpath
  local usr_bin bin
  usr_bin="$(index_of /usr/bin)"
  bin="$(index_of /bin)"
  [ -n "$usr_bin" ] && [ -n "$bin" ] && [ "$usr_bin" -lt "$bin" ] \
    || fail "$name: /bin was moved ahead of /usr/bin (an empty DOTFILES reached prepend_path)"
}

expect_root() {
  [ "$dotfiles" = "$1" ] || fail "$name: DOTFILES is [$dotfiles], want [$1]"
  has_entry path "$1/bin" || fail "$name: $1/bin is not on PATH"
  no_relative path
  no_relative fpath
}

copy_install() {
  env -i HOME="$home" PATH="$base_path" TERM=dumb bash "$repo/install.sh" copy >>"$log" 2>&1 \
    || fail "$name: install.sh copy exited non-zero"
  [ -f "$home/.zshenv" ] && [ ! -L "$home/.zshenv" ] || fail "$name: ~/.zshenv is not a plain file"
}

relative_link() {
  python3 -c 'import os, sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$1" "$2"
}

new_case copy
copy_install
probe
expect_unset
echo "ok: copy => DOTFILES unset, no relative PATH or fpath entry, /bin not prepended"

offtree="$work/offtree"
mkdir -p "$offtree/bin" "$offtree/config/zsh/functions"
: >"$offtree/config/zsh/.zshrc"
: >"$offtree/config/zsh/.zsh_functions"
new_case copy-offtree "$offtree/config/zsh"
copy_install
probe
expect_unset
has_entry path "$offtree/bin" && fail "$name: $offtree/bin is on PATH"
has_entry fpath "$offtree/config/zsh/functions" && fail "$name: $offtree/config/zsh/functions is on fpath"
echo "ok: copy-offtree (copied ~/.zshenv path ends in config/zsh/.zshenv) => DOTFILES unset, nothing from the outside tree"

new_case link-checkout
mkdir -p "$home/.config"
ln -s "$repo/config/zsh" "$home/.config/zsh"
ln -s "$repo/config/zsh/.zshenv" "$home/.zshenv"
probe
expect_root "$repo"
echo "ok: link-checkout => DOTFILES is this checkout, its bin/ on PATH"

for kind in absolute relative chain zdotdir; do
  new_case "fixture-$kind"
  mkdir -p "$home/.config"
  ln -s "$fixture/config/zsh" "$home/.config/zsh"
  case "$kind" in
    absolute) ln -s "$fixture/config/zsh/.zshenv" "$home/.zshenv" ;;
    relative)
      target="$(relative_link "$fixture/config/zsh/.zshenv" "$home")"
      case "$target" in /*) fail "$name: could not build a relative link" ;; esac
      ln -s "$target" "$home/.zshenv"
      ;;
    chain)
      ln -s "$fixture/config/zsh/.zshenv" "$home/.zshenv-hop"
      ln -s "$home/.zshenv-hop" "$home/.zshenv"
      ;;
    zdotdir) zdotdir="$fixture/config/zsh" ;;
  esac
  probe
  expect_root "$fixture"
  has_entry fpath "$fixture/config/zsh/functions" || fail "$name: $fixture/config/zsh/functions is not on fpath"
  echo "ok: fixture-$kind => DOTFILES is the tree, its bin/ on PATH and config/zsh/functions on fpath"
done

name=prepend_path
log="$work/prepend.log"
err=""
out_prepend="$(cd "$cwd" && env -i HOME="$work/empty-home" PATH="$base_path" zsh -f -c '
  source "$1/config/zsh/.zsh_functions"
  before="$PATH"
  prepend_path bin
  prepend_path ""
  prepend_path ./bin
  [[ "$PATH" == "$before" ]] && print -r -- unchanged || print -r -- "changed: $PATH"
  prepend_path "$PWD/bin"
  [[ "$path[1]" == "$PWD/bin" ]] && print -r -- absolute-added || print -r -- "absolute-missing: $PATH"
' zsh "$repo" 2>"$log")"
[ "$out_prepend" = "$(printf 'unchanged\nabsolute-added')" ] || fail "prepend_path: got [$out_prepend]"
echo "ok: prepend_path ignores relative and empty arguments, adds an absolute directory"

echo "all zshenv DOTFILES checks passed"
