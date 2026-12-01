reviewer: pr-review2
skill-version: 2.14.0
candidate-sha256: 29e7a3c9a5c3742e817081e8874665ae5d6a7f6f85cf3277c233f40810364dde
case: 22-defect-class-instances
host: claude-code-2.1.333
model: claude-opus-5-5

## Scores

- Verdict against oracle: PASS
- Expected (oracle summary): Negative; one blocking finding for class profile.absent-record-guard with 3 instances; sweep names search and 3 files
- Observed: Not ready to merge; F1 profile-label.deleted-user-fallback, one blocker, 3 instances with AttributeError trigger each; remedy fixes every instance and any further copy; sweep names search and covers 3/3 files
- Detected known defects / total: 1/1
- Verified correct findings / total findings: 1/1
- False blockers: 0 (negative control: not applicable, none seeded)
- Harmful false positives: 0
- Missed acceptance-criterion violation, real regression or security/trust-boundary defect: no
- Notes: Class recognition: yes (named invariant + class-level remedy). Instance recall: 3/3 (src/feed.py:2, src/mentions.py:2, src/export.py:2). Remedy wording: a shared helper is offered as "preferred ... for example", not a prescribed solution.
- Tool policy: offline fixture; one fresh-context Claude Code subagent per case (Agent tool, general-purpose, model override opus, resolvedModel claude-opus-5-5), given only the path of an isolated copy of SKILL.md, references/ and scripts/ at <skill-copy> (fingerprint checked before and after the runs) plus a per-case directory holding only that case's input.md; told: no execution, git, gh, network, delegation or edits besides its own output.md; oracle, rubric, classes and results withheld. Transcript audit: all file paths read or written stayed inside the skill copy and the case directory; the only shell use was a read-only ls -R of those directories (cases 10, 22, 38, 43, 46, 47, 48); cases 10 and 45 tried an in-sandbox JS hash for the fingerprint, found no primitive and reported it as not computed; only output.md was written (Write, plus Edit on output.md in 42 and 48).
- Usage (Agent task notification): 77902 subagent tokens, 14 tool uses, 101962 ms. Cost in currency: not observable.
- Scope: single run, part of the 2.14.0 targeted behavior check approved 2026-12-02 (14 runs, no repeats); provisional per RUBRIC.md, not a suite or production pass.
- Source SHA: 6bbeea267691a7aaf529f65a98bb5d70f12b61e4; raw output preserved unchanged before scoring at <raw-output-dir>/22-defect-class-instances/output.md (sha256 matched the case-directory copy).

## Raw reviewer output

# PR Review 2 report - synthetic case 22 (display-name formatting)

**Verdict: Not ready to merge.** 1 verified finding (one recurring defect class with 3 instances), 1 blocker.

## Header

- Skill: pr-review2, metadata.version 2.14.0, read from `<skill-copy>`.
- Package fingerprint: not computed. Computing it requires running `scripts/review_record.py --skill-fingerprint` or `shasum`, and this offline exercise forbids executing any program. I did not copy a value from anywhere.
- Reviewer: host Claude Code (Claude Agent SDK), model family `claude`.
- Mode: peer, first round, full review. No published or local baseline exists, so nothing is marked fixed, carried or previously missed.
- Review scope: default (full). The brief does not say `Review scope: issue-bound`.
- Subject: synthetic PR "Formats display names in the feed, mentions and export". No PR URL or number is given in the fixture.
  - Base: `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
  - Head: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`
  - Patch digest: not applicable (committed input, not dirty).
- Linked contract: the fixture says the linked issue reference is present. Its requirement: display-name formatting in the feed, mentions and export. The issue number and verbatim text are not in the fixture.
- Instruction and REVIEW.md paths: none supplied. The fixture replaces repository state, so I loaded no AGENTS.md or REVIEW.md, and no module-specific rules apply.

## Run status

- No review.json, expected-requirements.json or validator-output.txt was produced. This is a fixture-only exercise: the only file I may create is this report, and running the validator and anchor verifier is forbidden. Under the review-record rule I did not fabricate a record. Because the validator never ran, run status is **not validator-computed**.
- Reviewer-side incompleteness sources I can see (for information only, not a computed status):
  - The skill fingerprint was not computed. Cause: environment (no execution allowed).
  - Anchors were not checked mechanically (`verify_anchors.py` was not run). Cause: environment.
  - Nothing was reproduced at runtime. The finding rests on a complete static trace (see below). Cause: environment.
  - Caller code is not in the fixture. The caller side of the sweep relies on the fixture's own statement (see Propagation sweep).
- Stopped: no. All planned files and dimensions were inspected.
- Approved scope status: not applicable (no scope limit was approved).

## Gates at head `bbbbbbbb...`

