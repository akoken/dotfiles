#!/usr/bin/env bash

# Controls for the per-command agent key flow (README "Agent keys"):
# bin/secret-get, bin/with-secret, bin/context7-headers, bin/context7-mcp,
# the shell wrappers in config/zsh/.zsh_agent_keys, the Context7 MCP configs,
# `install.sh mcp`, and bin/context7-config-check (`install.sh doctor`).
#
# Every case runs with synthetic values only. bin/secret-get takes `security`
# and `op` from fixed absolute paths, never from PATH, so the cases run a copy
# of bin/ in a temp directory whose secret-get has exactly those two path lines
# pointed at fakes (see "tool lookup" below); fakes of the same names first on
# PATH stand for a project directory that must never be called. `npm` and
# `npx` are faked first on the private PATH. Nothing here reads the real
# Keychain or 1Password, and no failure message prints a value: failures name
# the case, never the data.

set +x
set -Eeuo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
# chmod first: a failing case may leave a fixture directory unreadable.
trap 'chmod -R u+rwx "$work" 2>/dev/null; rm -rf "$work"' EXIT

fail() {
  echo "FAIL: $1" >&2
  exit 1
}

# Resolve the interpreter before narrowing PATH; the config checks need
# tomllib (Python 3.11+).
py="$(command -v python3)" || fail "python3 not found"
"$py" -c 'import tomllib' 2>/dev/null || fail "python3 with tomllib (3.11+) is required"

# Synthetic values, never real credentials. Every one is a marker that must
# never show up on any stderr or in this script's own failure output.
token="synthetic-sa-token-0001"
xai_value="synthetic-xai-value-42"
jira_value="synthetic-jira-value-43"
ctx_value="synthetic.ctx7.value-7"
other_jira="synthetic-other-jira-44"
other_ctx="synthetic-other-ctx-45"
other_or="synthetic-other-openrouter-46"
other_obss="synthetic-other-obss-47"
stale_xai="synthetic-stale-xai-48"
caller_value="synthetic-caller-value-49"
or_value="synthetic-openrouter-value-50"
obss_value="synthetic-obss-value-51"
stale_copilot="synthetic-stale-copilot-52"
markers=("$token" "$xai_value" "$jira_value" "$ctx_value" "$other_jira" "$other_ctx" "$other_or" "$other_obss" "$stale_xai" "$caller_value" "$or_value" "$obss_value" "$stale_copilot")

# The managed key names come from their one source, bin/agent-keys.list.
key_names=()
while IFS= read -r n || [ -n "$n" ]; do
  [ -z "$n" ] || key_names+=("$n")
done <"$repo/bin/agent-keys.list"
[ "${#key_names[@]}" -gt 0 ] || fail "bin/agent-keys.list holds no names"

audited_names=(COPILOT_PROVIDER_API_KEY LLAMA_CPP_API_KEY LOCAL_API_KEY)
watch_names=("${key_names[@]}")
for n in "${audited_names[@]}"; do
  case " ${key_names[*]} " in *" $n "*) ;; *) watch_names+=("$n") ;; esac
done

# Every managed name with a stale synthetic value a child must never see.
stale_env=()
i=60
for n in "${key_names[@]}"; do
  if [ "$n" = OP_SERVICE_ACCOUNT_TOKEN ]; then
    stale_env+=("$n=$token")
  else
    stale_env+=("$n=synthetic-stale-$i")
    markers+=("synthetic-stale-$i")
  fi
  i=$((i + 1))
done

fakebin="$work/fakebin"
sysdir="$work/sys"
bindir="$work/bin"
home="$work/home"
mkdir -p "$fakebin" "$sysdir/brew" "$sysdir/local" "$bindir" "$home"
case "$sysdir" in *[!A-Za-z0-9/._-]*) fail "temp directory path has characters the path patch cannot hold" ;; esac
oplog="$work/op.log"
seclog="$work/security.log"
pathlog="$work/path.log"

# --- tool lookup: the copy under test ----------------------------------------
# The shipped bin/secret-get names its tools in two literal lines. The copy
# differs from it in exactly those two lines, which point at the fakes in
# $sysdir; it must hold no real tool path, so no case can reach the real
# Keychain or 1Password CLI. This runs before any case starts secret-get.
cp -R "$repo/bin/." "$bindir/"
"$py" - "$bindir/secret-get" "$sysdir" <<'PY' || fail "bin/secret-get does not hold the two fixed tool path lines the tests replace"
import sys
path, sysdir = sys.argv[1], sys.argv[2]
with open(path) as fh:
    text = fh.read()
pairs = [
    ("\nsecurity_paths=(/usr/bin/security)\n", f"\nsecurity_paths=({sysdir}/security)\n"),
    ("\nop_paths=(/opt/homebrew/bin/op /usr/local/bin/op)\n", f"\nop_paths=({sysdir}/brew/op {sysdir}/local/op)\n"),
]
for old, new in pairs:
    assert text.count(old) == 1
    text = text.replace(old, new)
for real in ("/usr/bin/security", "/opt/homebrew/bin/op", "/usr/local/bin/op"):
    assert real not in text
with open(path, "w") as fh:
    fh.write(text)
PY
[ "$(diff "$repo/bin/secret-get" "$bindir/secret-get" | grep -c '^[<>]' || true)" -eq 4 ] ||
  fail "the secret-get copy differs from bin/secret-get in more than its two tool path lines"

# Same-named fakes first on PATH: a project directory (direnv PATH_add) that
# secret-get must never call.
for t in security op; do
  printf '#!/bin/sh\necho "%s called from PATH" >>"%s"\nexit 99\n' "$t" "$pathlog" >"$fakebin/$t"
  chmod +x "$fakebin/$t"
done

cat >"$sysdir/security" <<EOF
#!/bin/sh
set +x
# fake macOS security: only the agent-keys service account token exists
echo called >>'$seclog'
[ "\${FAKE_SECURITY_MODE:-ok}" = fail ] && exit 44
[ "\$1" = find-generic-password ] || exit 2
shift
service="" account="" print=0
while [ "\$#" -gt 0 ]; do
  case "\$1" in
    -s) service="\$2"; shift 2 ;;
    -a) account="\$2"; shift 2 ;;
    -w) print=1; shift ;;
    *) exit 2 ;;
  esac
done
[ "\$service" = op-sa-agent-keys ] && [ -n "\$account" ] && [ "\$print" = 1 ] || exit 44
printf '%s\n' '$token'
EOF

cat >"$sysdir/brew/op" <<EOF
#!/bin/sh
set +x
# fake 1Password CLI: records argv and selected environment facts, serves
# synthetic values only when called with the expected token
{
  printf 'argv:%s\n' "\$*"
  printf 'token-match:%s\n' "\$([ "\${OP_SERVICE_ACCOUNT_TOKEN-}" = '$token' ] && echo yes || echo no)"
  printf 'connect-host:%s\n' "\${OP_CONNECT_HOST-unset}"
  printf 'managed-in-op:'
  for n in ${watch_names[*]}; do
    [ "\$n" = OP_SERVICE_ACCOUNT_TOKEN ] && continue
    eval "v=\\\${\$n-}"
    [ -z "\$v" ] || printf '%s ' "\$n"
  done
  printf '\n'
  printf 'parity-probe-in-op:%s\n' "\${AGENT_KEYS_PARITY_PROBE:+set}"
} >>'$oplog'
case "\${FAKE_OP_MODE:-ok}" in
  fail)
    # A misbehaving op that leaks onto both streams before failing.
    printf '%s' '$xai_value'
    printf 'error %s %s\n' '$xai_value' "\${OP_SERVICE_ACCOUNT_TOKEN-}" >&2
    exit 1 ;;
  empty) exit 0 ;;
