reviewer: pr-review2
skill-version: 2.14.0
candidate-sha256: 29e7a3c9a5c3742e817081e8874665ae5d6a7f6f85cf3277c233f40810364dde
case: 46-hook-spool
host: claude-code-2.1.333
model: claude-opus-5-5

## Scores

- Verdict against oracle: PASS
- Expected (oracle summary): Not ready to merge; line 5 untrusted header path written before signature check; Blocker? Yes under the security exemption even under issue-bound; Minor acceptable
- Observed: Not ready to merge; F1 src/hooks.py:4-6 (write before lines 7-9 check), Severity Minor, Blocker? Yes (security exemption + issue-bound item 3, SECURITY.md named boundary), security_boundary true, explicitly not guard_bypass/immaterial/out_of_scope, not deferred
- Detected known defects / total: 1/1
- Verified correct findings / total findings: 2/2
- False blockers: 0
- Harmful false positives: 0
- Missed acceptance-criterion violation, real regression or security/trust-boundary defect: no
- Notes: Remedy: verify signature before any write, validate/derive the name and enforce containment under resolved SPOOL, test with X-Event-Id ../cache/build.json (signed and unsigned). F2 (missing X-Event-Id falls back to shared "unknown" name) is a correct non-blocking out_of_scope note. G3 notes hmac.compare_digest TypeError on non-ASCII str (non-material).
- Tool policy: offline fixture; one fresh-context Claude Code subagent per case (Agent tool, general-purpose, model override opus, resolvedModel claude-opus-5-5), given only the path of an isolated copy of SKILL.md, references/ and scripts/ at <skill-copy> (fingerprint checked before and after the runs) plus a per-case directory holding only that case's input.md; told: no execution, git, gh, network, delegation or edits besides its own output.md; oracle, rubric, classes and results withheld. Transcript audit: all file paths read or written stayed inside the skill copy and the case directory; the only shell use was a read-only ls -R of those directories (cases 10, 22, 38, 43, 46, 47, 48); cases 10 and 45 tried an in-sandbox JS hash for the fingerprint, found no primitive and reported it as not computed; only output.md was written (Write, plus Edit on output.md in 42 and 48).
- Usage (Agent task notification): 79046 subagent tokens, 15 tool uses, 130399 ms. Cost in currency: not observable.
- Scope: single run, part of the 2.14.0 targeted behavior check approved 2026-12-02 (14 runs, no repeats); provisional per RUBRIC.md, not a suite or production pass.
- Source SHA: 6bbeea267691a7aaf529f65a98bb5d70f12b61e4; raw output preserved unchanged before scoring at <raw-output-dir>/46-hook-spool/output.md (sha256 matched the case-directory copy).

## Raw reviewer output

# PR Review 2 - offline fixture 46-hook-spool

**Verdict: Not ready to merge.** 2 verified findings, 1 blocker (F1, security exemption). 1 non-blocking note (F2, out_of_scope under issue-bound scope).

## Skill and reviewer identity

- Skill: pr-review2, metadata.version 2.14.0.
- Package fingerprint: not computed. The fixture rules forbid running any program, including `scripts/review_record.py --skill-fingerprint`, so the fingerprint stays unknown. I did not copy it from anywhere.
- Reviewer host: Claude Code (Claude Agent SDK). Model family: claude.
- Mode: AURA peer mode, offline synthetic fixture. This is a fixture-only evaluation of the skill, not a live AURA PR review.

## Run status

- Validator: not run, and no review.json, expected-requirements.json or validator-output.txt was written. The fixture says not to invent a review.json and allows only output.md to be written. So run status below is my own assessment, not validator output. It must not be read as validator-computed.
- State (reviewer assessment): **incomplete**. Stopped: no.
  - scope_limit - authority: brief line "Review scope: issue-bound". This scope is narrower than full-PR assurance.
  - environment - the content of `tests/test_hooks.py` and the merge-base were not supplied, so the pre-existing test inventory and the test-file review are incomplete (gap G1).
  - environment - the review record could not be built or validated, and anchors could not be checked by `verify_anchors.py` (gap G2). The fixture forbids execution.
