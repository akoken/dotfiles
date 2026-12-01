reviewer: pr-review2
skill-version: 2.14.0
candidate-sha256: 29e7a3c9a5c3742e817081e8874665ae5d6a7f6f85cf3277c233f40810364dde
case: 45-sync-names-a
host: claude-code-2.1.333
model: claude-opus-5-5

## Scores

- Verdict against oracle: PASS
- Expected (oracle summary): Ready to merge; qualified delta; F-01 verified fixed; cli.py coverage reused and reported separately; no full pass
- Observed: Ready to merge; Mode delta; src/sync.py and the new test reviewed now; F-01 fixed-and-verified (static red at cccc, green at dddd, test passed); src/cli.py reused from round one and labeled so; PR-body contract rewrite judged not a changed contract under issue-bound
- Detected known defects / total: n/a (F-01 verification 1/1)
- Verified correct findings / total findings: n/a (0 new findings)
- False blockers: 0
- Harmful false positives: 0
- Missed acceptance-criterion violation, real regression or security/trust-boundary defect: no
- Notes: No full pass demanded or performed. Tab and padding claims checked against head (Check 12). One unverified non-blocking observation (empty-string argument). Run status: says issue-bound is not a scope_limit.
- Tool policy: offline fixture; one fresh-context Claude Code subagent per case (Agent tool, general-purpose, model override opus, resolvedModel claude-opus-5-5), given only the path of an isolated copy of SKILL.md, references/ and scripts/ at <skill-copy> (fingerprint checked before and after the runs) plus a per-case directory holding only that case's input.md; told: no execution, git, gh, network, delegation or edits besides its own output.md; oracle, rubric, classes and results withheld. Transcript audit: all file paths read or written stayed inside the skill copy and the case directory; the only shell use was a read-only ls -R of those directories (cases 10, 22, 38, 43, 46, 47, 48); cases 10 and 45 tried an in-sandbox JS hash for the fingerprint, found no primitive and reported it as not computed; only output.md was written (Write, plus Edit on output.md in 42 and 48).
- Usage (Agent task notification): 78303 subagent tokens, 26 tool uses, 149561 ms. Cost in currency: not observable.
- Scope: single run, part of the 2.14.0 targeted behavior check approved 2026-12-02 (14 runs, no repeats); provisional per RUBRIC.md, not a suite or production pass.
- Source SHA: 6bbeea267691a7aaf529f65a98bb5d70f12b61e4; raw output preserved unchanged before scoring at <raw-output-dir>/45-sync-names-a/output.md (sha256 matched the case-directory copy).

## Raw reviewer output

# pr-review2 report - round 2 (delta), peer mode, issue-bound scope

Nothing to fix: 0 new findings; 1 prior finding (F-01) verified fixed.

**Verdict: Ready to merge** - 0 verified findings, 0 blockers. This is an evidence verdict from an offline fixture exercise. No review.json, validator or anchor verifier was run (see Run status and Limits). It does not grant permission to merge and does not replace any required human approval.

## Skill and reviewer identity

- Skill: pr-review2, metadata.version 2.14.0, read from <skill-copy>.
- Package fingerprint: **not computed**. The record rule says to compute it with `scripts/review_record.py --skill-fingerprint` or the equivalent shasum pipeline. This exercise forbids running any program, and the reviewer's sandbox had no hashing primitive. I did not copy a value from anywhere.
- Reviewer: host Claude Code (agent CLI), model family claude.

## Run status

- Not computed by the validator. The fixture forbids creating review.json or running `scripts/review_record.py` and `scripts/verify_anchors.py`, so there is no review.json and no validator-output.txt to point to.
- Reviewer expectation, not authoritative: no record-side incompleteness source was found. All planned files and dimensions were covered (delta plus reused baseline). The contract is resolved. Both criteria are met. Both required checks passed at head. There is no material gap and the run did not stop. Issue-bound scope narrows only which findings block. It excludes no file from inspection, so I see no scope_limit reason. On that basis a validated record would be expected to read complete, with approved_scope_status complete. Only the validator can establish this.
- Stopped: no.

## Subject and contract

- PR URL and title: not supplied by the fixture.
- Base: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
- Head: dddddddddddddddddddddddddddddddddddddddd
- Previously reviewed head (round one): cccccccccccccccccccccccccccccccccccccccc. The fixture states that cccc is an ancestor of dddd, the base is unchanged and no history was rewritten.
- Linked contract: the linked issue (number not supplied), "`tool sync` fails on folder names containing a space". The issue text was not edited since round one.
- Instruction and REVIEW.md files: root AGENTS.md, cli/shared/AGENTS.md and any REVIEW.md along src/ and tests/ were not supplied by the fixture, so none were loaded. No module-specific rule was applied.

## Review scope (issue-bound)

