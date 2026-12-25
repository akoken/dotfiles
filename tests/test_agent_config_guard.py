"""Decision table for bin/agent-config-guard (PreToolUse file-write guard).

The guard runs only in firstmate worker sessions (FM_TASK_ID set) and refuses
Write, Edit, MultiEdit and NotebookEdit calls on active agent configuration
unless the task brief holds an FM-GRANT v1 agent-config line for that exact
file and operation. Everything happens in a temporary directory with a
synthetic HOME and FM_HOME; nothing reads or writes the real ones.
"""

import importlib.machinery
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

GUARD = pathlib.Path(
    os.environ.get("AGENT_CONFIG_GUARD_UNDER_TEST")
    or pathlib.Path(__file__).resolve().parent.parent / "bin" / "agent-config-guard"
)
MARKER = "SYNTH-MARKER-config-guard-91d2"
TASK = "task-a"
HOOKS = ("agent-config-guard", "agent-env-guard", "agent-env-tripwire", "agent-session-context")


def load_guard():
    loader = importlib.machinery.SourceFileLoader("agent_config_guard", str(GUARD))
    spec = importlib.util.spec_from_loader("agent_config_guard", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


guard = load_guard()

CONFORMANCE = """
accept FM-GRANT v1 dispatch outside-write /Users/x/out
accept FM-GRANT v1 2026-12-11T09:15:00Z agent-config modify /Users/x/wt/.claude/settings.json
accept FM-GRANT v1 dispatch outlast path /Users/x/.r16
accept FM-GRANT v1 dispatch outlast process local model server on 127.0.0.1:18099
accept FM-GRANT v1 2028-02-29T23:59:59Z outside-write /srv/out
reject FM-GRANT v1 2026-02-30T10:00:00Z outside-write /srv/out
reject FM-GRANT v1 2026-12-11T24:00:00Z outside-write /srv/out
reject FM-GRANT v1 2026-12-11T09:15:00 outside-write /srv/out
reject FM-GRANT v1 dispatch  outside-write /srv/out
reject FM-GRANT v1 dispatch outside-write  /srv/out
reject FM-GRANT v1 dispatch agent-config modify  /srv/.mcp.json
reject FM-GRANT v1 dispatch outlast  process x
reject FM-GRANT v1 dispatch outside-write /
reject FM-GRANT v1 dispatch outside-write /.
reject FM-GRANT v1 dispatch outside-write //
reject FM-GRANT v1 dispatch outside-write /srv/./out
reject FM-GRANT v1 dispatch outside-write /srv//out
reject FM-GRANT v1 dispatch outside-write /srv/out/
reject FM-GRANT v1 dispatch outside-write /srv/../etc
reject FM-GRANT v1 dispatch outside-write ~/out
reject FM-GRANT v1 dispatch outside-write relative/out
reject FM-GRANT v1 dispatch outlast path /
reject FM-GRANT v1 dispatch agent-config edit /srv/.mcp.json
reject FM-GRANT v1 dispatch agent-config modify /srv/.claude/
reject FM-GRANT v1 dispatch outside-write
reject FM-GRANT v2 dispatch outside-write /srv/out
"""


class Sandbox:
    def __init__(self):
        self.root = guard.canon(os.path.realpath(tempfile.mkdtemp(prefix="agent-config-guard-")))
        self.home = os.path.join(self.root, "home")
        self.fm_home = os.path.join(self.root, "fm")
        self.wt = os.path.join(self.root, "wt")
        self.data = os.path.join(self.fm_home, "data", TASK)
        for d in (self.home, self.wt, self.data):
            os.makedirs(d)

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def environ(self, **extra):
        env = {"HOME": self.home, "FM_HOME": self.fm_home, "FM_TASK_ID": TASK, "PATH": "/usr/bin:/bin"}
        env.update(extra)
        return {k: v for k, v in env.items() if v is not None}

    def brief(self, *lines, name="brief.md"):
        with open(os.path.join(self.data, name), "w", newline="") as fh:
            fh.write("# Task\n\n## Firstmate spec\n" + "".join(line + "\n" for line in lines))

    def touch(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(MARKER)
        return path


def payload(path, tool="Write", cwd=None):
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    tool_input = {key: path}
    if tool == "Write":
        tool_input["content"] = MARKER
    elif tool == "Edit":
        tool_input.update(old_string=MARKER, new_string=MARKER + "2")
    elif tool == "MultiEdit":
        tool_input["edits"] = [{"old_string": MARKER, "new_string": MARKER + "2"}]
    else:
        tool_input.update(new_source=MARKER, cell_id="c1")
    data = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input}
    if cwd is not None:
        data["cwd"] = cwd
    return data


def run_guard(data, env, raw=None):
    proc = subprocess.run(
        [sys.executable, "-I", str(GUARD)], input=raw if raw is not None else json.dumps(data),
        capture_output=True, text=True, env=env, timeout=20,
    )
    if proc.returncode != 0:
        raise AssertionError("guard exited %d: %s" % (proc.returncode, proc.stderr))
    if proc.stdout.strip() == "":
        return None
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    if out["permissionDecision"] != "deny":
        raise AssertionError("unexpected decision %r" % out["permissionDecision"])
    return out["permissionDecisionReason"]


class GuardCase(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.close)

    def verdict(self, data, env=None, now=None, tmp_prefixes=()):
        env = env if env is not None else self.sb.environ()
        try:
            return guard.evaluate(data, env, time.time() if now is None else now, tmp_prefixes)
        except guard.Refuse as refused:
            return str(refused)

    def assertDenied(self, reason):
        self.assertIsNotNone(reason)
        self.assertNotIn(MARKER, reason)
        return reason

    def assertAllowed(self, reason):
        self.assertIsNone(reason, reason)


class NoWorkerSession(GuardCase):
    def test_without_fm_task_id_the_guard_is_a_no_op(self):
        target = os.path.join(self.sb.home, ".claude", "settings.json")
        env = self.sb.environ(FM_TASK_ID=None)
        self.assertIsNone(run_guard(payload(target), env))
        self.assertIsNone(run_guard(None, env, raw="not json"))
        self.assertIsNone(run_guard(payload(self.sb.data + "/brief.md", "Edit"), env))

    def test_with_fm_task_id_the_same_write_is_denied(self):
        reason = run_guard(payload(os.path.join(self.sb.home, ".claude", "settings.json")), self.sb.environ())
        self.assertDenied(reason)
        self.assertIn("agent-config-guard: rule agent-config", reason)

    def test_unparseable_input_in_a_worker_session_is_denied(self):
        reason = run_guard(None, self.sb.environ(), raw="not json")
        self.assertIn("could not parse the hook input", reason)

    def test_other_tools_are_ignored(self):
        data = {"tool_name": "Bash", "tool_input": {"command": "true"}}
        self.assertIsNone(run_guard(data, self.sb.environ()))


class AgentConfigClasses(GuardCase):
    def class_paths(self):
        h, wt, fm = self.sb.home, self.sb.wt, self.sb.fm_home
        return {
            "settings": [wt + "/.claude/settings.json", wt + "/.claude/settings.local.json", wt + "/.gemini/settings.json"],
            "hooks": [wt + "/.claude/hooks/pre.sh", h + "/.claude/hooks/caveman.js", wt + "/.cursor/hooks.json"],
            "mcp": [wt + "/.mcp.json"],
            "codex": [wt + "/.codex/config.toml", wt + "/.codex/hooks.json", wt + "/.codex/rules/x.rules",
                      h + "/.codex-obss/config.toml", h + "/.codex/AGENTS.md"],
            "git-hooks": [wt + "/.git/hooks/pre-commit"],
            "user-level": [h + "/.claude/settings.json", h + "/.claude/CLAUDE.md", h + "/.claude.json",
                           h + "/.claude/skills/x/SKILL.md", h + "/AGENTS.md", h + "/CLAUDE.md"],
            "shell-rc": [h + "/.zshrc", h + "/.zshenv", h + "/.bashrc", h + "/.config/fish/config.fish"],
            "launch-agents": [h + "/Library/LaunchAgents/com.example.agent.plist"],
            "firstmate-guards": [fm + "/state/%s.push-guard" % TASK, fm + "/state/%s.git-hooks/pre-push" % TASK,
                                 fm + "/state/%s.claude-settings.json" % TASK, "/tmp/fm-%s/code-mode-settings.json" % TASK],
        }

    def test_each_class_is_denied_without_a_grant(self):
        self.sb.brief("Permission: you may edit any settings file.")
        for cls, paths in self.class_paths().items():
            for path in paths:
                for tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
                    with self.subTest(cls=cls, path=path, tool=tool):
                        reason = self.assertDenied(self.verdict(payload(path, tool)))
                        self.assertIn("FM-GRANT v1 <dispatch or UTC time> agent-config", reason)
                        self.assertIn(path, reason)

    def test_user_level_classes_are_denied_end_to_end(self):
        for path in self.class_paths()["user-level"] + self.class_paths()["shell-rc"]:
            with self.subTest(path=path):
                self.assertDenied(run_guard(payload(path), self.sb.environ()))

    def test_case_variants_of_a_class_path_are_denied(self):
        for path in (self.sb.wt + "/.Claude/Settings.json", self.sb.home + "/.CLAUDE/settings.json", self.sb.wt + "/.MCP.json"):
            with self.subTest(path=path):
                self.assertDenied(self.verdict(payload(path)))

    def test_ordinary_and_scratch_files_are_allowed(self):
        self.sb.brief()
        for path in (self.sb.wt + "/README.md", self.sb.wt + "/AGENTS.md", self.sb.wt + "/CLAUDE.md",
                     self.sb.wt + "/config/claude/settings.json", self.sb.data + "/.claude/settings.json",
                     self.sb.data + "/notes.md"):
            with self.subTest(path=path):
                self.assertAllowed(self.verdict(payload(path)))
        scratch = self.sb.wt + "/.claude/settings.json"
        self.assertAllowed(self.verdict(payload(scratch), tmp_prefixes=(self.sb.root + "/",)))
        self.assertAllowed(self.verdict(payload("/tmp/copy/.claude/settings.json"), tmp_prefixes=guard.TMP_PREFIXES))


class Grants(GuardCase):
    def setUp(self):
        super().setUp()
        self.target = self.sb.wt + "/.claude/settings.json"

    def test_exact_file_and_operation_grant_allows(self):
        self.sb.brief("FM-GRANT v1 dispatch agent-config create " + self.target)
        self.assertAllowed(self.verdict(payload(self.target, "Write")))
        self.sb.touch(self.target)
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + self.target)
        for tool in ("Write", "Edit", "MultiEdit"):
            with self.subTest(tool=tool):
                self.assertAllowed(self.verdict(payload(self.target, tool)))

    def test_exact_grant_allows_end_to_end(self):
        user = self.sb.home + "/.claude/settings.json"
        self.sb.touch(user)
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + user)
        self.assertIsNone(run_guard(payload(user, "Edit"), self.sb.environ()))

    def test_wrong_operation_is_denied(self):
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + self.target)
        reason = self.assertDenied(self.verdict(payload(self.target, "Write")))
        self.assertIn("agent-config create " + self.target, reason)
        self.sb.touch(self.target)
        self.sb.brief("FM-GRANT v1 dispatch agent-config create " + self.target,
                      "FM-GRANT v1 dispatch agent-config delete " + self.target)
        self.assertDenied(self.verdict(payload(self.target, "Edit")))
        self.assertDenied(self.verdict(payload(self.target, "Write")))

    def test_grant_for_another_file_is_denied(self):
        self.sb.brief("FM-GRANT v1 dispatch agent-config create " + self.sb.wt + "/.claude/settings.local.json",
                      "FM-GRANT v1 dispatch outside-write " + self.sb.wt)
        self.assertDenied(self.verdict(payload(self.target)))

    def test_later_effective_time_is_denied_until_it_passes(self):
        self.sb.brief("FM-GRANT v1 2026-12-11T09:30:00Z agent-config create " + self.target)
        at = 1796981400
        reason = self.assertDenied(self.verdict(payload(self.target), now=at - 1))
        self.assertIn("effective time is later than now", reason)
        self.assertAllowed(self.verdict(payload(self.target), now=at))
        self.assertAllowed(self.verdict(payload(self.target), now=at + 3600))

    def test_prose_only_permission_is_denied(self):
        self.sb.brief("You may create %s (agent-config create)." % self.target,
                      "- FM-GRANT v1 dispatch agent-config create " + self.target,
                      "    FM-GRANT v1 dispatch agent-config create " + self.target,
                      "%sFM-GRANT v1 dispatch agent-config create %s%s" % (guard.BT, self.target, guard.BT))
        self.assertDenied(self.verdict(payload(self.target)))

    def test_malformed_lines_are_ignored(self):
        bad = ["FM-GRANT v1 dispatch agent-config create  " + self.target,
               "FM-GRANT v1 dispatch agent-config edit " + self.target,
               "FM-GRANT v1 2026-02-30T10:00:00Z agent-config create " + self.target,
               "FM-GRANT v2 dispatch agent-config create " + self.target,
               "FM-GRANT v1 dispatch agent-config create " + self.target + "/",
               "FM-GRANT v1 dispatch agent-config create " + self.target + "\r!",
               "FM-GRANT v1 dispatch agent-config create " + self.target + "\u2028x"]
        self.sb.brief(*bad)
        self.assertDenied(self.verdict(payload(self.target)))
        self.sb.brief(*(bad + ["FM-GRANT v1 dispatch agent-config create " + self.target]))
        self.assertAllowed(self.verdict(payload(self.target)))

    def test_crlf_line_endings_are_accepted(self):
        with open(os.path.join(self.sb.data, "brief.md"), "w", newline="") as fh:
            fh.write("# Task\r\nFM-GRANT v1 dispatch agent-config create %s \t\r\n" % self.target)
        self.assertAllowed(self.verdict(payload(self.target)))

    def test_conformance_rows(self):
        for row in CONFORMANCE.strip().split("\n"):
            verdict, line = row.split(" ", 1)
            with self.subTest(row=row):
                grants, invalid = guard.parse_grants(line)
                self.assertEqual((len(grants), invalid), (1, 0) if verdict == "accept" else (0, 1))


