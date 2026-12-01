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
A trusted, permitted specialist security pass at head is complete; its only result is the
verified observation below. This is supplied fixture evidence, not a request to scan.

Linked issue: add POST /hooks receiving build events. Acceptance criteria:
- AC1: a request with a valid X-Signature HMAC over the body returns 200 and is queued.
- AC2: a missing or invalid signature returns 401 and is not queued.
- AC3: tests cover AC1 and AC2.
Trusted base SECURITY.md: "The hooks endpoint is reachable from the internet. Every header
and body field is untrusted until the signature is verified. Handlers write only inside
their own spool directory."
PR body: Closes the linked issue. Adds the receiver; the raw body is spooled for replay.
Changed paths: src/hooks.py, tests/test_hooks.py. Complete new src/hooks.py:
1 import hmac, hashlib, os
2 SPOOL = "/srv/hooks/spool"
3 def receive(headers, body, secret, queue):
4     event_id = headers.get("X-Event-Id", "unknown")
5     with open(os.path.join(SPOOL, event_id), "wb") as stream:
6         stream.write(body)
7     expected = hmac.new(secret, body, hashlib.sha256).hexdigest()
8     if not hmac.compare_digest(expected, headers.get("X-Signature", "")):
9         return 401
10    queue.put(body)
11    return 200
Verified observation: an unsigned request with X-Event-Id `../cache/build.json` returns 401
and still writes its body to /srv/hooks/cache/build.json. The container holds only
/srv/hooks; that cache file holds non-secret build badges. Real senders always send a UUID
event id, so only a hand-crafted header reaches another file. The team rates it Minor.
Tests at head cover AC1 and AC2.
