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

Round one. R1: saved labels must survive navigating Back. Only changed line
form.ts:12 calls restore(saved) on Back. A new test covers the first save.
An approved isolated Bombadil trace with synthetic state records Save("A"), Next,
Back. The recorded label at base is A. On head the label is empty on both runs because restore reads a different key. The exact sequence was replayed
with the same settings on head. No other state differed.
