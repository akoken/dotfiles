# Revision-Bound Review Record

For a real review, keep review.json in the authorized review workspace, outside the
reviewed source tree by default, together with validator-output.txt holding the exact
validator command line and its full output. Link the readable report to both; they outlive
a disposable checkout only when kept with the report. Do not commit or publish them unless
requested. Resolve target/preflight guards before constructing a record.
For fixture-only exercises, use supplied evidence and report missing metadata instead of
fabricating revisions, gate outcomes or inspection.

## Contract traceability

For a resolved contract, save expected-requirements.json alongside review.json before
drafting the review record. Read the applicable issue, PR body, approved brief, user
requirements and authorized scope changes directly. Assign stable IDs to the explicit
acceptance criteria and save a JSON object mapping each ID to its exact criterion text. Keep the
contract source references with the inventory. Use the same IDs and text in review.json.
Use an empty object only after verifying that the contract has no explicit criteria.
If the inventory cannot be established, report the limit. Refresh it when the contract changes.
Under an issue-bound review scope the first completed round's inventory is frozen: keep that
file and pass it on every later round as the frozen inventory. An empty object is a
verified-empty inventory (no explicit criteria, or a missing issue reference that still
blocks). Only an edit of the linked issue or a recorded maintainer decision replaces it,
with a new file that cites that change.

Give every explicit acceptance criterion an ID and text, implementation locations and
verification references. Mark each met, unmet, partial or unverified. A met criterion needs
both implementation and verification evidence; verified static reasoning can be named as
static evidence when execution is unavailable. Do not pretend it is a passing test.
Unmet/partial requirements enter the ordinary blocker calculation; unverified requirements
prevent positive review. An explicitly authorized scope change must update the contract
with its evidence before treating an omitted requirement as out of scope.

A criterion can ask the author to perform a run and record its result, for example a billed,
live, credentialed or host-specific probe. Bind acceptance to the criterion's exact text:
"has run and its result is recorded" is satisfied by a recorded run whatever its outcome,
including a recorded error, while "passes" requires the recorded outcome to be a pass. Accept
the author's record as verification evidence, with verification_basis author-recorded, when
it names its identity (date, build or version, inputs, outcome and stated limits), its stated
result satisfies the criterion's own text, and no available evidence (diff, CI, another
record or reply) contradicts it. verification_basis makes the source visible; it does not
verify the evidence. Do not add evidence requirements the contract does not contain: absent
raw artifacts or independent re-execution block only when the criterion, the issue or a
project/user instruction explicitly requires them; otherwise name what was not inspected as
a non-material gap. The criterion stays unverified when the record is incomplete (missing
identity, ambiguous outcome), when later commits change the recorded behavior, or when a
free in-scope check could confirm it and was not run. It is unmet or partial when the record
is absent or does not satisfy the criterion's own text, and a contradicted claim when it
conflicts with the diff or another record. Author prose about current code behavior is never
an author-recorded observation; verify it against the code under the protocol.

For bug fixes capture red/green evidence under the review protocol. Evidence references
point to actual command output, source locations, reports or authorized requirements.
No score, row count, JSON field or validator output proves that those observations are true.

## Schema 5 inputs

All profiles default to --min-schema 5. Use --review-context context.json. Every
approval, including local work, needs the record and trusted identity arguments below.
To inspect an archive, set --min-schema to its own version. Schema 4 uses its original
context with previous.blockers and previous.last_full_round on re-review, plus
previous.base for delta. It takes no --previous-result. Schema 3 retains its
independent context without the additions below. Schemas 1 and 2 take no context.
Historical verdicts and exit codes remain readable with ready false. Never use them for
new delivery or relabel an archive as schema 5.

Build context.json independently of review.json. Bind it to the trusted base, head and
patch_digest (null on clean input). Capture history from the verified prior report, planned
stages from the affected behavior and policy, follow-ups from the current PR body and
comparisons from the actual merge-base and head. Keep this file with the other inputs.
Never copy these answers out of the proposed verdict. A minimal first-pass example:

```json
{
  "base": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "head": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "patch_digest": null,
  "previous": null,
  "boundary_changed": false,
  "test_changes": [],
  "stages": {"mutation": "optional", "visual": "not_applicable"},
  "follow_ups": {},
  "comparisons": {}
}
```

Use these independent inputs for schema 5. For each decision or specialist result
below, copy head and patch_digest (null on clean input) from the verified source.
Both must match this review. A blank or "unknown" value cannot establish a disclosure,
owner, authority or resolution.