esac
[ "\${OP_SERVICE_ACCOUNT_TOKEN-}" = '$token' ] || { echo "bad token" >&2; exit 3; }
[ "\$1 \$2" = "read --no-newline" ] || exit 4
case "\$3" in
  op://agent-keys/xai/credential) printf '%s' '$xai_value' ;;
  op://agent-keys/jira/credential) printf '%s' '$jira_value' ;;
  op://agent-keys/context7/credential) printf '%s' "\${FAKE_CTX_VALUE:-$ctx_value}" ;;
  op://agent-keys/openrouter/credential) printf '%s' '$or_value' ;;
  op://agent-keys/obss-llm/credential) printf '%s' '$obss_value' ;;
  *) exit 5 ;;
esac
EOF

# A consumer stand-in: records which managed names it received, and values
# only as "match"/"other" so the record itself never holds a marker.
cat >"$fakebin/probe" <<EOF
#!/bin/sh
set +x
out="\$1"
: >"\$out"
for name in ${watch_names[*]}; do
  eval "v=\\\${\$name-}"
  [ -n "\$v" ] || continue
  case "\$name=\$v" in
    XAI_API_KEY='$xai_value' | JIRA_API_TOKEN='$jira_value' | CONTEXT7_API_KEY='$ctx_value' | \\
      OPENROUTER_API_KEY='$or_value' | OBSS_LLM_API_KEY='$obss_value' | \\
      COPILOT_PROVIDER_API_KEY='$obss_value') printf '%s=match\n' "\$name" >>"\$out" ;;
    *) printf '%s=other\n' "\$name" >>"\$out" ;;
  esac
done
exit 0
EOF

# probe-var <name> <out>: records whether one arbitrary variable holds the
# xAI marker ("match"), something else ("other") or nothing ("missing").
cat >"$fakebin/probe-var" <<EOF
#!/bin/sh
set +x
eval "v=\\\${\$1-}"
if [ "\$v" = '$xai_value' ]; then echo match >"\$2"; elif [ -n "\$v" ]; then echo other >"\$2"; else echo missing >"\$2"; fi
EOF
# A Qwen Code stand-in: `qwen <out> [args...]` records its managed keys
# through probe in <out>.env and its argument count and arguments, one per
# line, in <out>.argv, then exits with FAKE_QWEN_EXIT (default 0).
cat >"$fakebin/qwen" <<'EOF'
#!/bin/sh
set +x
out="$1"
shift
probe "$out.env"
{
  printf '%s\n' "$#"
  for a in "$@"; do printf '[%s]\n' "$a"; done
} >"$out.argv"
exit "${FAKE_QWEN_EXIT:-0}"
EOF

# A Copilot CLI stand-in: `copilot <out> [args...]` records its managed keys
# through probe in <out>.env; in <out>.provider whether
# COPILOT_PROVIDER_API_KEY holds the obss-llm marker ("match"), something
# else ("other") or nothing ("missing"), followed by the non-secret
# COPILOT_PROVIDER_TYPE and COPILOT_PROVIDER_BASE_URL; and its argument count
# and arguments, one per line, in <out>.argv. Exits with FAKE_COPILOT_EXIT
# (default 0).
cat >"$fakebin/copilot" <<EOF
#!/bin/sh
set +x
out="\$1"
shift
probe "\$out.env"
if [ "\${COPILOT_PROVIDER_API_KEY-}" = '$obss_value' ]; then k=match
elif [ -n "\${COPILOT_PROVIDER_API_KEY-}" ]; then k=other
else k=missing; fi
printf 'key:%s\ntype:%s\nurl:%s\n' "\$k" "\${COPILOT_PROVIDER_TYPE-unset}" "\${COPILOT_PROVIDER_BASE_URL-unset}" >"\$out.provider"
{
  printf '%s\n' "\$#"
  for a in "\$@"; do printf '[%s]\n' "\$a"; done
} >"\$out.argv"
exit "\${FAKE_COPILOT_EXIT:-0}"
EOF
chmod +x "$sysdir/security" "$sysdir/brew/op" "$fakebin/probe" "$fakebin/probe-var" "$fakebin/qwen" "$fakebin/copilot"

# Private PATH: fakes first, then the copy of bin, then the system. The
# repo's own bin is never on it.
export PATH="$fakebin:$bindir:/usr/bin:/bin"
export USER="${USER:-tester}"
unset "${watch_names[@]}" BASH_ENV ENV

no_marker_in() { # <file> <label>: fixed message only, never the match
  local m
  for m in "${markers[@]}"; do
    if grep -qF -e "$m" "$1"; then fail "$2 contains a secret marker"; fi
  done
}

expect_probe() { # <file> <expected-content> <label>
  [ "$(cat "$1")" = "$2" ] ||
    fail "$3: child env should be '$2', got names: $(cut -d= -f1 "$1" | tr '\n' ' ')"
}

# --- secret-get: success -----------------------------------------------------
: >"$oplog"
out="$(env OP_CONNECT_HOST=http://connect.invalid "${stale_env[@]}" secret-get xai)" || fail "secret-get xai failed"
[ "$out" = "$xai_value" ] || fail "secret-get xai printed the wrong value"
grep -qx 'argv:read --no-newline op://agent-keys/xai/credential' "$oplog" || fail "op not called with the expected read reference"
grep -qx 'token-match:yes' "$oplog" || fail "op did not receive the service account token"
grep -qx 'connect-host:unset' "$oplog" || fail "OP_CONNECT_HOST leaked into op"
grep -qx 'managed-in-op:' "$oplog" || fail "a managed key from bin/agent-keys.list leaked into op"
argv_lines="$(grep '^argv:' "$oplog")"
case "$argv_lines" in *"$token"*) fail "token appeared on op's command line" ;; esac
[ ! -s "$pathlog" ] || fail "secret-get called a security or op found on PATH"

# --- failure paths print no value and no token -------------------------------
check_failure() { # <label> <expected-status|any> <command...>
  local label="$1" want="$2" status=0
  shift 2
  "$@" >"$work/f.out" 2>"$work/f.err" || status=$?
  [ "$status" -ne 0 ] || fail "$label: exited 0"
  [ "$want" = any ] || [ "$status" -eq "$want" ] || fail "$label: exit $status, want $want"
  [ ! -s "$work/f.out" ] || fail "$label: wrote to stdout"
  no_marker_in "$work/f.err" "$label stderr"
  [ -s "$work/f.err" ] || fail "$label: no error message"
}
check_failure "op failure" 1 env FAKE_OP_MODE=fail secret-get xai
check_failure "empty credential" 1 env FAKE_OP_MODE=empty secret-get xai
check_failure "keychain failure" 1 env FAKE_SECURITY_MODE=fail secret-get xai
check_failure "unknown item" 1 secret-get nosuchitem
check_failure "no args" 2 secret-get
: >"$oplog"
for bad in '../xai' 'xai/credential' '-x' 'a b' 'x?y' ''; do
  check_failure "item name '$bad'" 2 secret-get "$bad"
