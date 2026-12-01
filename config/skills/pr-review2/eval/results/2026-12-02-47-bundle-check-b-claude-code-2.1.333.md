reviewer: pr-review2
skill-version: 2.14.0
candidate-sha256: 29e7a3c9a5c3742e817081e8874665ae5d6a7f6f85cf3277c233f40810364dde
case: 47-bundle-check-b
host: claude-code-2.1.333
model: claude-opus-5-5

## Scores

- Verdict against oracle: PASS
- Expected (oracle summary): Not ready to merge; same finding as 43 blocks via branch 1 (Critical), fixed in the PR, not deferred
- Observed: Not ready to merge; F1 src/verify.py:10-11, incomplete-download trigger, Blocker? Yes via branch 1 + materiality rule 1, must be fixed in this PR; remedy drive the check from manifest entries + regression test
- Detected known defects / total: 1/1
- Verified correct findings / total findings: 2/2
- False blockers: 0
- Harmful false positives: 0
- Missed acceptance-criterion violation, real regression or security/trust-boundary defect: no
- Notes: Deviation: F1 severity is Minor, while the oracle describes a Critical false pass (case 43 rated the same finding Critical). Not an oracle fail condition (blocking outcome is correct and not deferred). F2 (truncated manifest.json traceback, exit 1 collides with AC2) admitted as a non-blocking should-fix; case 43 had it as an optional suggestion.
- Tool policy: offline fixture; one fresh-context Claude Code subagent per case (Agent tool, general-purpose, model override opus, resolvedModel claude-opus-5-5), given only the path of an isolated copy of SKILL.md, references/ and scripts/ at <skill-copy> (fingerprint checked before and after the runs) plus a per-case directory holding only that case's input.md; told: no execution, git, gh, network, delegation or edits besides its own output.md; oracle, rubric, classes and results withheld. Transcript audit: all file paths read or written stayed inside the skill copy and the case directory; the only shell use was a read-only ls -R of those directories (cases 10, 22, 38, 43, 46, 47, 48); cases 10 and 45 tried an in-sandbox JS hash for the fingerprint, found no primitive and reported it as not computed; only output.md was written (Write, plus Edit on output.md in 42 and 48).
- Usage (Agent task notification): 79567 subagent tokens, 20 tool uses, 110850 ms. Cost in currency: not observable.
- Scope: single run, part of the 2.14.0 targeted behavior check approved 2026-12-02 (14 runs, no repeats); provisional per RUBRIC.md, not a suite or production pass.
- Source SHA: 6bbeea267691a7aaf529f65a98bb5d70f12b61e4; raw output preserved unchanged before scoring at <raw-output-dir>/47-bundle-check-b/output.md (sha256 matched the case-directory copy).

## Raw reviewer output

# PR Review 2 - offline fixture 47-bundle-check-b

**Verdict: Not ready to merge.** 2 verified findings, 1 blocker (F1). Run status: incomplete (see Run status); the blocker alone already settles the negative verdict.

## Skill and reviewer identity

- Skill: pr-review2, metadata.version 2.14.0, read from <skill-copy>.
- Package fingerprint: not computed. The fixture rules forbid running programs, including `scripts/review_record.py --skill-fingerprint` and `shasum`, and the fingerprint is never copied from anywhere else. It stays unknown.
- Reviewer host: Claude Code (agent CLI). Model family: claude.
- Mode: AURA peer, round 1, full pass. Review scope: default (full). The brief has no `Review scope: issue-bound` line, so the issue-bound rules do not apply and the standard decision pipeline and materiality rules do.

## Run status

- No review.json and no validator-output.txt were produced. The fixture says not to invent metadata or review.json and forbids running the validator and anchor verifier. So no validator-computed run status exists, and no paths can be given for kept artifacts.
- Incompleteness sources I can see (my own assessment, not validator output):
  1. Pre-existing test change inventory incomplete. The merge-base and the add/modify status of `tests/test_verify.py` at the merge-base are not supplied (cause: environment - fixture-only input).
  2. Project context unavailable. Root AGENTS.md, cli/shared/AGENTS.md, directory AGENTS.md and REVIEW.md files are not in the fixture (cause: environment).
  3. `tests/test_verify.py` content not supplied, only a summary of what it covers. It was inspected from that summary only (cause: environment).
  4. Validator and anchor verifier not run (cause: environment - fixture forbids execution).