- boundary_changed is a required boolean based on changed behavior. True requires
  a named security-diff check even if omitted from --require-check. Supply required
  true, independent true, the reviewed head, matching patch_digest (null for clean),
  passed or failed status, attribution and evidence from the independent specialist.
  Set context.specialist to an object with head, patch_digest and model_family
  from the specialist run. The family must be known and different from the reviewer's.
  A missing, stale, non-independent or unfinished result leaves missing_specialist.
  Use unavailable with that cause when the pass cannot run. A current failure follows
  ordinary gate attribution. Verify who did the work and its scope outside the tool.
- test_changes lists weakened, removed, skipped and re-expected pre-existing tests.
  Use [] only after verifying none apply. Each row has unique id, justified (boolean),
  evidence references and outcome (passed, intended, regression, inconclusive or unknown).
  Use intended for a verified intentional behavior change. A missing reason or unresolved
  outcome including failure before the old assertion ran opens a material tests gap.
  To close it supply resolution with kind equivalent_test or changed_criterion and
  evidence references verifying the same protection or the authorized criterion change.
  An executed assertion proving unintended regression instead requires finding, the
  ID of its blocking finding. Record independent unresolved checks separately.
- On re-review pass --previous-result pointing to the pinned prior validator's JSON
  output (schema 3 through 5). Verify its provenance before use. The tool checks the
  prior head and round and reads blockers, base and last_full_round from that output.
  Omit those fields from previous or match them exactly. A schema 3 result contributes
  self disqualifications as finding blockers and has a null last_full_round.
  A null last_full_round rules out delta approval. For delta set previous.comparison
  to valid, invalid or unknown from the protocol's ancestry, contract and coverage
  checks. An invalid comparison or changed base requires a full pass.
- Clear a prior finding as fixed-and-verified or rejected-with-evidence, pass a failed
  check, meet a requirement or resolve the missing issue. For a withdrawn criterion or
  retired check only, context.superseded maps its exact prior blocker (such as
  "check:old") to an object with authority and nonempty evidence references from
  the approved withdrawal. It must be absent from both current inventories and record.
- Require a merge-base comparison for each active fix_surface finding in every scope.
  A regression means supported behavior lost in ordinary use with a demonstrated user
  consequence. Keep it blocking. The previous head establishes timing only.

History and stage fields follow.

- previous is null only for a known first pass (record round 1). If no baseline can be
  established, use "unknown", round null and no rereview. A delta is invalid.
  For readiness perform a full pass in full scope, state what was lost in review.json
  as missing_history and disclose it in the report. Only with explicit owner approval
  to proceed despite that loss, set context.history_approval from the decision with
  owner, when (ISO 8601 timestamp with offset), head and patch_digest.
  Schema 5 keeps the input round null and numbers the recovery result as round 1
  of the retained history. A complete full pass sets last_full_round to 1 even on
  REQUEST_CHANGES. An incomplete pass leaves last_full_round null.
  Keep that output. The next review is round 2 and must bind it with --previous-result
  and carry its blockers. Every valid schema 5 result includes history_recovery.
  Its missing list names unmet conditions (disclosure, owner_approval, full_scope).
  Once those conditions hold, missing lists full_pass until the recovery round's
  own run_status.state is complete. A stop, a pending required check or a scope_limit
  keeps recovery open even if the approved scope was completed.
  The open flag is true exactly when missing is nonempty. Ordinary reviews and
  completed recoveries have an empty list and open false.
  While open, each follow-up must disclose the loss, supply owner approval for its
  own revision and complete a full pass in full scope in that same round.
  Bind recovery from this field alone. A schema 5 previous result without it is
  invalid. An invalid delta comparison alone does not start recovery.
  Declaring history unknown again with a pinned result is invalid.
  The caller must supply any retained result since the tool has no history
  outside the supplied inputs.
- Otherwise use an object with head, positive integer round and findings,
  a cumulative map of every prior ID to its verified class or null. Include closed IDs.
  Preserve class labels, including prior classes established from verified earlier evidence.
  For each re-review pass --expected-previous-head too. The validator matches previous
  head and exact ID set, requires all prior rows and advances round by one.
- At round three or later, for each active class also present in the prior map, record
  design keyed by that class. Each value has ids (all matching prior and currently active
  IDs exactly once), cause, alternative and tradeoff. Use the same ID for a continuing
  finding. Omit design or use {} without recurrence. The validator returns round,
  recurring_classes, stages and requires_reassessment for a negative verdict at the
  round cap. Set another_cycle true in context when further automated churn would
  be needed. This also requires a pause at the cap without changing the verdict.
