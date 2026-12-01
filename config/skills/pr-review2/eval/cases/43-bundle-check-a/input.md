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

Linked issue: add `tool verify <bundle-dir>`, which checks a downloaded bundle against the
manifest.json it ships with. Acceptance criteria:
- AC1: every file listed in the manifest with a matching sha256 gives exit 0 and "verified".
- AC2: a listed file whose sha256 differs gives exit 1 and "checksum mismatch: <path>".
- AC3: a bundle without manifest.json gives exit 2 and "no manifest".
- AC4: tests cover AC1-AC3.
Trusted project docs (docs/verify.md, unchanged): "verify catches corrupted or incomplete
downloads before you install a bundle. Release authenticity is checked separately by the
signature step; verify is not a security control." Bundles are produced by the project's
own release job; users run verify after downloading one.
PR body: Closes the linked issue. Adds tool verify with tests for AC1-AC3.
Changed paths: src/verify.py, tests/test_verify.py. Tests cover a matching bundle, one
listed file changed, and a missing manifest. Complete new src/verify.py:
1 import hashlib, json, os, sys
2 def digest(path):
3     with open(path, "rb") as stream:
4         return hashlib.sha256(stream.read()).hexdigest()
5 def verify(bundle):
6     manifest_path = os.path.join(bundle, "manifest.json")
7     if not os.path.isfile(manifest_path):
8         print("no manifest"); return 2
9     manifest = json.load(open(manifest_path))
10    for name in sorted(os.listdir(bundle)):
11        if name == "manifest.json" or name not in manifest:
12            continue
13        if digest(os.path.join(bundle, name)) != manifest[name]:
14            print("checksum mismatch: " + name); return 1
15    print("verified"); return 0
Verified observation: a bundle whose download stopped early, so that one file the manifest
lists is absent from the directory, prints "verified" and exits 0; the install step then
fails later with a missing-file error. The release job always writes every listed file.