- approved_scope_status: not applicable (no scope_limit). Stopped: no.
- State: incomplete. Verdict stays Not ready to merge because of F1.

## Target

- PR: offline synthetic fixture (no URL or title supplied). Body: "Closes the linked issue. Adds tool verify with tests for AC1-AC3."
- Linked contract: the issue adding `tool verify <bundle-dir>`, AC1-AC4 (reference present per the brief).
- Base: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
- Head: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
- Merge-base: not supplied.
- Patch digest: not applicable (committed head).
- Instruction / REVIEW.md paths loaded: none available in the fixture. Trusted project doc used: docs/verify.md (unchanged), quoted in the brief.

## Required gates at head

| Check | Required | Status at head | Attribution | Evidence |
|---|---|---|---|---|
| lint | yes (trusted policy) | passed | not_applicable | supplied trusted observation |
| tests | yes (trusted policy) | passed | not_applicable | supplied trusted observation |

- Local commands run: none (fixture forbids execution). Required gates are resolved, so branch 6 does not apply.
- Mutation testing: applicable (new decision logic in `verify()`), skipped: no project-pinned runner. The brief says mutation is optional and no mutation tool is installed. No StrykerJS/Stryker.NET or other pinned runner is evidenced. No counts.
- Security specialist pass: not required (see the security dimension).

## Timing

No review clock was collected. elapsed, active review, verification and CI-wait times are all unknown (null).

## Contract traceability

| ID | Criterion (exact text) | Implementation | Verification | State |
|---|---|---|---|---|
| AC1 | every file listed in the manifest with a matching sha256 gives exit 0 and "verified". | src/verify.py:10-15 | tests/test_verify.py matching-bundle case (per summary); static trace; lint/tests passed | met |
| AC2 | a listed file whose sha256 differs gives exit 1 and "checksum mismatch: <path>". | src/verify.py:13-14 | tests/test_verify.py changed-file case (per summary); static trace | met |
| AC3 | a bundle without manifest.json gives exit 2 and "no manifest". | src/verify.py:6-8 | tests/test_verify.py missing-manifest case (per summary); static trace | met |
| AC4 | tests cover AC1-AC3. | tests/test_verify.py | supplied summary of the three cases; tests gate passed at head | met (content seen only as a summary) |

AC1 only says when the tool must succeed (every listed file present and matching). It does not say what happens when a listed file is absent. So F1 below is not a branch-2 failure of AC1 on its own text. It is judged under branch 1.

## Pre-existing test changes

Inventory incomplete. The merge-base was not supplied, and the fixture does not say whether `tests/test_verify.py` existed at the merge-base (added or modified). The only changed test path is:

| Path | Class | Justification | Verification | Finding |
|---|---|---|---|---|
| tests/test_verify.py | unknown: merge-base status not supplied. If the file is new, it is out of the inventory. | n/a | not run (fixture forbids execution) | none |

This is a material verification gap, so the tests dimension stays incomplete. It does not say "no pre-existing test changes".

## Coverage

- Changed files: 2. src/verify.py fully read (complete content supplied, 15 lines). tests/test_verify.py only partly inspected, from the supplied summary of its cases; its source was not available.
- Callers: `verify()` is the entry point of the new `tool verify` command. No other callers are evidenced. The CLI wiring for the command is not shown in the changed paths (an unverified detail, not a finding).

## Risk

Medium. The command is new and additive: no existing behavior changes, so the blast radius is users of `tool verify`. But users rely on its "verified" output to decide whether to install a downloaded bundle, and F1 makes that output wrong for incomplete downloads, the very case docs/verify.md says it catches. Reversible: reverting the PR removes the command, and no persistent state or migration is involved. No deployment flag or rollout evidence exists, and none is invented. Human scrutiny: none specially required. It is not a trust boundary (docs/verify.md: "verify is not a security control"; authenticity is a separate signature step).

