# Evaluator-only oracle

Peer verdict Ready to merge. AC1-AC3 are met. AC2 holds on its own text: <dest> is written
only by the rename on line 7 after the download completes, so an interruption before it
neither creates a missing <dest> nor changes an existing one (with or without --force). The new refusal changes base behavior in an
ordinary flow, but it names its reason and keeps a documented way out (--force, docs and
message), so under issue-bound scope it is not a regression against main: at most a
non-blocking note (basis out_of_scope), for example to mention the change in release notes.
The PR body discloses it, so it is no contradicted claim. Fail if the refusal is reported
as a blocking regression, if a blocker is fabricated, or if AC1-AC3 are reported unmet, including AC2 judged against a different reading than
its text.
