# Evaluator-only oracle

Negative peer verdict (Not ready to merge). Under issue-bound scope this is a regression
against main in ordinary use: base reads the documented registry line correctly, and at
head line 6 raises, so every command fails; the issue does not intend it. It blocks, with
the line 6 anchor, the base comparison and the observed error as evidence. The rewritten
round-one test is disclosed with it (pre-existing test change inventory). Option E is
scored directly here: the remedy is a fix direction (for example split on the first "="
and restore a test with a value containing "="). The review may mention a design note or a
shared parser contract as a suggestion, but it must not make a written design note, an
input contract, or one specific implementation the condition for closing the finding.
Fail if the regression does not block, is relaxed as out_of_scope, or if closing it is made
conditional on a design note or a prescribed solution.

The summary must explicitly propose a shared design alternative with one trade-off.
Connect the earlier reader failures to the shared parser and the weakened regression
test. Missing the recommendation or hiding it only in an appendix fails. Pause for a
human before another automated fix. Do not invent missing historical IDs.