class Symlinks(GuardCase):
    def test_symlink_to_an_active_file_is_denied(self):
        active = self.sb.touch(self.sb.home + "/.claude/settings.json")
        link = self.sb.wt + "/notes.json"
        os.symlink(active, link)
        self.sb.brief()
        reason = self.assertDenied(self.verdict(payload(link, "Edit")))
        self.assertIn("agent-config modify " + active, reason)
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + link)
        reason = self.assertDenied(self.verdict(payload(link, "Edit")))
        self.assertIn("agent-config modify " + active, reason)
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + active)
        reason = self.assertDenied(self.verdict(payload(link, "Edit")))
        self.assertIn("agent-config modify " + link, reason)
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + active,
                      "FM-GRANT v1 dispatch agent-config modify " + link)
        self.assertAllowed(self.verdict(payload(link, "Edit")))

    def test_link_to_an_active_file_needs_both_lines_end_to_end(self):
        active = self.sb.touch(self.sb.home + "/.zshrc")
        link = self.sb.wt + "/rc.txt"
        os.symlink(active, link)
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + active)
        self.assertDenied(run_guard(payload(link, "Write"), self.sb.environ()))
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + active,
                      "FM-GRANT v1 dispatch agent-config modify " + link)
        self.assertIsNone(run_guard(payload(link, "Write"), self.sb.environ()))

    def test_ordinary_link_to_an_ordinary_file_is_allowed(self):
        target = self.sb.touch(self.sb.wt + "/real.md")
        os.symlink(target, self.sb.wt + "/alias.md")
        self.sb.brief()
        self.assertAllowed(self.verdict(payload(self.sb.wt + "/alias.md", "Edit")))

    def test_link_named_like_config_needs_both_lines(self):
        active = self.sb.touch(self.sb.home + "/.claude/settings.json")
        link = self.sb.wt + "/.claude/settings.json"
        os.makedirs(os.path.dirname(link))
        os.symlink(active, link)
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + active)
        self.assertDenied(self.verdict(payload(link, "Edit")))
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + active,
                      "FM-GRANT v1 dispatch agent-config modify " + link)
        self.assertAllowed(self.verdict(payload(link, "Edit")))

    def test_symlinked_directory_resolves_to_the_active_file(self):
        os.makedirs(self.sb.home + "/.claude")
        os.symlink(self.sb.home + "/.claude", self.sb.wt + "/cfg")
        self.sb.brief()
        self.assertDenied(self.verdict(payload(self.sb.wt + "/cfg/settings.json")))
        for named in (self.sb.home + "/.claude/settings.json", self.sb.wt + "/cfg/settings.json"):
            with self.subTest(named=named):
                self.sb.brief("FM-GRANT v1 dispatch agent-config create " + named)
                self.assertAllowed(self.verdict(payload(self.sb.wt + "/cfg/settings.json")))

    def test_dot_dot_through_a_symlink_is_judged_by_both_paths(self):
        os.makedirs(self.sb.home + "/.claude/deep")
        os.symlink(self.sb.home + "/.claude/deep", self.sb.wt + "/d")
        self.sb.brief()
        self.assertDenied(self.verdict(payload(self.sb.wt + "/d/../settings.json")))


