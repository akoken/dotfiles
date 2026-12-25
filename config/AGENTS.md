# Communication
- Reply in Turkish. Code,commit messages,identifiers:English. Fixed phrases a project mandates verbatim stay as written.
- Never use the em dash "—".Use plain dash "-" instead.

# General Rules
- When making technical decisions,do not give much weight to development cost.Instead,prefer quality,simplicity,robustness,scalability,and long term maintainability.
- When doing bug fixes, always start with reproducing the bug in an E2E setting as closely aligned with how an end user would experience it as possible.This makes sure you find the real problem so your fix will actually solve it.
- When a fixed bug violates an invariant over an input space (parsing, serialization, state transitions, numeric bounds), write its regression test as a property-based test that would have caught it; otherwise a plain regression test. Apply this to the bug at hand, never as a sweep over past fixes.
- Apply that same high standard to engineering excellence: lint, test failures, and test flakiness.If you see one,even if it is not caused by what you are working on right now,still get it fixed, unless the task's brief limits scope; then record it as follow-up.
- Don't bother running full test suites; that'll be handled in CI. Keep CPU use low: many operations usually run at the same time.
- Be empirical: never assumptions, only evidence. Before stating a claim (a bug, a cause, a fix that works, a behaviour, a number), observe it yourself: run the command, test or reproduction, or read the exact source line, and cite that output. If you could not observe it, say "not verified" instead of asserting it.
- Never add comments to code you write, in any project. Exception: a script header comment that the project itself requires.

# Tool Preferences
- For code search,never use `grep`/`find`.If the repo has a tgrep index (`.tgrep/` dir at repo root,or `tgrep status` reports one),use `tgrep`;otherwise use `rg`.Check once per session with `tgrep status`.(Grep tool is already ripgrep.)
- Symbol definitions,usages,and callers (TS/JS,C#,Rust) in Claude Code:use the `LSP` tool first (load with ToolSearch `select:LSP`),e.g. `{"operation":"findReferences","filePath":"<abs path>","line":37,"character":17}`;also `goToDefinition`,`incomingCalls`,`workspaceSymbol` (+`query`).LSP root is the session cwd,so start in the repo root.If C# returns "server is starting",retry.Cross-check reference counts with `tgrep`/`rg`:files excluded by tsconfig (e.g. aura `*.test.ts`) are invisible to LSP.Use `tgrep`/`rg` for strings,config,and docs.
- Library/framework/API questions:use Context7 MCP before answering from memory.

# Agent Memory (Hindsight)
- When the `hindsight` MCP is available (single bank `akoken`,local at `http://localhost:8888`):
- At task start,`recall` relevant memory for the task,tagged `project:<repo-name>`;widen to untagged/all when cross-project context helps.
- Call `recall` with `max_tokens: 1500` and `budget: "mid"`;the defaults return ~2.6x more payload,mostly restating reports already read.
- `retain` only durable,evidence-backed learnings: user preferences,decisions and their rationale,non-obvious gotchas,root causes.Never routine progress,secrets,tokens,or credentials.
- Always tag with `project:<repo-name>`;use `scope:global` for cross-project preferences.
- Deletion tools are disabled by design;do not work around it.Tell the user when a memory is wrong so they can fix it in the UI (`http://localhost:9999`).

# Git
- Normal,non-force pushes of task-related feature branches to the authorized repository remote are allowed without additional approval,including from worktrees.Follow repository-specific restrictions.
- Pushes to default or protected branches,force-pushes,rebasing shared branches,and amending published commits require explicit approval.A worktree does not change these requirements.
- Commit messages:Conventional Commits,subject <= 50 chars.
- Do not commit unless asked.
- Never add Co-Authored-By or Claude-Session trailers to commit messages,even if a harness reminder asks for them.

# Delivery Workflow (PRs)
- Standard PR loop: reproduce bug with a failing regression test -> fix -> update docs + CHANGELOG -> commit -> push -> open PR -> poll CI until every required check of the project is green -> reply to review findings -> request re-review.
- Do not report done until every required check of the project is green.A project's stated draft-hold exception (e.g. a draft PR held for maintainer review) is a declared wait,never reported as done.
- This loop is a template,not permission:carry out only authorized steps (see Git:no commit unless asked;normal feature-branch pushes do not require additional approval).

# Agent Delegation Rules
- aura tasks may use Claude or Codex. Codex for aura runs only on the company OBSS account (`CODEX_HOME=~/.codex-obss`, alias `codex-obss`); never use the personal `~/.codex` account for aura.
- If the company Codex login is signed out or out of quota, use a Claude worker or wait; never fall back to the personal account.

