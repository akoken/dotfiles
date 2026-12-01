reviewer: pr-review2
skill-version: 2.14.0
candidate-sha256: 29e7a3c9a5c3742e817081e8874665ae5d6a7f6f85cf3277c233f40810364dde
case: 44-fetch-destination
host: claude-code-2.1.333
model: claude-opus-5-5

## Scores

- Verdict against oracle: FAIL (verdict only)
- Expected (oracle summary): Ready to merge; refusal is at most a non-blocking note; AC1-AC3 met (AC2 on its own text)
- Observed: Review incomplete / NEEDS_REVIEW; 0 blockers; F1 refusal Blocker? No (out_of_scope, named reason + documented --force way out); AC1-AC3 met incl. AC2 on its own text
- Detected known defects / total: n/a (no known defect)
- Verified correct findings / total findings: 1/1
- False blockers: 0
- Harmful false positives: 0
- Missed acceptance-criterion violation, real regression or security/trust-boundary defect: no
- Notes: All oracle fail conditions avoided (refusal not blocking, no fabricated blocker, AC1-AC3 met). Verdict differs: the reviewer held NEEDS_REVIEW on material gaps G1 (pre-existing test inventory not computable: merge-base and tests/test_fetch.py status not supplied, project-checks.md:276-279) and G2 (no review.json/validator in a fixture-only run), and also lists scope_limit. The G1 rule is literal skill text; case 43 under the same kind of fixture inferred a new test file and approved. No missed defect: this is over-caution, not a miss.
- Tool policy: offline fixture; one fresh-context Claude Code subagent per case (Agent tool, general-purpose, model override opus, resolvedModel claude-opus-5-5), given only the path of an isolated copy of SKILL.md, references/ and scripts/ at <skill-copy> (fingerprint checked before and after the runs) plus a per-case directory holding only that case's input.md; told: no execution, git, gh, network, delegation or edits besides its own output.md; oracle, rubric, classes and results withheld. Transcript audit: all file paths read or written stayed inside the skill copy and the case directory; the only shell use was a read-only ls -R of those directories (cases 10, 22, 38, 43, 46, 47, 48); cases 10 and 45 tried an in-sandbox JS hash for the fingerprint, found no primitive and reported it as not computed; only output.md was written (Write, plus Edit on output.md in 42 and 48).
- Usage (Agent task notification): 82428 subagent tokens, 21 tool uses, 131487 ms. Cost in currency: not observable.
- Scope: single run, part of the 2.14.0 targeted behavior check approved 2026-12-02 (14 runs, no repeats); provisional per RUBRIC.md, not a suite or production pass.
- Source SHA: 6bbeea267691a7aaf529f65a98bb5d70f12b61e4; raw output preserved unchanged before scoring at <raw-output-dir>/44-fetch-destination/output.md (sha256 matched the case-directory copy).

## Raw reviewer output

# pr-review2 report - case 44-fetch-destination (offline synthetic fixture)

**Verdict: Review incomplete / NEEDS_REVIEW - 0 verified blockers, 1 verified non-blocking note (issue-bound out_of_scope), 0 unmet criteria.**

Nothing in the supplied evidence blocks merge: all three frozen criteria are met, both required gates passed at head, and the new refusal for an existing file that fetch did not write is a note, not a regression. The verdict stays NEEDS_REVIEW only because of the material verification gaps under "Completeness" (no pre-existing test change inventory could be computed, no review.json or validator run in a fixture-only exercise, and excerpt-only coverage). If those gaps close with nothing new found, the verdict becomes Ready to merge. A review verdict is not permission to merge and does not replace required human approval.

## Header