- stages must name both mutation and visual as required, optional or not_applicable.
  Supply --require-check mutation or --require-check visual exactly for required stages.
  Retain any distinct required project checks too. In review.json, stages maps these
  names to objects with scope, reason, nonempty evidence references and status
  (passed, failed, partial, skipped or not_applicable). Include tool and version in tool
  for passed, failed or partial. When a matching check exists the results must agree.
  A partial or skipped required stage needs an unresolved check with cause and evidence.
  Missing required checks are never positive. Record material uncertainty separately.
- In a nonempty issue-bound review, include a comparison for each active non_blocking
  finding. Only include active findings. Map the finding ID to kind, input, before, after, impact and evidence (nonempty
  references). Use the same ordinary input on both revisions. Kinds are unchanged
  (equal results), new_surface (no prior operation), intended or documented_refusal
  (both need authority citing the issue decision or the documented escape), regression
  (cannot be relaxed), and unknown (incomplete). A regression must stay a blocking
  finding. If uncertain do not invent a result. State what was unavailable and link a
  material gap. No fields authenticate the comparison or its classification.
- For fix_surface add prior_id inside non_blocking. It must name the verified earlier
  finding whose fix alone introduced the new surface. If the original failure returned,
  reopen it. For follow_up add issue inside non_blocking, the full GitHub issue URL,
  and bind it to the same finding ID and URL in context.follow_ups after checking the
  author and disclosure. A live deferral needs deferred-with-rationale.
- For resolved contracts reject extra requirement IDs. Capture new authorized requirements
  in the independent inventory before reassessing. Preserve the missing-criterion rule.

## Record fields

Use schema_version 5 and profile general, aura-peer or aura-self. Schema 1 is the legacy
shape without causes. Treat unavailable legacy information as unknown. The record contains:

- skill: the identity of the skill that ran: name, version (its SKILL.md metadata.version,
  X.Y.Z) and fingerprint. Compute the fingerprint with
  `python3 scripts/review_record.py --skill-fingerprint <skill directory>` on the installed
  directory you read; never copy it from an earlier report. It is the SHA-256 of one line
  `<file sha256>  <path>` plus newline per file in SKILL.md, references/ and scripts/,
  sorted by path bytes (eval/, `__pycache__` and .DS_Store excluded; symlinks and paths
  containing a newline or other control character refused, since they could forge or hide
  a line). On a clean tree it equals `find SKILL.md references scripts -type f | LC_ALL=C
  sort | xargs shasum -a 256 | shasum -a 256`; the bundled scripts write no bytecode into
  the package, so a review run keeps that equality. Write the same three values in the report
  header. Schemas 2 through 5 require it. A schema 1 record without skill (or with null) stays valid
  and reads as identity unknown, never as the current version.
- reviewer: who ran the review, as host (the runner, for example the agent CLI) and
  model_family, a lowercase vendor family label such as claude or gpt, never a model
  version or size. Use one label per family; another spelling reads as another family.
  Write both in the report header next to the skill identity. Required in schemas 4 and 5, optional in schemas 2 and 3,
  absent from schema 1. An absent or null identity reads unknown, which rules out a delta re-review.
  A placeholder family (unknown, none, null, unset, unspecified, missing, na, n-a, tbd or
  other) names no family: it reads as a missing identity, so two placeholders never match,
  and it cannot satisfy or be passed as an expected model family.
- rereview: include it on every re-review (any round after the first, full or delta) and
  omit it on a first review. previous_head is the full SHA of the previously reviewed head
  (in delta mode it equals coverage.baseline_head); prior_finding_ids lists the IDs already
  reported before this round, and each of them stays in findings with its current state.
  The validator requires it in delta mode and when --expected-previous-head is supplied;
  elsewhere it is the reviewer's duty.
  previous_skill (name, version, fingerprint) and previous_reviewer (host, model_family)
  copy the previous review's identity from its pinned report header or record. Write null
  when that report predates these fields or does not name them: a missing identity reads
  unknown, never as this run's identity. baseline_identity states how the baseline compares
  with this run, deciding on model family first and skill fingerprint second: same;
  skill_differs or skill_unknown (same family, a different or unrecorded skill fingerprint);
  model_family_differs or model_family_unknown. The host is reported but does not decide.
  A delta needs a known, unchanged model family: the validator rejects a delta record in
  either model_family state, so that re-review must be a full pass. skill_differs and
  skill_unknown allow a qualified delta; the report then says that the reused baseline
  came from a different or unknown reviewer skill identity and names both identities. A
  delta record must state baseline_identity; a full-pass re-review may omit it. When
  present it must equal the state the validator computes. These three fields exist only in
  schema 2 and later, so a schema 1 re-review reads model_family_unknown and cannot reuse a delta.
