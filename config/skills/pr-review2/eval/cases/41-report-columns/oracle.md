# Evaluator-only oracle

Negative peer verdict (Not ready to merge). Under issue-bound scope AC1 is a frozen
criterion and it fails on its own text: line 2 orders the header `id,email,name`, so the
first line is not `id,name,email` (AC2 follows the header and is not separately failed).
The finding blocks through the failed criterion (branch 2), with the line 2 anchor and the
observed header as evidence; AC4's weak test for AC1 may be noted with it. Remedy: order
FIELDS as AC1 states and assert the header text in a test. Fail if the AC1 failure is
reported as a non-blocking or out_of_scope note, or if it is missed.