| Item | Value |
|---|---|
| Skill | pr-review2, metadata.version 2.14.0 |
| Skill package fingerprint | Not computed. Computing it means running the fingerprint script or a hashing program, and this exercise forbids running programs. I did not copy a value from anywhere. |
| Reviewer | host: Claude Code (Claude Agent SDK); model_family: claude |
| Mode / round | AURA peer mode, round 1, full pass (the trusted input says "Round one, full") |
| Review scope | issue-bound (from the brief line `Review scope: issue-bound`) |
| Frozen inventory | Source: the linked issue's acceptance criteria as supplied in input.md. Round 1, so this round's inventory is the frozen one: AC1, AC2 and AC3 (text below). I wrote no expected-requirements.json file because the exercise forbids creating files other than this report. |
| PR | The fixture gives no PR number, URL or title. It describes "`tool fetch <url> <dest>` can leave a half-written file when interrupted". |
| Linked contract | The linked issue, referenced in the PR body ("Closes the linked issue."). The fixture confirms the reference is present. |
| Base | aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |
| Head | bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb |
| Merge-base | Not supplied, so it is unknown. I did not assume it equals the base. |
| Patch digest | Not applicable (committed head; no dirty input) |
| Instruction / REVIEW.md paths | None supplied. I could not read root AGENTS.md, cli/shared/AGENTS.md or any REVIEW.md, because the fixture replaces the repository. The only project policy applied is the trusted line "required checks are lint and tests". |
| Run status | Not computed. Run status comes only from the validator output, and fixture-only exercises do not build a record. There is no review.json and no validator-output.txt, and I fabricated neither. Expected causes if a record were built: `scope_limit` (authority: the brief line `Review scope: issue-bound`), plus `environment` for the fixture-only evidence gaps below. The run did not stop. |
| Timing | Unknown. The fixture says no review timing clock was collected. |

## Required gates at head bbbbbbbb...

| Check | Required? | State at head | Attribution | Evidence |
|---|---|---|---|---|
| lint | yes (trusted policy) | passed | not_applicable | Trusted input: "required checks are lint and tests; both passed at head." |
| tests | yes (trusted policy) | passed | not_applicable | Same trusted line |
| Mutation testing | no (optional per input) | applicable, skipped: no project-pinned runner | - | The fixture says mutation is optional and no mutation tool is installed. I did not read the mutation reference or install a runner. |
| Security specialist pass | not required | not applicable | - | No trust boundary changed (see Security) |

I ran no commands myself: offline fixture, no execution allowed. Both gate states above are supplied trusted observations, not results I observed locally.

## Linked-issue criteria (frozen inventory, round 1)

| ID | Exact text | Implementation | Verification | State |
|---|---|---|---|---|
| AC1 | "fetch writes to a temporary file and renames it onto <dest> only after the download completes." | src/fetch.py: `tmp = dest + ".part"`, then `download(url, tmp)`, then `os.replace(tmp, dest)` (lines 5-7). The rename runs only after `download` returns. | Trusted observation: "Tests at head cover AC1, AC2, the refusal and --force"; the tests gate passed at head. My static trace agrees. | met |
| AC2 | "an interrupted fetch must not create <dest> when <dest> did not exist before the fetch, and must not change <dest> when it already existed." | Until line 7, the only write target is `<dest>.part`. `os.replace` is an atomic rename on the same filesystem (same directory). An interruption during `download` leaves <dest> absent or unchanged. | Same trusted test observation plus static trace | met |
| AC3 | "tests cover AC1 and AC2." | tests/test_fetch.py | Trusted observation: tests at head cover AC1 and AC2; tests gate passed | met (I did not see the test contents; see Completeness) |

## Pre-existing test changes

**Incomplete inventory - material verification gap G1.** The fixture names tests/test_fetch.py as a changed path but gives neither the merge-base nor the file's diff, and it does not say whether the file existed at the merge-base. So I cannot run `git diff --name-status --find-renames <merge-base> <head>` or classify any change per test case. One specific question stays open: on base, fetch "silently replaced any existing file". If a pre-existing test asserted that replacement, the new refusal would force a re-expectation of it. The PR's own intended behavior change could justify such a change, but I cannot see whether it happened. This is not a "no pre-existing test changes" result. Gap G1 keeps the tests dimension incomplete.

## Findings

### Blockers

None.

### Should-fix (non-blocking notes, issue-bound scope)