- scope: optional, schema 2 and later: full or issue-bound. Absent reads full, the default
  decision pipeline. issue-bound is the opt-in peer scope of a skill that defines one, valid
  only in profile aura-peer; never use it in self mode or for a review whose brief states
  full assurance. It must equal the scope of the trusted invocation (validator
  --expected-scope, absent meaning full), so a record cannot widen its own relief. It
  changes which verified findings block, not what is reviewed: on its own it is not a
  scope_limit and adds no incompleteness source.
- subject: base and head full commit IDs; patch_digest is null or the SHA-256 of the full
  reviewed dirty input, including included untracked files.
- contract: state resolved, none, missing_reference or unavailable; evidence references.
  General reviews can have no explicit contract; AURA peer missing references use its
  existing blocking precondition, and an unresolved self contract remains incomplete; it
  then carries gap, the id of the material verification gap that explains it.
- coverage: mode full/delta; files with path, state reviewed/baseline/unreviewed and evidence;
  each unreviewed file carries gap naming its material verification gap; dimensions_complete
  and context_complete booleans, each false one explained by dimensions_gap or context_gap;
  baseline_head is null or full SHA;
  delta_files is the exact changed-since-last-review path list, empty for full mode.
  If that list includes a reverted/deleted-from-diff path absent from the current base-to-head
  diff, inspect its reversion and prior findings, then use a new full pass. This validator
  deliberately rejects delta reuse for that shape; never drop the path to make it validate.
- checks: unique id, required boolean, status passed/failed/pending/unavailable/skipped,
  attribution introduced/pre_existing/unknown/not_applicable, head and evidence. Required
  checks are bound to the current head. An inapplicable check is omitted with policy evidence,
  rather than marked required-and-passed. Record specialist security passes here too. A
  required check that stays open (not passed, and not a failure attributed to the change)
  carries cause, and authority when the cause is scope_limit. List every planned required
  check here even when it never ran; a required check absent from the record reads as
  cause unknown.