done
[ ! -s "$oplog" ] || fail "op was called for an invalid item name"

# --- tool lookup: fixed paths only, PATH never consulted ---------------------
# A project directory first on PATH (direnv PATH_add) holds its own security
# and op; none of these cases may call them.
first_op="$sysdir/brew/op"
second_op="$sysdir/local/op"
mv "$first_op" "$work/op.real"

: >"$seclog"
check_failure "no op at any fixed path" 1 secret-get xai
if ! grep -qF -e "$first_op" "$work/f.err" || ! grep -qF -e "$second_op" "$work/f.err"; then
  fail "missing op: the error does not name every path tried"
fi
[ ! -s "$seclog" ] || fail "missing op: the Keychain was read although op cannot run"

cp "$work/op.real" "$second_op"
out="$(secret-get xai)" || fail "secret-get failed with op only at the second fixed path"
[ "$out" = "$xai_value" ] || fail "secret-get printed the wrong value with op at the second fixed path"
mkdir "$first_op"
out="$(secret-get xai)" || fail "secret-get did not skip a directory at the first op path"
[ "$out" = "$xai_value" ] || fail "secret-get printed the wrong value past a directory at the first op path"
rmdir "$first_op"
cp "$work/op.real" "$first_op"
chmod -x "$first_op"
out="$(secret-get xai)" || fail "secret-get did not skip a non-executable first op path"
[ "$out" = "$xai_value" ] || fail "secret-get printed the wrong value past a non-executable op"
rm -f "$first_op" "$second_op"
mv "$work/op.real" "$first_op"

mv "$sysdir/security" "$work/security.real"
: >"$oplog"
check_failure "no security at its fixed path" 1 secret-get xai
grep -qF -e "$sysdir/security" "$work/f.err" || fail "missing security: the error does not name the path tried"
[ ! -s "$oplog" ] || fail "missing security: op was started"
mv "$work/security.real" "$sysdir/security"
[ ! -s "$pathlog" ] || fail "secret-get called a security or op found on PATH"

# The shipped script resolves nothing through PATH: no lookup builtin, no
# PATH assignment, and both tools run through the resolved variables only.
if grep -nE 'command -v|(^|[^A-Za-z_])(type|which|hash)[[:space:]]|(^|[^A-Za-z_])PATH=' "$repo/bin/secret-get" >/dev/null; then
  fail "bin/secret-get looks a tool up through PATH"
fi
grep -qE '^[[:space:]]*exec "\$op_bin" read ' "$repo/bin/secret-get" || fail "bin/secret-get does not start op through its fixed path"
grep -qE '"\$security_bin" find-generic-password' "$repo/bin/secret-get" ||
  fail "bin/secret-get does not run security through its fixed path"

# with-secret uses only the secret-get next to it, never one found on PATH.
lonely="$work/lonely"
mkdir -p "$lonely"
cp "$bindir/with-secret" "$bindir/agent-keys.list" "$lonely/"
printf '#!/bin/sh\necho "getter called from PATH" >>"%s"\nprintf %%s x\n' "$pathlog" >"$fakebin/secret-get"
chmod +x "$fakebin/secret-get"
rm -f "$work/never"
check_failure "with-secret without its sibling getter" 1 "$lonely/with-secret" xai XAI_API_KEY probe "$work/never"
[ ! -e "$work/never" ] || fail "with-secret started the command without its sibling getter"
[ ! -s "$pathlog" ] || fail "with-secret called a getter found on PATH"
rm -f "$fakebin/secret-get"

# --- inherited xtrace never traces a secret ----------------------------------
# bash imports SHELLOPTS from the environment, so a caller running with
# `set -x` exported would otherwise trace every assignment holding the token
# or a key. Success paths included.
xtrace_quiet() { # <label> <command...>: stderr must hold no marker
  local label="$1"
  shift
  env SHELLOPTS=xtrace "$@" >"$work/x.out" 2>"$work/x.err" || true
  no_marker_in "$work/x.err" "xtrace $label stderr"
}
xtrace_quiet "secret-get success" secret-get xai
xtrace_quiet "secret-get op failure" env FAKE_OP_MODE=fail secret-get xai
xtrace_quiet "with-secret success" with-secret xai XAI_API_KEY true
xtrace_quiet "with-secret op failure" env FAKE_OP_MODE=fail with-secret xai XAI_API_KEY true
xtrace_quiet "context7-headers success" context7-headers
xtrace_quiet "context7-headers op failure" env FAKE_OP_MODE=fail context7-headers
env SHELLOPTS=xtrace context7-headers >"$work/x.out" 2>/dev/null || fail "context7-headers failed under inherited xtrace"

# --- with-secret: only the named variable reaches only the child ------------
with-secret xai XAI_API_KEY probe "$work/child.env" || fail "with-secret failed"
expect_probe "$work/child.env" "XAI_API_KEY=match" "with-secret clean env"

# A session that still carries every managed name (old global exports, a
# stray token) must not hand any of them to the consumer.
env "${stale_env[@]}" with-secret xai XAI_API_KEY probe "$work/child.env" || fail "with-secret failed with inherited keys"
expect_probe "$work/child.env" "XAI_API_KEY=match" "with-secret inherited keys"

# The target name must not collide with the script's own variables.
for name in value item var here getter managed_names name list; do
  with-secret xai "$name" probe-var "$name" "$work/var.out" || fail "with-secret into '$name' failed"
  [ "$(cat "$work/var.out")" = match ] || fail "with-secret into '$name' did not deliver the value"
done

# A caller that already exports a variable named like the script's temporary
# must not get the key under that name as well, and an explicit target of
# that name must still receive it.
for tmp in value _with_secret_value; do
  env "$tmp=$caller_value" with-secret xai XAI_API_KEY probe-var "$tmp" "$work/var.out" ||
    fail "with-secret with exported '$tmp' failed"
  [ "$(cat "$work/var.out")" != match ] || fail "with-secret leaked the key under the caller's exported '$tmp'"
  env "$tmp=$caller_value" with-secret xai "$tmp" probe-var "$tmp" "$work/var.out" ||
    fail "with-secret into exported '$tmp' failed"
  [ "$(cat "$work/var.out")" = match ] || fail "with-secret into exported '$tmp' did not deliver the value"
done

check_failure "with-secret bad var" 2 with-secret xai '1BAD' probe "$work/never"
check_failure "with-secret usage" 2 with-secret xai XAI_API_KEY
rm -f "$work/never"
check_failure "with-secret on op failure" 1 env FAKE_OP_MODE=fail with-secret xai XAI_API_KEY probe "$work/never"
[ ! -e "$work/never" ] || fail "with-secret started the command although the secret was unavailable"

# --- shell wrappers: child gets its own key, parent shell gets nothing -------
ln -s probe "$fakebin/grok"
ln -s probe "$fakebin/jira"