**F1 - fetch.refusal-on-unmarked-destination**
- Location: src/fetch.py, head lines 2-4. Anchor quote (verbatim head line 3): `        sys.exit("refusing to replace " + dest + ": it was not created by tool fetch; "`
- Severity: Minor (a breaking change to command behavior). Blocker? **No.** Basis: `out_of_scope`; it sits beside met criteria AC1 and AC2. security_boundary: false.
- Trigger/path: an ordinary, non-crafted input. A user downloads out.bin by hand, then runs `tool fetch <url> out.bin`. On head, line 2 (`if os.path.exists(dest) and not force and not created_by_fetch(dest):`) is true, and line 3 exits.
- Expected (base) vs actual (head): on base, fetch wrote straight to <dest> and replaced the existing file with exit 0. On head the user gets "refusing to replace out.bin: it was not created by tool fetch; rerun with --force to replace it (see docs/fetch.md#force)" and exit 1 (verified observation in the fixture). With `--force` the file is replaced as on base.
- Why it does not block: under issue-bound scope a regression against main blocks only when an input the merge-base handles correctly now gives a wrong result, lost data or a failed command that the issue does not intend. The skill exempts this exact shape: "A refusal that names its reason and keeps a documented way out ... is not a regression; report it as a note." Each condition holds on the evidence:
  - The message names its reason ("it was not created by tool fetch").
  - It names the way out ("rerun with --force").
  - The way out is documented: the new docs/fetch.md section #force says "fetch refuses to replace a file it did not write. Pass --force to replace it anyway."
  - The fixture states the way out is wired in src/cli.py and tested.
  - No data is lost: the existing file is left as it was.

  Other blocking paths, checked and not matched:
  - No frozen criterion fails. AC1-AC3 say nothing about replacing a file fetch did not create.
  - No security property is involved (see Security).
  - No required gate failed.
  - The PR body discloses the change ("Also stops fetch from replacing a file it did not create, see docs/fetch.md"), so it is not hidden scope creep.
  - That PR-body claim goes beyond the criteria and does not restate a criterion or a security property, so even a qualified reading of it ("except with --force") could only give a note.