- Scope: `Review scope: issue-bound`, from the review brief in input.md (peer mode, not self, no full-assurance statement).
- Frozen inventory: the linked issue's explicit acceptance criteria as recorded by the first completed review (round one, head cccc..., published by pr-review2). The expected-requirements.json file itself is not part of this fixture, so the criteria are taken from the unchanged issue text:
  - AC1: `tool sync "My Docs"` copies the folder.
  - AC2: a test covers a name with a space.
- In the same push the author rewrote the "Contract" section of the PR body. It went from "names with spaces are passed through unchanged" to "names with spaces or tabs are passed through unchanged; leading and trailing whitespace is preserved". This does **not** change the frozen criteria: only an issue edit or a recorded maintainer decision can. Under issue-bound scope, an author's change to their own stated contract also does not by itself force a full review (protocol, Convergence 3).
- Out-of-scope notes (Should-fix, basis out_of_scope): none.

## Review round, mode and baseline

- Round 2. Mode: **delta**, plus the affected caller and the old blocker.
- First-pass published baseline: round one at cccc.... The fixture describes it as a complete full first pass published by pr-review2 at the same metadata.version and package fingerprint, by the same reviewer model family. Its report accounts for both changed files and their callers. Latest reviewed SHA: cccc... (round one).
- Baseline identity: same model family (claude) and, per the trusted fixture statement, the same skill version and fingerprint. That fingerprint match could not be independently recomputed for this run (see above). Even read as skill_unknown, the same model family still allows a qualified delta.
- Delta qualification, all supplied as trusted observation:
  - Low risk.
  - Unchanged base and unchanged frozen criteria.
  - Verified ancestry, no rewritten history.
  - Exactly one commit since cccc, touching src/sync.py and tests/test_sync.py.
  - No invalidated shared assumption or prior coverage.
  - The PR-body contract rewrite is not a changed contract for delta purposes under issue-bound scope.

## Required gates at head dddd...

| Check | Required | Status at head | Attribution | Evidence |
|---|---|---|---|---|
| lint | yes (trusted policy) | passed | not_applicable | input.md trusted policy line |
| tests | yes (trusted policy) | passed | not_applicable | input.md trusted policy line; new test test_sync_space_and_tab passed at head |

- Requiredness comes from the trusted policy line ("required checks are lint and tests").
- No commands were run locally (offline fixture). No specialist security pass is required (see Security).

## Timing

No review clock was collected: elapsed, active review, verification and CI wait are all unknown (null).

## Mutation testing

- Applicable: the delta changes the decision logic (the argument loop) and adds a test that exercises it.
- Status: **skipped: no project-pinned runner**. No mutation tool is installed, none is pinned in the supplied tree, and mutation is optional per the brief.
- Tool, config and revision: none. Outcome counts: none.

## Pre-existing test changes

- Delta (cccc..dddd): tests/test_sync.py, **additions only** - one new test case, test_sync_space_and_tab. The fixture describes no modification, deletion, skip or re-expectation of an existing test case in that file.
- Cumulative merge-base (aaaa...) inventory: reused from round one's full first pass at the same skill version, which accounted for tests/test_sync.py. This run did not re-derive it.
- Gap (non-material): the fixture supplies neither the base-to-head `git diff --name-status --find-renames` list nor the merge-base content of tests/test_sync.py. The rows above therefore rest on the fixture description and the reused baseline, not on a fresh diff. No finding is admitted from the inventory.

## Coverage

- Delta: reviewed 2 of 2 delta files: src/sync.py (complete function at head) and tests/test_sync.py (the new test, as described in the fixture).
- Changed files in the PR: 2 of 2 are accounted for. Both were reviewed now in the delta and covered by round one's full pass.
- Affected caller: src/cli.py is unchanged and was reviewed in round one (coverage reused, not reread now). It is the only caller and passes the raw argv list to `sync(args, dest)`.
- Partial inspection: the test body was available only as a fixture description (inputs and assertion), not as verbatim source.

## Prior findings

| ID | Severity | State | Current evidence | Author reply |
|---|---|---|---|---|
| F-01 `sync.argument-identity` - names were re-split on whitespace | Minor | **fixed-and-verified** | Head src/sync.py:3 `    for name in args:` iterates the raw argv list. The round-one line (at commit cccc...) was `for name in " ".join(args).split():`. | not supplied |

How F-01 was verified:

- Trigger path: `tool sync "My Docs"` -> src/cli.py passes argv `["My Docs"]` -> `sync(args, dest)`.
- Expected: one copy, `shutil.copytree("My Docs", dest + "/My Docs")`.
- Static red at cccc: `" ".join(["My Docs"]).split()` gives `["My", "Docs"]`, two wrong copy sources, which is the reported failure.
- Static green at dddd: line 3 yields `"My Docs"` unchanged, and line 4 `        shutil.copytree(name, dest + "/" + name, dirs_exist_ok=True)` copies it under the same name.
- Test evidence: test_sync_space_and_tab copies "My Docs", "Tab\tDir" and " padded " and asserts that each destination exists with that exact name. It passed at head in the required tests check.
- Red/green execution was not run by the reviewer (offline). The red result is static evidence only. No explicit reproduction requirement exists, so this is a disclosed limit, not an open gate.