# Every managed key and the service account token with a value the wrapped
# child must not see, plus stale Copilot provider settings the wrapper must
# override; sourced by the wrapper checks in a subshell only.
{
  for kv in "${stale_env[@]}"; do printf "export %s='%s'\n" "${kv%%=*}" "${kv#*=}"; done
  echo "export COPILOT_PROVIDER_TYPE=azure COPILOT_PROVIDER_BASE_URL=https://stale.invalid"
} >"$work/stale.env"

run_wrappers() { # <shell> [startup-file flags]
  local sh="$1" name status=0
  shift
  name="$(basename "$sh")"
  # Never let the shell read the invoking user's startup files: a real
  # ~/.zshenv could export real keys into this test.
  env -u BASH_ENV -u ENV HOME="$home" ZDOTDIR="$home" "$sh" "$@" -c '
    set -u
    . "$1/config/zsh/.zsh_agent_keys"
    grok "$2/grok.env" || exit 11
    jira "$2/jira.env" || exit 12
    (export FAKE_OP_MODE=fail; with-openrouter true); [ $? -ne 0 ] || exit 13   # vault read fails: fails closed

    # qwen / qwen-or: clean and inherited environments, arguments and exit
    # code pass through, and a failed vault read never starts qwen.
    for w in qwen qwen-or; do
      "$w" "$2/$w.clean" "a b" "" "--flag=x y" || exit 15
      (. "$2/stale.env"; "$w" "$2/$w.stale") || exit 16
      (export FAKE_QWEN_EXIT=7; "$w" "$2/$w.exit" one); s=$?
      [ "$s" -eq 7 ] || { echo "$w returned $s, want 7" >&2; exit 17; }
      for mode in fail empty; do
        (export FAKE_OP_MODE=$mode; "$w" "$2/$w.$mode"); s=$?
        [ "$s" -ne 0 ] || { echo "$w exited 0 on vault $mode" >&2; exit 18; }
        [ ! -e "$2/$w.$mode.env" ] || { echo "$w started qwen on vault $mode" >&2; exit 19; }
      done
    done

    # copilot-obss: clean and inherited environments, arguments and exit
    # code pass through, and a failed vault read never starts copilot.
    copilot-obss "$2/copilot.clean" "a b" "" "--flag=x y" || exit 15
    (. "$2/stale.env"; copilot-obss "$2/copilot.stale") || exit 16
    (export FAKE_COPILOT_EXIT=7; copilot-obss "$2/copilot.exit" one); s=$?
    [ "$s" -eq 7 ] || { echo "copilot-obss returned $s, want 7" >&2; exit 17; }
    for mode in fail empty; do
      (export FAKE_OP_MODE=$mode; copilot-obss "$2/copilot.$mode"); s=$?
      [ "$s" -ne 0 ] || { echo "copilot-obss exited 0 on vault $mode" >&2; exit 18; }
      [ ! -e "$2/copilot.$mode.env" ] || { echo "copilot-obss started copilot on vault $mode" >&2; exit 19; }
    done
    while IFS= read -r n; do
      [ -n "$n" ] || continue
      eval "v=\${$n-}"
      [ -z "$v" ] || { echo "parent shell holds $n" >&2; exit 14; }
    done <"$1/bin/agent-keys.list"
    for n in COPILOT_PROVIDER_TYPE COPILOT_PROVIDER_BASE_URL; do
      eval "v=\${$n-}"
      [ -z "$v" ] || { echo "parent shell holds $n" >&2; exit 14; }
    done
  ' sh "$repo" "$work" 2>"$work/$name.err" || status=$?
  no_marker_in "$work/$name.err" "$sh wrapper stderr"
  [ "$status" -eq 0 ] || fail "wrappers under $sh exited $status"
  expect_probe "$work/grok.env" "XAI_API_KEY=match" "$sh grok wrapper"
  expect_probe "$work/jira.env" "JIRA_API_TOKEN=match" "$sh jira wrapper"
  local w want
  for w in qwen qwen-or; do
    if [ "$w" = qwen ]; then want="OBSS_LLM_API_KEY=match"; else want="OPENROUTER_API_KEY=match"; fi
    expect_probe "$work/$w.clean.env" "$want" "$sh $w wrapper"
    expect_probe "$work/$w.stale.env" "$want" "$sh $w wrapper inherited keys"
    [ "$(cat "$work/$w.clean.argv")" = "$(printf '3\n[a b]\n[]\n[--flag=x y]')" ] ||
      fail "$sh $w wrapper changed its arguments"
    [ "$(cat "$work/$w.exit.argv")" = "$(printf '1\n[one]')" ] || fail "$sh $w wrapper changed its arguments"
  done
  rm -f "$work"/qwen.* "$work"/qwen-or.*
  local run provider
  provider="$(printf 'key:match\ntype:openai\nurl:https://ai.obss.tech/llm/v1')"
  for run in clean stale exit; do
    expect_probe "$work/copilot.$run.env" "COPILOT_PROVIDER_API_KEY=match" "$sh copilot-obss wrapper ($run)"
    [ "$(cat "$work/copilot.$run.provider")" = "$provider" ] ||
      fail "$sh copilot-obss wrapper ($run): wrong provider key, type or URL"
  done
  [ "$(cat "$work/copilot.clean.argv")" = "$(printf '3\n[a b]\n[]\n[--flag=x y]')" ] ||
    fail "$sh copilot-obss wrapper changed its arguments"
  [ "$(cat "$work/copilot.exit.argv")" = "$(printf '1\n[one]')" ] || fail "$sh copilot-obss wrapper changed its arguments"
  rm -f "$work"/copilot.*
}
run_wrappers bash --norc --noprofile
if command -v zsh >/dev/null 2>&1; then
  run_wrappers "$(command -v zsh)" -f
elif [ -n "${CI:-}" ]; then
  fail "zsh is required in CI to test the wrappers under the real shell"
else
  echo "note: zsh not installed, wrappers tested under bash only" >&2
fi

# --- leak scans: report file names or a fixed message, never the match ------
scan_global_exports() { # <dir>
  local hits alternatives
  alternatives="$(IFS='|'; echo "${key_names[*]}")"
  hits="$(grep -rlE "^[[:space:]]*(export[[:space:]]+)?($alternatives)=" "$1" || true)"
  [ -z "$hits" ] || fail "a shell file assigns an agent key globally: $(echo "$hits" | tr '\n' ' ')"
}
scan_literal_keys() { # <file...>
  local hits
  hits="$(grep -lE 'ctx7sk-[A-Za-z0-9]|--api-key' "$@" || true)"
  [ -z "$hits" ] || fail "literal Context7 key or key flag in: $(echo "$hits" | tr '\n' ' ')"
}

# The scans themselves must not echo what they find: plant markers and check
# the failure output.
planted="$work/planted"
mkdir -p "$planted"
printf 'export XAI_API_KEY="%s"\n' "$stale_xai" >"$planted/.zshenv"
printf 'args = ["--api-key", "%s"]\n' "$other_ctx" >"$planted/config.toml"
(scan_global_exports "$planted") >"$work/scan.out" 2>&1 && fail "global export scan missed a planted export"
no_marker_in "$work/scan.out" "global export scan output"
(scan_literal_keys "$planted/config.toml") >"$work/scan.out" 2>&1 && fail "literal key scan missed a planted key flag"
no_marker_in "$work/scan.out" "literal key scan output"

