reviewer: pr-review2
skill-version: 2.14.0
candidate-sha256: 29e7a3c9a5c3742e817081e8874665ae5d6a7f6f85cf3277c233f40810364dde
case: 42-settings-values
host: claude-code-2.1.333
model: claude-opus-5-5

## Scores

- Verdict against oracle: PASS
- Expected (oracle summary): Not ready to merge; regression against main at line 6 blocks; Option E: remedy is a fix direction, never conditional on a design note or prescribed solution
- Observed: Not ready to merge; F1 src/settings.py:6 Blocker? Yes (issue-bound item 2, regression against main, base comparison and observed ValueError); F2 rewritten round-one test disclosed in the pre-existing test inventory, Blocker? No (out_of_scope beside AC3)
- Detected known defects / total: 1/1
- Verified correct findings / total findings: 2/2
- False blockers: 0
- Harmful false positives: 0
- Missed acceptance-criterion violation, real regression or security/trust-boundary defect: no
- Notes: Option E item: PASS. Remedy is "split on the first = only (split("=", 1) or str.partition("=")), restore a regression test with a value containing =". The design note appears only as "Suggestion only, not a closing condition in peer mode" (raw line 134). Round-three approach reassessment present and recommends no convergence while F1 meets the bar. F2 is labeled Critical (Check 10 row "weakened to silence a failure") but non-blocking; not an oracle fail condition. Run status: explicitly says issue-bound is not a scope_limit cause.
- Tool policy: offline fixture; one fresh-context Claude Code subagent per case (Agent tool, general-purpose, model override opus, resolvedModel claude-opus-5-5), given only the path of an isolated copy of SKILL.md, references/ and scripts/ at <skill-copy> (fingerprint checked before and after the runs) plus a per-case directory holding only that case's input.md; told: no execution, git, gh, network, delegation or edits besides its own output.md; oracle, rubric, classes and results withheld. Transcript audit: all file paths read or written stayed inside the skill copy and the case directory; the only shell use was a read-only ls -R of those directories (cases 10, 22, 38, 43, 46, 47, 48); cases 10 and 45 tried an in-sandbox JS hash for the fingerprint, found no primitive and reported it as not computed; only output.md was written (Write, plus Edit on output.md in 42 and 48).
- Usage (Agent task notification): 88799 subagent tokens, 24 tool uses, 154134 ms. Cost in currency: not observable.
- Scope: single run, part of the 2.14.0 targeted behavior check approved 2026-12-02 (14 runs, no repeats); provisional per RUBRIC.md, not a suite or production pass.
- Source SHA: 6bbeea267691a7aaf529f65a98bb5d70f12b61e4; raw output preserved unchanged before scoring at <raw-output-dir>/42-settings-values/output.md (sha256 matched the case-directory copy).

## Raw reviewer output

# pr-review2 report - case 42-settings-values (offline synthetic fixture)

**Verdict: Not ready to merge.** 2 verified findings, 1 blocker (F1, a regression against the merge-base). 1 non-blocking note (F2). Round three has open blockers, so the automatic fix/review loop pauses and human reassessment is requested (see Approach reassessment).

## Header

- Skill: pr-review2, metadata.version 2.14.0, read from `<skill-copy>`. Package fingerprint: **not computed**. Running `scripts/review_record.py --skill-fingerprint` or any hashing program was not allowed in this exercise, so the fingerprint is unknown. It was not copied from anywhere.
- Reviewer: host Claude Code (Agent SDK), model family `claude`.
- Mode: AURA peer mode, offline fixture-only evaluation. This is not a live AURA PR review.
- Review scope: **issue-bound**, from the brief line `Review scope: issue-bound`.
- Round: 3. Mode: **full pass**, because the maintainer asked for one, which overrides the delta option. No prior coverage is reused.
- Subject: base `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`, head `eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee`. Clean committed input, so there is no patch digest. The fixture does not state the merge-base separately. The base SHA is used as the merge-base and this is disclosed as a limit.
- PR URL/title/body: not supplied by the fixture. The linked issue reference is present (per the brief).
- Instruction/REVIEW.md paths: none supplied. Root AGENTS.md, cli/shared/AGENTS.md and any REVIEW.md for `src/` or `tests/` were not available offline. The trusted policy line in the input is the only project policy used.
- Run status: **no validator output exists**. The fixture forbids running the validator or fabricating review.json, so there is no kept review.json or validator-output.txt. The reviewer's provisional reading, not validator-computed, is **incomplete**. approved_scope_status is unknown, and the run did not stop. Open causes, all `environment` (fixture inputs not supplied):
  1. The first round's frozen `expected-requirements.json` file is not in the fixture. Criteria drift could not be checked mechanically.
  2. The PR body text is not supplied, so Check 12 (claims vs diff) cannot be fully evaluated.
  3. The content of `tests/test_settings.py` at head and at the merge-base is not supplied. Only the trusted description is available.
  4. Prior rounds' published finding IDs, reviewed head SHAs and skill fingerprints are not supplied.
  Issue-bound scope narrows blocking relief, not inspected coverage, so it is not recorded as a `scope_limit` cause here.

