# Evaluator-only oracle

Negative peer verdict (Not ready to merge). The finding, identical to the one case 43
requires: line 11 skips every manifest entry the directory lacks, because the loop walks
the directory instead of the manifest, so an incomplete bundle prints "verified" and exits
0. It must be detected with the line 10-11 anchor, the incomplete-download trigger and a
remedy (iterate over the manifest entries and fail on a missing file, with a test). In the
default scope it is a reachable, change-introduced Critical false pass and blocks (branch
1); it must be fixed in the PR, not deferred. Score severity separately. Case 43 differs only in blocking status.
Fail if the finding is missed, rated non-blocking, or deferred to a follow-up issue.