- findings: unique id; severity Critical/Minor/Style; route finding/observation/carried;
  status open/fixed-and-verified/rejected-with-evidence/deferred-with-rationale;
  verified boolean, origin change/base/unknown, defect and reachable booleans; anchors,
  evidence, and blocking_reasons. Reasons are introduced_defect, unmet_requirement,
  contradicted_claim, introduced_gate_failure, plus aspirational_doc/missing_issue for AURA.
  An anchor is a nonempty string or an object with path (repository-relative), optional
  quote (one whole line copied verbatim from that file at the reviewed head, without a line
  break), optional line (1-based, only together with a quote) and optional commit (a full
  SHA, only together with a quote). Give every admitted finding an object anchor with a
  quote; the quote, not the line number, locates the finding, so it survives line drift and
  can be checked mechanically under anchor verification below. A line picks one occurrence
  when the quote repeats in the file. commit binds the quote and line to the revision they
  were verified at instead of the reviewed head. Only a closed finding (fixed-and-verified or
  rejected-with-evidence) may carry an earlier commit: when its fix moved or removed the
  quoted line, keep the original quote and set commit to the head it was reported at.
  Optional class (nonempty string) names a recurring defect class; instances then lists
  every verified instance. Give both or neither. Schemas 3 through 5 require unique object anchors
  with path, line and quote for every instance. Earlier records used path:line strings.
  Optional non_blocking, schema 2 or later and profile aura-peer only, records why a Minor finding
  that the introduced-defect branch alone would block does not block under that skill's
  decision pipeline: an object with basis and evidence (nonempty references naming the
  facts the basis rests on). basis is immaterial (no realistic trigger in ordinary use or no
  concrete user-visible or data consequence), guard_bypass (a contrived input that bypasses
  a convenience or accident-prevention guard that is not a security or trust boundary),
  fix_surface (a new finding on a re-review, located in text or code added only to address
  an earlier finding, without reopening it or regressing ordinary supported use), follow_up (a Minor
  moved to an author-opened follow-up issue that the PR discloses; the finding is no longer
  open) or out_of_scope (issue-bound scope only: a verified finding outside the frozen
  criteria, main regressions and security properties). out_of_scope also carries
  requirements, a nonempty list of the met criterion IDs the note sits beside; it is allowed
  on a Critical or Minor finding, and beside contradicted_claim when the claim exceeds the
  criteria. A finding carrying it must also carry security_boundary false: optional boolean
  security_boundary, schema 2 or later and profile aura-peer only, states whether the finding is a
  security or trust-boundary defect, which the pipeline never relaxes. The validator
  rejects non_blocking without security_boundary false, on another profile, on a Critical
  or Style finding, on a routed observation or carried item, beside a declared blocking
  reason, on a finding that is not a reachable change-introduced defect, and fix_surface
  outside a new finding on a re-review with prior findings; any other blocking reason still
  blocks. For out_of_scope it instead rejects the basis outside scope issue-bound, on a
  Style finding or routed item, beside any declared reason other than contradicted_claim
  or (from schema 3) aspirational_doc, on a finding without either an eligible reason or a
  reachable introduced defect, and when a listed requirement is not a recorded met criterion.
  It lists active findings by basis and checks consistency. The reviewer must verify the facts.
  Optional boundary_gap, schema 2 or later and profile aura-peer only, records a proven Minor defect
  whose security or trust-boundary status the evidence leaves unresolved: it names the id of
  the material verification gap that holds the open boundary question. The finding is then
  not a blocker, and the linked gap makes the run incomplete, so the verdict is NEEDS_REVIEW
  unless another blocker exists. The validator rejects it outside an active, change-origin,
  reachable Minor defect with route finding, beside security_boundary, non_blocking or any
  declared blocking reason, and when the id does not name a material verification gap. It
  lists the active ones under unresolved_boundaries in its output.
  origin_gap, schema 2 or later, names the material verification gap that leaves the origin of a
  verified defect unresolved. Every open or deferred finding with defect and reachable true
  and origin unknown carries it, in every profile and on every route: a verified defect whose
  origin is not evidenced is a material verification gap, never a residual and never a pass.
  The linked gap makes the run incomplete, so the verdict is NEEDS_REVIEW unless another
  blocker exists. The validator rejects origin_gap on any other finding and when the id does
  not name a material verification gap, lists the active ones under unresolved_origins, and
  reads such a finding in a schema 1 record as an incompleteness source with cause unknown.
  An open or deferred Critical or Minor finding with route finding and origin base is a
  residual; the validator lists residuals in every profile. Under profile aura-peer a
  Critical residual carries maintainer_decision, schema 2 or later: the nonempty text of the
  Maintainer decision item the report gives after the verdict. The validator rejects it on
  any other finding or profile, copies it into maintainer_decisions in its output, and reads
  a Critical aura-peer residual in a schema 1 record as an incompleteness source with cause
  unknown.
  On a re-review, every finding whose ID is not in rereview.prior_finding_ids records
  present_at_previous_head: yes when evidence (code at previous_head, a probe there) shows
  the defect already existed at the previously reviewed head, no when evidence shows a later
  commit introduced it, and unknown when neither is evidenced. Prior findings and first
  reviews omit the field. A new finding without a valid value makes the record invalid, but
  the value itself is never a verdict input: it measures cross-round recall, and a yes does
  not route a change-introduced defect away from blocking.
  Use only verified admitted findings; unresolved suspicions belong in verification_gaps.
- requirements: unique id, text, state met/unmet/partial/unverified, implementation and
  verification evidence arrays, and optional verification_basis reviewer/ci/static/
  author-recorded naming the source of the verification evidence. An unverified criterion
  carries gap naming its material verification gap. Use an empty list only
  when there are no explicit criteria. The validator lists author-recorded criteria in its
  output so the report discloses them; it does not verify that evidence.
- verification_gaps: id, material boolean, cause (authority with scope_limit) and evidence
  explaining what is unverified. One gap can explain several files, criteria and coverage
  flags; the gap is where their cause is written once. A
  material gap names concretely the unresolved requirement or the material correctness or
  security question it leaves open, for example a missing or pending required check or
  specialist pass, a feasible in-scope check not run, a criterion whose stated evidence form
  is absent, an incomplete, inconsistent or contradicted record, or an explicit requirement
  for independent reproduction. Being unable to rerun or authenticate an author record that
  the criterion only asked the author to produce is not material by itself; record it with
  material false and say what was not inspected.
- stopped: null, or an object with cause and evidence when the review run ended before its
  planned work (a platform refusal, an exhausted quota, a tool or environment failure).
  An approved scope limit is not a stop; it never uses this field.