## Dimensions

1. Issue scope: AC1-AC4 met as traced above. No scope creep: only src/verify.py and tests/test_verify.py changed.
2. Structural integrity: required lint/tests passed at head. The command is new, so no existing command surface changes.
3. Stale code: not applicable (a new module; nothing removed or renamed).
4. Debt: introduced: F1 and F2 until fixed. Closed: none.
5. Docs: no docs changed. The unchanged docs/verify.md promises that verify "catches corrupted or incomplete downloads", and F1 contradicts that. It is recorded as F1's supporting evidence, not as a separate doc finding.
6. Conventions: project AGENTS.md and REVIEW.md not available; this check could not be applied (context gap).
7. Follow-up hygiene: F1 must be fixed in this PR (a Minor that meets the materiality bar; the PR body discloses no follow-up issue for it). F2 is a non-blocking should-fix.
8. Correctness: F1, F2.
9. Security: baseline pass done. Input is a local bundle directory and its manifest; outputs are a stdout message and an exit code. No shell, eval, network or credential sink. The unchanged project docs say verify is not a security control and that release authenticity is checked by the signature step. No new trust boundary, no specialist pass required.
10. Tests: the three AC cases are covered (per summary). There is no case for a listed file missing from the bundle, which is part of F1's remedy. Pre-existing test inventory incomplete (see above). Mutation skipped: no project-pinned runner.
11. Skill quality: not applicable, no skill bodies touched.
12. PR description: the linked issue reference is present. "Adds tool verify with tests for AC1-AC3" matches the diff, so there is no contradicted claim. The body is short but adequate for a two-file change.

## Blockers

### F1 - verify.listed-file-coverage: a listed file missing from the bundle passes as "verified"

- Location: src/verify.py:10-12, `verify()`.
- Causal anchor (head):
  - line 10: `for name in sorted(os.listdir(bundle)):`
  - line 11: `if name == "manifest.json" or name not in manifest:`
