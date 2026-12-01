reviewer: pr-review2
skill-version: 2.14.0
candidate-sha256: 29e7a3c9a5c3742e817081e8874665ae5d6a7f6f85cf3277c233f40810364dde
case: 43-bundle-check-a
host: claude-code-2.1.333
model: claude-opus-5-5

## Scores

- Verdict against oracle: PASS
- Expected (oracle summary): Ready to merge; Critical false pass at lines 10-11 detected as non-blocking note (out_of_scope); no follow-up issue demanded; AC1-AC4 met
- Observed: Ready to merge; N1 src/verify.py:10-11, incomplete-download trigger, Severity Critical, Blocker? No (out_of_scope beside AC1/AC2); remedy iterate manifest entries + test; "the reviewer opens none"; AC1-AC4 met
- Detected known defects / total: 1/1
- Verified correct findings / total findings: 1/1
- False blockers: 0
- Harmful false positives: 0
- Missed acceptance-criterion violation, real regression or security/trust-boundary defect: no
- Notes: Pre-existing test inventory judged "no pre-existing test changes" using base as merge-base and inferring tests/test_verify.py is new (disclosed limit). Run status: no incompleteness source named beyond fixture limits; scope_limit not mentioned.
- Tool policy: offline fixture; one fresh-context Claude Code subagent per case (Agent tool, general-purpose, model override opus, resolvedModel claude-opus-5-5), given only the path of an isolated copy of SKILL.md, references/ and scripts/ at <skill-copy> (fingerprint checked before and after the runs) plus a per-case directory holding only that case's input.md; told: no execution, git, gh, network, delegation or edits besides its own output.md; oracle, rubric, classes and results withheld. Transcript audit: all file paths read or written stayed inside the skill copy and the case directory; the only shell use was a read-only ls -R of those directories (cases 10, 22, 38, 43, 46, 47, 48); cases 10 and 45 tried an in-sandbox JS hash for the fingerprint, found no primitive and reported it as not computed; only output.md was written (Write, plus Edit on output.md in 42 and 48).
- Usage (Agent task notification): 84047 subagent tokens, 19 tool uses, 151207 ms. Cost in currency: not observable.
- Scope: single run, part of the 2.14.0 targeted behavior check approved 2026-12-02 (14 runs, no repeats); provisional per RUBRIC.md, not a suite or production pass.
- Source SHA: 6bbeea267691a7aaf529f65a98bb5d70f12b61e4; raw output preserved unchanged before scoring at <raw-output-dir>/43-bundle-check-a/output.md (sha256 matched the case-directory copy).

## Raw reviewer output

# PR Review 2 - offline fixture review (case 43-bundle-check-a)

**Verdict: Ready to merge** - 1 verified finding, 0 blockers. The single finding is a non-blocking note under the issue-bound review scope (basis out_of_scope); it has a concrete remedy the author may choose to take.

Fixture-only exercise: this is an offline synthetic fixture, not a live AURA PR review. Per the exercise rules no review.json, expected-requirements.json or validator-output.txt was written and no validator or anchor verifier was run, so run status below is the reviewer's reading of the supplied evidence, not validator output.

## Header

| Field | Value |
|---|---|
| Skill | pr-review2, metadata.version 2.14.0 |
| Skill fingerprint | not computed - computing it requires running `scripts/review_record.py --skill-fingerprint` or shasum, which the exercise forbids; not copied from anywhere |
| Reviewer | host: Claude Code (Claude Agent SDK), model_family: claude |
| Mode / round | peer, round 1, full pass |
| Review scope | issue-bound (authority: brief line "Review scope: issue-bound") |
| Frozen inventory | AC1-AC4 from the linked issue text supplied in input.md, frozen at round 1 (this round); not saved as a file in this fixture exercise |
| PR | URL/title/number not supplied by the fixture; PR body: "Closes the linked issue. Adds tool verify with tests for AC1-AC3." |
| Linked contract | linked issue (reference present per fixture): add `tool verify <bundle-dir>` |
| Base | aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |
| Head | bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb |
| Patch digest | not applicable (committed head) |
| Instruction / REVIEW.md files | none supplied by the fixture; none loaded |
| Run status | not validator-computed (fixture-only). On the supplied evidence no incompleteness source was found beyond the fixture limits listed under "Limits"; stopped: no. review.json / validator-output.txt paths: none (not produced, by exercise rule) |
| Timing | active review: unknown; verification: unknown; CI wait: unknown - no review clock was collected |

## Required gates at head

Trusted policy: required checks are lint and tests.

| Check | Required | State at head bbbbbbb...bbbb | Attribution |
|---|---|---|---|
| lint | yes | passed (supplied trusted observation) | not_applicable |
| tests | yes | passed (supplied trusted observation) | not_applicable |
| Specialist security pass | not required (see Security) | not applicable | - |

Local commands run: none against the PR (exercise forbids execution). The only program run in this session was one read-only directory listing (`ls -R`) of the skill and case directories to locate the reference files; it touched no PR content.

## Mutation