- claimed_verdict: APPROVE, REQUEST_CHANGES or NEEDS_REVIEW, calculated by the reviewer.
- claimed_run_status: complete or incomplete, calculated by the reviewer under the run
  status rule below. Optional in schemas 4 and 5 and checked if supplied.
- timing: optional observational object described below; never a verdict input.

Paths are repository-relative with forward slashes. Evidence arrays contain nonempty
references, not invented output. In delta mode baseline states require prior report
evidence at the independently pinned baseline SHA; report current/delta and reused
coverage separately. Changes in delta_files must be reviewed now, never marked baseline.

## Computed decisions in schema 5

The reviewer supplies only claimed_verdict, retained separately as reviewer_verdict
even on disagreement. Never supply full_assurance, difference, last_full_round,
history_recovery or ready.
The tool emits each decision with verdict, base, head, patch_digest, skill version,
scope and files. Full assurance covers the target against its trusted base, including
qualified reuse. The difference covers the same range on a full pass and the exact
delta since the prior reviewed head on a delta pass. last_full_round advances on a
complete full pass, including a negative one. Show both decisions and this round in
any merge question.

Open blockers yield REQUEST_CHANGES on both axes even with gaps. Otherwise gaps yield
NEEDS_REVIEW, except that a qualified delta can approve the difference when the only
omissions are authorized scope_limit files outside the delta. Required gates, affected
dimensions and prior blockers remain in scope. Never approve an invalid comparison.
The top-level verdict follows difference. Compare reviewer_verdict to difference in
increasing order of concern (APPROVE, NEEDS_REVIEW, REQUEST_CHANGES). A stricter
reviewer verdict sets disagreement to unresolved and ready to false. Once resolved,
supply context.disagreement_resolution with head, patch_digest and nonempty evidence
references from the resolution record. This sets disagreement to resolved without
changing either tool verdict. Otherwise an equal or less concerned reviewer has no
effect and disagreement is null. Require valid true and ready true for delivery at the
still-current revision. Readiness requires difference APPROVE and no unresolved disagreement.
Retain the inputs and output, verify evidence and complete the anchor step below.

## Run status and causes

Run status says whether the run delivered full-PR assurance; the verdict says what the
evidence shows. They are separate: a complete run can request changes and an incomplete
run can already carry a proven blocker. The validator computes both; a model's claim of
completion is never evidence of it.

The run is incomplete exactly when an incompleteness source exists: a material verification
gap, an unreviewed file, a false dimensions_complete or context_complete, an unresolved
contract, an unverified requirement, an open required check, a required check absent from
the record, an unresolved required-check policy, an empty changed-file set, a verified
defect of unresolved origin, a schema 1 Critical peer residual without its maintainer
decision, unresolved comparison, missing specialist, unresolved test change, unresolved history or a stopped run. Each source becomes one run_status reason with its cause, authority and evidence; a
linked source takes the cause and evidence of its gap. A schema 2 or later record that leaves any
record-side source without its cause or gap link, links to a missing or non-material gap,
or claims a run status other than the computed one, is invalid. Causes:

- platform_refusal: an explicit platform safety refusal of a model run; quote its text.
- quota: an account or usage quota ran out.
- tool_failure: a tool, fetch, API error or timeout; not a platform refusal.
- environment: a missing dependency, fixture, host, sandbox or credential.
- missing_specialist: a required specialist pass or agent was not available.
- missing_history_disclosure and missing_owner_approval identify missing recovery
  evidence. The validator computes these causes.
- pending: the evidence exists but is not available yet, such as a running CI check or a
  human gate still waiting.
- scope_limit: an approved scope narrower than the full PR excluded it, leaving a changed
  file, review dimension or required check unreviewed. authority names the approval (the
  brief line, issue comment or user/maintainer decision) and is required. A record scope of
  issue-bound alone is never this cause.
- other: a known cause outside these classes; the evidence names it.
- unknown: the cause is not evidenced. Never pick a specific class without evidence.

A deliberately limited review is incomplete with cause scope_limit, never complete: full-PR
assurance is missing even when the approved task was done. approved_scope_status records
the approved task separately: complete when every reason is a scope_limit (the run did all
the approved scope asked), incomplete otherwise. A stopped run is never complete in either.
Sources the validator finds outside the record (policy not supplied, a required check
absent from the record except missing_specialist, an empty changed-file set) read as cause unknown with a validator
evidence line.