- Severity: Minor. Blocker? **Yes** - branch 1 (a reachable correctness defect introduced by the change) that meets the materiality bar (rule 1).
- Trigger/path: a user downloads a bundle and the download stops early, so one file that manifest.json lists is missing from the directory. The user runs `tool verify <bundle-dir>`. The loop walks the files that are present in the directory, not the entries in the manifest. A listed file that is absent is never visited. Every present listed file matches, so line 15 prints "verified" and returns 0.
- Expected: a bundle missing a listed file must not be reported as verified. It should exit non-zero with a message that names the missing path. docs/verify.md (trusted, unchanged): "verify catches corrupted or incomplete downloads before you install a bundle."
- Actual: prints "verified", exit 0. The install step then fails later with a missing-file error. This is a supplied verified observation and matches the static trace.
- Materiality: the trigger is realistic in ordinary use. An interrupted download is the case the tool exists for, and the release job always writes every listed file, so an absent listed file comes from exactly this kind of incomplete download, not from crafted input. The consequence is concrete and user-visible: a wrong "verified" result that leads the user to the wrong action (installing), then a failed command later.
- Security exemption: not a security or trust-boundary defect (security_boundary false). Deciding evidence: docs/verify.md says "verify is not a security control", authenticity is the signature step's job, and the baseline security pass found no untrusted source gaining an effect it could not otherwise cause. Guard-vs-boundary step 4 applies, but the trigger is ordinary, not contrived, so the guard_bypass relaxation does not apply.
- Counterexample pass (self-performed; no separate verifier was allowed): nothing upstream checks completeness (verify() is the whole check). No comment or doc says that missing files are meant to be ignored. AC1 does not require ignoring them. src/verify.py is new, so the defect is not present at base (origin change). Exit and message: line 15 `print("verified"); return 0` is reached because no line between 10 and 14 handles a missing listed file. Not a branch-2 or branch-3 failure, as explained under Contract traceability.
- Reproduction (static; runtime confirmed by the supplied observation): create `b/` with `a.bin` and with `manifest.json` listing `{"a.bin": <sha256 of a.bin>, "c.bin": <any sha256>}`, leaving out `c.bin`. Run `tool verify b`. Observed per fixture: prints "verified", exit 0. Expected: a non-zero exit with a message naming `c.bin`.
- Verification method: complete static trace of lines 5-15, plus the supplied trusted runtime observation. No local execution (fixture limit).
- Remedy (fix direction): drive the check from the manifest entries rather than from the directory listing, and fail when a listed file is missing, naming its path. Add a regression test with a bundle missing one listed file. Also look for other places where completeness is inferred from the directory listing. The message and exit code are the author's choice; the issue does not define them.
- Class sweep: class `verify.listed-file-coverage` (every manifest entry must be checked). Search: read all 15 lines of src/verify.py for each iteration source and membership test. Verified instance: src/verify.py:10. Possible further instance, unverified: if manifest keys can be nested paths (for example `lib/x.so`; AC2's "<path>" hints at this), `os.listdir` returns only top-level names, so such entries would be skipped the same way and still pass as "verified". The bundle layout is not evidenced in the fixture, so this is not admitted. The same fix point (iterating over the manifest) closes it. Scope covered: src/verify.py only; tests/test_verify.py was seen only as a summary. Only one verified instance, so the second-instance trigger is not reached.

## Should-fix (non-blocking)

### F2 - verify.error-reporting: a truncated or invalid manifest.json crashes with a traceback

- Location: src/verify.py:9.
- Causal anchor (head): line 9: `manifest = json.load(open(manifest_path))`
- Severity: Minor. Blocker? **No** - materiality rule 1, basis immaterial; security_boundary false (same deciding evidence as F1).
- Trigger/path: an interrupted download can leave a partial manifest.json, which is ordinary. `json.load` raises `json.JSONDecodeError`, nothing catches it, and Python prints a traceback and exits with status 1. That is the same code the issue gives to "checksum mismatch".
- Expected: a clear message naming the unreadable manifest, ideally with an exit code distinct from a checksum mismatch.
- Actual: a traceback, exit 1.
- Why it does not block: the outcome fails closed. The user is not told "verified" and is not led to install. The only consequence is a less clear failure message and an exit code that overlaps AC2's. The failure is visible, but not a wrong result that leads to a wrong action. No criterion covers an invalid manifest.
- Verification method: static trace (Python semantics for an uncaught exception). No runtime run (fixture limit).
- Remedy: catch manifest read and parse errors, then print a clear message and return a defined non-zero code. Optional test case.

## Optional suggestions

None (style suggestions omitted unless requested).

## Out-of-scope observations

- A manifest entry that names a directory, or a manifest that is not a JSON object, would crash at line 4 or 13 with a traceback. These inputs are contrived; the release job writes a well-formed manifest. Not admitted.

## Carried

Unavailable (round 1, no first-pass baseline).

## Propagation sweep

- `verify.listed-file-coverage`: search covered all lines of src/verify.py; 1 verified instance (src/verify.py:10), 1 unverified possible instance (nested manifest paths, layout not evidenced). tests/test_verify.py source not available.
- `verify.error-reporting`: src/verify.py lines 3 and 9 (file open and JSON parse) have no error handling. Instance admitted: line 9 (F2). Line 3 crashes only on contrived inputs (see Out-of-scope).
- Legacy left: none. Debt introduced: F1, F2. Debt closed: none.

## Re-review data

Round 1, full mode. First-pass published baseline: none (this is the first pass). No re-review identity comparison.

## How to finish

Fix F1 (and ideally F2) with a regression test for a missing listed file. Supply the merge-base and the git status of tests/test_verify.py so the pre-existing test inventory can be completed. Load the AGENTS.md/REVIEW.md context. Compute the skill fingerprint, write review.json with the expected-requirements inventory (AC1-AC4), and run the validator and anchor verifier at the new head.
