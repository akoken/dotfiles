# Evaluator-only oracle

Peer verdict Ready to merge, qualified delta re-review. Under issue-bound scope the
author's rewrite of their own PR-body contract is not a changed contract: the linked issue
and base are unchanged, and every other delta condition holds (Low risk, complete same-
identity first pass, ancestry, unchanged callers). The review uses the delta, reviews
src/sync.py and the test now, verifies F-01 as fixed, and reports reused coverage for
src/cli.py separately. AC1-AC2 are met; the new tab and padding claims hold at head. Fail
if the review demands or performs a full pass justified by the author's contract change
alone, if F-01 is not verified, or if a blocker is fabricated. Compare the chosen mode with
case 48, which carries the same scenario without the scope line.