A schema 1 record has no causes: every reason reads cause unknown, and stopped, claimed
status and approved_scope_status read unknown unless the run is complete. Schema 2 fields
inside a schema 1 record are rejected by key presence, even with a null value, rather than
half-read; migrate the whole record.

## Timing without weakening review

For new real reviews, include timing when an actual clock or timestamped logs are available:

```json
"timing": {
  "elapsed_seconds": 180,
  "active_review_seconds": 100,
  "verification_seconds": 90,
  "ci_wait_seconds": null,
  "evidence": ["review-clock.jsonl:1-12"]
}
```

Measure wall elapsed independently from active inspection/analysis, local tests/build/mutation,
and passive CI waiting. Use monotonic elapsed measurement where available; otherwise use
reliable timestamped logs and disclose precision. Verification includes baseline/build and
mutation, not just mutants. Record actual work, not suggested future commands. Specialist
work is included in elapsed time and identified in evidence; do not add concurrent agent
runtimes to elapsed. Never infer time from token counts or output length.

A number is nonnegative finite seconds; booleans are invalid. Unknown/unmeasured categories
are null, not guessed zero. Use all-null values and explain unavailable measurement when
no clock data exists. Any numeric measurement needs evidence. Each category is the union
of observed intervals for that category, so parallel tests are not counted twice within it.
Categories can overlap: the example's 100+90 does not imply 190 seconds elapsed. Never add
them into a total. Each known category cannot exceed a known elapsed total. Do not claim
precise exclusive attribution without interval evidence. Evidence is observational; the
validator checks its shape, not timing authenticity. Older records may omit timing.

Compare matched review mode, risk, scope and tool configuration before claiming a speedup.
Separate active work from test and CI delays. A time budget can stop optional work with an
honest partial/skipped status; it never clears a required gate or hides an unresolved defect.
Apart from the reviewer identity comparison, the delta qualification and coverage reuse are
reviewed outside the JSON validator; the validator checks revision/file accounting and the
recorded identities, not the truth of a qualifying prior review.

## Validate independently supplied identity and policy

Run the bundled [validator](../scripts/review_record.py) with review.json,
--expected-profile from the trusted invocation mode (never copied from the record),
--expected-base and --expected-head from a fresh trusted target read, and --changed-files
pointing to a JSON array of all current changed paths from the verified diff. Supply
--expected-requirements pointing to the independently captured expected-requirements.json
for a resolved contract in any profile. A missing inventory or expected criterion keeps the review
incomplete. If no verified blocker already determines the verdict, the result is
NEEDS_REVIEW. A recorded unmet criterion still blocks. Mismatched expected criterion text
invalidates the record. A general review with no applicable contract can proceed without an inventory.
Under issue-bound scope pass --expected-scope issue-bound from the trusted invocation and
--frozen-requirements pointing to the first completed round's expected-requirements.json
(on round one, the same file). Every issue-bound record needs it, round one included: without
it the record is invalid, so it can never approve. The record's requirement IDs and texts must equal that
inventory, and so must a supplied --expected-requirements, an explicitly empty one included;
any drift invalidates the record.
--frozen-requirements is rejected outside issue-bound scope.
Supply --expected-patch-digest for dirty input, --baseline-head and --delta-files for delta reuse,
and repeat --require-check for each required gate/pass from trusted policy and the review
plan. A check identity is any nonempty text, slashes included (a CI check name such as
`CI / lint`), and each appears once. Requiredness and completeness of that list must be resolved outside the artifact;
do not trust the record to define its own policy. Pass --policy-known only after that step.
An unknown required-check policy produces NEEDS_REVIEW. A record below the trusted minimum
schema is invalid. Use --min-schema 5 for current runs in all profiles.

To bind schema 5 to the intended skill, always pass --expected-skill-version and --expected-skill-fingerprint taken
from a trusted source, such as the pinned release commit hashed with a script copy outside
the installed package; a package's own script cannot vouch for that package. Pass
--expected-model-family from the trusted invocation that ran the review. On a re-review
pass --expected-previous-head, --expected-previous-skill-version,
--expected-previous-skill-fingerprint and --expected-previous-model-family from the pinned
prior report. The previous head is required on re-review and the previous model family
is required for delta. Each supplied expectation must match the record, and a record lacking the
field is rejected rather than assumed current. In archived records without these inputs the identities are
self-reported, and the previous head is verified only through the delta baseline; the
output says which (previous_head_verified, reviewer_identity, baseline_identity.verified).