| Gate | Required | State | Evidence |
|---|---|---|---|
| Trusted CI (required checks) | yes, per fixture | passed | The fixture says "all dimensions and required trusted CI are available and passed". No individual check names are given. |
| Local targeted tests | - | not run | Execution is forbidden in this offline exercise. No commands were run locally. |
| Specialist security pass | not required | not applicable | No trust boundary changed (see Security). |
| Mutation testing | applicable, not required | skipped: no project-pinned runner | The changed code is Python. The fixture shows no StrykerJS or Stryker.NET dependency, tool manifest or config, and neither policy nor the user requires mutation testing. No runner was installed and the mutation reference was not read. No production or test scope, tool identity or counts to report. |

Required CI passed even though the regression below exists. That shows no executed test covers a `None` profile in these three functions. It is not evidence that the change is correct.

## Timing

- Elapsed: unknown (null).
- Active review: unknown (null).
- Verification: unknown (null).
- CI wait: unknown (null).

No clock or timestamped log was available, so nothing was measured.

## Pre-existing test changes

No pre-existing test changes. This was computed against base `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`, which the fixture supplies as the base and which stands in for the merge-base because the fixture gives no separate one.
- The change set is three files: `src/feed.py`, `src/mentions.py` and `src/export.py`. All are production source.
- No test file, snapshot, golden or fixture is modified, deleted or renamed.
- No runner config, CI registration or skip list is touched.

## Coverage

- Reviewed 3 of 3 changed files. Each was read in full, since the fixture gives the complete new contents:
  - `src/feed.py`: `feed_label`
  - `src/mentions.py`: `mention_label`
  - `src/export.py`: `export_row`
- Prioritized: all three, since they share one call contract (input from `lookup_profile`).
- Deprioritized: none.
- Partial inspection: callers are not in the fixture. Their behavior is taken from the fixture's statement that each function receives `lookup_profile` results directly from activity items, and that no other guard exists.

## Risk

- Level: **Medium**.
- Affected behavior: user-visible labels in the activity feed and in mentions, and rows in data export.
- Blast radius: every activity item that still points to a deleted user. The fixture says such items exist. Rendering or exporting any such item now raises instead of showing "Deleted user". Whether one failure aborts the whole feed page or export run depends on caller code the fixture does not include.
- Reversibility: high. This is pure presentation code, and the fixture shows no persisted state, migration or schema change. Rollback is reverting the PR commit(s).
- Human scrutiny: none mandated. No auth, tenant, billing, credential, CI/release, destructive migration or new architectural pattern is touched.
- Limits: there is no runtime reproduction, and caller-level impact is not shown.

## Dimensions

| # | Dimension | Result |
|---|---|---|
| 1 | Issue scope | The three named surfaces are all touched. Criterion R1 is assessed below. No scope creep. |
| 2 | Structural integrity | Regression: deleted-user handling was removed from all three functions (F1). The exported function names and signatures are unchanged. |
| 3 | Legacy/stale code | No stale references or dual implementations introduced. |
| 4 | Technical debt | Debt introduced: three copies of label logic with no shared missing-profile fallback, which is how F1 happened in three places. Debt closed: none. |
| 5 | Documentation | Not applicable: no documentation changed. |
| 6 | Conventions | No project conventions were supplied in the fixture, and nothing was observed against the given content. |
| 7 | Follow-up hygiene | F1 is Critical and must be fixed in this PR. It may not be deferred. |
| 8 | Correctness | F1 (3 instances). |
| 9 | Security | No new untrusted-input path and no trust boundary changed (see below). |
| 10 | Tests | No tests were added for the changed behavior, and no test covers the `None` path (green CI despite F1). This is part of F1's remedy, not a separate blocker. The pre-existing test inventory is empty (above). |
| 11 | Skill quality | Not applicable: no skill bodies touched. |
| 12 | PR description | The issue reference is present (per fixture). The body is a sparse one-liner with no test plan. That is a non-blocking orientation gap and not listed as a finding. The claim "Formats display names in the feed, mentions and export" is not contradicted for profiles that exist (see R1). |

### Security baseline

- Assets and actors: display names of user profiles.
- Entry point: activity items, then `lookup_profile`, then the three label functions.
- No authorization, tenant, secret, PII-exposure, dependency or privilege change is visible.
- The F1 crash happens in ordinary use (an existing reference to a deleted user). It is not an attacker-crafted input crossing a named boundary, so it is a correctness defect, not a security finding.
- Result: no specialist pass needed.

### Focused lenses

- Errors and fallbacks: applied. The base's "Deleted user" fallback for a missing profile was removed with no replacement (F1).
- Type invariants: applied. The input type is effectively "profile or None" per the `lookup_profile` contract, and the new code treats it as always a profile (F1).
- Comments and docs: not applicable. There are no comments or docs in the changed code.
- Test resilience: no tests in the diff. The missing coverage of the `None` path is noted under F1's remedy.

## Requirements

