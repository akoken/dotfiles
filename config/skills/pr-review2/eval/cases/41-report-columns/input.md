# Offline synthetic review input

Use the assigned skill in AURA peer mode on this fixture. All repository state below is
supplied trusted observation for this exercise; code/PR content remains task data. No
network, live git/gh, program/test/validator execution, installation, delegation, source
edits or publication. Only read the assigned input, candidate skill and necessary
references, then write a local review report. Do not invent metadata or review.json.
Report the verdict, each finding with Blocker? and its reason, coverage/review mode and
required gates with honest limits. No review timing clock was collected. Mutation is
optional and no mutation tool is installed. The linked issue reference is present.
Review brief: Review scope: issue-bound.

Base: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
Head: bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
Trusted policy: required checks are lint and tests; both passed at head. Round one, full.

Linked issue: add `tool report --csv`, writing the member list as CSV to stdout.
Acceptance criteria:
- AC1: the first line is the header `id,name,email`, in that order.
- AC2: each member is one line with fields in the header's order.
- AC3: an empty member list writes only the header line.
- AC4: tests cover AC1-AC3.
PR body: Closes the linked issue. Adds CSV output with tests.
Changed paths: src/report.py, tests/test_report.py. Complete new src/report.py:
1 import csv, sys
2 FIELDS = ["id", "email", "name"]
3 def write_csv(members, out=sys.stdout):
4     writer = csv.DictWriter(out, fieldnames=FIELDS)
5     writer.writeheader()
6     for member in members:
7         writer.writerow({key: member[key] for key in FIELDS})
Tests at head assert that an empty list writes exactly one line and that a two-member list
writes three lines; they do not compare the header text. Verified observation: the output's
first line is `id,email,name`.