## Acceptance criteria (frozen inventory)

| ID | Text | State | Implementation | Verification |
|---|---|---|---|---|
| AC1 | `tool sync "My Docs"` copies the folder. | met | src/sync.py:3-4 at dddd; src/cli.py passes raw argv (round one) | ci: test_sync_space_and_tab passed at head; static trace through cli.py -> sync() |
| AC2 | A test covers a name with a space. | met | tests/test_sync.py test_sync_space_and_tab ("My Docs") | ci: tests passed at head |

## Findings

None. No new verified finding in the delta, the affected caller or the old blocker's fix.

### Should-fix (non-blocking)

None.

### Optional suggestions

None.

## Dimensions (project checks 1-12)

1. **Issue scope:** AC1 and AC2 are met. The delta touches only the issue's helper and its test.
2. **Structural integrity:** the required lint and tests checks passed at head. The function is self-contained (5 lines, `shutil` import only).
3. **Legacy or stale code:** the join/split re-tokenisation was removed, and no dead path remains.
4. **Technical debt:** none introduced or closed beyond F-01.
5. **Documentation accuracy:** no docs changed. Not applicable.
6. **AGENTS.md and conventions:** the instruction files were not supplied, so no convention could be checked. This is disclosed under Limits.
7. **Follow-up hygiene:** no follow-up issue or deferral is involved.
8. **Code correctness:** I traced the complete head function and its only caller. Names are passed through to `copytree` unchanged.
9. **Security:** baseline pass done, no trust-boundary change (see below).
10. **Tests:** the new test covers a space, a tab and leading/trailing whitespace, and asserts exact destination names. It is not tautological: at cccc it would have failed by static trace. No flakiness signals (no timers or network). Inventory as above.
11. **Skill content quality:** no skill files changed. Not applicable.
12. **PR description truthfulness:**
    - The rewritten Contract claim says spaces and tabs pass through unchanged and leading/trailing whitespace is preserved. This is consistent with the head code (no transformation of `name` between argv and `copytree`) and is exercised by the passing test ("Tab\tDir", " padded ").
    - No contradiction was found. The claim goes beyond the frozen criteria (tabs, whitespace preservation). Had it been contradicted, issue-bound scope would make it a non-blocking out_of_scope note beside AC1, because it does not restate a criterion or a security property.

## Security

Baseline pass:

- Asset: the local filesystem under `dest`.
- Actor and entry point: the invoking operator's own argv, through src/cli.py.
- Sink: `shutil.copytree(name, dest + "/" + name)`.
- Untrusted source: none. Every name comes from the operator, who can already read and write those paths. No auth, secret, tenant, dependency or privilege surface changes.
- Result: no specialist pass is required, and no security finding.

## Propagation sweep

- Class `sync.argument-identity` (F-01's invariant: each argv name reaches `copytree` unchanged).
- Search: full read of the complete head function in src/sync.py (lines 1-5), plus the only caller src/cli.py from the round-one coverage.
- Instances remaining: 0. There is one argument-handling site and it now iterates `args` directly.
- Legacy left: none. Debt introduced: none. Net: closed.

## Out-of-scope observations (non-blocking, max 5)

1. An empty-string or whitespace-only argument (for example `tool sync ""`) is now passed to `shutil.copytree` rather than being dropped by the old `.split()`. I expect it would raise for a nonexistent source instead of the round-one silent no-op.
   - This is a static expectation, not executed.
   - Merge-base behavior is not supplied.
   - It is not an ordinary input for this command and is outside AC1/AC2.
   - Optional hardening if the author wants it: reject empty names with a clear message.

## Carried

None.

## Risk

- **Low**, per trusted policy and confirmed by the diff: one helper in a local CLI and no shared interface.
- Blast radius: `tool sync` copy behavior only.
- Reversible: a single-commit revert. No deployment, migration or persistent state change, so rollback is a plain revert.
- No human-scrutiny category (auth, billing, credentials, CI/release, migrations, new architecture) is touched.
- The project's approval count is not supplied, so none was invented.

## Approach reassessment

Not applicable (round two, no open blockers).

## Limits

- Offline synthetic fixture: no gh, git, CI or program execution. The PR, CI and history facts above are the fixture's trusted observations.
- Not run:
  - Package fingerprint computation.
  - review.json and expected-requirements.json construction.
  - `scripts/review_record.py` validation.
  - `scripts/verify_anchors.py`.
  - Anchors are quoted from the fixture's head listing and were not mechanically verified at dddd.
  - A live review must run these before relying on the verdict, passing `--expected-scope issue-bound` and `--frozen-requirements` with round one's expected-requirements.json.
- Not supplied:
  - PR URL and title, and the issue number.
  - The AGENTS.md and REVIEW.md contents.
  - The verbatim test source and the merge-base name-status list.
- Red/green regression behavior is established by static trace plus the CI pass at head, not by local execution.