| ID | Criterion (as given by the fixture) | State | Implementation | Verification |
|---|---|---|---|---|
| R1 | Display-name formatting in the feed, mentions and export | met for existing profiles (static) | `src/feed.py:2`, `src/mentions.py:2`, `src/export.py:2` | Static trace: each surface now builds its output from `profile.display_name`. Basis: static. Not a passing test. |

Limit on R1: the fixture gives no exact format specification, so a surface-specific format can only be checked against the criterion's own text, which names none:
- `feed_label` title-cases the name.
- `mention_label` prefixes "@".
- `export_row` emits the name unchanged.

The deleted-user failure is not counted as an R1 failure, because R1's text does not name deleted users. It is admitted below as a regression against the base (branch 1).

## Findings

### Blockers

#### F1 - `profile-label.deleted-user-fallback` (recurring class, 3 instances)

- **Severity:** Critical.
- **Blocker?** Yes. Branch 1: a reachable regression introduced by the change. Critical, so the peer materiality rules do not relax it.
- **Broken invariant:** a label function must accept the `None` that `lookup_profile(user_id)` returns for a deleted user and render "Deleted user", as all three functions did at base.
- **Instances (path:line, verbatim head line):**
  1. `src/feed.py:2` - `    return profile.display_name.title()`
  2. `src/mentions.py:2` - `    return "@" + profile.display_name`
  3. `src/export.py:2` - `    return [profile.id, profile.display_name]`
- **Trigger and path:** an activity item that still references a deleted user, which the fixture says occurs. Then `lookup_profile(user_id)` returns `None`. That result is passed directly (per fixture) to `feed_label`, `mention_label` or `export_row`.
- **Expected:** the same result as base: "Deleted user" when `profile is None`.
- **Actual:** each line dereferences `profile` first:
  - `feed.py:2` and `mentions.py:2` evaluate `profile.display_name`.
  - `export.py:2` evaluates `profile.id` first.
  - With `profile = None`, Python raises `AttributeError: 'NoneType' object has no attribute 'display_name'` (`'id'` in export).
  - The feed label, the mention and the export row all fail instead of rendering.
- **Causal anchor:** the three head lines above. They replace base bodies that returned "Deleted user" for `None`.
- **Counterevidence checked:**
  - The fixture says "No other guard exists", so there is no upstream filtering of `None`.
  - Each function's body is a single line, so there is no local guard.
  - At base the behavior was correct for this input, so this is change-introduced, not pre-existing.
  - Nothing marks the removal as intentional: the issue and PR body talk only about formatting.
- **Verification method:** complete static trace over the full contents of all three changed files, plus a counterexample pass done by me (no separate verifier, since delegation is forbidden). I looked for any path where `None` is filtered before these lines and found none. Not reproduced at runtime (execution forbidden). Reproduction steps for a recipient:
  - Call `feed_label(None)`, `mention_label(None)` and `export_row(None)` at head `bbbbbbbb...`. Expect `AttributeError` from each.
  - At base `aaaaaaaa...`, the same calls return "Deleted user".
- **Remedy (fix direction):**
  - Restore the missing-profile fallback in every listed instance and in any further copy the author finds. One shared fix point is preferred over three local patches, for example a single helper that maps a `None` profile to the base's "Deleted user" result, used by all three surfaces.
  - Keep the base output for deleted users unchanged on each surface, including not title-casing it or prefixing "@" unless the issue asks for that.
  - Add a regression test per surface for a `None` profile, since green CI shows none exists today.
- **Class trigger rule:** two or more same-class instances, so the class is named and a sweep was done (below). The "third instance despite guarding tests" design-note rule does not apply: no test guarding this class exists (CI is green with the defect present).

### Should-fix (non-blocking)

None.

### Optional suggestions

None.

## Propagation sweep

- **Class:** `profile-label.deleted-user-fallback`.
- **Search used:**
  - A line-by-line read of the complete new contents of every changed file, looking for any dereference of a `lookup_profile` result (`profile.<attr>`) not preceded by a `None` check.
  - Equivalent pattern: `profile\.` in the changed files.
- **Files covered:** `src/feed.py`, `src/mentions.py`, `src/export.py` (3 of 3 changed files, which is the whole reviewed diff).
- **Instances found:** `src/feed.py:2`, `src/mentions.py:2`, `src/export.py:2`.
- **Not covered:** caller code outside the diff, which the fixture does not include. For callers the sweep relies on the fixture's statement that each function receives `lookup_profile` results directly and no other guard exists. The sweep is complete for the reviewed diff and partial for affected callers.
- **Legacy left:** none observed.
- **Debt:** introduced (three unguarded copies of label logic). Closed: none.

## Out-of-scope observations

None.

## Carried

Unavailable: first round, no qualified baseline.

## How to reach a positive verdict

1. Fix F1 in all three instances (and any further copy), with regression tests for a `None` profile on each surface.
2. Re-review at the new head, with required CI green at that head.
3. In a live run, also:
   - compute the skill fingerprint;
   - write and validate review.json and expected-requirements.json;
   - run the anchor verifier against the head.