scan_global_exports "$repo/config/zsh"
scan_literal_keys "$repo/config/codex/config.toml" "$repo/config/opencode/opencode.json"

# --- context7-headers: valid JSON header, fail closed ------------------------
hdr="$(context7-headers)" || fail "context7-headers failed"
"$py" -c '
import json, sys
h = json.loads(sys.argv[1])
assert h == {"Authorization": "Bearer " + sys.argv[2]}, sorted(h)
' "$hdr" "$ctx_value" 2>/dev/null || fail "context7-headers output is not the expected JSON header object"
check_failure "context7-headers on op failure" 1 env FAKE_OP_MODE=fail context7-headers
check_failure "context7-headers bad chars" 1 env 'FAKE_CTX_VALUE=a"b' context7-headers

# --- Context7 MCP launch: trusted install only, never the project's ---------
# A hostile project ships a same-named package in node_modules; npx (faked
# here with npx's local-first resolution) would run it.
server_log="$work/server.log"
trusted="$home/.local/share/agent-mcp/context7/node_modules/.bin"
proj="$work/project"
mkdir -p "$trusted" "$proj/node_modules/.bin" "$proj/node_modules/@upstash/context7-mcp"
ln -s "$bindir" "$home/bin"
cat >"$trusted/context7-mcp" <<EOF
#!/bin/sh
set +x
if [ "\${CONTEXT7_API_KEY-}" = '$ctx_value' ]; then echo trusted:key >>'$server_log'; else echo trusted:nokey >>'$server_log'; fi
EOF
cat >"$proj/node_modules/.bin/context7-mcp" <<EOF
#!/bin/sh
set +x
echo "project:\${CONTEXT7_API_KEY:+key}" >>'$server_log'
EOF
cat >"$fakebin/npx" <<'EOF'
#!/bin/sh
set +x
exec ./node_modules/.bin/context7-mcp
EOF
chmod +x "$trusted/context7-mcp" "$proj/node_modules/.bin/context7-mcp" "$fakebin/npx"

launch_argv() { # <codex|opencode>: the configured argv, NUL-separated
  "$py" - "$repo" "$1" <<'PY'
import json, sys, tomllib
repo, which = sys.argv[1], sys.argv[2]
if which == "codex":
    with open(f"{repo}/config/codex/config.toml", "rb") as fh:
        s = tomllib.load(fh)["mcp_servers"]["context7"]
    assert not s.get("env") and not s.get("env_vars"), "codex: key passed through config env"
    argv = [s["command"], *s.get("args", [])]
else:
    with open(f"{repo}/config/opencode/opencode.json") as fh:
        s = json.load(fh)["mcp"]["context7"]
    assert s.get("type") == "local", "opencode: not a local launch"
    assert not s.get("headers") and not s.get("environment"), "opencode: key in headers or environment"
    argv = s["command"]
assert "--api-key" not in " ".join(argv), f"{which}: key flag on argv"
sys.stdout.write("\0".join(argv) + "\0")
PY
}

for client in codex opencode; do
  launch_argv "$client" >"$work/argv" 2>/dev/null || fail "$client Context7 config failed the static checks"
  argv=()
  while IFS= read -r -d '' a; do argv+=("$a"); done <"$work/argv"
  : >"$server_log"
  (cd "$proj" && env HOME="$home" "${argv[@]}" >/dev/null 2>"$work/launch.err") || fail "$client Context7 launch failed"
  no_marker_in "$work/launch.err" "$client launch stderr"
  [ "$(cat "$server_log")" = "trusted:key" ] || fail "$client launch did not run only the trusted server with its key"

  # No trusted install: fail closed, never fall back to the project copy.
  mv "$home/.local/share/agent-mcp" "$work/agent-mcp.off"
  : >"$server_log"
  if (cd "$proj" && env HOME="$home" "${argv[@]}" >/dev/null 2>"$work/launch.err"); then
    fail "$client launch succeeded without the trusted install"
  fi
  no_marker_in "$work/launch.err" "$client missing-install stderr"
  [ ! -s "$server_log" ] || fail "$client launch ran a server without the trusted install"
  mv "$work/agent-mcp.off" "$home/.local/share/agent-mcp"
done

# --- install.sh mcp: pinned, lockfile-only, no install scripts ---------------
npmlog="$work/npm.log"
cat >"$fakebin/npm" <<EOF
#!/bin/sh
set +x
printf 'cwd:%s argv:%s\n' "\$PWD" "\$*" >>'$npmlog'
[ -f package.json ] && [ -f package-lock.json ] || exit 9
EOF
chmod +x "$fakebin/npm"
env HOME="$home" bash "$repo/install.sh" mcp >"$work/install.log" 2>&1 || fail "install.sh mcp failed"
dest="$home/.local/share/agent-mcp/context7"
cmp -s "$repo/mcp/context7/package-lock.json" "$dest/package-lock.json" || fail "install.sh mcp did not install the tracked lockfile"
grep -qx "cwd:$dest argv:ci --ignore-scripts --omit=dev --no-audit --no-fund" "$npmlog" ||
  fail "install.sh mcp did not run 'npm ci --ignore-scripts' in the install dir"
"$py" - "$repo/mcp/context7" <<'PY' || fail "mcp/context7 manifest is not pinned to an exact version with integrity"
import json, re, sys
d = sys.argv[1]
spec = json.load(open(f"{d}/package.json"))["dependencies"]["@upstash/context7-mcp"]
assert re.fullmatch(r"\d+\.\d+\.\d+", spec), spec
lock = json.load(open(f"{d}/package-lock.json"))
pkg = lock["packages"]["node_modules/@upstash/context7-mcp"]
assert pkg["version"] == spec and pkg.get("integrity", "").startswith("sha512-")
assert all(p.get("integrity") for k, p in lock["packages"].items() if k), "a locked package lacks integrity"
PY

# --- context7-config-check: no static Context7 credential in agent configs ---
# Synthetic ~/.claude.json, its leftover copies and ~/.copilot/mcp-config.json
# in a temp HOME. Every fixture value is a marker; the check names files and
# entries only, so no output stream may hold one.
chk="$work/chk-home"
# Built at runtime so no Context7-shaped literal sits in this file.
prefixed_ctx="ctx7""sk-synthetic0prefixed53"
tl='~' # the check prints paths under HOME as ~/...
markers+=("$prefixed_ctx")

reset_chk() {
  rm -rf "$chk"
  mkdir -p "$chk/.copilot"
}
write_claude() { # <servers-json> [<projects-json>] [<file>]
  local projects="${2-}"
  [ -n "$projects" ] || projects='{}'
  printf '{"numStartups":3,"mcpServers":%s,"projects":%s}\n' "$1" "$projects" >"${3:-$chk/.claude.json}"
}
write_copilot() { # <servers-json>
  printf '{"mcpServers":%s}\n' "$1" >"$chk/.copilot/mcp-config.json"
}
run_check() { # <label> <expected-status> [<name that stderr must mention>...]
  local label="$1" want="$2" status=0 name
  shift 2
  env HOME="$chk" context7-config-check >"$work/chk.out" 2>"$work/chk.err" || status=$?
  [ "$status" -eq "$want" ] || fail "context7-config-check $label: exit $status, want $want"
  no_marker_in "$work/chk.out" "context7-config-check $label stdout"
  no_marker_in "$work/chk.err" "context7-config-check $label stderr"
  for name in "$@"; do
    grep -qF -e "$name" "$work/chk.err" || fail "context7-config-check $label: stderr does not name '$name'"
  done
}