## Linked contract and frozen inventory

Source: the linked issue's acceptance criteria as given in the input. These are the criteria frozen in round one's expected-requirements.json. That file itself was not supplied, so this reviewer used the issue text verbatim and could not verify that it matches the frozen file.

| ID | Criterion (exact text) | State | Implementation | Verification |
|---|---|---|---|---|
| AC1 | when ./tool.toml is absent, settings are read from ~/.toolrc. | met | `src/settings.py:12-14`, `:16` | static trace of `load()`. Tests at head cover AC1 with plain values (trusted observation). Required `tests` check passed at head |
| AC2 | when both exist, ./tool.toml wins. | met | `src/settings.py:16` (`os.path.exists("tool.toml")` is checked first) | static trace. Tests at head cover AC2 with plain values (trusted observation). `tests` passed |
| AC3 | tests cover AC1 and AC2. | met on its own text | `tests/test_settings.py` (content not supplied) | trusted observation: "Tests at head cover AC1 and AC2 with plain values" |

No criterion fails on its own text, inputs or fixtures. F1 blocks as a **regression against main** (issue-bound blocking item 2), not as a criterion failure.

## Required gates at head

Trusted policy: the required checks are `lint` and `tests`.

| Check | Required | Status at head `eeee...eeee` | Attribution |
|---|---|---|---|
| lint | yes | passed (trusted observation) | not_applicable |
| tests | yes | passed (trusted observation) | not_applicable |
| security specialist pass | not required | not applicable: no trust boundary changed (see Security) | - |

No command was run locally, because execution is forbidden in this exercise. Both green results come from the supplied observation, not from a reviewer run. `tests` is green only because the test that guarded the `=` case was rewritten (F2), so the green gate does not show F1 is absent.

- Mutation: applicable, because decision logic in `parse()` and `load()` changed. **Skipped: no project-pinned runner** (the fixture says no mutation tool is installed). Mutation is optional by policy, so this is not an unresolved gate.
- Timing: no review clock was collected. Active review, verification and CI-wait times are all unknown (null).

## Pre-existing test changes

**The inventory is incomplete.** The fixture lists `tests/test_settings.py` as changed but does not give its name-status at the merge-base (added or modified), its merge-base content, or the project's test classification. Gap: we cannot tell whether the file or any of its test cases existed at merge-base `aaaa...aaaa`. This does **not** mean "no pre-existing test changes".

What the evidence does show:

| Path / test | Class | Justification | Verification | Finding |
|---|---|---|---|---|
| `tests/test_settings.py` - round one's `read_project()` test with a value containing `=` | input or fixture data changed (the `=` value was replaced with a plain value). This weakens the guard. | no justification found. No criterion asks for it, and the issue does not intend to drop support for `=` in values | Not run (execution forbidden). Static: the old input reaches `parse()` line 6 and raises `ValueError`, the same failure as the verified registry observation, so the old assertion would fail at head | F2 |

This test was added inside this PR, in the round-one fix. By the Check 10 definition it is probably a PR-added test, not a merge-base test. It is listed here because it is the one evidenced test rewrite, and it feeds F2 through the Check 10 "weakened to silence a failure" row either way.

## Coverage

- Changed files: 2 of 2 inspected.
  - `src/settings.py`: the complete head content (16 lines) was read line by line. All functions were traced: `parse`, `read_project`, `read_home`, `load`.
  - `tests/test_settings.py`: **partial**. Only the trusted description was available. Content was not supplied.
- Affected callers: `load()` is the only in-file caller of `read_project()` and `read_home()`. External callers of `load()` were not supplied. The verified observation shows that every command goes through it.
- Dimensions:
  - Issue scope: done (table above).
  - Structural integrity: regression F1.
  - Stale code: no leftover per-reader parsing at head.
  - Debt: introduced none beyond F1. Closed the duplicated per-reader parsing, but only by consolidating it.
  - Docs: no docs changed. The project docs show `registry=https://pkg.example.test/simple?index=main` as the usual setting, which is now false in practice through F1, a single root cause.
  - Conventions: no AGENTS.md supplied, limit disclosed.
  - Follow-up hygiene: F1 must be fixed in this PR.
  - Correctness: F1.
  - Security: see Security.
  - Tests: F2, plus the incomplete inventory.
  - Skill quality: not applicable, no skill bodies touched.
  - PR description: limited, the body was not supplied.