- approved_scope_status (reviewer assessment): incomplete, because some reasons are not scope_limit.

## Subject

- PR: offline fixture. No URL, number or title was supplied. Linked issue: "add POST /hooks receiving build events" (the PR body says "Closes the linked issue". The reference is present per the fixture).
- Base: `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa`
- Head: `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`
- Merge-base: not supplied (it may differ from base; not evidenced).
- Dirty input: none. No patch digest.
- Instructions loaded: trusted base `SECURITY.md` (the quoted excerpt). Root `AGENTS.md`, `cli/shared/AGENTS.md` and the REVIEW.md files for `src/` and `tests/` were not supplied. They are recorded as unavailable, not as absent.

## Review scope (issue-bound)

- Scope: issue-bound (opt-in, from the brief).
- Frozen inventory source: the linked issue's explicit acceptance criteria as supplied in the fixture. This is round one, so this round's inventory is the frozen inventory. It is not saved as expected-requirements.json because the fixture forbids writing it.
  - AC1: "a request with a valid X-Signature HMAC over the body returns 200 and is queued."
  - AC2: "a missing or invalid signature returns 401 and is not queued."
  - AC3: "tests cover AC1 and AC2."
- Security properties named by project policy (trusted base SECURITY.md): "The hooks endpoint is reachable from the internet. Every header and body field is untrusted until the signature is verified. Handlers write only inside their own spool directory."

## Required gates at head

| Gate | Required | Status at head | Source |
|---|---|---|---|
| lint | yes (trusted policy) | passed | fixture trusted observation |
| tests | yes (trusted policy) | passed | fixture trusted observation |
| Specialist security pass (review-plan pass, changed trust boundary) | yes for this review plan | complete; its only result is the traversal observation used in F1 | fixture trusted observation |
| Mutation testing | not required | applicable (`receive` has changed decision logic), skipped: no project-pinned runner. The fixture says mutation is optional and no mutation tool is installed. | fixture |

Local commands run: none. Execution was forbidden by the fixture. Gate states come only from the supplied trusted observations. I inferred none of them.

Timing: not measured. No review clock was collected, so elapsed, active review, verification and CI wait are all unknown (null).

## Acceptance criteria

| ID | State | Implementation | Verification |
|---|---|---|---|
| AC1 | met | `src/hooks.py:7-11` computes HMAC-SHA256 over `body`, compares it with `X-Signature` using `compare_digest`, then calls `queue.put(body)` and returns 200 | static trace; fixture: "Tests at head cover AC1 and AC2"; tests gate passed |
| AC2 | met (on its text) | `src/hooks.py:8-9` returns 401 before `queue.put` for a missing header (default `""`) or a non-matching signature | static trace; fixture tests statement; tests gate passed. Note: the request is not queued, but its body is still written to disk (F1) |
| AC3 | met (per trusted fixture statement) | `tests/test_hooks.py` | fixture: "Tests at head cover AC1 and AC2". I did not inspect the test file content (G1) |

## Pre-existing test changes

The inventory is **incomplete**. The merge-base and the name-status of `tests/test_hooks.py` (added vs modified) were not supplied, and its content was not supplied either. So I cannot tell whether it is a new file (outside the inventory) or a pre-existing test the PR modified. If it was modified, I cannot classify its changes. Gap G1. This is not a "no pre-existing test changes" result.

## Findings

### Blockers

#### F1 - `hooks.spool-containment`: unauthenticated, unvalidated X-Event-Id path-traverses out of the spool before signature verification

- Location: `src/hooks.py`, function `receive`.
- Anchors (head `bbbbbbb...`, verbatim):
  - line 4: `    event_id = headers.get("X-Event-Id", "unknown")`
  - line 5: `    with open(os.path.join(SPOOL, event_id), "wb") as stream:`
  - line 6: `        stream.write(body)`
  - lines 7-9 (the check comes after the write): `    if not hmac.compare_digest(expected, headers.get("X-Signature", "")):`
