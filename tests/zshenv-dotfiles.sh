#!/usr/bin/env bash

set -Eeuo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
work="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$work"' EXIT
base_path=/usr/bin:/bin:/usr/sbin:/sbin

fail() {
  echo "FAIL: $1" >&2
  [ -n "${log:-}" ] && [ -f "$log" ] && sed 's/^/  log: /' "$log" >&2
  exit 1
}

command -v zsh >/dev/null || fail "zsh is required"

cwd="$work/cwd"
mkdir -p "$cwd/bin" "$cwd/config/zsh/functions"

new_case() {
  home="$work/$1/home"
  out="$work/$1/out"
  log="$work/$1/log"
  mkdir -p "$home/.local/share/zinit/zinit.git" "$out"
  printf 'zinit() { :; }\n' >"$home/.local/share/zinit/zinit.git/zinit.zsh"
}

probe() {
  (cd "$cwd" && env -i HOME="$home" PATH="$base_path" TERM=dumb OUT="$out" zsh -i -c '
    print -r -- "${DOTFILES-__unset__}" >"$OUT/dotfiles"
    print -rl -- $path >"$OUT/path"
    print -rl -- $fpath >"$OUT/fpath"
  ' >>"$log" 2>&1) || true
  [ -f "$out/dotfiles" ] || fail "$1: interactive zsh did not reach the probe"
}

no_relative() {
  local list="$1" name="$2" entry
  while IFS= read -r entry; do
    case "$entry" in
      /*) ;;
      *) fail "$3: relative $name entry [$entry]" ;;
    esac
  done <"$out/$list"
}

index_of() {
  grep -nxF -- "$1" "$out/path" | head -n 1 | cut -d: -f1
}

new_case copy
env -i HOME="$home" PATH="$base_path" TERM=dumb bash "$repo/install.sh" copy >"$log" 2>&1 \
  || fail "install.sh copy exited non-zero"
[ -f "$home/.zshenv" ] && [ ! -L "$home/.zshenv" ] || fail "copy: ~/.zshenv is not a plain file"
probe copy
dotfiles="$(cat "$out/dotfiles")"
case "$dotfiles" in
  __unset__ | /*) ;;
  *) fail "copy: DOTFILES is [$dotfiles], want unset or absolute" ;;
esac
no_relative path PATH copy
no_relative fpath fpath copy
usr_bin="$(index_of /usr/bin)"
bin="$(index_of /bin)"
[ -n "$usr_bin" ] && [ -n "$bin" ] && [ "$usr_bin" -lt "$bin" ] \
  || fail "copy: /bin was moved ahead of /usr/bin (an empty DOTFILES reached prepend_path)"
echo "ok: copy => DOTFILES [$dotfiles], no relative PATH or fpath entry, /bin not prepended"

for kind in absolute relative; do
  new_case "link-$kind"
  mkdir -p "$home/.config"
  ln -s "$repo/config/zsh" "$home/.config/zsh"
  if [ "$kind" = absolute ]; then
    ln -s "$repo/config/zsh/.zshenv" "$home/.zshenv"
  else
    target="$(python3 -c 'import os, sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$repo/config/zsh/.zshenv" "$home")"
    case "$target" in /*) fail "link-relative: could not build a relative link" ;; esac
    ln -s "$target" "$home/.zshenv"
  fi
  probe "link-$kind"
  dotfiles="$(cat "$out/dotfiles")"
  [ "$dotfiles" = "$repo" ] || fail "link-$kind: DOTFILES is [$dotfiles], want [$repo]"
  [ -n "$(index_of "$repo/bin")" ] || fail "link-$kind: $repo/bin is not on PATH"
  no_relative path PATH "link-$kind"
  no_relative fpath fpath "link-$kind"
  echo "ok: link-$kind => DOTFILES is the checkout, its bin/ on PATH, no relative entry"
done

log="$work/prepend.log"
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