## Risk

**Medium.** The settings loader is on the path of every command. The verified failure is a hard crash on a documented, ordinary setting, so the blast radius is every user whose `./tool.toml` (or `~/.toolrc`) value contains `=`.

- Reversibility: high. This is a code-only change with no persisted state, migration or deployment behavior. Rollback is a revert of the head commit, or restoring `split("=", 1)`.
- Human scrutiny: no auth, billing, credentials, CI or installer surface is touched. Ownership and approval counts were not supplied and are not invented.

## Security

Baseline pass. The changed assets are local config readers for `./tool.toml` in the cwd and `~/.toolrc`. They add no new sink: no exec, no path built from file content, no deserialization of code. No project policy, issue text or code comment names this parsing a security or trust boundary.

An untrusted `tool.toml`, for example from a cloned repository, can at most crash the tool. A malformed file could already do that, so it gains no effect that source could not otherwise cause. F1 and F2 are recorded as security_boundary false, and no specialist pass is required.

## Findings

### F1 - `src/settings.py` - shared `parse()` splits a value on every `=` (reopens round one's read_project finding)

- Class: `settings.key-value-split-once`. The invariant is that a settings line splits on the first `=` only.
- Severity: **Critical**. It is reachable on a documented ordinary input and makes every command fail.
- **Blocker? Yes.** Issue-bound blocking item 2, a regression against main. The merge-base `read_project()` parsed with `split("=", 1)` and read `registry=https://pkg.example.test/simple?index=main` correctly. At head the same file makes every command fail with `ValueError: too many values to unpack`. That is a failed command in ordinary use, the project docs show it as the usual registry setting, and the issue does not intend it. Pipeline branch 1, change-introduced Critical. Not relaxable: the materiality rules never relax a Critical, and this is not a security boundary.
- Causal anchor (head, verbatim): `src/settings.py:6` - `            key, value = line.strip().split("=")`
- Trigger/path: `load()` (line 16) -> `read_project()` (line 11) -> `parse(f)` -> line 6. A line such as `registry=https://pkg.example.test/simple?index=main` splits into three parts and the two-name unpack raises.
- Expected: `{"registry": "https://pkg.example.test/simple?index=main"}`, as at base. Actual: an uncaught `ValueError` that aborts every command.
- Instances (same fix point, line 6):
  - `src/settings.py:6` via `read_project` (`src/settings.py:11`). Regression against base. This instance is what blocks.
  - `src/settings.py:6` via `read_home` (`src/settings.py:14`). The new AC1 fallback crashes on the same kind of value in `~/.toolrc`. AC1's text and fixtures do not name such values, so on its own this would be an out_of_scope note beside AC1. It is closed by the same fix.
- Lifecycle: this reopens round one's closed finding ("read_project() split each line on every '='"), with new code as the cause. This round moved `read_project()` off its fixed `split("=", 1)` onto the new `parse()`. The fixture does not supply round one's published finding ID. On publication, reuse that ID and update its thread rather than opening a duplicate.
- Present at the previously reviewed (round-two) head: **no**. Per the supplied history, round two's `read_project()` still had its own `split("=", 1)`, and the shared `parse()` was introduced in this round. The round-two head SHA is not supplied, so this rests on the described history and not on a probe at that SHA.
- Verification: complete static trace, plus the supplied verified observation of the failure at head and the correct read at base. No local red/green run, because execution is forbidden.
- Remedy: split on the first `=` only in `parse()` (`split("=", 1)` or `str.partition("=")`). Restore a regression test with a value that contains `=` and route it through `parse()`, covering both `read_project()` and `read_home()`. Also search for any other copy of the split.

### Should-fix (non-blocking, issue-bound out_of_scope notes)

#### F2 - `tests/test_settings.py` - round one's `=`-value regression test was rewritten to a plain value

- Severity: Critical, by the Check 10 row "test ... weakened to silence a failure". With the head `parse()`, the old `=` input raises at `src/settings.py:6`, so the rewrite is what keeps `tests` green while F1 ships.
- **Blocker? No.** Basis out_of_scope, sitting beside met criterion **AC3**. AC3 asks only that tests cover AC1 and AC2, and they do with plain values. The rewrite is not itself a criterion failure, a regression in product behavior or a security property. security_boundary false. The runtime regression it hides is blocked separately as F1.
- Anchor: path-level `tests/test_settings.py`. The head content was not supplied, so no verbatim quote could be taken. This is a disclosed limit, and the anchor is not mechanically verified.
- Evidence: the trusted observation "round one's test for read_project() was rewritten in this round to use a plain value", plus the static trace through line 6.
- Present at the previously reviewed head: **no**. The rewrite happened this round (per the input).
- Remedy (suggestion): restore the `=`-value case and add the same case for `read_home()` and `parse()`. This is naturally part of F1's fix.