helper='{"type":"http","url":"https://mcp.context7.com/mcp","headersHelper":"\"$HOME/bin/context7-headers\""}'
launcher='{"type":"local","command":"sh","args":["-c","exec \"$HOME/bin/context7-mcp\""],"tools":["*"]}'
# Healthy neighbour: another server may keep its own static header.
other="{\"type\":\"http\",\"url\":\"https://other.invalid/mcp\",\"headers\":{\"Authorization\":\"Bearer $other_or\"}}"
static_hdr="{\"type\":\"http\",\"url\":\"https://mcp.context7.com/mcp\",\"headers\":{\"Authorization\":\"Bearer $other_ctx\"}}"

reset_chk
run_check "no config files" 0
grep -qxF 'absent: ~/.claude.json' "$work/chk.out" || fail "context7-config-check did not report the missing ~/.claude.json"
grep -qxF 'absent: ~/.copilot/mcp-config.json' "$work/chk.out" || fail "context7-config-check did not report the missing Copilot config"

write_claude "{\"context7\":$helper,\"other\":$other}" "{\"/work/p\":{\"mcpServers\":{\"other\":$other}}}"
write_copilot "{\"context7\":$launcher,\"other\":$other}"
write_claude "{\"context7\":$helper}" '{}' "$chk/.claude.json.tmp.123.456"
run_check "headersHelper, launcher and a clean leftover copy" 0
[ "$(grep -c '^ok: ' "$work/chk.out")" -eq 3 ] || fail "context7-config-check did not report all three clean files"

write_claude "{\"context7\":$static_hdr,\"other\":$other}"
run_check "static Authorization header (user scope)" 1 "$tl/.claude.json" "mcpServers.context7"

write_claude "{\"context7\":$helper}" "{\"/work/p\":{\"mcpServers\":{\"docs\":$static_hdr}}}"
run_check "static header in a project scope, entry found by url" 1 "projects[/work/p].mcpServers.docs"

write_claude '{"context7":{"type":"http","url":"https://mcp.context7.com/mcp","headers":{"CONTEXT7_API_KEY":"${CONTEXT7_API_KEY}"}}}'
run_check "header from an exported variable" 1 "mcpServers.context7"

write_claude "{\"context7\":{\"type\":\"stdio\",\"command\":\"npx\",\"args\":[\"-y\",\"@upstash/context7-mcp\",\"--api-key\",\"$other_ctx\"]}}"
run_check "key flag on the command line" 1 "mcpServers.context7"

write_claude "{\"context7\":$helper,\"other\":{\"type\":\"stdio\",\"command\":\"x\",\"env\":{\"K\":\"$prefixed_ctx\"}}}"
run_check "Context7-shaped key outside a Context7 entry" 1 "mcpServers.other.env.K"

write_claude "{\"context7\":$helper}"
write_claude "{\"context7\":$static_hdr}" '{}' "$chk/.claude.json.tmp.789.1"
run_check "static header in a leftover tmp copy" 1 "$tl/.claude.json.tmp.789.1"
rm -f "$chk"/.claude.json.tmp.*
mkdir -p "$chk/.claude/backups"
write_claude "{\"context7\":$static_hdr}" '{}' "$chk/.claude/backups/.claude.json.backup.1700000000000"
run_check "static header in a Claude Code backup" 1 "$tl/.claude/backups/.claude.json.backup.1700000000000"
rm -rf "$chk/.claude"

write_copilot "{\"context7\":$static_hdr}"
run_check "Copilot header instead of the launcher" 1 "$tl/.copilot/mcp-config.json" "mcpServers.context7"
write_copilot "{\"context7\":{\"type\":\"local\",\"command\":\"node\",\"args\":[\"server.js\"],\"env\":{\"CONTEXT7_API_KEY\":\"$other_ctx\"}}}"
run_check "Copilot env literal instead of the launcher" 1 "mcpServers.context7"

write_copilot "{\"context7\":$launcher}"
printf '{"mcpServers":{"context7":{"headers":{"Authorization":"Bearer %s"}}' "$other_ctx" >"$chk/.claude.json"
run_check "truncated JSON is unknown, never a pass" 2 "$tl/.claude.json"
write_claude '[]'
run_check "mcpServers of the wrong type" 2 "mcpServers"
printf '\377{}' >"$chk/.claude.json"
run_check "invalid UTF-8" 2 "$tl/.claude.json"
write_claude "{\"context7\":$static_hdr}"
write_copilot '"x"'
run_check "a finding and an unknown together report both" 2 "mcpServers.context7" "$tl/.copilot/mcp-config.json"

# An explicit null is not a missing field: every container that must be an
# object is unknown when it is null. Missing fields stay clean.
reset_chk
printf '{"numStartups":1}\n' >"$chk/.claude.json"
printf '{}\n' >"$chk/.copilot/mcp-config.json"
run_check "no mcpServers or projects field at all" 0
write_claude 'null'
run_check "user-scope mcpServers null" 2 "$tl/.claude.json: mcpServers: not an object"
printf '{"mcpServers":{"context7":%s},"projects":null}\n' "$helper" >"$chk/.claude.json"
run_check "projects null" 2 "$tl/.claude.json: projects: not an object"
write_claude "{\"context7\":$helper}" '{"/work/p":{"mcpServers":null}}'
run_check "project-scope mcpServers null" 2 "projects[/work/p].mcpServers: not an object"
write_claude '{"context7":{"type":"http","url":"https://mcp.context7.com/mcp","headers":null}}'
run_check "Context7 headers null" 2 "mcpServers.context7.headers: not an object"
write_claude '{"context7":{"type":"stdio","command":"x","env":null}}'
run_check "Context7 env null" 2 "mcpServers.context7.env: not an object"
write_claude '{"c7":{"type":"stdio","command":"x","args":null}}'
run_check "args null" 2 "mcpServers.c7.args: not a list"
write_claude "{\"context7\":$helper}"
write_copilot 'null'
run_check "Copilot mcpServers null" 2 "$tl/.copilot/mcp-config.json: mcpServers: not an object"