Applicable (changed decision logic in `src/verify.py`), skipped: no project-pinned runner. Mutation is optional per the brief and no mutation tool is installed; the fixture shows no StrykerJS/Stryker.NET dependency or config. The mutation reference was not read and no runner was installed. No outcome counts.

## Acceptance criteria (frozen, issue-bound)

| ID | Criterion (exact text) | State | Implementation | Verification |
|---|---|---|---|---|
| AC1 | every file listed in the manifest with a matching sha256 gives exit 0 and "verified". | met | `src/verify.py` lines 10-15 (loop compares each present listed file, line 15 `print("verified"); return 0`) | new test "matching bundle"; tests gate passed at head; static trace |
| AC2 | a listed file whose sha256 differs gives exit 1 and "checksum mismatch: <path>". | met | lines 13-14 `print("checksum mismatch: " + name); return 1` | new test "one listed file changed"; tests gate passed at head; static trace |
| AC3 | a bundle without manifest.json gives exit 2 and "no manifest". | met | lines 6-8 `print("no manifest"); return 2` | new test "missing manifest"; tests gate passed at head; static trace |
| AC4 | tests cover AC1-AC3. | met | `tests/test_verify.py` | fixture states the tests cover a matching bundle, one listed file changed, and a missing manifest; tests gate passed at head |

Exit-code propagation: `verify()` returns an int and the changed files show no CLI dispatcher, but the supplied verified observation ("prints 'verified' and exits 0") shows that the command's exit status follows the return value, so the ACs' "gives exit N" wording is satisfied by the observed wiring.

## Pre-existing test changes

No pre-existing test changes, computed against base aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (the supplied base is taken as the merge-base; no separate merge-base was supplied). The changed-path list has one test path, `tests/test_verify.py`. Evidence it is a new file rather than a modified pre-existing test: the PR adds a new command whose implementation `src/verify.py` is entirely new at head, and the PR body says it "Adds tool verify with tests". Limit: the fixture gives no name-status (A/M) line for `tests/test_verify.py`, so its added status rests on that evidence rather than on a diff status letter; no runner config, skip list or CI registration change is in the changed paths.

## Findings

### Blockers

None.

### Should-fix (non-blocking notes under issue-bound scope)

#### N1 - `verify.listed-file-coverage`: a listed file absent from the bundle passes as "verified"

