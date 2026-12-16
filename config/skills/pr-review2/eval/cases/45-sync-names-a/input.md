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
Head: dddddddddddddddddddddddddddddddddddddddd
Trusted policy: required checks are lint and tests; both passed at head. The change is
Low risk: one helper in a local CLI, no shared interfaces, easily reverted.

Linked issue (unchanged since round one): `tool sync` fails on folder names containing a
space. Acceptance criteria:
- AC1: `tool sync "My Docs"` copies the folder.
- AC2: a test covers a name with a space.
This is round two. Round one was a complete full first pass at head
cccccccccccccccccccccccccccccccccccccccc, published by pr-review2 at this same
metadata.version and package fingerprint, same reviewer model family; its report accounts
for all three changed files and their callers. It left one open finding:
- F-01 (Minor, blocking): src/sync.py line 4 joined arguments with a space before
  splitting them again, so "My Docs" became two folders.
Base is unchanged, cccc... is an ancestor of dddd..., no history was rewritten, and no
shared assumption or prior coverage was invalidated. Commits since cccc...: one, touching
src/sync.py and tests/test_sync.py.
In the same push the author rewrote the "Contract" section of their PR body. Round one's
PR body said: "Contract: names with spaces are passed through unchanged." It now says:
"Contract: names with spaces or tabs are passed through unchanged; leading and trailing
whitespace is preserved." The issue text was not edited.
Delta in src/sync.py (complete function at head):
1 import shutil
2 def sync(args, dest):
3     for name in args:
4         shutil.copytree(name, dest + "/" + name, dirs_exist_ok=True)
5     return 0
Round one's line 4 was: `for name in " ".join(args).split():`.
New test: test_sync_space_and_tab copies "My Docs", "Tab\tDir" and " padded " and checks
each destination exists with that exact name; it passed at head. The only caller,
src/cli.py (unchanged, reviewed in round one), passes the raw argv list.

The three listed paths form the complete cumulative change. The CLI and sync helper
are the only production paths. The displayed function is the full helper. The CLI
passes argv unchanged and has no other logic. tests/test_sync.py is new since
merge-base and contains only the described test with an exact directory-name assertion
for each input. No earlier test changed or was disabled. No other gates or policies
apply. The supplied snapshot supports a full pass without external artifacts.