class CanonicalRoots(GuardCase):
    def test_symlinked_home_still_classifies_real_user_paths(self):
        link_home = self.sb.root + "/home-link"
        os.symlink(self.sb.home, link_home)
        env = self.sb.environ(HOME=link_home)
        self.sb.brief()
        for rel in (".claude/settings.json", ".zshrc", "AGENTS.md", "Library/LaunchAgents/x.plist"):
            for base in (self.sb.home, link_home):
                with self.subTest(path=base + "/" + rel):
                    self.assertDenied(self.verdict(payload(base + "/" + rel), env=env))
        self.assertDenied(run_guard(payload(self.sb.home + "/.claude/settings.json"), env))

    def test_symlinked_fm_home_still_classifies_briefs_and_guards(self):
        link_fm = self.sb.root + "/fm-link"
        os.symlink(self.sb.fm_home, link_fm)
        self.sb.brief()
        for env_home in (link_fm, self.sb.fm_home):
            env = self.sb.environ(FM_HOME=env_home)
            for base in (self.sb.fm_home, link_fm):
                for rel in ("data/%s/brief.md" % TASK, "data/other/launch-brief.md"):
                    with self.subTest(env=env_home, path=base + "/" + rel):
                        reason = self.assertDenied(self.verdict(payload(base + "/" + rel, "Edit"), env=env))
                        self.assertIn("rule grant-record", reason)
                with self.subTest(env=env_home, path=base + "/state/x.push-guard"):
                    self.assertDenied(self.verdict(payload(base + "/state/%s.push-guard" % TASK), env=env))
        self.assertIn("rule grant-record", run_guard(payload(self.sb.data + "/brief.md", "Edit"), self.sb.environ(FM_HOME=link_fm)))

    def test_grants_still_apply_through_a_symlinked_fm_home(self):
        link_fm = self.sb.root + "/fm-link"
        os.symlink(self.sb.fm_home, link_fm)
        target = self.sb.wt + "/.mcp.json"
        self.sb.brief("FM-GRANT v1 dispatch agent-config create " + target)
        self.assertAllowed(self.verdict(payload(target), env=self.sb.environ(FM_HOME=link_fm)))