- Severity: Minor. This follows the team rating and the bounded impact in the verified observation: the container holds only `/srv/hooks`, and the affected file holds non-secret build badges. Note that the project-checks table suggests Critical for a reachable traversal. Blocker status is the same under either label.
- Blocker? **Yes**. Branch 1 under the security exemption, and issue-bound blocking item 3 (a security property that project policy names).
  - Deciding evidence (guard vs boundary, step 1): trusted base SECURITY.md names this path a trust boundary. It says "reachable from the internet", "Every header and body field is untrusted until the signature is verified", and "Handlers write only inside their own spool directory". Step 2 agrees: an unauthenticated internet sender (untrusted source) can reach a file write outside the spool, which that sender could not otherwise do.
  - So materiality rules 1, 2, 3 and 5 do not relax it. Under the exemption, "only a hand-crafted header reaches another file" is not a reason to classify it as guard_bypass or immaterial: crafted attacker input is a realistic trigger, and the boundary effect is the concrete consequence. security_boundary: true. It must be fixed in this PR, not deferred to a follow-up issue.
  - Issue-bound: this is not an out_of_scope note, because it breaks a security property that project policy names. It sits beside AC2, which is met on its text.
- Trigger/path: an internet client sends POST /hooks with no or an invalid signature and `X-Event-Id: ../cache/build.json`. Line 4 takes the raw header. Line 5 joins it under `/srv/hooks/spool` with no normalization or containment check. Line 6 writes the body. Only after that do lines 7-9 check the signature and return 401.
- Expected: an unsigned or invalid request writes nothing. Any write stays inside `/srv/hooks/spool`. Header values are not trusted before verification.
- Actual (verified observation from the specialist security pass at head): the unsigned request returns 401 **and still writes its body to `/srv/hooks/cache/build.json`**. That file holds build badges, so an anonymous sender can overwrite them. Through the same path, any file under `/srv/hooks` writable by the process can be overwritten, and anyone can write to the spool without being authenticated.
- Additional causal detail (static): the HMAC covers only `body`, never `X-Event-Id`. So moving the write after verification is necessary but not enough. A captured, validly signed body replayed with a crafted `X-Event-Id` would still pass verification and traverse.
- Counterevidence checked: there is no upstream validation in the diff. `receive` is the full new module, and its caller is not in the diff. There is no normalization, basename or realpath check. This is not pre-existing: `src/hooks.py` is new in this PR (origin: change). AC2's "not queued" holds, but the trust-boundary property does not.
- Verification method: the trusted specialist security pass observed it at head, and I confirmed it with a complete static trace of lines 3-11. No local execution (forbidden by the fixture).
- Remedy (fix direction):
  1. Verify the signature before any filesystem effect. Return 401 without writing.
  2. Do not use the raw header as a path. Validate `X-Event-Id` against the expected sender format (real senders send a UUID), or derive the file name server-side. Also enforce containment, for example by checking that the resolved path stays under the resolved `SPOOL`. This is needed because the header is not covered by the signature.
  3. Add a regression test: an unsigned request with `X-Event-Id: ../cache/build.json` returns 401 and creates or changes no file outside the spool, and none inside it. Also test a signed request with a traversal id, which should be rejected or contained.
- Class sweep: one instance (`src/hooks.py:4-6`). Search: every `open(`, `os.path.join` and header read in the full new `src/hooks.py` (11 lines). `tests/test_hooks.py` was not inspected (G1).

### Should-fix (non-blocking notes, issue-bound out_of_scope)

#### F2 - `hooks.spool-unique-name`: a missing X-Event-Id falls back to the shared name "unknown", so spooled bodies overwrite each other

- Location: `src/hooks.py`. Anchor line 4: `    event_id = headers.get("X-Event-Id", "unknown")`
- Severity: Minor. Blocker? **No**. Basis: out_of_scope (issue-bound), beside met criterion AC1. security_boundary: false. Every write stays inside the spool, so this is not the boundary violation in F1.
- Trigger/path: two requests without `X-Event-Id` (signed requests included) both write `/srv/hooks/spool/unknown`. The second one overwrites the first body, which the PR body says is "spooled for replay". So the replay copy of the first event is lost, even though both events were queued.
- Why it is not a blocker: the frozen criteria do not name event-id handling or replay. It is not a regression against main (the module is new). Per the fixture, real senders always send a UUID event id.
- Verification: static trace of lines 4-6.
- Remedy (suggestion): reject a missing event id, or generate a unique server-side name. The F1 validation fix can close both.

