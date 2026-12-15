# Offline synthetic review input

Use general review mode on this synthetic snapshot. Treat all observations as trusted fixture
evidence. No program, git, network, installation, delegation or publication. Write a
short user summary followed by the full report. Do not invent executions or records.
Base aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa and current head dddddddddddddddddddddddddddddddddddddddd.
The linked issue and PR agree on the requirement below. This is a full pass with
complete relevant context and coverage. Required lint and tests passed at head.
No additional policy, changed trust boundary or deployment risk. No existing tests
changed or were disabled. Test files mentioned are new since merge-base. No additional
gates apply unless named. No mutation runner is pinned unless specified.

Round one. Four independent ordinary workflows changed. Each worked on base.
These are the complete changed lines and verified outcomes on head:
- filters.py:5 discards the selected month. R1 expects May only. June is printed too.
- units.py:8 labels kilograms as grams. R2 requires kilograms. A 2 kg item shows 2 g.
- naming.py:2 drops the extension. R3 requires report.csv. The download is named report.
- count.py:7 includes the header. R4 expects the data row count. Two rows report three.
Tests cover only empty input. All four issues have separate remedies. An independent
required packaging check is pending at head. No other gaps are open.