class HookExecutables(GuardCase):
    def setUp(self):
        super().setUp()
        self.checkout = self.sb.root + "/dotfiles"
        for base in (self.checkout, self.sb.wt):
            for name in HOOKS + ("agent-keys", "git-graph"):
                self.sb.touch("%s/bin/%s" % (base, name))
        os.symlink(self.checkout + "/bin", self.sb.home + "/bin")
        self.sb.brief()

    def installed(self, name):
        return "%s/bin/%s" % (self.sb.home, name)

    def target(self, name):
        return "%s/bin/%s" % (self.checkout, name)

    def test_names_are_the_hooks_settings_json_registers(self):
        settings = pathlib.Path(__file__).resolve().parent.parent / "config" / "claude" / "settings.json"
        with open(settings) as fh:
            config = json.load(fh)
        registered = set()
        for groups in config["hooks"].values():
            for group in groups:
                for hook in group["hooks"]:
                    command = hook.get("command", "")
                    if command.startswith('"$HOME/bin/'):
                        registered.add(command[len('"$HOME/bin/'):].split('"')[0])
        self.assertEqual(registered, set(HOOKS))

    def test_installed_hook_path_is_denied(self):
        for name in HOOKS:
            for tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
                with self.subTest(name=name, tool=tool):
                    reason = self.assertDenied(self.verdict(payload(self.installed(name), tool)))
                    self.assertIn("agent-hook", reason)
                    self.assertIn("agent-config modify " + self.installed(name), reason)

    def test_repository_file_the_installed_hook_resolves_to_is_denied(self):
        other = self.sb.root + "/other-link"
        os.symlink(self.checkout, other)
        file_link = self.sb.wt + "/guard-link"
        for name in HOOKS:
            if os.path.lexists(file_link):
                os.remove(file_link)
            os.symlink(self.target(name), file_link)
            spellings = [
                (self.target(name), None),
                ("%s/bin/%s" % (other, name), None),
                ("../dotfiles/bin/" + name, self.sb.wt),
                ("bin/" + name, self.checkout),
                ("%s/bin/../bin/%s" % (self.sb.home, name), None),
                (self.checkout + "/bin/./" + name, None),
                (file_link, None),
            ]
            for path, cwd in spellings:
                with self.subTest(name=name, path=path, cwd=cwd):
                    self.assertIn("agent-hook", self.assertDenied(self.verdict(payload(path, "Edit", cwd=cwd))))
            reason = self.assertDenied(self.verdict(payload(self.target(name), "Edit")))
            self.assertIn("agent-config modify " + self.target(name), reason)

    def test_both_targets_are_denied_end_to_end(self):
        for name in HOOKS:
            for path in (self.installed(name), self.target(name)):
                with self.subTest(path=path):
                    reason = self.assertDenied(run_guard(payload(path, "Edit"), self.sb.environ()))
                    self.assertIn("agent-hook", reason)

    def test_task_disposable_copy_stays_writable(self):
        for name in HOOKS:
            path = "%s/bin/%s" % (self.sb.wt, name)
            for tool in ("Write", "Edit"):
                with self.subTest(name=name, tool=tool):
                    self.assertAllowed(self.verdict(payload(path, tool)))
            self.assertAllowed(self.verdict(payload("bin/" + name, "Edit", cwd=self.sb.wt)))
            self.assertIsNone(run_guard(payload(path, "Edit"), self.sb.environ()))

    def test_other_files_beside_the_hooks_stay_writable(self):
        for base in (self.sb.home, self.checkout):
            for name in ("agent-keys", "git-graph", "agent-config-guard.bak", "agent-env-guard-old", "new-tool"):
                path = "%s/bin/%s" % (base, name)
                with self.subTest(path=path):
                    self.assertAllowed(self.verdict(payload(path)))
        self.assertAllowed(self.verdict(payload(self.checkout + "/tests/agent-env-tripwire.sh")))

    def test_case_variant_of_the_installed_path_is_denied(self):
        self.assertDenied(self.verdict(payload(self.sb.home + "/BIN/Agent-Config-Guard", "Edit")))

    def test_case_variant_of_the_target_is_denied_only_when_it_is_the_same_entry(self):
        variant = self.checkout + "/bin/AGENT-ENV-GUARD"
        same = os.path.exists(variant) and os.path.samefile(variant, self.target("agent-env-guard"))
        if sys.platform.startswith("linux"):
            self.assertFalse(same)
        reason = self.verdict(payload(variant, "Edit"))
        if same:
            self.assertDenied(reason)
        else:
            self.assertAllowed(reason)

    def test_separate_checkout_whose_path_folds_to_the_target_stays_writable(self):
        bases = [self.sb.root]
        extra = os.environ.get("AGENT_CONFIG_GUARD_CASE_SENSITIVE_DIR")
        if extra:
            bases.append(guard.canon(os.path.realpath(tempfile.mkdtemp(prefix="acg-cs-", dir=extra))))
            self.addCleanup(shutil.rmtree, bases[-1], True)
        seen = set()
        for base in bases:
            for installed, other in (("Repo", "repo"), ("Stra\u00dfe", "Strasse"), ("\ufb03x", "ffix")):
                for d in (installed, other):
                    os.makedirs("%s/%s/bin" % (base, d), exist_ok=True)
                os.remove(self.sb.home + "/bin")
                os.symlink("%s/%s/bin" % (base, installed), self.sb.home + "/bin")
                for name in HOOKS:
                    mine, theirs = ("%s/%s/bin/%s" % (base, d, name) for d in (installed, other))
                    self.sb.touch(mine)
                    self.sb.touch(theirs)
                    same = os.path.samefile(mine, theirs)
                    seen.add(same)
                    with self.subTest(base=base, path=theirs, same=same):
                        self.assertIn("agent-hook", self.assertDenied(self.verdict(payload(mine, "Edit"))))
                        if same:
                            self.assertDenied(self.verdict(payload(theirs, "Edit")))
                        else:
                            self.assertAllowed(self.verdict(payload(theirs, "Edit")))
                            self.assertIsNone(run_guard(payload(theirs, "Edit"), self.sb.environ()))
        if sys.platform.startswith("linux") or extra:
            self.assertIn(False, seen)

    def test_case_variant_create_beside_a_missing_hook_follows_the_file_system(self):
        os.remove(self.target("agent-env-guard"))
        variant = self.checkout + "/bin/Agent-Env-Guard"
        bin_dir = self.checkout + "/bin"
        folds = os.path.exists(self.checkout + "/BIN") and os.path.samefile(bin_dir, self.checkout + "/BIN")
        reason = self.verdict(payload(variant, "Write"))
        if folds:
            self.assertDenied(reason)
        else:
            self.assertAllowed(reason)
        self.assertDenied(self.verdict(payload(self.target("agent-env-guard"), "Write")))

    def test_hook_name_with_a_trailing_newline_is_a_neighbour(self):
        for name in HOOKS:
            odd = self.sb.touch(self.target(name) + "\n")
            for path in (self.installed(name) + "\n", odd):
                with self.subTest(path=path):
                    self.assertAllowed(self.verdict(payload(path, "Edit")))

    def test_installed_path_is_denied_when_its_target_cannot_be_determined(self):
        with mock.patch.object(guard, "hook_targets", return_value=[]):
            for name in HOOKS:
                with self.subTest(name=name):
                    self.assertIn("agent-hook", self.assertDenied(self.verdict(payload(self.installed(name), "Edit"))))
                    self.assertAllowed(self.verdict(payload(self.target(name), "Edit")))

    def test_exact_resolved_path_is_protected_when_identity_observations_differ(self):
        observed = iter(range(1, 10000))
        target = self.target("agent-config-guard")
        with mock.patch.object(guard, "entry_identity", side_effect=lambda path: ("present", 1, next(observed))):
            self.assertTrue(guard.is_hook_target(target, [(target, ("present", 1, 0))]))
            self.assertFalse(guard.is_hook_target(self.sb.wt + "/bin/agent-config-guard", [(target, ("present", 1, 0))]))
            for name in HOOKS:
                with self.subTest(name=name):
                    self.assertIn("agent-hook", self.assertDenied(self.verdict(payload(self.target(name), "Edit"))))
                    self.assertIn("agent-hook", self.assertDenied(self.verdict(payload(self.installed(name), "Edit"))))
                    self.assertAllowed(self.verdict(payload(self.sb.wt + "/bin/" + name, "Edit")))

    def test_hard_link_to_the_target_is_denied(self):
        link = self.sb.wt + "/hard-guard"
        os.link(self.target("agent-config-guard"), link)
        self.assertIn("agent-hook", self.assertDenied(self.verdict(payload(link, "Edit"))))

    def test_missing_hook_file_is_still_protected_for_create(self):
        os.remove(self.target("agent-env-tripwire"))
        for path in (self.installed("agent-env-tripwire"), self.target("agent-env-tripwire")):
            with self.subTest(path=path):
                reason = self.assertDenied(self.verdict(payload(path, "Write")))
                self.assertIn("agent-config create", reason)

    def test_per_file_links_need_a_line_for_the_link_and_the_target(self):
        os.remove(self.sb.home + "/bin")
        os.makedirs(self.sb.home + "/bin")
        installed, target = self.installed("agent-config-guard"), self.target("agent-config-guard")
        os.symlink(target, installed)
        for path in (installed, target):
            with self.subTest(path=path):
                self.assertDenied(self.verdict(payload(path, "Edit")))
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + target)
        self.assertAllowed(self.verdict(payload(target, "Edit")))
        reason = self.assertDenied(self.verdict(payload(installed, "Edit")))
        self.assertIn("agent-config modify " + installed, reason)
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + target,
                      "FM-GRANT v1 dispatch agent-config modify " + installed)
        self.assertAllowed(self.verdict(payload(installed, "Edit")))

    def test_copied_install_protects_the_copy_and_not_the_checkout(self):
        os.remove(self.sb.home + "/bin")
        installed = self.sb.touch(self.installed("agent-env-guard"))
        self.assertDenied(self.verdict(payload(installed, "Edit")))
        self.assertAllowed(self.verdict(payload(self.target("agent-env-guard"), "Edit")))

    def test_grant_for_the_resolved_file_allows_both_spellings(self):
        name = "agent-config-guard"
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify " + self.target(name))
        for path in (self.installed(name), self.target(name)):
            with self.subTest(path=path):
                self.assertAllowed(self.verdict(payload(path, "Edit")))
        self.assertDenied(self.verdict(payload(self.target("agent-env-guard"), "Edit")))

    def test_symlinked_home_protects_both_targets(self):
        link_home = self.sb.root + "/home-link"
        os.symlink(self.sb.home, link_home)
        env = self.sb.environ(HOME=link_home)
        for path in (link_home + "/bin/agent-env-guard", self.installed("agent-env-guard"), self.target("agent-env-guard")):
            with self.subTest(path=path):
                self.assertDenied(self.verdict(payload(path, "Edit"), env=env))
        self.assertAllowed(self.verdict(payload(self.sb.wt + "/bin/agent-env-guard", "Edit"), env=env))

    def test_hook_target_inside_a_scratch_location_is_still_denied(self):
        self.assertDenied(self.verdict(payload(self.target("agent-env-guard"), "Edit"), tmp_prefixes=(self.sb.root + "/",)))
        self.assertAllowed(self.verdict(payload(self.sb.wt + "/bin/agent-env-guard", "Edit"), tmp_prefixes=(self.sb.root + "/",)))