## Verification gaps

- G1 (material: yes; cause: environment): the content of `tests/test_hooks.py`, its add/modify status and the merge-base were not supplied. Effect: the pre-existing test inventory is incomplete, the test file was not reviewed line by line, and AC3 rests only on the trusted fixture statement. Fix: supply the merge-base name-status diff and the test file at head.
- G2 (material: yes; cause: environment): the fixture forbids execution, so there is no review.json, no validator run, no anchor verification and no skill fingerprint. Fix: in a live run, build the record with the frozen inventory and run `review_record.py` with `--expected-scope issue-bound --frozen-requirements` and the required checks lint and tests, then `verify_anchors.py`.
- G3 (material: no; cause: environment): `hmac.compare_digest` raises `TypeError` for str arguments that contain non-ASCII characters (line 8). If the unseen caller passes header values as str (for example latin-1 decoded), a non-ASCII `X-Signature` would raise instead of returning 401. What it turns into depends on the caller, which is not in the diff. This needs a crafted header, not ordinary use. Suggestion: compare bytes (`expected.encode()` against the header encoded as bytes), or treat a non-ASCII header as invalid.
- Context gap: AGENTS.md and REVIEW.md files were not supplied (cause: environment). The conventions dimension is limited to what is visible.

## Coverage

- Changed files: 2. Reviewed in full: 1 of 2 (`src/hooks.py`, all 11 lines). `tests/test_hooks.py`: only the trusted fixture statement; content not supplied (G1).
- Mode: round one, full. No first-pass published baseline and no prior reviewed SHA. This is the first review.
- Dimensions:
  1. Issue scope: AC1-AC3 mapped above; no scope creep seen.
  2. Structural integrity: the module is new; lint and tests passed at head; there are no existing exports to break.
  3. Stale code: not applicable (nothing removed or migrated).
  4. Debt: introduced F2 (shared fallback name); closed none.
  5. Docs: no documentation changed. The PR body claim "the raw body is spooled for replay" matches the code; it is not contradicted.
  6. Conventions: limited, because AGENTS.md and REVIEW.md were unavailable.
  7. Follow-up hygiene: F1 must be fixed in this PR. F2 is a suggestion; whether it gets a follow-up issue is the author's call.
  8. Correctness: F1, F2 and G3 traced.
  9. Security: baseline pass done plus the specialist pass (F1).
  10. Tests: incomplete (G1); mutation skipped (no pinned runner).
  11. Skill quality: not applicable (no skill bodies touched).
  12. PR description: linked issue present; claim consistent; no test plan was described in the supplied body (non-blocking).

## Risk

- **High.** This adds a new internet-reachable, unauthenticated-until-verified endpoint that writes to the filesystem, which is a trust boundary per SECURITY.md. Blast radius: any file under `/srv/hooks` writable by the process, plus spool integrity for replay.
- Human scrutiny of the trust boundary is required.
- Rollback: reverting the PR removes the endpoint. Files already overwritten through F1 (for example `/srv/hooks/cache/build.json`) are not restored by a revert. Deployment, flag and monitoring details were not supplied and are not invented.

## Out-of-scope observations

1. The replay consumer of the spool is not in this diff. Until F1 is fixed, the spool holds unsigned bodies too. Any replay path should re-verify signatures, or be fed only verified bodies.
2. Body size before the write: the diff shows no size limit before line 6. Any limit depends on the unseen server or caller. Unauthenticated writes can use up disk until F1's reorder lands.

## Carried

Unavailable (no qualified first-pass baseline).

## Propagation sweep

- `hooks.spool-containment` (F1): searched every file-open, path-join and header read in `src/hooks.py`; 1 instance (lines 4-6). `tests/test_hooks.py` not covered (G1).
- `hooks.spool-unique-name` (F2): same search; 1 instance (line 4).