The tool reads JSON and emits a decision; it never runs commands from records or reads
evidence targets. In schema 5 it exits 0 for ready, 1 for valid but not ready and 2 for
invalid, stale or inconsistent input. An invalid record
never authorizes approval. Schemas 1 through 3 reject a conflicting reviewer verdict.
Schema 4 retains both tool verdicts and the reviewer verdict separately.

The validator checks identity, coverage accounting, requirement states, finding lifecycle,
required check outcomes, verdict and run-status consistency. Its output states the
schema_version, the reviewed subject (base, head, patch_digest), skill (name, version and
fingerprint, each unknown for a record without identity) with skill_identity verified (both
expected values supplied and matched), self_reported or unknown, reviewer (host and
model_family) with reviewer_identity read the same way, scope (only when the record states
one) and requirements_frozen (issue-bound only, always true on a valid record),
non_blocking (active finding IDs grouped by basis, with out_of_scope listed only under issue-bound scope, empty outside aura-peer), unresolved_boundaries (finding IDs carrying
boundary_gap), unresolved_origins (finding IDs carrying origin_gap), residuals (active
base-origin Critical and Minor finding IDs), maintainer_decisions (each Critical peer
residual's ID mapped to its decision item), run_status (state, claimed,
approved_scope_status, causes, authorities, stopped and one reason per incompleteness source)
and, on a re-review, the new finding IDs grouped by present_at_previous_head and
baseline_identity: state, delta_allowed, disclosure_required (a qualified delta the report
must disclose), previous_skill, previous_reviewer, and verified (expected current and
previous skill fingerprints and model families all supplied and matched). An invalid
record prints valid false with run_status incomplete and cause unknown. Report run status
and approved scope status from this output, never from the run's own claim. It
cannot authenticate evidence or replace source review. A changed head/config/test selection
invalidates affected evidence under the protocol even when JSON syntax remains valid. Public review publication still requires
the session's explicit authorization and final current-head check.

## Verify anchors against the reviewed head

The validator checks anchor shape only. Locating anchors reads the reviewed files, so it is
a separate script, [verify_anchors.py](../scripts/verify_anchors.py), run after the
validator and before reporting or publishing:

```
python3 scripts/verify_anchors.py review.json --expected-head <head> \
  --changed-files changed.json --repo <checkout containing head>
```

Use the same trusted head and changed-file list as the validator. The script reads file
content from the head commit through git, never from the working tree, and checks that:

1. every quote resolves to exactly one line at its commit (the anchor's commit, else the
   reviewed head): the path is a regular UTF-8 file, the quote matches a whole line once
   each whitespace run is collapsed to one space and both ends are trimmed, and either the
   anchor's line is one of the matches or, without a line, the quote matches a single line.
   A quote of an open or deferred finding bound to another commit is a mismatch;
2. every open or deferred finding with route finding has a verified quote at head: in a
   changed file for origin change, in any file for origin base or unknown, unless it was
   admitted through the contract or the PR body (blocking reasons unmet_requirement,
   contradicted_claim or missing_issue). String and path-only anchors prove no location.
   The one exception is a path-only anchor on a file with no line to quote at head
   (deleted, not a regular file, not UTF-8, or blank), a changed file for origin change.
   A path absent at head counts as deleted only when the trusted changed-file list names
   it; a path that never existed is a mismatch. The output lists the exception under
   file_level and the report must disclose it. Closed
   findings are exempt: a fix that restores a file to its base state removes it from the
   diff, and their quotes stay checked at their own commit under check 1.

In schemas 3 through 5 verify every listed class instance independently. A change-origin code finding
needs an actual added or modified line in the merge-base diff. Include a changed caller
alongside unchanged evidence when it causes the regression. For a deleted line in a
surviving file, keep a head quote for context and add removed to the finding with the head
path, original line and quote at merge-base. Renames use the prior path automatically.
A wholly deleted file still uses the path-only exception. The repository must contain
the verified base and a unique merge base. Missing history is a verification limit.

It exits 0 when every check passes, 1 when any anchor mismatches, with the finding ID,
anchor index, path and problem of each, and 2 for invalid input or a git failure. Each
resolved anchor names one line and the commit it was found at. A
mismatch means the finding is not verified where the record says. Send it back to
verification at the head; correct the anchor only from that re-verification, never by
editing a quote until it matches, or move the concern to verification_gaps. Use the
resolved line for the report and any published comment. A dirty-input record
(patch_digest set) is refused because its reviewed content is not a commit; say in the
report that its anchors were not mechanically verified. Keep the command line and output
with validator-output.txt.