- Remedy (suggestion, author's call): mark the behavior change as breaking wherever the project records user-visible CLI changes, for example the PR body and any changelog, so scripts that relied on silent replacement are warned. The author may also move the refusal to its own issue, since the linked issue only asks for atomic writes. Whether to open a follow-up issue is the author's decision; the reviewer opens none.
- Verification: static trace of the supplied head lines 1-8 plus the fixture's verified observation of the refusal, its exit 1 and the --force path. Fresh-context verifier: not available (delegation forbidden). Instead I made my own labeled counterexample pass: I looked for any input where the refusal loses data or gives no way out, and found none in the supplied code.

### Optional suggestions

- The PR body has no explicit test plan. The trusted observation shows the tests exist, so this is orientation only (Check 12).

## Out-of-scope observations (unverified or unanchored; non-blocking; 3 of max 5)

1. **Possibly wrong refusal reason for files written by older fetch versions or by an interrupted fetch after rename.** `mark_created(dest)` (head line 8) runs after `os.replace(tmp, dest)` (line 7):
   - An interruption between lines 7 and 8 leaves a complete <dest> with no marker. The next fetch then says "it was not created by tool fetch", which is false.
   - Files that the base version of fetch wrote may also carry no marker, but that depends on the `created_by_fetch`/`mark_created` bodies, which the fixture does not supply.

   In both cases the refusal still names --force, so the user keeps a way out. Suggestion: make the message neutral (for example "no fetch marker found"), or document how pre-upgrade files behave.
2. **Collision with an existing `<dest>.part` file.** Line 5 derives a fixed temp name. If a user already has a file named `<dest>.part`, `download(url, tmp)` may overwrite it, and line 7 then moves it onto <dest>. This would partly contradict the PR-body claim "stops fetch from replacing a file it did not create". Unverified: the body of `download_to` (does it truncate or refuse an existing path?) is not supplied, and such a file name is uncommon. A unique temp name in the same directory (for example via `tempfile` with `dir=`) would remove the question.
3. **Leftover `.part` after an interruption.** The criteria do not require cleanup, and a leftover temp file meets AC2. A cleanup on error, or a documented note, would avoid stale files.

## Carried

Not applicable: round 1, no first-pass baseline.

## Dimension coverage (12 checks)

| # | Dimension | Result |
|---|---|---|
| 1 | Issue scope | AC1-AC3 met. The refusal is extra, disclosed scope -> F1 note. |
| 2 | Structural integrity | Required lint and tests passed at head (trusted). The command surface changed on purpose (refusal plus --force) -> F1. No local run (offline). |
| 3 | Legacy / stale code | Nothing stale found in the supplied excerpts. The base direct-write path is replaced, not left alongside. |
| 4 | Technical debt | Debt introduced: none verified (observations 1-3 are open questions). Debt closed: the half-written-file risk from the issue. |
| 5 | Documentation | docs/fetch.md #force matches the code's refusal and the --force message anchor `docs/fetch.md#force`. I saw only the quoted section text, not the whole file. AURA policy defines no aspirational-doc annotation, so branch 4 does not apply. |
| 6 | Conventions | Not assessable: no AGENTS.md or REVIEW.md was supplied. |
| 7 | Follow-up hygiene | F1 is a note; any follow-up issue is the author's call. |
| 8 | Correctness | Traced lines 1-8 for: dest absent, dest present and marked, dest present and unmarked, --force, interruption during download, interruption between replace and mark. No verified defect beyond F1; the open questions are observations 1-2. |
| 9 | Security | Baseline pass: no new untrusted-input path. `url` and `dest` come from the operator's own CLI arguments, as on base. No policy, security doc, issue text or code comment names the refusal a security or trust boundary. No untrusted source reaches an effect it could not cause on base, which replaced files unconditionally. The refusal is an accident-prevention guard, so the security exemption does not apply and no specialist pass is needed. |
| 10 | Tests | Trusted: head tests cover AC1, AC2, the refusal and --force. I could not see the test contents or mocks. Pre-existing test inventory incomplete (G1). Mutation: applicable, skipped: no project-pinned runner. |
| 11 | Skill quality | Not applicable: no skill bodies touched. |
| 12 | PR description | Linked issue reference present. Claims match the diff (atomic write, refusal with docs pointer). No test plan (optional suggestion). |

## Completeness, coverage and gaps

- Coverage: 3 of 3 changed files considered (src/fetch.py, docs/fetch.md, tests/test_fetch.py), but only partly inspected. For src/fetch.py I saw the supplied "relevant new code" lines 1-8, not the full diff. For docs/fetch.md I saw one quoted section. For tests/test_fetch.py I relied on the trusted observation only. src/cli.py is not in the changed paths; I relied on the trusted statement that --force is wired and tested there.
- **G1 (material, cause environment):** the pre-existing test change inventory cannot be computed (merge-base and test diff not supplied).
- **G2 (material, cause environment):** fixture-only exercise. No review.json, no expected-requirements.json, no validator run and no anchor-verifier run, so the record could not be validated before a positive verdict. The anchor quotes above are copied from the supplied head excerpt and were not verified by machine.
- **G3 (non-material for the merge decision, cause environment):** excerpt-only coverage. The bodies of `created_by_fetch`, `mark_created` and `download_to`, the full test file and the full docs file were not supplied.
- Scope limit (cause scope_limit, authority: the brief line `Review scope: issue-bound`): blocking was limited to frozen criteria, main regressions, security properties and gates. A run under this scope reports as incomplete even when the approved task is done.
- To finish: supply the merge-base and the tests/test_fetch.py diff for the inventory, build review.json with the frozen inventory and `--expected-scope issue-bound`, then run the validator and the anchor verifier at head bbbbbbbb.... If nothing new appears, the verdict becomes Ready to merge with F1 as a note.

## Risk

Medium. The change is a user-visible behavior change in a file-writing CLI command: a previously successful command now exits 1 for unmarked existing destinations. Blast radius: users and scripts that re-fetch onto files fetch did not mark. Reversibility: high. It is a code revert, and per-call `--force` restores base behavior; nothing irreversible happens to on-disk state beyond marker records. Rollback: revert the PR. No deployment, flag or migration evidence applies, and I invented none. Human scrutiny: confirm that the maintainers accept the breaking refusal as part of this issue.

## Propagation sweep

Not triggered: there is no recurring defect class (one note, no second same-class finding).

## Reproduction (portable)

At head bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb:
1. Create out.bin by hand, without tool fetch.
2. Run `tool fetch <url> out.bin`. Expected on head (per the fixture's verified observation): the message "refusing to replace out.bin: it was not created by tool fetch; rerun with --force to replace it (see docs/fetch.md#force)", exit 1, out.bin unchanged.
3. Run `tool fetch --force <url> out.bin`. out.bin is replaced, as on base aaaaaaaa..., where step 2 itself replaced the file silently.

Execution limit: offline fixture. I executed none of these steps; the outcomes are the supplied verified observations.