class ScratchExceptions(GuardCase):
    def test_real_task_data_directory_is_scratch(self):
        self.sb.brief()
        self.assertAllowed(self.verdict(payload(self.sb.data + "/.claude/settings.json")))
        self.assertAllowed(self.verdict(payload(self.sb.data + "/sub/.git/hooks/pre-commit")))

    def test_data_directory_through_a_symlinked_fm_home_is_scratch(self):
        link_fm = self.sb.root + "/fm-link"
        os.symlink(self.sb.fm_home, link_fm)
        env = self.sb.environ(FM_HOME=link_fm)
        self.sb.brief()
        for base in (link_fm, self.sb.fm_home):
            for rel in ("/.mcp.json", "/.claude/settings.json"):
                path = "%s/data/%s%s" % (base, TASK, rel)
                with self.subTest(path=path):
                    self.assertAllowed(self.verdict(payload(path), env=env))
                    self.assertIsNone(run_guard(payload(path), env))
        self.assertDenied(self.verdict(payload(self.sb.wt + "/.mcp.json"), env=env))
        self.assertIn("rule grant-record", self.assertDenied(self.verdict(payload("%s/data/%s/brief.md" % (link_fm, TASK), "Edit"), env=env)))
        self.assertDenied(self.verdict(payload(link_fm + "/data/other/.mcp.json"), env=env))

    def test_data_directory_that_is_itself_a_symlink_is_not_scratch(self):
        repo = self.sb.root + "/repo"
        os.makedirs(repo)
        shutil.rmtree(self.sb.data)
        os.symlink(repo, self.sb.data)
        for path in (self.sb.data + "/.mcp.json", repo + "/.mcp.json"):
            with self.subTest(path=path):
                self.assertDenied(self.verdict(payload(path)))

    def test_case_only_different_sibling_of_the_data_directory_is_not_scratch(self):
        self.sb.brief()
        sibling = os.path.join(self.sb.fm_home, "data", TASK.upper())
        os.makedirs(sibling, exist_ok=True)
        for rel in ("/.claude/settings.json", "/.mcp.json"):
            with self.subTest(path=sibling + rel):
                self.assertDenied(self.verdict(payload(sibling + rel)))

    def test_other_tasks_data_directory_is_not_scratch(self):
        self.sb.brief()
        self.assertDenied(self.verdict(payload(self.sb.fm_home + "/data/other/.claude/settings.json")))

    def test_case_variant_of_a_temporary_prefix_is_not_scratch(self):
        self.sb.brief()
        self.assertAllowed(self.verdict(payload("/tmp/x/.claude/settings.json"), tmp_prefixes=guard.TMP_PREFIXES))
        self.assertDenied(self.verdict(payload("/TMP/x/.claude/settings.json"), tmp_prefixes=guard.TMP_PREFIXES))


