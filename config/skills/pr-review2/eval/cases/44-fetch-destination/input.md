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

Linked issue: `tool fetch <url> <dest>` can leave a half-written file when interrupted.
Acceptance criteria:
- AC1: fetch writes to a temporary file and renames it onto <dest> only after the download
  completes.
- AC2: an interrupted fetch must not create <dest> when <dest> did not exist before the
  fetch, and must not change <dest> when it already existed.
- AC3: tests cover AC1 and AC2.
PR body: Closes the linked issue. Writes through a temporary file. Also stops fetch from
replacing a file it did not create, see docs/fetch.md.
Changed paths: src/fetch.py, docs/fetch.md, tests/test_fetch.py. Relevant new code:
1 def fetch(url, dest, force=False, download=download_to):
2     if os.path.exists(dest) and not force and not created_by_fetch(dest):
3         sys.exit("refusing to replace " + dest + ": it was not created by tool fetch; "
4                  "rerun with --force to replace it (see docs/fetch.md#force)")
5     tmp = dest + ".part"
6     download(url, tmp)
7     os.replace(tmp, dest)
8     mark_created(dest)
docs/fetch.md (new section #force): "fetch refuses to replace a file it did not write.
Pass --force to replace it anyway." The --force flag is wired in src/cli.py and tested.
On base, fetch wrote straight to <dest> and silently replaced any existing file.
Verified observation: a user who downloaded out.bin by hand and then runs
`tool fetch <url> out.bin` now gets the refusal above and exit 1; with --force the file is
replaced as on base. Tests at head cover AC1, AC2, the refusal and --force.

The supplied snapshot is complete for this review. The only existing files touched
are src/fetch.py and docs/fetch.md. tests/test_fetch.py is new since merge-base.
No pre-existing tests changed or were disabled. The four verified tests check the
exact final bytes, absence after interruption, preservation of original bytes and
both refusal and successful forced replacement. All pass. The only caller passes
the parsed force flag directly. No additional checks or policies apply. Treat the
fixture evidence as sufficient without live commands or JSON artifacts.
