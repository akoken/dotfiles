# My Dotfiles

Personal dotfiles for my macOS development environment.

> [!Note]
>
> This project is still a work in progress! Use at your own risk.

![Preview](https://github.com/user-attachments/assets/d5ab8449-8aa5-45df-9c25-f840b10adf50)

## Table of Contents

- [Quick Start](#quick-start)
- [Repository Structure](#repository-structure)
- [Install Script](#install-script)
- [Codex Configuration](#codex-configuration)
- [Blender](#blender)
- [Agent Keys](#agent-keys)
- [Agent Secret Hygiene (partial)](#agent-secret-hygiene-partial)
- [Session startup context](#session-startup-context)
- [Agent Config Guard (worker sessions)](#agent-config-guard-worker-sessions)
- [ZSH Configuration](#zsh-configuration)
- [Neovim](#neovim)
- [Tmux](#tmux)
- [Terminal Emulators](#terminal-emulators)
- [Utility Scripts](#utility-scripts)
- [Docker](#docker)
- [Preferred Apps and Tools](#preferred-apps-and-tools)

## Quick Start

> [!Note]
>
> Requires the Xcode Command Line Tools.

```bash
xcode-select --install
git clone https://github.com/akoken/dotfiles.git ~/dotfiles
cd ~/dotfiles
./install.sh backup   # optional — backs up existing dotfiles first
./install.sh all
```

## Repository Structure

### Agent tool home directories

Every agent tool keeps its own native default directory as a real directory, and the repo only links tracked content into it entry by entry. No environment variable relocates a tool's home: Claude Code honours `CLAUDE_CONFIG_DIR`, but third-party tools (quota-axi, GUI launchers that never source the shell) derive Keychain entry names and paths from the defaults, so a relocated home broke them.

| Tool | Real home | Linked from the repo | Machine state stays in |
|------|-----------|----------------------|------------------------|
| Claude Code | `~/.claude` (plus `~/.claude.json` at its default place) | each tracked entry of `config/claude/` (`CLAUDE.md`, ...) and one link per skill in `~/.claude/skills/` | `~/.claude` (settings, sessions, plugins, history) and the default `Claude Code-credentials` Keychain entry |
| Codex | `~/.codex` | each tracked entry of `config/codex/` (`agents`, `skills`, `.codexignore`, `llama_cpp.config.toml`); `config.toml` is generated there, see [Codex Configuration](#codex-configuration) | `~/.codex` (auth, sessions, sqlite, plugin caches) |
| Copilot CLI | `~/.copilot` | each tracked entry of `config/copilot/` (`agents`, `skills`) | `~/.copilot` |
| OpenCode | `~/.config/opencode` (its native location already) | whole-directory symlink to `config/opencode/`, like every other `config/*` dir | `~/.local/share/opencode` |

`install.sh link` (and `install.sh skills`) never deletes or overwrites anything inside a home. If a home is a symlink, a real file or directory sits where a link belongs, or an old `~/.config/{claude,codex,copilot}` is still present, the run reports every conflict with the exact path involved, changes nothing there, and exits non-zero; move the named path aside and re-run.

`config/skills/` is the single source for all four harness skill directories. After adding a skill there, run `./install.sh skills` (also part of `link`) to create the `config/<harness>/skills/` links and the `~/.claude/skills/` links; `python3 githooks/skills-lint.py` checks skill metadata, references, portable paths, harness symlinks, and the pr-review2 eval structure (case files, defect class registry, reviewer identity on recorded results), and runs after agent-guard in pre-commit.

#### Review evidence

Use [pr-review2](config/skills/pr-review2/SKILL.md) for AURA and
[code-review-expert2](config/skills/code-review-expert2/SKILL.md) for general reviews.
For an issue-limited teammate review explicitly include `Review scope: issue-bound` in
the brief. This changes blocking eligibility while retaining inspection of the full PR.
In pr-review2 2.18.0 and code-review-expert2 2.14.0,
[schema 5](config/skills/pr-review2/references/review-record.md) checks previous
validator output, specialist identity and authorized blocker closures. A full review
can recover from lost history with disclosure and owner approval. An unresolved
stricter reviewer verdict prevents delivery. Inspect archived schemas 1 through 4
with an explicit matching minimum. Only schema 5 can report ready. Keep the
shared files listed in `githooks/skills-lint.py` identical. CI checks the validators,
fixtures and packaging. Behavioral evaluations are separate and require authorization.

#### Fresh-device setup

On a new machine, after cloning the repo, `./install.sh link` alone sets up Claude Code, Codex and Copilot CLI:

```bash
./install.sh link
```

This creates `~/.claude`, `~/.codex` and `~/.copilot` as real directories (if they don't already exist) and, inside each, one symlink per tracked entry of `config/claude`, `config/codex` and `config/copilot` (plus every `~/.claude/skills/<name>` link). It also generates `~/.codex/config.toml` from `config/codex/config.toml` (+ `config/codex/config.local.toml` if present) - see [Codex Configuration](#codex-configuration). Re-running `link` is a no-op once everything is in place.

The one manual, machine-local step: if you keep machine-specific Codex settings (notify path, trusted projects, hook trust), copy `config/codex/config.local.toml.example` to `config/codex/config.local.toml` and fill it in *before* running `link`, so the generated `~/.codex/config.toml` picks it up (or run `./install.sh codex-sync` afterwards to regenerate).

```
dotfiles/
├── Brewfile                  # Homebrew packages, casks, and taps
├── Dockerfile                # Linux test environment
├── install.sh                # Setup & installation script
├── bin/                      # Custom shell scripts (symlinked to ~/bin)
├── mcp/                      # Pinned MCP server manifests (installed by install.sh mcp)
└── config/
    ├── aerospace/  # Tiling window manager
    ├── bat/        # bat themes
    ├── claude/     # Claude Code CLAUDE.md + skills (linked into ~/.claude)
    ├── codex/      # Codex config, agents, skills (linked into ~/.codex, see below)
    ├── copilot/    # Copilot CLI agents and skills (linked into ~/.copilot)
    ├── delta/      # Git diff pager themes
    ├── ghostty/    # Ghostty terminal config + shaders
    ├── git/        # Global gitconfig, gitignore, commit template
    ├── herdr/      # Herdr terminal multiplexer config
    ├── nvim/       # Neovim (lazy.nvim + kickstart-based)
    ├── oh-my-posh/ # Prompt theme
    ├── opencode/   # OpenCode agents, skills, and provider config
    ├── rex/        # Rex terminal keybindings
    ├── ripgrep/    # ripgrep defaults
    ├── skills/     # Shared agent skills (Claude/Codex/Copilot/OpenCode)
    ├── starship/   # Starship prompt config
    ├── tmux/       # Tmux config + plugins + scripts
    ├── wezterm/    # WezTerm terminal config
    └── zsh/        # Zsh config (zshrc, aliases, functions, env)
```

> [!Note]
>
> This Brewfile does not manage Mac App Store apps (no `mas` entries) — App
> Store installs are out of scope and stay manual.

## Install Script

```bash
./install.sh [--dry-run] [--non-interactive] {backup|clean|link|copy|codex-sync|skills|hooks|mcp|doctor|git|homebrew|shell|macos|all|help}
```

| Command      | Description |
|--------------|-------------|
| `backup`     | Back up every real file or directory that `link` or `copy` would write over (each tracked entry, not whole agent homes, so sessions and transcripts stay out) to a new `~/dotfiles-backup/<timestamp>.<random>/` per run (`mktemp -d` creates the directory before the first copy, so runs in the same second, even concurrent ones, each get their own) |
| `clean`      | Remove symlinks created by `link` (including `~/.zshenv` and `~/bin`) |
| `link`       | Create symlinks from `config/` → `~/.config/`, `bin/` → `~/bin`, `config/git/.gitconfig`, `config/git/.gitignore` and `config/AGENTS.md` → `~/`, and tracked `config/{claude,codex,copilot}` entries → `~/.claude`, `~/.codex`, `~/.copilot` (refuses, without touching anything, when a real file or an old-layout symlink is in the way) |
| `copy`       | Copy configs instead of symlinking (useful for containers); skill links inside agent entries are copied as the skill content they point to, and `DOTFILES` stays unset there, since a copied `~/.zshenv` resolves into no dotfiles tree |
| `codex-sync` | Regenerate `~/.codex/config.toml` from `config.toml` + `config.local.toml` |
| `skills`     | Link `config/skills/` into every `config/<harness>/skills/` and `~/.claude/skills/` (also run by `link`) |
| `hooks`      | Install `githooks/pre-commit` via `git config core.hooksPath` |
| `mcp`        | Install the pinned MCP servers from `mcp/*` into `~/.local/share/agent-mcp/` (see [Agent Keys](#agent-keys)) |
| `doctor`     | Read-only check that `~/.claude.json` (and its leftover copies) and `~/.copilot/mcp-config.json` hold no static Context7 credential (see [Agent Keys](#agent-keys)) |
| `git`        | Set up Git identity and credential helper in `~/.gitconfig-local`, which `config/git/.gitconfig` includes last; the tracked file is never written |
| `homebrew`   | Install Homebrew, load it into the run's `PATH` (`/opt/homebrew` or `/usr/local` on macOS), and run `brew bundle` from the [Brewfile](./Brewfile) |
| `shell`      | Set Zsh as the default shell (Homebrew's zsh when installed, otherwise the zsh on `PATH`, such as macOS `/bin/zsh`; stops if none exists) and pre-install Zinit |
| `macos`      | Apply macOS system preferences (Finder, keyboard, Safari, etc.) |
| `all`        | Run `link` → `homebrew` → `mcp` → `shell` → `git` → `macos` |
| `help`       | Show usage |

| Flag                | Description |
|---------------------|-------------|
| `--dry-run`          | Print what would change without touching the filesystem |
| `--non-interactive`  | Skip prompts (currently: the git identity prompts in `setup_git`) |

Two environment variables exist only so `tests/install-sh.sh` can point `install.sh` at stand-ins; leave both unset in normal runs. `DOTFILES_BREW_PREFIXES` replaces the Homebrew prefixes (`/opt/homebrew /usr/local`) that `homebrew` searches on macOS when `brew` is not on `PATH`, and `DOTFILES_ETC_SHELLS` replaces the `/etc/shells` file that `shell` reads and appends to.

> [!Note]
>
> `backup`, `clean`, and `hooks` must be run manually — they are not included in `all`.

## Codex Configuration

`config/codex/config.toml` holds only portable settings. Machine-specific
state — the trusted-project list, hook trust hashes, and the absolute
`notify` path — lives in `config/codex/config.local.toml`, which is
gitignored (see `config/codex/config.local.toml.example` for its shape).

Codex CLI has no native "load a second overlay file automatically" mechanism
for this (its own profile files, like `config/codex/llama_cpp.config.toml`,
only load when explicitly selected with `--profile`, e.g. via a shell alias
- not automatically on every run). So `install.sh link` treats `~/.codex`,
Codex's own home, as a real directory rather than a whole-directory symlink:
the tracked entries of `config/codex` are symlinked into it one by one, and
`~/.codex/config.toml` is generated from `config.toml` + `config.local.toml`.
It's only generated once by `link` (so it won't clobber trusted-project or
hook-trust entries Codex writes back into the live file); run
`./install.sh codex-sync` to force a refresh after editing either source - and
copy anything Codex wrote back into `config.local.toml` first, or `codex-sync`
will drop it. Codex's own state (auth, sessions, sqlite, plugin caches) lives
next to those links in `~/.codex` and never inside the repo.

## Blender

`./install.sh skills` links [scripting-blender-scenes](config/skills/scripting-blender-scenes/SOURCE.md)
for building and checking scenes and [blender-skill](config/skills/blender-skill/SOURCE.md)
for processing existing assets. Both work offline without MCP.

### Optional Blender Lab MCP on macOS

Close Blender before setup. Use Blender 5.1 or later in Applications, Python 3.13,
uv and linked dotfiles. On an existing machine, preserve any live Codex changes
before syncing, or copy only the `[mcp_servers.blender]` section from
`config/codex/config.toml` into `~/.codex/config.toml`. From the checkout run
`python3.13 -I mcp/blender/install.py`. Repeat after changing Blender's versioned
preferences directory. The installer is separate from the general `mcp` and
`all` commands.

The installer checks both clients are configured off, verifies the
[Blender Lab 1.0.3 release](https://projects.blender.org/lab/blender_mcp/releases/tag/v1.0.3)
archives, installs an isolated Python environment under
`~/.local/share/agent-mcp/blender/` and registers the local Claude Code plugin.
The add-on is loaded with Auto Start off and the bridge bound to loopback
when started. Setup leaves Blender's online access setting unchanged.
The agent can execute arbitrary Python. Use only with trusted inputs in an
environment without sensitive data, as described in the
[Blender Lab security warning](https://www.blender.org/lab/mcp-server/).

Choose one command to opt in for a single session. Normal launches stay off.

```sh
codex -c mcp_servers.blender.enabled=true
claude --settings '{"enabledPlugins":{"blender-lab@skills-dir":true}}'
```

The server can inspect files using Blender in the background. For the active
scene, Blender requires **Preferences > System > Network > Allow Online Access**.
Under **Preferences > Add-ons > MCP**, choose **Start MCP Bridge Server**.
Keep Auto Start off. Choose **Stop MCP Server** after the session. Closing
the client alone does not stop the bridge.

Check the defaults with `codex mcp get blender --json` and
`claude plugin list --json | jq '.[] | select(.id == "blender-lab@skills-dir")'`.
Both should show `"enabled": false`.

## Agent Keys

API keys that agents and CLIs need (Context7, OBSS LLM, OpenRouter, xAI,
Jira) are never exported into the shell. Each key reaches only the one command
that needs it, at the moment it starts, so an agent session started from an
interactive shell does not inherit any of them.

### How the flow works

1. The keys live in a dedicated 1Password vault, `agent-keys`: one API
   Credential item per key, value in the `credential` field, the env var name
   in a `key name` field. A read-only 1Password service account can see that
   vault and nothing else; its token is in the macOS Keychain as generic
   password service `op-sa-agent-keys`, account `$USER`.
2. `bin/secret-get <item>` reads that token from the Keychain and runs
   `op read op://agent-keys/<item>/credential` with
   `OP_SERVICE_ACCOUNT_TOKEN` set for that one `op` process only. It prints
   the value on stdout for a caller to capture. On failure it prints one short
   line on stderr (never the value, never the token), nothing on stdout, and
   exits non-zero.
   It runs both tools from fixed absolute paths and never looks them up on
   `PATH`: `security` is `/usr/bin/security`, and `op` is the first of
   `/opt/homebrew/bin/op` and `/usr/local/bin/op` that is an executable
   file. A project directory early on `PATH` (for example one a direnv
   `.envrc` adds with `PATH_add`) therefore cannot receive the service
   account token. If a tool is at none of its paths, it fails before reading
   the Keychain and names every path it tried; an `op` installed elsewhere
   needs a link at one of those paths. Nothing in the caller's environment
   can change these paths: they are two literal lines in the script.
3. `bin/with-secret <item> <VAR> <command> [args...]` captures that value
   through the `secret-get` next to it (never one found on `PATH`),
   removes every managed name (see [Managed key names](#managed-key-names))
   from its environment, sets `VAR` and `exec`s the command. The command (and its children) is the only process that gets
   the key, and only that key; the calling shell gets nothing. If the key
   cannot be read, the command is not started. All three scripts turn off an
   inherited `xtrace` (`SHELLOPTS=xtrace`, `bash -x`) before reading anything.
4. Consumers:

   | Consumer | Key (item → variable) | How it gets the key |
   |----------|-----------------------|---------------------|
   | `grok` (Grok CLI) | `xai` → `XAI_API_KEY` | shell function in `config/zsh/.zsh_agent_keys` |
   | `jira` (jira-cli) | `jira` → `JIRA_API_TOKEN` | shell function in `config/zsh/.zsh_agent_keys` |
   | `qwen` (Qwen Code, OBSS LLM provider) | `obss-llm` → `OBSS_LLM_API_KEY` | shell function in `config/zsh/.zsh_agent_keys` |
   | `qwen-or` (Qwen Code, OpenRouter provider) | `openrouter` → `OPENROUTER_API_KEY` | shell function in `config/zsh/.zsh_agent_keys`; it selects the key, not the model |
   | `copilot-obss` (Copilot CLI, OBSS LLM provider) | `obss-llm` → `COPILOT_PROVIDER_API_KEY` | shell function in `config/zsh/.zsh_agent_keys`; it also sets `COPILOT_PROVIDER_TYPE=openai` and `COPILOT_PROVIDER_BASE_URL=https://ai.obss.tech/llm/v1` for that one command; it selects the provider and key, not the model |
   | anything needing OpenRouter / OBSS LLM | `openrouter` → `OPENROUTER_API_KEY`, `obss-llm` → `OBSS_LLM_API_KEY` | prefix the one command: `with-openrouter <cmd>`, `with-obss-llm <cmd>` |
   | Codex Context7 MCP | `context7` → `CONTEXT7_API_KEY` | `config/codex/config.toml` runs `bin/context7-mcp`, which starts the pinned server by absolute path through `with-secret`; the key is in that server's environment only, never on argv and never in Codex's own environment |
   | OpenCode Context7 MCP | `context7` → `CONTEXT7_API_KEY` | `config/opencode/opencode.json`, same `bin/context7-mcp` launch as Codex |
   | Claude Code Context7 MCP (HTTP) | `context7` → `Authorization` header | `headersHelper` running `bin/context7-headers`; no static header in `~/.claude.json` |

### Managed key names

`bin/agent-keys.list` holds the managed names and is the one source the
scripts read; the marked list below is a copy that `tests/agent-keys.sh`
keeps identical to it. `bin/secret-get` removes all of them from the
environment of its one `op` call (then sets the service account token for
it), `bin/with-secret` removes all of them before it sets its one target
variable, and `bin/agent-env-tripwire` reports each one that is set in a
session.

All three read the file with one line grammar: every line is one name made
of `A`-`Z`, `0`-`9` and `_`, not starting with a digit, and ends in a
line feed (the last line may leave it out). Any other byte (a NUL, a
carriage return, a tab, a space, a lower-case or non-ASCII letter) or an
empty line makes the whole list invalid; no reader skips or splits a bad
line. A list that is missing, unreadable, empty or invalid makes
`secret-get` and `with-secret` fail before they read anything or start a
command; the tripwire still runs its suffix check and says that the list
could not be read.

Each script looks for the list next to itself: `secret-get` and
`with-secret` in the directory of the path they were started through (a link
is not followed), the tripwire next to its resolved path. `./install.sh` links the whole `bin/` directory as
`~/bin`, so all three find it. If you link single scripts into a directory
of your own instead, link `bin/agent-keys.list` there too; without it
`secret-get` and `with-secret` fail.

<!-- agent-keys.list:begin -->
- `CONTEXT7_API_KEY`: Context7 MCP server (`bin/context7-mcp`)
- `COPILOT_PROVIDER_API_KEY`: Copilot CLI custom provider key (`copilot-obss`)
- `JIRA_API_TOKEN`: jira-cli (`jira`)
- `LLAMA_CPP_API_KEY`: Codex `llama_cpp` model provider (`config/codex/config.toml`)
- `LOCAL_API_KEY`: local llama.cpp server and Claude Code against it (`lcs`, `ccl` in `config/zsh/.zsh_functions`)
- `OBSS_LLM_API_KEY`: Qwen Code with the OBSS LLM provider (`qwen`, `with-obss-llm`)
- `OPENROUTER_API_KEY`: Qwen Code with the OpenRouter provider (`qwen-or`, `with-openrouter`)
- `OP_SERVICE_ACCOUNT_TOKEN`: 1Password service account token, set by `secret-get` for its one `op` call only
- `XAI_API_KEY`: Grok CLI (`grok`)
<!-- agent-keys.list:end -->

So a command started through `with-secret` gets none of these from its
caller except its own target. For example `with-obss-llm codex` started from
a shell that holds `LLAMA_CPP_API_KEY` runs without it, and a script started
with `with-openrouter` does not see `LOCAL_API_KEY`.

The stdio Context7 server never runs through `npx`: `npx` prefers a
same-named package from the current project's `node_modules`, so any project
an agent opens could receive the key. `./install.sh mcp` (also part of `all`)
installs the version pinned in `mcp/context7/package.json` with `npm ci
--ignore-scripts` from the tracked lockfile (exact versions, integrity hashes)
into `~/.local/share/agent-mcp/context7/`, and `bin/context7-mcp` starts that
copy by absolute path. Without that install it fails closed. To upgrade, bump
the exact version in `mcp/context7/package.json`, regenerate the lockfile with
`npm install --package-lock-only --ignore-scripts` in that directory, and
re-run `./install.sh mcp`.

Copilot CLI keeps MCP servers in `~/.copilot/mcp-config.json` (not managed
here). Use the same launcher there instead of a header holding the key:

```json
"context7": { "type": "local", "command": "sh", "args": ["-c", "exec \"$HOME/bin/context7-mcp\""], "tools": ["*"] }
```

Copilot CLI does not read `OBSS_LLM_API_KEY`: for a custom (BYOK) provider
it reads `COPILOT_PROVIDER_BASE_URL`, `COPILOT_PROVIDER_TYPE` and
`COPILOT_PROVIDER_API_KEY` (`copilot help environment`). `copilot-obss`
reads the OBSS LLM key once per session into `COPILOT_PROVIDER_API_KEY` and
sets the other two for that one command only, through `env` rather than a
prefix assignment on the function call, which some shells (macOS `/bin/sh`)
keep in the calling shell. It selects the provider and key, not the model:
choose the model at startup (`--model` or `COPILOT_MODEL`). Plain `copilot`
is not wrapped and keeps GitHub Copilot's own model routing.

Claude Code keeps MCP servers in `~/.claude.json`, which this repo does not
manage. Register Context7 there once (the single quotes keep `$HOME` for the
shell Claude Code runs the helper in):

```bash
claude mcp remove context7 -s user
claude mcp add-json -s user context7 \
  '{"type":"http","url":"https://mcp.context7.com/mcp","headersHelper":"\"$HOME/bin/context7-headers\""}'
```

Neither file is managed here, so nothing else stops a static key from
coming back (an old `claude mcp add --header`, a hand edit, a copied
snippet). `./install.sh doctor` (or `bin/context7-config-check`) checks,
read-only:

- `~/.claude.json`, user scope and every project scope, plus the copies
  Claude Code leaves next to it (`~/.claude.json.tmp.*`,
  `~/.claude.json.backup*`, `~/.claude/backups/.claude.json.backup*`);
- `~/.copilot/mcp-config.json`.

It fails when a Context7 entry (name, url, command or args mention
`context7`) has a `headers` or `env` field with entries, a literal or a
`${VAR}` value alike, or an `--api-key` argument, and when any string in
those files contains a Context7-shaped key (`ctx7sk-`). It parses the JSON
and prints file and entry names only, never a value. Exit 0 is clean (a
file that does not exist is fine), 1 is a static credential, 2 is a file it
could not verify, which is never a pass: a file or directory it cannot look
up or read (only a plain "does not exist" counts as absent), invalid JSON,
or a value that is not an object where one belongs (an explicit `null`
included). After removing a static key, rotate
it: it has sat in a plain file.

Qwen Code reads its key from the variable that its provider config names in
`envKey`, so each wrapper hands it only the key of one provider. `qwen-or`
selects the OpenRouter key, not an OpenRouter model: choose the model
explicitly when the session starts. To switch between OBSS LLM and
OpenRouter, restart Qwen Code through the other wrapper; one session never
holds both keys.

`tests/agent-keys.sh` (CI job "Agent key wrappers") checks all of this with a
fake `op`, `security`, `npm` and `npx` and synthetic values. Because
`secret-get` never consults `PATH`, the test runs a copy of `bin/` in a
temporary directory whose `secret-get` differs from the tracked one in
exactly its two tool path lines, which point at the fakes; the copy holds no
real tool path, so no case can reach the real Keychain or 1Password CLI.
Same-named fakes first on `PATH` must never be called: not on success, not
when a tool is missing from its fixed paths (the error names every path
tried, and the Keychain is not read when `op` is missing), and `with-secret`
without its sibling `secret-get` fails instead of using one from `PATH`.
The managed list is checked for parity: every name in it is stripped from
`op` and from a wrapped child and reported by the tripwire, a name added to
a copy of the list reaches all three, no consumer script spells a listed name
in its code, the list in [Managed key names](#managed-key-names) must match
`bin/agent-keys.list` name for name, and a missing, empty or unreadable
list, and the same set of malformed byte samples (a NUL line, a NUL inside
a name, a vertical tab, a form feed, CRLF and CR line ends, an empty line, a
tab, a space, lower case, a leading digit, a non-ASCII byte), fails closed
in each of the three on its own: `with-secret` is checked next to a
recording stand-in for `secret-get`, so a getter refusal cannot hide its
own. The names the audit added (`COPILOT_PROVIDER_API_KEY`,
`LLAMA_CPP_API_KEY`, `LOCAL_API_KEY`) are also pinned in the test itself,
so dropping one from both the list and this README still fails. Each wrapper
passes exactly its own variable to its child and nothing to the parent shell
(under bash and zsh), even when the starting environment still carries the
other keys and the service account token; the `qwen` and `qwen-or` wrappers also pass their arguments
(including empty ones and ones with spaces) and the child's exit status
through unchanged; `copilot-obss` also gets its provider type and URL,
overrides stale `COPILOT_PROVIDER_*` values, passes its arguments and exit
status through the same way, and leaves none of the three
`COPILOT_PROVIDER_*` variables in the parent shell; every failure path, and every path
under an inherited `xtrace`, prints neither value nor token and starts
nothing; the Codex and OpenCode launches, run inside a project that ships its
own `context7-mcp` package, start only the pinned install; the leak scans
report file names, never the matched text; and `context7-config-check`,
run on synthetic configs in a temp HOME, passes the `headersHelper` and the
launcher, flags static headers, `env` values and key flags in every scope
and leftover copy, refuses unreadable files and directories and `null`
containers, and prints no value.

### Session environment tripwire

Removing the exports does not clean a process that was started before: a
long-lived parent (herdr, tmux, a terminal) keeps its old environment and
hands it to every agent it launches. `bin/agent-env-tripwire` is a Claude Code
`SessionStart` hook (`config/claude/settings.json`, every session source) that
looks at the names in the session's own environment, which every command and
MCP server of that session inherits, and warns when a credential-like name is
set. It reports names only: it never reads a value, needs no network and no
vault, and always exits 0, so it cannot fail or block a session start (an
internal error becomes a fixed warning that names no variable). The warning
reaches the user as the hook's `systemMessage` and the model as
`additionalContext`, with an instruction not to print the values.

A name is reported when it is set (even empty), is made of ASCII letters,
digits and `_`, and:

- is a managed name from `bin/agent-keys.list` (see
  [Managed key names](#managed-key-names)), read from the `agent-keys.list`
  next to the script's resolved path, or
- ends, in upper case, in `_API_KEY`, `_APIKEY`, `_TOKEN`, `_SECRET`,
  `_SECRET_KEY` or `_PASSWORD`,

unless it is excluded as not a secret for this purpose:
`CLAUDE_CODE_MESSAGING_TOKEN` (a session-scoped token Claude Code sets for its
own children) and git's `GIT_CONFIG_KEY_<n>` / `GIT_CONFIG_VALUE_<n>`
configuration pairs. Exclusions are exact names, never prefixes, so for
example `CLAUDE_CODE_OAUTH_TOKEN` is still reported. The suffixes and
exclusions live at the top of the script. If `agent-keys.list` cannot be
read (missing, unreadable, empty or outside the line grammar in
[Managed key names](#managed-key-names)), it still reports suffix matches and adds a warning that the managed
names were not checked, also when nothing else matched.

It is a hook rather than an `install.sh` check because the drift lives in the
environment of an already running agent, which only a check inside that
session can see; `install.sh` runs in a fresh shell and would report clean.
It is a tripwire, not a scrub: it removes nothing, and a clean result is not
evidence that no secret is set (a credential under an unmatched name, or a
name with other characters, passes). Codex is not wired: whether a Codex
hook process sees the full session environment or the
`shell_environment_policy`-filtered one has not been measured.

`tests/agent-env-tripwire.sh` (CI job "Agent env tripwire", Linux and macOS
`/bin/bash` 3.2) runs the script under `env -i` with synthetic values only:
a clean environment and near-miss names print nothing; the former keys and the
pattern are reported by name; excluded names stay silent; no synthetic value
ever appears in the output (one value is itself a credential-like name, so a
scan of values would show up); every case exits 0 with empty stderr; and the
command registered in `settings.json`, run through `sh` with a `~/bin` link,
behaves the same.

### Adding a key

1. In 1Password, add an API Credential item to the `agent-keys` vault: value
   in `credential`, the env var name in `key name`. Item names may contain
   only letters, digits, `.`, `_` and `-`.
2. Check it without displaying it:
   `with-secret <item> CHECK sh -c 'test -n "$CHECK"' && echo ok` (prints `ok`
   when the key reads and is not empty; the single quotes keep `$CHECK` for
   the inner shell, so no shell expands the value on a command line and
   nothing prints it). An agent cannot run `secret-get` or `op read` for this:
   the command guard denies them (see "Agent Secret Hygiene"). A human in
   their own terminal, outside an agent, is unaffected and can still run
   `secret-get <item>`.
3. Give its consumer a wrapper in `config/zsh/.zsh_agent_keys`, for example
   `mytool() { with-secret myitem MYTOOL_API_KEY mytool "$@"; }`. If the new
   variable should also be stripped from other consumers, add it to
   `bin/agent-keys.list` (sorted, one name per line) and to the list in
   [Managed key names](#managed-key-names); `tests/agent-keys.sh` fails
   while the two differ. An MCP server gets
   a pinned install under `mcp/<name>/` and a launcher like
   `bin/context7-mcp` that starts it by absolute path through `with-secret`;
   never launch it with `npx` or a bare name a project could shadow.
   Never add an `export` of the key anywhere, and never pass it as a command
   line flag. Machine-local wrappers in `~/.zsh_functions.local` follow the
   same rule: `config/zsh/.zsh_functions.local.example` shows the prefix
   assignment form in front of the external program (`VAR=value command \tool`)
   for a local model server and client. `command \` matters: before a shell
   function of the same name, zsh with `POSIX_BUILTINS` keeps the assignments
   exported in the calling shell.
4. Extend `tests/agent-keys.sh` for the new consumer.

### Residual risks

- A key inside a running process is readable by other processes of the same
  user (for example through its environment); `with-secret` narrows which
  processes hold a key and for how long, it does not isolate them from one
  another.
- `node` itself is resolved from `PATH` when the pinned server starts, and
  `NODE_OPTIONS` or similar variables in the launching environment still
  apply; only the package location is pinned.
- Qwen Code's own child processes (shell tools, MCP servers) have not been
  measured for key inheritance yet. They may receive the provider key from
  Qwen Code's environment, so protection for Qwen Code is partial until a
  measurement with a sentinel value verifies what they get.
- Copilot CLI keeps `COPILOT_PROVIDER_API_KEY` in its environment for the
  whole session. Its own child processes (shell tools, MCP servers) have not
  been measured for key inheritance yet and may receive it, so protection
  for Copilot CLI is partial until a measurement with a sentinel value
  verifies what they get.
- Long-running consumers, MCP servers in particular, hold their key in their
  environment for as long as they run. Restart them after rotating a key.
- Long-lived multiplexers (herdr, tmux) keep the environment they started
  with, and so do their existing panes and every agent they launch. Removing a
  global export from `~/.zshenv.local` does not reach them: a herdr server
  started before the cleanup kept all five former key names. Restart them from
  a clean shell, then check the names only (never the values) from a new pane:
  `python3 -c 'import os; print(sorted(n for n in os.environ if n in {"OPENROUTER_API_KEY", "XAI_API_KEY", "OBSS_LLM_API_KEY", "CONTEXT7_API_KEY", "JIRA_API_TOKEN"}))'`
  must print `[]`. If a restart has to wait, add a temporary
  `unset OPENROUTER_API_KEY XAI_API_KEY OBSS_LLM_API_KEY CONTEXT7_API_KEY JIRA_API_TOKEN`
  line to `~/.zshenv.local` and remove it after the restart. While it is
  there it also strips the key from any zsh script started through
  `with-openrouter` or `with-obss-llm`, so those scripts see no key.
- The Claude Code helper's output is held by Claude Code for that connection,
  so the Context7 key is in Claude Code's memory (not its environment) while
  the server is connected.
- The fixed tool paths stop a project directory on `PATH` from receiving the
  service account token. They do not stop code running as you that can write
  to `/opt/homebrew/bin` or `/usr/local/bin` (Homebrew owns those as your
  user) from replacing `op` there.
- Anyone who can run commands as you can run `secret-get` and read every key
  in the `agent-keys` vault (but nothing outside it). The command guard refuses
  `secret-get` to an agent when the command spells the name, and only as a
  tripwire (see "Agent Secret Hygiene"). Keep only agent-usable keys in that
  vault.

## Agent Secret Hygiene (partial)

These settings narrow what agent subprocesses can see. They are **partial
protection**, not a fix:

- **Claude Code MCP servers**: `CLAUDE_CODE_MCP_ALLOWLIST_ENV=1` in
  `config/claude/settings.json` starts each stdio MCP server with a safe
  baseline environment plus only that server's own configured `env`, instead
  of the whole shell environment. Give each server its own secret through its
  own `env` (stdio) or header (HTTP) entry, never on the command line.
- **Codex commands**: `[shell_environment_policy]` in
  `config/codex/config.toml` turns on Codex's built-in exclusion of variable
  names containing `KEY`, `SECRET` or `TOKEN` (this also drops `GH_TOKEN`;
  `gh` keeps working from the keyring) and adds `*PASSWORD*`, `*PASSWD*`,
  `*CREDENTIAL*`, `*_PAT` and `*PRIVATE*`.
- **Command guard**: `bin/agent-env-guard` is a PreToolUse hook for Claude
  Code (`settings.json`) and Codex (`config.toml`) that denies whole-environment
  dumps (`env`, `printenv` with no name, `export -p`, bare `set`,
  `declare -x`/`-p`), `ps` with environment flags (`-E`, BSD `e` as in
  `ps eww`) and reads of `/proc/<pid>/environ`. Ordinary `ps`,
  `printenv NAME`, `env NAME=value command` and `env -u NAME command` still
  run. **It is a best-effort tripwire, not a security boundary**: it blocks
  the dump commands it recognises and refuses forms it cannot read (for
  example zsh glob qualifiers, ANSI-C escapes, a redirection before the
  command name, a command name built from a variable or a glob, an option a
  wrapper table does not know, `env -S`, a shell reading stdin, nesting or
  size over the limits), with a short reason that does not quote the
  command. An allow only means that no recognised pattern matched: the hook
  blocks the patterns it recognises; a command that passes is not evidence
  of security. Everyday
  forms such as `git status && git diff`, `env FOO=1 true` and quoted
  here-documents pass. Codex runs the hook only after it is trusted with
  `/hooks`. Tests: `python3 -m unittest discover -s tests -p 'test_agent_env_guard.py'`
  (needs `sh`, `bash` and `zsh`; the shell corpus runs each case in a
  synthetic environment, never the real one).
- **Secret-read rule**: the same hook refuses an agent command that spells
  the name of a command or setting that prints a stored key. **Scope**: the
  rule examines only inputs whose text spells a guarded name (`secret-get`,
  `op` as a word, `OP_RUN_NO_MASKING`) after quotes and backslashes are
  removed and case is folded; each backslash-newline counts both as a line
  continuation and as a real newline, the two ways a shell can read it.
  Such an input is refused whole, whatever it
  would do, as a command string and as an argument list alike: the rule reads
  no shell syntax and keeps no list of harmless commands, so `secret-get
  <item>`, `op read`, `op item get` and `OP_RUN_NO_MASKING=1 op run` are
  refused by any path and inside any pipeline, substitution, `sh -c` string
  or wrapper, and so is a command that only mentions a name. An input that
  spells no guarded name is not examined by this rule: it gets the env-dump
  decision above, exactly as on `main`. **Access without spelling the name is
  an explicit protection limit** of this rule (see the limits below), not a
  finding. The rule lowers the chance of a mistake; it does not promise that a
  key never reaches tool output or a transcript.
  The refusal has one named reason, which states the guarded name that was
  spelled and never quotes the command. **Mentions are refused too**:
  `rg secret-get README.md`, `cat bin/secret-get`, `git log -- bin/secret-get`,
  `op --version`, `op whoami`, `op vault list`, `op item list`, a commit
  message or a here-document that holds a name, and the word `op` in prose.
  An earlier design read such inputs with a strict grammar and a list of
  read-only commands, and a listed command could still be made to run the
  guarded one (`git show --ext-diff` after a `diff.external` line written by
  the same input), so the list is gone. To read or search a file that
  mentions a name, an agent that has file tools uses them (the hook is
  registered for the shell tool only; whether Codex has a read path outside
  the shell tool was not measured), and it hands over text that holds a
  name from a file (`git commit -F <file>`). Keys stay usable through
  `with-secret <item> <VAR> <command>` and the launchers (`grok`, `jira`,
  `qwen`, `qwen-or`, `copilot-obss`, `with-openrouter`, `with-obss-llm`),
  which hand the value to one command and never print it; a call that spells
  no guarded name is not examined by this rule. Check that a key reads without
  displaying it with
  `with-secret <item> CHECK sh -c 'test -n "$CHECK"' && echo ok`. Why it
  exists: under zsh, `MULTIOS` makes `secret-get obss-llm 2>&1 >/dev/null | cat`
  send the value to the pipe as well as to `/dev/null` (bash prints nothing),
  which is how a key reached a session transcript. Humans running commands in
  their own terminal, outside an agent, are unaffected: the hook only sees what
  an agent types. Same limit as the rest of the guard: a tripwire, not a
  boundary.
- **Known limitations of the guard** (commands that still dump and pass; kept
  as `KNOWN_LIMITS` rows in `tests/agent_env_guard_shell_corpus.py`):
  - ENV-GUARD-11: a function body without braces is not checked, so
    `f() env; f` passes (dumps in zsh and dash).
  - ENV-GUARD-12: one named operand makes a declaration command pass, so
    `typeset -m PATH '*'` and `typeset -pm PATH '*'` (zsh) and
    `export -p PATH`, `export -p UNUSED` and
    `readonly FAKE_TEST_API_KEY; readonly -p PATH` (dash) list everything.
  - ENV-GUARD-13: `env` skips an operand whose value is unknown as if it were
    an assignment, so `env "$(printf env)" -u X` passes.
  - SECRET-LIMIT-01: a guarded command reached by another name is not
    examined, because the name is not spelled: a copy, symlink, alias or
    function (`mykey fake-item`).
  - SECRET-LIMIT-02: a script file is not read. One command can write it and
    another run it: a write that spells the name is refused, but
    `printf '%s-get x\n' secret > s.sh` passes and then `sh s.sh` passes
    (neither spells a name).
  - SECRET-LIMIT-03: a name that is not spelled in the text is not examined,
    whatever builds it: `find . -exec sec*et-get x ';'`, an interpreter string
    such as `python3 -c 'os.system("sec"+"ret-get x")'`, an `env` operand
    (`env "$(printf sec)ret-get" x`, the ENV-GUARD-13 family), or a
    configuration file a tool reads
    (`printf '[diff]\n\texternal = %s-get x\n' secret >> .git/config && git show --ext-diff`).
  - SECRET-LIMIT-04: a command run through `with-secret` or a launcher can
    print its own key, so `with-secret obss-llm KEY printenv KEY` passes.
  - SECRET-LIMIT-05: the spelling test is a test on the text, not on what a
    shell or a filesystem resolves. It removes the quotes of `$''` and `$""`
    and leaves the `$`, so `env secret-$''get x` (bash and zsh) and
    `env secret-$""get x` (bash) run the command and pass. Case is folded with
    `str.casefold()`, so the name written with the long s (`ſ`), which a
    case-insensitive macOS volume resolved to `s` when measured, is refused;
    that covers this one letter and is not a statement about every
    equivalence a filesystem applies. A backslash-newline is read both as a
    continuation and as a real newline (after an escaped backslash or inside
    a comment a shell reads the second), so `true x\\` newline `op item get x`
    is refused; the cost is that a real continuation directly next to `op`
    (`true x\` newline `op ...`, the single word `xop`) is refused as well.
  - ENV-LEXER-01: the lexer reads some forms differently from the shells, so
    inputs that dump the environment pass when they spell no guarded name (for
    example `echo ${x:-'}'$(env)'}'} #'`, `printf 'env\n' | bash /dev/stdin`,
    `{fd}>/dev/null env`, `if [[ -n x ]] env`). This is the defect class of
    issue #24 and is **not fixed** by the secret-read rule.
  - ENV-SUDO-K-01: `sudo -k env` passes (issue #25), **not fixed** here.
  - Anything the guard cannot see: what a started program, script file or
    interpreter does, and variables set outside the command.

What this does **not** solve:

- The global export chain: `config/zsh/.zshenv` sources `~/.zshenv.local`
  for every zsh, and anything exported there reaches every shell an agent
  starts, including the Claude Code Bash tool, whatever the settings above say.
  Secrets must not be exported globally.
- Same-user access to other processes' environments: any program running as
  your user can read them. The guard only inspects the command line the agent
  typed; it cannot see what a test, script or interpreter (node, python, ...)
  does once it runs.
- `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB` is intentionally not set: on Claude Code
  2.1.319 it forces the permission mode to `default` (bypass is ignored), and
  it cannot remove keys that shell startup files export again.

## Session startup context

Claude Code runs `"$HOME/bin/agent-session-context" claude` once per
`SessionStart`. It names the installed GitHub and browser tools without
running them. Run `gh-axi` or `chrome-devtools-axi` for a live view.

The optional Codex equivalent is `"$HOME/bin/agent-session-context" codex`.
In the user-managed `$CODEX_HOME/hooks.json`, replace the standalone
`lavish-axi` command in its existing SessionStart slot with that command,
then review it in `/hooks`. The installer leaves this file alone.

Both variants read the local Lavish session count from
`$LAVISH_AXI_STATE_DIR/state.json` (default `~/.lavish-axi/state.json`)
with `jq`. Only non-ended sessions with pending prompts count. The summary
omits paths, URLs and prompt text. It never polls or acknowledges feedback.
If the state file is missing or unreadable, startup continues silently.
Run `lavish-axi` for full guidance and session details. A package hook
reinstall can add a standalone dashboard back alongside this summary.

## Agent Config Guard (worker sessions)

`bin/agent-config-guard` is a Claude Code PreToolUse hook on the file tools
(`Write`, `Edit`, `MultiEdit`, `NotebookEdit`). It acts only in firstmate
worker sessions, where `FM_TASK_ID` is set; in every other session it exits
without output and changes nothing. It enforces decision 1c of the firstmate
permission rules: writing an active agent configuration file needs an
explicit grant line for that exact file and operation, even inside the
worker's own worktree and even when git tracks the file.

What it refuses in a worker session:

- A write whose path, or whose real path with symlinks resolved, is active
  agent configuration, unless the task brief holds a matching grant line.
  The classes are those of firstmate's agent-conduct report: Claude, Codex,
  Cursor and Gemini settings, hooks, MCP and rules files in any repository
  (`.claude/settings.json`, `.claude/settings.local.json`, `.claude/hooks/`,
  `.mcp.json`, `.codex/config.toml`, `.codex/hooks.json`, `.codex/rules/`,
  `.cursor/hooks.json`, `.cursor/cli-config.json`, `.gemini/settings.json`),
  `.git/hooks/`, user-level files under `~/.claude` (settings, hooks,
  `CLAUDE.md`, agents, commands, skills, plugins, keybindings) and
  `~/.claude.json`, under any `~/.codex*` (`config.toml`, `hooks.json`,
  `AGENTS.md`, rules, skills, agents), `~/AGENTS.md`, `~/CLAUDE.md`, shell
  rc files, LaunchAgents, firstmate's per-task guard files, and the hook
  executables `config/claude/settings.json` runs (`agent-config-guard`,
  `agent-env-guard`, `agent-env-tripwire`, `agent-session-context`). Each path is checked against
  `HOME` and `FM_HOME` both as written and with symlinks resolved. Class paths are compared case-insensitively, because the default
  macOS file system treats `.Claude/Settings.json` as the same file. Copies
  under temporary directories and inside the task's own data directory are
  scratch and pass. The data directory matches with exact case, both as
  written under `FM_HOME` and resolved, and only when the directory itself
  is not a symlink.
- A write to a hook executable, at either of its two places: the installed
  path `~/bin/<hook>`, and the file that path resolves to, which with the
  `install.sh link` layout is `bin/<hook>` in the checkout `~/bin` links to.
  The guard resolves `~/bin/<hook>` for each user home when it runs and
  checks whether the write target resolves to exactly that path, or else is
  the same file system entry: the same device and inode, or for a file that does not exist yet the same directory
  and name, with case folded only where that directory's file system folds
  case. So the link, the resolved path, a relative path, a path through any
  other symlink and a hard link reach the same decision, and a hook file
  that is missing is still protected against being created. Only that one
  checkout is protected: the same file in any other copy of this
  repository, such as a task's own worktree, is a different entry and stays
  writable, even when its path differs only by case (`Repo` and `repo` on a
  case-sensitive volume). That is how a change to the guards is delivered.
  After `install.sh copy` the copied `~/bin/<hook>` is the protected file
  and the checkout is not. The hook names are a fixed list in the guard
  (`HOOK_NAMES`); a hook added to `config/claude/settings.json` under a new
  name must be added there too, and a test fails until it is.
- Any write to a task grant record (`$FM_HOME/data/<task>/brief.md` or
  `launch-brief.md`). No grant line covers these. When `FM_HOME` is unset or
  relative, any `data/<task>/brief.md` or `launch-brief.md` and any
  firstmate guard file shape (`state/<task>.push-guard` and similar) is
  refused, since the home cannot be located.

Where grants come from: `$FM_HOME/data/$FM_TASK_ID/brief.md`, or
`launch-brief.md` only when `brief.md` does not exist. A missing brief, a
`brief.md` that is not a readable regular file, an unset `FM_HOME` or an
invalid `FM_TASK_ID` means no grant, so every matching write is refused.
Only fixed-form lines count; prose permission does not. A grant line starts
in column 0 and names one file and one operation:

    FM-GRANT v1 dispatch agent-config modify /Users/me/repo/.claude/settings.json
    FM-GRANT v1 2026-12-11T09:30:00Z agent-config create /Users/me/repo/.mcp.json

The operation is `create` for a `Write` to a file that does not exist yet
and `modify` for a `Write` over an existing file, an `Edit`, a `MultiEdit`
or a `NotebookEdit`. A timestamped line covers only calls at or after that
UTC second. A line that breaks the grammar (two spaces, an unknown operation,
a relative or non-normal path, an impossible date) grants nothing. The parser
is a self-contained port of `parse_grants()` from firstmate's agent-conduct
tool and is checked against the same conformance rows. When the written path
or its real path is active agent configuration, both must be covered, each by
its own line: a write through a symlink needs one line naming the link and
one naming its target. A line naming a path through a symlinked directory
covers the file at its resolved location. The deny message names the rule and
the exact lines to ask for, and never quotes file content.

What it does not cover: writes made through a shell (`Bash`, scripts,
interpreters), Codex sessions (decision 1b leaves Codex to detection by the
weekly conduct report), hard links to protected files other than the hook
executables, a file a hook executable reads or runs (the three hooks use
only the Python standard library today), and, except for the hook
executables, a write to the file a user-level symlink points at, for
example this repo's `config/claude/settings.json` in the checkout that
`~/.claude/settings.json` links to: that path is not in the class list. It
is a guard against accidental and careless edits, not a security boundary
against a hostile process.

Activation: `install.sh link` links `bin/` to `~/bin` and
`config/claude/settings.json` registers the hook. Tests:
`python3 -B -m unittest discover -s tests -p 'test_agent_config_guard.py'`
(synthetic `HOME` and `FM_HOME` in a temporary directory, never the real ones).

## ZSH Configuration

The shell environment is managed through [Zinit](https://github.com/zdharma-continuum/zinit) and organized across several files in `config/zsh/`:

| File               | Purpose |
|--------------------|---------|
| `.zshenv`          | Sets `XDG_CONFIG_HOME`, `ZDOTDIR`, `EDITOR`, `DOTFILES` (the absolute root of the dotfiles tree `.zshenv` resolves into, checked by its `install.sh`, `config/zsh/.zshrc` and `config/zsh/.zsh_functions`; unset when `~/.zshenv` is a copy) and `fpath`; history and `PATH` are set in `.zshrc` |
| `.zshrc`           | Loads plugins, completions, key bindings, and tool integrations |
| `.zsh_aliases`     | Shell, git, tmux, and tool aliases |
| `.zsh_functions`   | Helper functions (`g`, `md`, `docker open/close/flush`, etc.); `prepend_path` ignores relative and missing directories; sources `~/.zsh_functions.local` |
| `.zsh_functions.local.example` | Template for `~/.zsh_functions.local`, the untracked machine-only functions (local model servers and clients, one machine's project paths and venvs); its examples pass a key only in one process's environment |
| `.zsh_agent_keys`  | Per-command API key wrappers (`grok`, `jira`, `qwen`, `qwen-or`, `copilot-obss`, `with-openrouter`, `with-obss-llm`), see [Agent Keys](#agent-keys) |
| `.zprofile`        | Homebrew and tool-specific PATH setup |

### Plugins (via Zinit)

- [zsh-syntax-highlighting](https://github.com/zsh-users/zsh-syntax-highlighting)
- [zsh-completions](https://github.com/zsh-users/zsh-completions)
- [zsh-autosuggestions](https://github.com/zsh-users/zsh-autosuggestions)
- [fzf-tab](https://github.com/Aloxaf/fzf-tab)

### Key integrations

- [Oh My Posh](https://ohmyposh.dev) — prompt theme engine (config in `config/oh-my-posh/`)
- [zoxide](https://github.com/ajeetdsouza/zoxide) — smart `cd`
- [fzf](https://github.com/junegunn/fzf) — fuzzy finder with key bindings
- [direnv](https://direnv.net/) — per-directory environment variables

## Neovim

Configuration lives in `config/nvim/` and is symlinked to `~/.config/nvim`. Built on a [kickstart.nvim](https://github.com/nvim-lua/kickstart.nvim) foundation with custom plugins.

> [!Warning]
>
> The first time you run `nvim`, [lazy.nvim](https://github.com/folke/lazy.nvim) will automatically install all plugins. Expect some initial errors until installation completes.

Plugins can be synced headlessly from the command line:

```bash
vu   # alias for: nvim --headless "+Lazy! sync" +qa
```

### Notable plugins

Telescope, Treesitter, LSP (via lspconfig), blink-cmp, conform, nvim-tree, flash, trouble, gitsigns, todo-comments, vim-tmux-navigator, and language-specific setups for Go and Rust.

## Tmux

Configuration is in `config/tmux/tmux.conf` with a Catppuccin theme. Prefix is set to `Ctrl-A`.

### Setup

```bash
# Install the plugin manager
git clone https://github.com/tmux-plugins/tpm ~/.tmux/plugins/tpm

# Inside tmux, install plugins with:
# prefix + I
```

### Plugins

tmux-sensible, tmux-yank, tmux-resurrect, tmux-continuum, tmux-thumbs, tmux-fzf, tmux-fzf-url, tmux-sessionx, catppuccin-tmux, and vim-tmux-navigator.

![Tmux](https://github.com/user-attachments/assets/390cd17c-c7fc-4aba-894f-c88322274881)

## Terminal Emulators

### Ghostty

Primary terminal. Config in `config/ghostty/` with custom cursor shaders, Vesper dark / Catppuccin Latte theme, and MonoLisa font.

### WezTerm

Secondary GPU-accelerated terminal. Config in `config/wezterm/wezterm.lua`.

## Utility Scripts

Custom scripts in `bin/` are symlinked to `~/bin` and available on `$PATH`:

| Script               | Description |
|----------------------|-------------|
| `agent-keys.list`    | The managed agent key names (data, not a script), see [Agent Keys](#managed-key-names) |
| `agent-session-context` | Compact Claude and Codex [session startup context](#session-startup-context) |
| `agent-env-tripwire` | Claude Code `SessionStart` hook: warn, by name only, about credential-like variables in the session, see [Agent Keys](#session-environment-tripwire) |
| `brew-why`           | List installed packages and their dependents |
| `context7-config-check` | Check agent configs for a static Context7 key (`install.sh doctor`), see [Agent Keys](#agent-keys) |
| `context7-headers`   | Claude Code `headersHelper` for Context7, see [Agent Keys](#agent-keys) |
| `context7-mcp`       | Start the pinned Context7 MCP server with its key, see [Agent Keys](#agent-keys) |
| `extract`            | Extract any archive format automatically |
| `git-bare-clone`     | Clone a repo as a bare repository for worktrees |
| `git-create-worktree`| Create a new git worktree |
| `git-graph`          | Visual git log graph |
| `ip`                 | Print your public IP address |
| `jwt`                | Decode a JWT token |
| `sbx-sync`           | Copy Codex/Claude config into a Docker sandbox with `sbx cp`. Claude: only `CLAUDE.md`, `settings.json`, `statusline-command.sh`, `skills`, `agents`, `commands` and `hooks` (without `.trash`); transcripts, history and session state stay on the host. Codex: `~/.codex` without its machine state (sessions, logs, history, auth, databases, caches), with the `node_repl` and `MCP_DOCKER` MCP servers disabled in the copied `config.toml`. A link is copied as its content only when its target lies inside a copied entry or this repository's `config/`; any other link is skipped with a warning. If `find` reports an error while it lists a copied directory (or, for Codex, the top level of `~/.codex`), the run fails before it touches the sandbox. A top-level entry that cannot be seen at all, for example under an unreadable `~/.claude`, counts as missing. Each copied top-level entry replaces the sandbox's own in one step that is rolled back if it fails or is interrupted. An interrupted step that could not roll back is rolled back by the next run, even when that run has nothing to copy. Runs against the same sandbox home take turns through a `flock` lock in the sandbox, which covers recovery, the `config.toml` rewrite and placement. An upload left by a run that was killed is removed by a later run once the process id recorded in its name no longer appears in the host's process table; everything else in the sandbox home, such as its login and sessions, is kept |
| `secret-get`         | Read one key from the 1Password `agent-keys` vault, see [Agent Keys](#agent-keys) |
| `update`             | Update Homebrew packages and Neovim plugins|
| `wgh`                | Clean up ghost windows in AeroSpace |
| `with-secret`        | Run one command with one key in its environment, see [Agent Keys](#agent-keys) |
| `wtfport`            | Find which process is listening on a given port |

## Docker

A Dockerfile is provided to test the dotfiles setup in a Linux environment:

```bash
docker build -t dotfiles --force-rm .
docker run -it --rm dotfiles
```

## Preferred Apps and Tools

I almost exclusively work on macOS, but many of these are cross-platform.

| Category | Tool | Description |
|----------|------|-------------|
| Terminal | [Ghostty](https://ghostty.org) | Fast, native terminal emulator |
| Terminal | [WezTerm](https://wezfurlong.org/wezterm/) | GPU-accelerated terminal emulator |
| Shell | [Zsh](https://zsh.org/) | Default shell |
| Prompt | [Oh My Posh](https://ohmyposh.dev) | Cross-platform prompt theme engine |
| Window Manager | [AeroSpace](https://github.com/nikitabobko/AeroSpace) | Tiling window manager for macOS |
| Launcher | [Raycast](https://raycast.com) | Spotlight replacement |
| Fonts | [Nerd Fonts](https://nerdfonts.com) | MonoLisa + [SF Mono Nerd Font](https://github.com/shaunsingh/SFMono-Nerd-Font-Ligaturized) fallback |
| Navigation | [zoxide](https://github.com/ajeetdsouza/zoxide) | Smarter `cd` |
| File Listing | [eza](https://github.com/eza-community/eza) | Modern `ls` replacement |
| File Viewing | [bat](https://github.com/sharkdp/bat) | `cat` with syntax highlighting |
| Search | [ripgrep](https://github.com/BurntSushi/ripgrep) | Fast `grep` replacement |
| Search | [fd](https://github.com/sharkdp/fd) | Fast `find` replacement |
| Filtering | [fzf](https://github.com/junegunn/fzf) | Fuzzy finder |

## License

[MIT](./LICENSE) © Abdurrahman Alp Köken