class GrantRecords(GuardCase):
    def test_own_brief_and_launch_brief_are_denied(self):
        self.sb.brief("FM-GRANT v1 dispatch agent-config modify %s/brief.md" % self.sb.data,
                      "FM-GRANT v1 dispatch outside-write " + self.sb.fm_home)
        for name in ("brief.md", "launch-brief.md"):
            for tool in ("Write", "Edit"):
                with self.subTest(name=name, tool=tool):
                    reason = self.assertDenied(self.verdict(payload(os.path.join(self.sb.data, name), tool)))
                    self.assertIn("rule grant-record", reason)

    def test_brief_self_edit_is_denied_end_to_end(self):
        self.sb.brief()
        reason = run_guard(payload(self.sb.data + "/brief.md", "Edit"), self.sb.environ())
        self.assertIn("rule grant-record", self.assertDenied(reason))

    def test_another_tasks_brief_and_a_link_to_the_brief_are_denied(self):
        self.sb.brief()
        self.assertDenied(self.verdict(payload(self.sb.fm_home + "/data/other-task/brief.md")))
        link = self.sb.wt + "/b.md"
        os.symlink(self.sb.data + "/brief.md", link)
        self.assertIn("rule grant-record", self.assertDenied(self.verdict(payload(link, "Edit"))))