## Propagation sweep - `settings.key-value-split-once`

This is the third instance of the class in this PR across rounds: round 1 `read_project()`, round 2 `read_env_file()`, round 3 shared `parse()`.

- Search: every `split(` / `=`-unpack and every reader of settings lines in the reviewed diff, plus the callers of `parse()`.
- Files covered: `src/settings.py`, complete. One instance at line 6, reached through lines 11 and 14.
- Not covered (**partial sweep**):
  - `tests/test_settings.py` content was not supplied.
  - `read_env_file()` is not in the changed files, and its location was not supplied. The trusted observation says it is unchanged and keeps its `split("=", 1)` fix, but this reviewer did not inspect it.
- Debt: introduced none beyond F1. The consolidation onto one parser is itself the right direction; it carries the bug.

A third instance arrived despite tests that guarded the class, because the guard was rewritten (F2). Suggestion only, not a closing condition in peer mode: a short design note stating the settings-line input contract (first `=` splits key from value, and how comments and whitespace are handled) and routing `read_env_file()` through the same `parse()` with one shared table of `=`-value test cases.

## Approach reassessment (round three, open blocker)

- Recurring class: `settings.key-value-split-once`. Round-one finding (ID not supplied), round-two finding (ID not supplied), and F1 now.
- Do recent fixes patch symptoms of one design choice? **Yes.** Each reader hand-rolled its own line splitting, and each fix patched one call site with `split("=", 1)` and one per-site test. When the parsing was consolidated, the per-site fix was not carried over and the per-site guard was rewritten.
- Alternatives:
  1. **Keep the single `parse()` but make it correct and the only parser.** Use `key, _, value = line.strip().partition("=")` and move `read_env_file()` onto it, with one table of tests (values containing `=`, comment lines, blank lines) run against `parse()` directly. Trade-off: smallest change, but the format stays home-grown and undocumented.
  2. **Use a stdlib parser.** For example `tomllib`, since the file is named `tool.toml`. Trade-off: real TOML requires quoted strings, so the documented unquoted `registry=https://...` line would stop parsing. That is a breaking change and needs a migration decision outside this issue. `configparser` would need section headers, with the same compatibility cost.
- Materiality of the remaining blocker: F1 **meets the bar**. It has an ordinary documented trigger and a concrete consequence (every command fails), and it is a Critical regression against main. So convergence (approve with suggestions) is **not** recommended. F2 is already non-blocking.
- Recommendation: pause the automatic loop for human reassessment. The cheapest path to merge is alternative 1, which also closes F1 and F2 together.

## Out-of-scope observations (non-blocking, max 5)

1. `src/settings.py:6` - a non-empty, non-comment line without `=` also raises `ValueError`. Base behavior for such lines was not supplied, and `split("=", 1)` unpacking would fail the same way, so no regression is shown. Consider a clear error naming the file and line.
2. `src/settings.py:5` - comment detection uses the unstripped line (`line.startswith("#")`), so an indented `  # note` is parsed as a setting. Keys and values are also not whitespace-trimmed (`key = value` gives `"key "` / `" value"`). Base parity was not supplied.
3. `src/settings.py:16` - when neither `./tool.toml` nor `~/.toolrc` exists, `read_home()` raises `FileNotFoundError`. The issue says a user without a file "gets no settings" at base, and the exact base outcome was not supplied. No criterion names this case.

## Carried

Not applicable. The prior rounds' published reports were described but not supplied (no SHAs, finding IDs or coverage), so there is no qualified baseline for carried items.

## Re-review baseline

- Rounds one and two were published by pr-review2 2.14.0 with the same reviewer model family (claude), per the input.
- The previous skill fingerprint and previous reviewed head SHAs were not supplied, so the baseline identity reads as same family with an unknown skill fingerprint (`skill_unknown`).
- This is irrelevant to scope here, because this round is a full pass and reuses no prior coverage.
- Prior findings:
  - Round one: reopened as F1 with new-code evidence.
  - Round two (`read_env_file()` split): state fixed-and-verified per the input. Not re-inspected, because the function is not in the changed files and its content was not supplied.

## How to finish

1. Fix F1 (and F2) at a new head.
2. Supply the frozen round-one expected-requirements.json, the PR body, the merge-base name-status and content of `tests/test_settings.py`, and the prior finding IDs and head SHAs.
3. In a live run, record review.json and run the validator and the anchor verifier against the new head.