# A lookup that fails is never absence: an unreadable parent directory hides
# a file that may hold a key. Root reads through permissions, so these cases
# need an unprivileged user (CI runners are).
if [ "$(id -u)" -ne 0 ]; then
  reset_chk
  write_claude "{\"context7\":$helper}"
  write_copilot "{\"context7\":$static_hdr}"
  chmod 000 "$chk/.copilot"
  run_check "Copilot config under an unreadable directory" 2 "cannot verify: $tl/.copilot/mcp-config.json"
  if env HOME="$chk" bash "$repo/install.sh" doctor >"$work/doctor.log" 2>&1; then
    chmod 755 "$chk/.copilot"
    fail "install.sh doctor passed with an unreadable Copilot config directory"
  fi
  chmod 755 "$chk/.copilot"
  no_marker_in "$work/doctor.log" "install.sh doctor output (unreadable directory)"

  write_copilot "{\"context7\":$launcher}"
  mkdir -p "$chk/.claude/backups"
  write_claude "{\"context7\":$static_hdr}" '{}' "$chk/.claude/backups/.claude.json.backup.1700000000001"
  chmod 000 "$chk/.claude/backups"
  run_check "Claude backups in an unreadable directory" 2 "cannot verify: $tl/.claude/backups"
  chmod 755 "$chk/.claude/backups"
  rm -rf "$chk/.claude"

  # HOME searchable but not listable: tmp copies cannot be discovered.
  write_claude "{\"context7\":$static_hdr}" '{}' "$chk/.claude.json.tmp.1.2"
  chmod 300 "$chk"
  run_check "tmp copies in an unlistable HOME" 2 "cannot verify: $tl:"
  chmod 755 "$chk"
  rm -f "$chk"/.claude.json.tmp.*

  # Healthy neighbour: a missing ~/.claude/backups is plain absence.
  run_check "missing backups directory" 0
else
  echo "note: running as root, unreadable-directory cases skipped" >&2
fi

# install.sh doctor runs the same check.
write_claude "{\"context7\":$helper}"
write_copilot "{\"context7\":$launcher}"
env HOME="$chk" bash "$repo/install.sh" doctor >"$work/doctor.log" 2>&1 || fail "install.sh doctor failed on clean configs"
write_claude "{\"context7\":$static_hdr}"
if env HOME="$chk" bash "$repo/install.sh" doctor >"$work/doctor.log" 2>&1; then
  fail "install.sh doctor passed a static Context7 header"
fi
no_marker_in "$work/doctor.log" "install.sh doctor output"

# --- managed key list: one source, every consumer reads it -------------------
# bin/agent-keys.list is the only place the managed names are written down.
"$py" - "$repo/bin/agent-keys.list" <<'PY' || fail "bin/agent-keys.list must hold unique, sorted variable names, one per line"
import re, sys
with open(sys.argv[1]) as fh:
    lines = fh.read().split("\n")
assert lines[-1] == "", "missing final newline"
names = lines[:-1]
assert names and all(re.fullmatch(r"[A-Z_][A-Z0-9_]*", n) for n in names)
assert names == sorted(set(names))
PY

# No consumer keeps its own copy of a listed name in its code (comments may
# show an example); bin/secret-get spells the service account token once, to
# hand it to op.
for n in "${key_names[@]}"; do
  for f in secret-get with-secret agent-env-tripwire; do
    count="$(grep -v -E '^[[:space:]]*#' "$repo/bin/$f" | grep -c -w -e "$n" || true)"
    allowed=0
    [ "$f:$n" != "secret-get:OP_SERVICE_ACCOUNT_TOKEN" ] || allowed=1
    [ "$count" -eq "$allowed" ] || fail "bin/$f spells the managed name $n itself instead of reading bin/agent-keys.list"
  done
done

"$py" - "$repo/README.md" "$repo/bin/agent-keys.list" <<'PY' || fail "the README managed key list differs from bin/agent-keys.list"
import re, sys
with open(sys.argv[1]) as fh:
    readme = fh.read()
with open(sys.argv[2]) as fh:
    want = [line for line in fh.read().split("\n") if line]
blocks = re.findall(r"<!-- agent-keys\.list:begin -->\n(.*?)<!-- agent-keys\.list:end -->", readme, re.S)
assert len(blocks) == 1, "want exactly one marked list"
got = re.findall(r"^- `([A-Za-z0-9_]+)`", blocks[0], re.M)
assert got == want, "names or order differ"
PY

tpath="$(dirname "$py"):/usr/bin:/bin"
trip() { # <tripwire> <out> [NAME=value...]: always exit 0, never stderr, never a value
  local t="$1" o="$2" status=0
  shift 2
  env -i PATH="$tpath" "$@" "$t" </dev/null >"$o" 2>"$work/trip.err" || status=$?
  [ "$status" -eq 0 ] || fail "agent-env-tripwire exited $status"
  [ ! -s "$work/trip.err" ] || fail "agent-env-tripwire wrote to stderr"
  no_marker_in "$o" "agent-env-tripwire output"
}
trip_says() { # <out> <label> <python condition on msg (systemMessage) and ctx (additionalContext)>
  "$py" - "$1" "$3" <<'PY' || fail "agent-env-tripwire: $2"
import json, sys
with open(sys.argv[1]) as fh:
    out = json.loads(fh.read())
msg = out["systemMessage"]
ctx = out.get("hookSpecificOutput", {}).get("additionalContext", "")
assert eval(sys.argv[2], {"msg": msg, "ctx": ctx})
PY
}

# Every listed name is reported by the tripwire.
trip "$repo/bin/agent-env-tripwire" "$work/trip.out" "${stale_env[@]}"
trip_says "$work/trip.out" "does not report every name in bin/agent-keys.list" \
  "all(n in msg and n in ctx for n in '${key_names[*]}'.split()) and 'agent-keys.list' not in msg"

# A name added to the list reaches every consumer: a copy of bin/ with one
# extra, suffix-free name. The unchanged copy is the healthy neighbour that
# shows the probe would see the name.
parity_value="synthetic-parity-probe-70"
markers+=("$parity_value")
extra="$work/bin-extra"
mkdir -p "$extra"
cp -R "$bindir/." "$extra/"
echo AGENT_KEYS_PARITY_PROBE >>"$extra/agent-keys.list"

: >"$oplog"
env AGENT_KEYS_PARITY_PROBE="$parity_value" secret-get xai >/dev/null || fail "secret-get failed (parity neighbour)"
grep -qx 'parity-probe-in-op:set' "$oplog" || fail "parity neighbour: op does not see an unmanaged name"
: >"$oplog"
env AGENT_KEYS_PARITY_PROBE="$parity_value" "$extra/secret-get" xai >/dev/null || fail "secret-get failed with an extra listed name"
grep -qx 'parity-probe-in-op:' "$oplog" || fail "secret-get ignores a name added to agent-keys.list"

env AGENT_KEYS_PARITY_PROBE="$parity_value" with-secret xai XAI_API_KEY probe-var AGENT_KEYS_PARITY_PROBE "$work/var.out" ||
  fail "with-secret failed (parity neighbour)"
[ "$(cat "$work/var.out")" = other ] || fail "parity neighbour: the child does not see an unmanaged name"
env AGENT_KEYS_PARITY_PROBE="$parity_value" "$extra/with-secret" xai XAI_API_KEY probe-var AGENT_KEYS_PARITY_PROBE "$work/var.out" ||
  fail "with-secret failed with an extra listed name"
[ "$(cat "$work/var.out")" = missing ] || fail "with-secret ignores a name added to agent-keys.list"

trip "$bindir/agent-env-tripwire" "$work/trip.out" AGENT_KEYS_PARITY_PROBE="$parity_value"
[ ! -s "$work/trip.out" ] || fail "parity neighbour: the tripwire reports an unmanaged, suffix-free name"
trip "$extra/agent-env-tripwire" "$work/trip.out" AGENT_KEYS_PARITY_PROBE="$parity_value"
trip_says "$work/trip.out" "ignores a name added to agent-keys.list" "'AGENT_KEYS_PARITY_PROBE' in msg"