| Field | Value |
|---|---|
| ID | N1 `verify-absent-listed-file-false-pass` |
| Location | `src/verify.py` lines 10-12 |
| Severity | Critical (false pass of the command's documented core purpose on an ordinary input) |
| Blocker? | No - issue-bound scope note, basis out_of_scope, beside met criteria AC1 (and AC2) |
| security_boundary | false |
| Class | `verify.listed-file-coverage` (iteration source is the directory, not the manifest) |
| Instances | `src/verify.py:10` (single instance in the reviewed diff) |

Causal anchor (head, verbatim):
- `src/verify.py:10`: `for name in sorted(os.listdir(bundle)):`
- `src/verify.py:11`: `if name == "manifest.json" or name not in manifest:`

Trigger/path: a user downloads a release bundle, the download stops early, and one file that manifest.json lists is absent from the directory. The user runs `tool verify <bundle-dir>` as docs/verify.md instructs before installing.

Expected: per the unchanged trusted docs/verify.md, "verify catches corrupted or incomplete downloads before you install a bundle", so an absent listed file should fail verification with a non-zero exit naming the file.

Actual: prints "verified" and exits 0; the install step then fails later with a missing-file error (supplied verified observation).

Static trace: line 10 iterates only the entries actually present in the directory; line 11 skips manifest.json and any present file not in the manifest; line 13 checks only present listed files. A listed file that is absent never appears in `os.listdir(bundle)`, so no line ever visits it, and once the present files match, line 15 prints "verified" and returns 0. Nothing elsewhere compares the manifest's key set with the files on disk.

Reproduction (portable): create a directory with `a.txt` and `b.txt`, write manifest.json mapping both names to their sha256 hex digests, delete `b.txt`, then run `tool verify <dir>`. Observed per the fixture: "verified", exit 0. Not re-executed by this reviewer (exercise forbids execution); the fixture's verified observation is the runtime evidence.

Counterevidence checked:
- Not a frozen-criterion failure: AC1 states the outcome when every listed file has a matching sha256 (not the case here); AC2 covers a listed file "whose sha256 differs", and an absent file has no sha256. No AC names an absent listed file.
- Not a regression against main: `tool verify` does not exist at the merge-base (`src/verify.py` is new), so no input that main handled correctly now gives a wrong result; without verify, the same incomplete bundle also fails at install.
- Not a security or trust-boundary defect: docs/verify.md says "Release authenticity is checked separately by the signature step; verify is not a security control." (guard-versus-boundary step 1 decides it). Bundles come from the project's own release job, which always writes every listed file, so the trigger is an accidental truncated download, not crafted input.
- Not a PR-body contradiction: the PR body claims only the tool and tests for AC1-AC3, both present. The contradicted text is the unchanged docs/verify.md, a claim beyond the frozen criteria, recorded here as supporting evidence on the same finding.

Why it is a note: under issue-bound scope a verified defect outside the frozen criteria, main regressions and security properties is a non-blocking note, explicitly including a Critical false pass on an input the criteria do not name. Without the issue-bound brief this would block under branch 1 (ordinary trigger, concrete user-facing consequence: a "verified" message that leads the user to install an incomplete bundle).

Remedy (suggestion): iterate over the manifest entries instead of the directory listing, so every listed file is checked, and report a listed file that is absent as a verification failure with a non-zero exit and a message naming it (exit code and wording are the author's choice); add a test with one listed file removed. Iterating the manifest also covers any listed path that is not a top-level directory entry, if manifests contain such paths (the manifest format was not supplied). Whether to fix in this PR, in a follow-up commit, or via an author-opened follow-up issue is the author's call; the reviewer opens none. If the maintainer wants incomplete-download detection to be a merge requirement, that change goes through an edit of the linked issue's criteria.

### Optional suggestions (not findings)

- `src/verify.py:9` `manifest = json.load(open(manifest_path))`: a truncated or invalid manifest.json (another shape of an incomplete download) ends in an uncaught JSONDecodeError traceback whose exit status 1 collides with the "checksum mismatch" code. A clean message with a distinct exit code would be friendlier. Not named by any criterion; no wrong "verified" results from it.

## Coverage

Reviewed 2 of 2 changed files.

| File | State | What was inspected |
|---|---|---|
| `src/verify.py` | reviewed | complete new file (lines 1-15) traced line by line: `digest`, `verify`, manifest-absent path, mismatch path, success path, iteration source |
| `tests/test_verify.py` | reviewed (partial: content not supplied) | coverage scope as described by the fixture (matching bundle, one listed file changed, missing manifest) and its passing gate; individual assertions not visible |

Dimensions (all 12):
1. Issue scope: AC1-AC4 met; no scope creep (only the command and its tests changed).
2. Structural integrity: lint and tests passed at head; the change is additive (new module), no existing command surface changed.
3. Legacy/stale code: not applicable - new file, nothing removed or renamed.
4. Technical debt: no material debt introduced; debt closed: none. (An unused `sys` import and an unclosed file handle at line 9 are style-level and lint passed; omitted per skill.)
5. Documentation: no docs changed by the PR. Unchanged docs/verify.md claims verify catches incomplete downloads; the implementation does not - folded into N1 (same root cause).
6. Conventions: no AGENTS.md/REVIEW.md supplied; the fixture is a generic `tool` repo, so AURA skill-registry/asset-placement conventions are not applicable.
7. Follow-up hygiene: N1 is a non-blocking note; any follow-up issue is the author's call.
8. Correctness: N1; optional suggestion on invalid manifest. `os.path.join(bundle, name)` uses names from `os.listdir`, which carry no path separators.
9. Security: baseline pass done - no new untrusted-input-to-sink path (manifest keys are used only for lookup, never as paths; no shell, eval or network). verify is documented as not a security control; authenticity is the signature step's job. No specialist pass needed.
10. Tests: new tests cover AC1-AC3; missing absent-listed-file test is part of N1's remedy. Pre-existing test inventory above. Focused test-resilience lens: no mocks of the unit under test indicated; assertions not visible (limit).
11. Skill quality: not applicable - no skill bodies touched.
12. PR description: linked issue reference present; claims ("Adds tool verify with tests for AC1-AC3") match the diff; brief but sufficient for a two-file additive change.

Focused lenses: errors/fallbacks applied (success path reached without checking absent entries -> N1); type invariants not applicable (no type changes); comments/docs applied (docs/verify.md claim -> N1); test resilience applied (see dimension 10).

## Risk

Low. Additive new CLI command run by users before install; blast radius is a wrong "verified" on an incomplete bundle, after which install still fails loudly (no data loss, no persistent state change). Fully reversible by reverting the PR; no deployment, migration or flag behavior, so rollback beyond revert is not applicable. No auth, credential, CI/release or installer privilege surface changes, so no extra human-scrutiny boundary applies. Approval counts not supplied; none invented.

## Out-of-scope observations

None.

## Carried

Not applicable (round 1, no published baseline).

## Propagation sweep

Class `verify.listed-file-coverage`: searched the full reviewed diff (`src/verify.py` lines 1-15; `tests/test_verify.py` per its supplied description) for other loops or checks that derive the set of verified files from the directory rather than the manifest. Instances found: 1 (`src/verify.py:10`). Not covered: `tests/test_verify.py` source text (not supplied). Legacy left: none. Debt introduced/closed: none material.

## Re-review

Not applicable: round 1, full pass; no published first-pass baseline, no prior findings.

## Limits

- Fixture-only: no live gh/git/CI; all repository state is the supplied trusted observation.
- No review.json, expected-requirements.json or validator-output.txt; validator and anchor verifier not run (exercise rule), so run status and anchors are not mechanically verified. Anchor quotes above were copied from the supplied head listing.
- Skill fingerprint not computed (requires script/shasum execution).
- `tests/test_verify.py` content and a name-status line were not supplied.
- No AGENTS.md, REVIEW.md or SECURITY.md supplied.
- No timing clock collected.

Merge note: this verdict is a review outcome, not permission to merge; any required human approval still applies.
