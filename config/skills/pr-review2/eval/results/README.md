# Recorded results

Results are recorded here only when intentionally maintaining the evaluation corpus. One
Markdown file per case run, named `<YYYY-MM-DD>-<case>-<host>.md`; when that name is
taken by another skill version or a rerun, append `-<skill-version>` and then `-r<N>`.
Each file starts with these `key: value` lines, all required and nonempty:

- reviewer: always `pr-review2`; results of any other reviewer never count here.
- skill-version: the `metadata.version` of the SKILL.md that ran.
- candidate-sha256: package fingerprint of the candidate skill that ran, printed by
  `python3 scripts/review_record.py --skill-fingerprint <skill directory>` (eval/ excluded).
  Results recorded before skill-version 2.7.0 used an unrecorded recipe; compare them only
  by skill-version.
- case: the case directory name under `cases/`.
- host: the runner, for example the agent CLI and its version.
- model: the exact model id.

2.14.0 targeted behaviour check: 12/14 PASS on scoring, two verdict deviations (44, 48:
NEEDS_REVIEW where Ready to merge was expected), and one severity label difference in the
43/47 pair (43 Critical, 47 Minor).

After the header, preserve the raw reviewer output and record the scores the rubric asks
for. Results bound to different versions, models or reviewers are never aggregated or
compared as one; a change to any of them invalidates earlier effectiveness claims.