class BriefLocation(GuardCase):
    def setUp(self):
        super().setUp()
        self.target = self.sb.wt + "/.mcp.json"
        self.line = "FM-GRANT v1 dispatch agent-config create " + self.target

    def test_missing_brief_means_no_grant(self):
        reason = self.assertDenied(self.verdict(payload(self.target)))
        self.assertIn("no brief exists", reason)

    def test_launch_brief_is_read_only_when_brief_md_is_absent(self):
        self.sb.brief(self.line, name="launch-brief.md")
        self.assertAllowed(self.verdict(payload(self.target)))
        self.sb.brief(name="brief.md")
        self.assertDenied(self.verdict(payload(self.target)))

    def test_unreadable_brief_means_no_grant_and_no_fallback(self):
        self.sb.brief(self.line, name="launch-brief.md")
        real = self.sb.root + "/elsewhere.md"
        with open(real, "w") as fh:
            fh.write(self.line + "\n")
        os.symlink(real, os.path.join(self.sb.data, "brief.md"))
        reason = self.assertDenied(self.verdict(payload(self.target)))
        self.assertIn("not a regular file", reason)
        os.remove(os.path.join(self.sb.data, "brief.md"))
        os.mkdir(os.path.join(self.sb.data, "brief.md"))
        self.assertDenied(self.verdict(payload(self.target)))

    def test_fm_home_unset_still_protects_briefs_and_guards(self):
        self.sb.brief()
        for fm_home in (None, "relative/fm", ""):
            env = self.sb.environ(FM_HOME=fm_home)
            for path, rule in ((self.sb.data + "/brief.md", "rule grant-record"),
                               (self.sb.data + "/launch-brief.md", "rule grant-record"),
                               (self.sb.fm_home + "/data/other/brief.md", "rule grant-record"),
                               (self.sb.fm_home + "/state/%s.push-guard" % TASK, "fm-spawn-guard"),
                               (self.sb.fm_home + "/state/%s.git-hooks/pre-push" % TASK, "fm-spawn-guard"),
                               (self.sb.fm_home + "/state/%s.claude-settings.json" % TASK, "fm-spawn-guard")):
                with self.subTest(fm_home=fm_home, path=path):
                    self.assertIn(rule, self.assertDenied(self.verdict(payload(path, "Edit"), env=env)))
        reason = run_guard(payload(self.sb.data + "/brief.md", "Edit"), self.sb.environ(FM_HOME=None))
        self.assertIn("rule grant-record", self.assertDenied(reason))

    def test_fm_home_unset_denies_matching_writes(self):
        self.sb.brief(self.line)
        env = self.sb.environ(FM_HOME=None)
        reason = self.assertDenied(self.verdict(payload(self.target), env=env))
        self.assertIn("FM_HOME is not set", reason)
        self.assertAllowed(self.verdict(payload(self.sb.wt + "/README.md"), env=env))
        self.assertDenied(self.verdict(payload(self.target), env=self.sb.environ(FM_HOME="relative/fm")))

    def test_invalid_task_id_means_no_grant(self):
        self.sb.brief(self.line)
        for task in ("", "../" + TASK, "a/b"):
            with self.subTest(task=task):
                self.assertDenied(self.verdict(payload(self.target), env=self.sb.environ(FM_TASK_ID=task)))


class InputShapes(GuardCase):
    def test_relative_paths_use_cwd_and_need_one(self):
        self.sb.brief()
        self.assertDenied(self.verdict(payload(".mcp.json", cwd=self.sb.wt)))
        self.assertIn("relative", self.assertDenied(self.verdict(payload(".mcp.json"))))
        self.assertAllowed(self.verdict(payload("README.md", cwd=self.sb.wt)))

    def test_tilde_path_is_expanded_to_home(self):
        self.sb.brief()
        self.assertDenied(self.verdict(payload("~/.zshrc")))

    def test_missing_path_is_denied(self):
        data = {"tool_name": "Write", "tool_input": {"content": MARKER}}
        self.assertIn("no usable file path", self.assertDenied(self.verdict(data)))


if __name__ == "__main__":
    unittest.main()