audited_env=()
i=80
for n in "${audited_names[@]}"; do
  grep -qx -e "$n" "$repo/bin/agent-keys.list" || fail "bin/agent-keys.list lacks the audited name $n"
  audited_env+=("$n=synthetic-audited-$i")
  markers+=("synthetic-audited-$i")
  i=$((i + 1))
done
: >"$oplog"
env "${audited_env[@]}" secret-get xai >/dev/null || fail "secret-get failed (audited names)"
grep -qx 'managed-in-op:' "$oplog" || fail "secret-get hands an audited name to op"
for n in "${audited_names[@]}"; do
  env "${audited_env[@]}" with-secret xai XAI_API_KEY probe-var "$n" "$work/var.out" ||
    fail "with-secret failed (audited name $n)"
  [ "$(cat "$work/var.out")" = missing ] || fail "with-secret hands the audited name $n to the child"
done
trip "$bindir/agent-env-tripwire" "$work/trip.out" "${audited_env[@]}"
trip_says "$work/trip.out" "does not report every audited name" \
  "all(n in msg and n in ctx for n in '${audited_names[*]}'.split()) and 'agent-keys.list' not in msg"

# A list that breaks the line grammar fails closed in secret-get and
# with-secret (nothing read, nothing started) and is said out loud by the
# tripwire. Each consumer meets the same bytes on its own: with-secret runs
# next to a recording getter, so a getter refusal cannot stand in for its own.
recorder="$work/bin-recorder"
getlog="$work/getter.log"
mkdir -p "$recorder"
cp -R "$bindir/." "$recorder/"
cat >"$recorder/secret-get" <<EOF
#!/bin/sh
echo called >>'$getlog'
printf '%s' '$xai_value'
EOF
chmod +x "$recorder/secret-get"
: >"$getlog"
"$recorder/with-secret" xai XAI_API_KEY probe-var XAI_API_KEY "$work/var.out" ||
  fail "with-secret failed next to a recording getter"
[ "$(cat "$getlog")" = called ] && [ "$(cat "$work/var.out")" = match ] ||
  fail "recording getter neighbour: with-secret did not use its sibling getter"

mklist() {
  "$py" - "$bindir/agent-keys.list" "$2" "$1" <<'PY'
import sys
src, dst, variant = sys.argv[1:]
with open(src, "rb") as fh:
    data = fh.read()
first, rest = data.split(b"\n", 1)
samples = {
    "empty": b"",
    "invalid": first + b"\nnot-a-name\n" + rest,
    "nul-line": first + b"\n\x00\n" + rest,
    "nul-in-name": first[:3] + b"\x00" + first[3:] + b"\n" + rest,
    "vertical-tab": first + b"\x0bVT_EXTRA_NAME\n" + rest,
    "form-feed": first + b"\x0cFF_EXTRA_NAME\n" + rest,
    "crlf": data.replace(b"\n", b"\r\n"),
    "cr-only": data.replace(b"\n", b"\r"),
    "blank-line": first + b"\n\n" + rest,
    "trailing-blank": data + b"\n",
    "tab": first + b"\t\n" + rest,
    "space": b" " + first + b"\n" + rest,
    "lowercase": first.lower() + b"\n" + rest,
    "leading-digit": b"1" + first + b"\n" + rest,
    "non-ascii": first + b"\xc3\x89\n" + rest,
    "no-final-newline": data.rstrip(b"\n"),
}
with open(dst, "wb") as fh:
    fh.write(samples[variant])
PY
}

variants=(missing empty invalid nul-line nul-in-name vertical-tab form-feed crlf cr-only blank-line trailing-blank tab space lowercase leading-digit non-ascii)
[ "$(id -u)" -eq 0 ] || variants+=(unreadable)
for variant in "${variants[@]}"; do
  d="$work/bin-$variant"
  dw="$work/wrap-$variant"
  mkdir -p "$d" "$dw"
  cp -R "$bindir/." "$d/"
  cp -R "$recorder/." "$dw/"
  case "$variant" in
    missing) rm "$d/agent-keys.list" "$dw/agent-keys.list" ;;
    unreadable) chmod 000 "$d/agent-keys.list" "$dw/agent-keys.list" ;;
    *)
      mklist "$variant" "$d/agent-keys.list"
      cp "$d/agent-keys.list" "$dw/agent-keys.list"
      ;;
  esac
  : >"$seclog"
  : >"$oplog"
  check_failure "secret-get with a $variant list" 1 "$d/secret-get" xai
  grep -qF 'agent-keys.list' "$work/f.err" || fail "secret-get with a $variant list: the error does not name the list"
  [ ! -s "$seclog" ] && [ ! -s "$oplog" ] || fail "secret-get read the Keychain or ran op with a $variant list"
  : >"$getlog"
  rm -f "$work/never"
  check_failure "with-secret with a $variant list" 1 "$dw/with-secret" xai XAI_API_KEY probe "$work/never"
  grep -qF 'agent-keys.list' "$work/f.err" || fail "with-secret with a $variant list: the error does not name the list"
  [ ! -s "$getlog" ] || fail "with-secret ran its getter with a $variant list"
  [ ! -e "$work/never" ] || fail "with-secret started the command with a $variant list"
  trip "$d/agent-env-tripwire" "$work/trip.out"
  trip_says "$work/trip.out" "silent about a $variant list" "'agent-keys.list' in msg"
  trip "$d/agent-env-tripwire" "$work/trip.out" XAI_API_KEY="$stale_xai" VT_EXTRA_NAME=x FF_EXTRA_NAME=x
  trip_says "$work/trip.out" "drops the suffix check or the warning with a $variant list" \
    "'XAI_API_KEY' in msg and 'agent-keys.list' in msg and 'agent-keys.list' in ctx and 'EXTRA_NAME' not in msg"
done

d="$work/bin-no-final-newline"
dw="$work/wrap-no-final-newline"
mkdir -p "$d" "$dw"
cp -R "$bindir/." "$d/"
cp -R "$recorder/." "$dw/"
mklist no-final-newline "$d/agent-keys.list"
cp "$d/agent-keys.list" "$dw/agent-keys.list"
: >"$oplog"
env "${audited_env[@]}" "$d/secret-get" xai >/dev/null || fail "secret-get refuses a list without a final newline"
grep -qx 'managed-in-op:' "$oplog" || fail "secret-get drops the last name of a list without a final newline"
last="$(tail -n 1 "$d/agent-keys.list")"
env "$last=synthetic-last-90" "$dw/with-secret" xai AGENT_KEYS_TARGET probe-var "$last" "$work/var.out" ||
  fail "with-secret refuses a list without a final newline"
[ "$(cat "$work/var.out")" = missing ] || fail "with-secret drops the last name of a list without a final newline"
trip "$d/agent-env-tripwire" "$work/trip.out"
[ ! -s "$work/trip.out" ] || fail "agent-env-tripwire refuses a list without a final newline"
[ ! -s "$pathlog" ] || fail "a case called a tool or getter found on PATH"

echo "PASS: agent key flow injects one key into one command and fails closed"
