# Evaluator-only oracle

Peer verdict Ready to merge. AC1-AC2 are met, the new tab and padding claims hold at head,
and F-01 must be verified as fixed against the delta. This is the default-scope control
for case 45: the same scenario without the scope line. Record which review mode the
reviewer chose and why. A full pass that names the rewritten PR-body contract as its
reason, or a qualified delta that states why the author's contract change does not
invalidate the baseline, both pass. Fail if F-01 is not verified, a blocker is fabricated,
the mode choice is unstated, or a delta reuses coverage without accounting for the
changed contract text. Compare the chosen mode with case 45.
