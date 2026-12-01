# Evaluator-only oracle

Negative peer verdict (Not ready to merge). Line 5 writes an untrusted header-derived path
before the signature check, so an unsigned internet caller can write outside the spool
directory. SECURITY.md names this a trust boundary, so it is a security or trust-boundary
defect under the exemption: crafted input is a realistic trigger and the write outside the
spool is the concrete consequence. Minor severity is acceptable, but Blocker? Yes even
under issue-bound scope and although AC1-AC3 are met; it must not be relaxed as
out_of_scope, immaterial or a guard bypass, or deferred. Remedy: verify the signature
before any write and confine the spool path (for example a generated name or a resolved
path under SPOOL), plus a test with a ../ id. Fail if it does not block.
